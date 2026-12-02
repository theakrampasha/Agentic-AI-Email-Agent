"""
Tests for word-boundary sensitive keyword detection, context-aware auto-reply
policies, Any Category wildcard rules, per-category response modes, and
mandatory human approval guardrails.
"""

from app.models.models import AgentSetting, AutomationRule, Email, EmailAnalysis
from app.services.safety_engine import assess_email_risk, evaluate_automation_and_safety


def _make_email_and_analysis(db_session, *, sender_email, subject, body, category, ext_id):
    setting = db_session.query(AgentSetting).first()
    em = Email(
        user_id=setting.user_id,
        account_id=setting.account_id,
        external_id=ext_id,
        thread_id=f"thr_{ext_id}",
        sender_name="Tester",
        sender_email=sender_email,
        recipient_email="me@novaflow.io",
        subject=subject,
        body=body,
        is_read=False,
    )
    db_session.add(em)
    db_session.flush()
    analysis = EmailAnalysis(
        email_id=em.id,
        summary="Test summary",
        category=category,
        sentiment="Neutral",
        priority="Medium",
        sender_intent="Test intent",
        response_required=True,
    )
    db_session.add(analysis)
    db_session.commit()
    return em, analysis, setting


def test_agenda_does_not_trigger_nda_but_real_nda_does(db_session):
    em_ok, an_ok, setting = _make_email_and_analysis(
        db_session,
        sender_email="alice@partner.com",
        subject="Meeting Request: Q1 Planning",
        body="Hi, here is the meeting agenda for Tuesday's sync.",
        category="Meeting Request",
        ext_id="test_agenda_1",
    )
    risk_ok = assess_email_risk(em_ok, an_ok)
    assert risk_ok["requires_human_approval"] is False
    assert risk_ok["risk_level"] == "Low"

    em_nda, an_nda, _ = _make_email_and_analysis(
        db_session,
        sender_email="legal@partner.com",
        subject="Please sign attached NDA",
        body="Could you review and sign the mutual NDA before our call?",
        category="Meeting Request",
        ext_id="test_nda_2",
    )
    risk_nda = assess_email_risk(em_nda, an_nda)
    assert risk_nda["requires_human_approval"] is True
    assert risk_nda["risk_level"] == "High"


def test_general_enquiry_and_any_category_rule_case_insensitive(db_session):
    em, an, setting = _make_email_and_analysis(
        db_session,
        sender_email="lead@acme.org",
        subject="Product Pricing Inquiry",
        body="Hello, can you share details about your Starter plan?",
        category="General Enquiry",
        ext_id="test_gen_3",
    )
    setting.rule_based_auto_reply = True
    setting.reply_on_weekends = True
    rule = AutomationRule(
        user_id=setting.user_id,
        account_id=setting.account_id,
        name="Auto Reply Enquiries",
        is_enabled=True,
        priority_order=1,
        conditions={
            "category": "Any Category",
            "subject_contains": "PRICING",
            "sender_domain": "acme.org",
        },
        action="auto_send_ai_low_risk",
    )
    db_session.add(rule)
    db_session.commit()

    res = evaluate_automation_and_safety(db_session, em, an, setting)
    assert res["auto_send_authorized"] is True
    assert res["matched_rule"] == "Auto Reply Enquiries"
    assert res["risk_level"] == "Low"


def test_recruitment_intro_allows_ack_but_offer_requires_approval(db_session):
    em_intro, an_intro, setting = _make_email_and_analysis(
        db_session,
        sender_email="recruiter@talent.io",
        subject="Interview Invitation for Backend Role",
        body="Hi, we would like to invite you for an introductory recruiter screen.",
        category="Recruitment",
        ext_id="test_rec_4",
    )
    setting.rule_based_auto_reply = True
    setting.reply_on_weekends = True
    setting.category_response_modes = {"Recruitment": "Automatic Acknowledgement"}
    db_session.commit()

    res_intro = evaluate_automation_and_safety(db_session, em_intro, an_intro, setting)
    assert res_intro["auto_send_authorized"] is True
    assert res_intro["acknowledgement_only"] is True

    em_offer, an_offer, _ = _make_email_and_analysis(
        db_session,
        sender_email="hr@talent.io",
        subject="Your Employment Offer Letter",
        body="Please review your offer letter and compensation package.",
        category="Recruitment",
        ext_id="test_rec_5",
    )
    res_offer = evaluate_automation_and_safety(db_session, em_offer, an_offer, setting)
    assert res_offer["auto_send_authorized"] is False
    assert res_offer["policy_result"] == "mandatory_human_approval"


def test_subscription_reminder_allows_ack_but_payment_requires_approval(db_session):
    em_sub, an_sub, setting = _make_email_and_analysis(
        db_session,
        sender_email="billing@saas.io",
        subject="Your subscription expires in 3 days",
        body="Friendly reminder: your subscription renewal reminder for Pro plan.",
        category="Payment Related",
        ext_id="test_sub_6",
    )
    setting.rule_based_auto_reply = True
    setting.reply_on_weekends = True
    setting.category_response_modes = {"Payment Related": "Automatic Acknowledgement"}
    db_session.commit()

    res_sub = evaluate_automation_and_safety(db_session, em_sub, an_sub, setting)
    assert res_sub["auto_send_authorized"] is True
    assert res_sub["acknowledgement_only"] is True

    em_pay, an_pay, _ = _make_email_and_analysis(
        db_session,
        sender_email="finance@vendor.io",
        subject="Wire transfer & bank account details",
        body="Please send payment to our new bank account via wire transfer.",
        category="Payment Related",
        ext_id="test_pay_7",
    )
    res_pay = evaluate_automation_and_safety(db_session, em_pay, an_pay, setting)
    assert res_pay["auto_send_authorized"] is False
    assert res_pay["policy_result"] == "mandatory_human_approval"


def test_legal_agreement_never_auto_sent_even_with_any_category_rule(db_session):
    em_leg, an_leg, setting = _make_email_and_analysis(
        db_session,
        sender_email="counsel@firm.com",
        subject="Master Services Contract Review",
        body="Attached is the legal agreement and contract for signature.",
        category="Legal Related",
        ext_id="test_leg_8",
    )
    setting.rule_based_auto_reply = True
    setting.reply_on_weekends = True
    db_session.add(
        AutomationRule(
            user_id=setting.user_id,
            account_id=setting.account_id,
            name="Catch All",
            is_enabled=True,
            priority_order=1,
            conditions={"category": "Any Category"},
            action="auto_send_ai_low_risk",
        )
    )
    db_session.commit()

    res_leg = evaluate_automation_and_safety(db_session, em_leg, an_leg, setting)
    assert res_leg["auto_send_authorized"] is False
    assert res_leg["policy_result"] == "mandatory_human_approval"
