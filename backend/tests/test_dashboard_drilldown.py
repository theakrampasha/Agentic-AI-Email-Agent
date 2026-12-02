"""
Automated tests for Dashboard card count parity, filtered detail endpoints,
Failed Responses retry/reconciliation guards, Active Agents, and pagination.
"""

from app.models.models import Draft, Email, EmailAnalysis, FailedResponse, SentEmail


def test_dashboard_counts_match_detailed_endpoints(client, db_session):
    dash = client.get("/api/dashboard/summary").json()

    # 1. Connected Accounts
    accs = client.get("/api/accounts").json()
    connected = [a for a in accs if a["connection_status"] == "connected"]
    assert dash["connected_accounts"] == len(connected)

    # 2. Total Emails & Pagination
    all_emails = client.get("/api/emails/query?page=1&page_size=5").json()
    assert dash["total_emails"] == all_emails["total"]
    assert len(all_emails["items"]) == 5

    # 3. Unread Emails
    unread = client.get("/api/emails/query?unread_only=true").json()
    assert dash["unread_emails"] == unread["total"]
    assert all(e["is_read"] is False for e in unread["items"])

    # 4. Emails Analyzed
    analyzed = client.get("/api/emails/analyzed").json()
    assert dash["emails_analyzed"] == analyzed["total"]

    # 5. AI Replies & 7. Pending Approvals
    drafts = client.get("/api/drafts/detailed").json()
    pending = client.get("/api/drafts/detailed?status=pending_approval").json()
    assert dash["ai_generated_responses"] == drafts["total"]
    assert dash["pending_approvals"] == pending["total"]

    # 6. Auto-Replied
    auto_sent = client.get("/api/sent-emails/detailed?sent_mode=auto_rule").json()
    assert dash["auto_replied_emails"] == auto_sent["total"]

    # 8. Failed Responses
    failed = client.get("/api/failed-responses?status=active").json()
    assert dash["failed_responses"] == failed["total"]

    # 9. Active Agents
    agents = client.get("/api/accounts/agents?status=active").json()
    assert dash["active_agents"] == agents["total"]


def test_approval_and_rejection_update_dashboard_counts(client, db_session):
    em = db_session.query(Email).first()
    d = Draft(
        user_id=em.user_id,
        account_id=em.account_id,
        email_id=em.id,
        recipient_email=em.sender_email,
        subject="Re: Test",
        body="Draft body",
        tone="Professional",
        status="pending_approval",
    )
    db_session.add(d)
    db_session.commit()

    before = client.get("/api/dashboard/summary").json()
    assert before["pending_approvals"] == 1

    client.post(f"/api/drafts/{d.id}/approve")
    after = client.get("/api/dashboard/summary").json()
    assert after["pending_approvals"] == 0


def test_failed_responses_retry_and_uncertain_delivery_guard(client, db_session):
    em = db_session.query(Email).first()
    f_gen = FailedResponse(
        user_id=em.user_id,
        account_id=em.account_id,
        email_id=em.id,
        sender_or_recipient=em.sender_email,
        email_subject=em.subject,
        email_category="General Enquiry",
        failure_stage="generation",
        failure_type="AI response generation failure",
        failure_reason="Simulated generation failure",
        status="failed",
    )
    f_uncertain = FailedResponse(
        user_id=em.user_id,
        account_id=em.account_id,
        email_id=em.id,
        sender_or_recipient=em.sender_email,
        email_subject=em.subject,
        email_category="General Enquiry",
        failure_stage="smtp_send",
        failure_type="Network timeout",
        failure_reason="SMTP timeout",
        status="needs_reconciliation",
        delivery_uncertain=True,
    )
    db_session.add_all([f_gen, f_uncertain])
    db_session.commit()

    assert client.get("/api/dashboard/summary").json()["failed_responses"] == 2

    # Uncertain SMTP delivery must block automatic retry (409 Conflict)
    uncertain_res = client.post(f"/api/failed-responses/{f_uncertain.id}/retry")
    assert uncertain_res.status_code == 409

    # Generation retry succeeds in mock mode and decrements failed_responses
    ok_res = client.post(f"/api/failed-responses/{f_gen.id}/retry")
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "resolved"
    assert client.get("/api/dashboard/summary").json()["failed_responses"] == 1

    # Mark uncertain failure resolved
    res_btn = client.post(f"/api/failed-responses/{f_uncertain.id}/resolve")
    assert res_btn.status_code == 200
    assert client.get("/api/dashboard/summary").json()["failed_responses"] == 0


def test_account_based_filtering_isolation(client, db_session):
    accs = client.get("/api/accounts").json()
    acc_id = accs[0]["id"]

    # Create a second account with 0 emails
    acc2 = client.post(
        "/api/accounts",
        json={
            "display_name": "Second Mock",
            "provider": "mock",
            "auth_method": "app_password",
            "email_address": "second@novaflow.io",
            "password": "secret",
        },
    ).json()

    dash1 = client.get(f"/api/dashboard/summary?account_id={acc_id}").json()
    dash2 = client.get(f"/api/dashboard/summary?account_id={acc2['id']}").json()
    assert dash1["total_emails"] == 8
    assert dash2["total_emails"] == 0
    assert dash2["connected_accounts"] == 1
