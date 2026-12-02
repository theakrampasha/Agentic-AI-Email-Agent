"""
Comprehensive automated tests for all 21+ automation decision scenarios,
category normalization, 24/7 weekend handling, response validation,
and configuration persistence.
"""

from datetime import datetime, timezone
import pytest

from app.agent.prompts import normalize_category
from app.models.models import AgentSetting, AutomationRule, Email, EmailAnalysis, SentEmail
from app.services.safety_engine import (
    evaluate_automation_and_safety,
    is_within_working_hours,
    validate_generated_response,
)


def _setup_rule(db_session, *, conditions=None, action="auto_send_ai_low_risk"):
    setting = db_session.query(AgentSetting).first()
    setting.rule_based_auto_reply = True
    setting.working_hours_only = False
    setting.reply_on_weekends = False  # Even with False, working_hours_only=False must allow 24/7!
    rule = AutomationRule(
        user_id=setting.user_id,
        account_id=setting.account_id,
        name="Intelligent Automatic Reply",
        is_enabled=True,
        priority_order=1,
        conditions=conditions or {"category": "Any Category", "subject_contains": "", "sender_domain": "", "is_unread": True},
        action=action,
    )
    db_session.add(rule)
    db_session.commit()
    return setting


def _make_email(db_session, setting, *, ext_id, sender="client@example.com", subject="Hello", body="Hi there", category="General Enquiry", confidence=0.92, injection=False):
    em = Email(
        user_id=setting.user_id,
        account_id=setting.account_id,
        external_id=ext_id,
        thread_id=f"thr_{ext_id}",
        sender_name="Client",
        sender_email=sender,
        recipient_email="me@novaflow.io",
        subject=subject,
        body=body,
        is_read=False,
        injection_suspected=injection,
    )
    db_session.add(em)
    db_session.flush()
    an = EmailAnalysis(
        email_id=em.id,
        summary="Summary",
        category=normalize_category(category),
        sentiment="Neutral",
        priority="Medium",
        sender_intent="Intent",
        response_required=True,
        confidence_score=confidence,
    )
    db_session.add(an)
    db_session.commit()
    return em, an


def test_saturday_weekend_allowed_when_working_hours_only_false(db_session):
    setting = _setup_rule(db_session)
    saturday = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    assert saturday.weekday() == 5
    assert is_within_working_hours(setting, now=saturday) is True


@pytest.mark.parametrize(
    "scenario,category,subject,body",
    [
        ("General greeting", "Greeting", "Hi team", "Good morning, hope you are doing well!"),
        ("Website development enquiry", "Sales Inquiry", "Website development quote", "We need a company website built."),
        ("Product features enquiry", "Product Inquiry", "Product features question", "Does NovaFlow support SSO?"),
        ("Basic customer support", "Customer Service", "How to export CSV", "Where can I download my report?"),
        ("Thank-you email", "Thank You Email", "Thanks for your help", "Thank you for the quick support!"),
        ("Business enquiry", "Business Enquiry", "Partnership opportunity", "We would like to discuss reselling."),
        ("General follow-up", "General Follow-up", "Checking in", "Following up on my message from Monday."),
    ],
)
def test_low_risk_categories_auto_reply_without_special_keywords(db_session, scenario, category, subject, body):
    setting = _setup_rule(db_session)
    em, an = _make_email(
        db_session, setting, ext_id=f"low_{scenario[:8]}", subject=subject, body=body, category=category
    )
    res = evaluate_automation_and_safety(db_session, em, an, setting)
    assert res["auto_send_authorized"] is True, f"{scenario} failed: {res}"
    assert res["acknowledgement_only"] is False


@pytest.mark.parametrize(
    "scenario,category,subject,body",
    [
        ("Interview invitation", "Recruitment", "Interview Invitation", "We would like to invite you for an interview."),
        ("Meeting request", "Meeting Request", "Quick sync with agenda", "Can we meet next week? Here is the agenda."),
        ("Subscription expiry reminder", "Payment Related", "Subscription expires soon", "Your subscription renewal reminder: expires in 5 days."),
    ],
)
def test_acknowledgement_categories_auto_acknowledge(db_session, scenario, category, subject, body):
    setting = _setup_rule(db_session)
    em, an = _make_email(
        db_session, setting, ext_id=f"ack_{scenario[:8]}", subject=subject, body=body, category=category
    )
    res = evaluate_automation_and_safety(db_session, em, an, setting)
    assert res["auto_send_authorized"] is True, f"{scenario} failed: {res}"
    assert res["acknowledgement_only"] is True


@pytest.mark.parametrize(
    "scenario,category,subject,body",
    [
        ("Financial transaction", "Payment Related", "Wire transfer request", "Please wire transfer $5000 to bank account 1234."),
        ("Employment offer acceptance", "Recruitment", "Offer Letter", "Please review the attached offer letter and compensation package."),
        ("Legal agreement", "Legal Related", "Master Services Contract", "Please sign the legal agreement and NDA."),
        ("Security alert", "Security Alert", "Suspicious login", "Unauthorized access detected on your workspace."),
    ],
)
def test_high_risk_categories_require_human_approval(db_session, scenario, category, subject, body):
    setting = _setup_rule(db_session)
    em, an = _make_email(
        db_session, setting, ext_id=f"high_{scenario[:8]}", subject=subject, body=body, category=category
    )
    res = evaluate_automation_and_safety(db_session, em, an, setting)
    assert res["auto_send_authorized"] is False
    assert res["action"] == "request_human_approval"


def test_promotional_newsletter_and_self_email_and_duplicate_ignored(db_session):
    setting = _setup_rule(db_session)

    # Newsletter
    em_news, an_news = _make_email(
        db_session, setting, ext_id="news_1", subject="Weekly Newsletter", body="Click to unsubscribe", category="Newsletter"
    )
    assert evaluate_automation_and_safety(db_session, em_news, an_news, setting)["action"] == "ignore"

    # Self outgoing email loop prevention
    em_self, an_self = _make_email(
        db_session, setting, ext_id="self_1", sender="me@novaflow.io", subject="Re: Hello", body="Reply", category="General Enquiry"
    )
    assert evaluate_automation_and_safety(db_session, em_self, an_self, setting)["action"] == "ignore"

    # Duplicate email
    em_dup, an_dup = _make_email(db_session, setting, ext_id="dup_1", subject="Question", body="Help", category="General Enquiry")
    db_session.add(
        SentEmail(
            user_id=setting.user_id,
            account_id=setting.account_id,
            email_id=em_dup.id,
            recipient_email=em_dup.sender_email,
            subject="Re: Question",
            body="Done",
            provider="mock",
            sent_mode="auto_rule",
        )
    )
    db_session.commit()
    assert evaluate_automation_and_safety(db_session, em_dup, an_dup, setting)["action"] == "ignore"


def test_prompt_injection_and_post_generation_validation():
    ok, _ = validate_generated_response("Thank you for reaching out. We will review shortly.", acknowledgement_only=True)
    assert ok is True

    bad_secret, _ = validate_generated_response("Your OTP is 445566 and password is abc.", acknowledgement_only=False)
    assert bad_secret is False

    bad_commit, _ = validate_generated_response("We accept the offer and payment is authorized.", acknowledgement_only=True)
    assert bad_commit is False


def test_agent_configuration_persistence_via_api(client):
    accs = client.get("/api/accounts").json()
    acc_id = accs[0]["id"]

    res = client.patch(
        f"/api/accounts/{acc_id}/agent-config",
        json={
            "category_response_modes": {
                "General Enquiry": "Automatic Low-Risk Reply",
                "Newsletter": "Ignore",
            }
        },
    )
    assert res.status_code == 200

    reloaded = client.get(f"/api/accounts/{acc_id}/agent-config").json()
    assert reloaded["category_response_modes"]["General Enquiry"] == "Automatic Low-Risk Reply"
    assert reloaded["category_response_modes"]["Newsletter"] == "Ignore"
