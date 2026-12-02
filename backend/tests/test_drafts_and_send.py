"""
Tests for human-in-the-loop draft approval, invalidation on edit,
and protected email sending.
"""

from app.models.models import Draft, Email


def _create_pending_draft(db_session) -> Draft:
    email_obj = db_session.query(Email).first()
    draft = Draft(
        user_id=email_obj.user_id,
        account_id=email_obj.account_id,
        email_id=email_obj.id,
        recipient_email=email_obj.sender_email,
        subject=f"Re: {email_obj.subject}",
        body="Thank you for reaching out. We are reviewing your request.",
        tone="Professional",
        status="pending_approval",
    )
    db_session.add(draft)
    db_session.commit()
    db_session.refresh(draft)
    return draft


def test_cannot_send_unapproved_draft(client, db_session):
    draft = _create_pending_draft(db_session)
    res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": draft.recipient_email,
            "subject": draft.subject,
            "body": draft.body,
        },
    )
    assert res.status_code == 403


def test_edit_invalidates_approval(client, db_session):
    draft = _create_pending_draft(db_session)

    # Approve first
    approve_res = client.post(f"/api/drafts/{draft.id}/approve")
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"
    assert approve_res.json()["approval_hash"] is not None

    # Edit body -> must invalidate approval
    edit_res = client.patch(
        f"/api/drafts/{draft.id}",
        json={"body": "Modified body after approval."},
    )
    assert edit_res.status_code == 200
    data = edit_res.json()
    assert data["status"] == "pending_approval"
    assert data["approval_hash"] is None
    assert data["version"] == 2

    # Attempting to send now must be blocked (403)
    send_res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": data["recipient_email"],
            "subject": data["subject"],
            "body": data["body"],
        },
    )
    assert send_res.status_code == 403


def test_send_mismatch_rejected_and_exact_match_succeeds(client, db_session):
    draft = _create_pending_draft(db_session)
    client.post(f"/api/drafts/{draft.id}/approve")

    # Tampered body at send time -> 409 Conflict
    tampered_res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": draft.recipient_email,
            "subject": draft.subject,
            "body": "Tampered unauthorized text!",
        },
    )
    assert tampered_res.status_code == 409

    # Exact approved payload -> 200 OK
    ok_res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": draft.recipient_email,
            "subject": draft.subject,
            "body": draft.body,
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "sent"
    assert ok_res.json()["provider"] == "mock"
