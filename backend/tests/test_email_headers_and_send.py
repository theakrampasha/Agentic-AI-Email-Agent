"""
Regression tests for RFC 5322 email header unfolding, CRLF injection prevention,
Python 3.14 EmailMessage compatibility, manual & automatic SMTP sending,
failure handling, safe retry, and duplicate send prevention (using mocked SMTP).
"""

import smtplib
import pytest

from app.core.email_headers import (
    normalize_message_id,
    normalize_references,
    unfold_and_validate_header,
    validate_email_address_header,
)
from app.models.models import Draft, Email, EmailAccount, EncryptedEmailCredential, FailedResponse, SentEmail
from app.core.security import encrypt_secret
from app.services.providers.imap_smtp_adapter import ImapSmtpAdapter


def test_header_unfolding_and_validation_cases():
    # Normal References header
    assert (
        normalize_references("<msg1@example.com>", "<msg2@example.com>")
        == "<msg1@example.com> <msg2@example.com>"
    )

    # Folded multiline References header (CRLF + tab / LF + space)
    folded = "<msg1@a.com>\r\n\t<msg2@b.com>\n <msg3@c.com>"
    assert (
        normalize_references(folded, "<msg3@c.com>")
        == "<msg1@a.com> <msg2@b.com> <msg3@c.com>"
    )

    # Missing References header falls back to In-Reply-To
    assert normalize_references(None, "<only@example.com>") == "<only@example.com>"
    assert normalize_references("", None) is None

    # Invalid message ID rejected in strict mode
    with pytest.raises(ValueError):
        normalize_references("not-a-valid-msgid", strict=True)
    with pytest.raises(ValueError):
        normalize_message_id("invalid-no-at", strict=True)

    # CRLF header injection rejected
    with pytest.raises(ValueError):
        unfold_and_validate_header("Hello\r\nBcc: evil@attacker.com", "Subject")
    with pytest.raises(ValueError):
        normalize_references("<a@b.com>\r\nX-Injected: true", strict=True)
    with pytest.raises(ValueError):
        validate_email_address_header("user@example.com\r\nBcc: evil@x.com", "To")


def test_imap_smtp_adapter_send_reply_python314_folded_references(monkeypatch):
    sent_messages = []

    class FakeSMTP:
        def send_message(self, msg):
            sent_messages.append(msg)

        def quit(self):
            pass

    adapter = ImapSmtpAdapter(
        email_address="sender@gmail.com",
        username="sender@gmail.com",
        password="app_password",
        imap_host="imap.gmail.com",
        imap_port=993,
        imap_security="SSL/TLS",
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        smtp_security="STARTTLS",
    )
    monkeypatch.setattr(adapter, "_validate_hosts", lambda: None)
    monkeypatch.setattr(adapter, "_connect_smtp", lambda: FakeSMTP())

    folded_refs = "<id1@mail.gmail.com>\r\n\t<id2@mail.gmail.com>"
    res = adapter.send_reply(
        recipient_email="client@example.com",
        subject="Re: Project\r\n Update",
        body="Reply body",
        in_reply_to="<id2@mail.gmail.com>",
        references=folded_refs,
    )
    assert len(sent_messages) == 1
    msg = sent_messages[0]
    assert msg["References"] == "<id1@mail.gmail.com> <id2@mail.gmail.com>"
    assert msg["In-Reply-To"] == "<id2@mail.gmail.com>"
    assert msg["Subject"] == "Re: Project Update"
    assert "\r" not in res["references"] and "\n" not in res["references"]


def test_manual_send_failure_preserves_approved_draft_and_retry_succeeds(client, db_session, monkeypatch):
    # Create a Gmail account with encrypted dummy password
    user_id = db_session.query(Email).first().user_id
    acc = EmailAccount(
        user_id=user_id,
        display_name="Test Gmail",
        email_address="testgmail@gmail.com",
        provider="gmail",
        auth_method="app_password",
        imap_host="imap.gmail.com",
        imap_port=993,
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        connection_status="connected",
        is_active=True,
    )
    db_session.add(acc)
    db_session.flush()
    db_session.add(
        EncryptedEmailCredential(
            account_id=acc.id,
            user_id=user_id,
            encrypted_password=encrypt_secret("dummy_app_pw"),
        )
    )
    em = Email(
        user_id=user_id,
        account_id=acc.id,
        external_id="gmail_msg_20",
        thread_id="thr_20",
        message_id_header="<msg20@mail.gmail.com>",
        references_header="<msg19@mail.gmail.com>\r\n\t<msg20@mail.gmail.com>",
        sender_name="Partner",
        sender_email="partner@example.com",
        recipient_email="testgmail@gmail.com",
        subject="Partnership",
        body="Let's connect.",
        is_read=False,
    )
    db_session.add(em)
    db_session.flush()
    draft = Draft(
        user_id=user_id,
        account_id=acc.id,
        email_id=em.id,
        recipient_email="partner@example.com",
        subject="Re: Partnership",
        body="Sounds great!",
        tone="Professional",
        status="pending_approval",
    )
    db_session.add(draft)
    db_session.commit()

    # Approve draft
    assert client.post(f"/api/drafts/{draft.id}/approve").status_code == 200

    # 1. Simulate SMTP failure -> must return 502 (not 500), keep draft approved, and record FailedResponse
    def fail_connect(self):
        raise smtplib.SMTPAuthenticationError(535, b"Auth failed")

    monkeypatch.setattr(ImapSmtpAdapter, "_validate_hosts", lambda self: None)
    monkeypatch.setattr(ImapSmtpAdapter, "_connect_smtp", fail_connect)

    fail_res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": draft.recipient_email,
            "subject": draft.subject,
            "body": draft.body,
        },
    )
    assert fail_res.status_code == 502
    db_session.refresh(draft)
    assert draft.status == "approved"  # NOT marked as sent!
    assert db_session.query(SentEmail).filter(SentEmail.draft_id == draft.id).count() == 0
    failure = db_session.query(FailedResponse).filter(FailedResponse.draft_id == draft.id).first()
    assert failure is not None
    assert failure.failure_stage == "smtp_send"

    # 2. Recover SMTP and retry via /api/failed-responses/{id}/retry -> succeeds!
    class OkSMTP:
        def send_message(self, msg):
            pass

        def quit(self):
            pass

    monkeypatch.setattr(ImapSmtpAdapter, "_connect_smtp", lambda self: OkSMTP())
    retry_res = client.post(f"/api/failed-responses/{failure.id}/retry")
    assert retry_res.status_code == 200
    assert retry_res.json()["status"] == "resolved"
    db_session.refresh(draft)
    assert draft.status == "sent"

    # 3. Duplicate send attempt must be blocked
    dup_res = client.post(
        f"/api/drafts/{draft.id}/send",
        json={
            "recipient_email": draft.recipient_email,
            "subject": draft.subject,
            "body": draft.body,
        },
    )
    assert dup_res.status_code == 400
