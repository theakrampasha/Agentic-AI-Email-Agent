"""
Email service abstraction supporting both a local Mock Gmail dataset
and a real Gmail API integration via Google OAuth 2.0.
"""

import base64
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, List, Optional
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Email, OAuthToken
from app.services.oauth_service import GoogleOAuthService


class BaseEmailService(ABC):
    """Unified interface for fetching and sending emails."""

    provider_name: str = "base"

    @abstractmethod
    def sync_emails(self, db: Session, max_results: int = 20) -> List[Email]:
        """Sync incoming emails into the local database."""

    @abstractmethod
    def send_email(
        self,
        db: Session,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send an approved email."""


class MockGmailService(BaseEmailService):
    """
    Mock Gmail service backed by `data/mock_emails.json`.

    Ideal for learning, offline development, and automated Pytest suites.
    """

    provider_name = "mock"

    def __init__(self, mock_path: Optional[str] = None):
        settings = get_settings()
        self.mock_path = Path(mock_path or settings.MOCK_EMAILS_PATH)
        self.sent_log: List[Dict[str, Any]] = []

    def sync_emails(self, db: Session, max_results: int = 20) -> List[Email]:
        if not self.mock_path.exists():
            return []

        with open(self.mock_path, "r", encoding="utf-8") as f:
            raw_emails = json.load(f)[:max_results]

        synced: List[Email] = []
        for item in raw_emails:
            existing = (
                db.query(Email)
                .filter(Email.external_id == item["external_id"])
                .first()
            )
            if existing:
                synced.append(existing)
                continue

            received_at = datetime.fromisoformat(
                item["received_at"].replace("Z", "+00:00")
            )
            email_obj = Email(
                external_id=item["external_id"],
                thread_id=item["thread_id"],
                sender_name=item.get("sender_name", ""),
                sender_email=item["sender_email"],
                recipient_email=item.get("recipient_email", "me@novaflow.io"),
                subject=item["subject"],
                body=item["body"],
                snippet=item.get("snippet") or item["body"][:140],
                is_read=bool(item.get("is_read", False)),
                received_at=received_at,
                source="mock",
                thread_history=item.get("thread_history", []),
            )
            db.add(email_obj)
            db.flush()
            synced.append(email_obj)

        db.commit()
        return synced

    def send_email(
        self,
        db: Session,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        msg_id = f"mock_sent_{int(datetime.now(timezone.utc).timestamp())}"
        record = {
            "external_message_id": msg_id,
            "recipient_email": recipient_email,
            "subject": subject,
            "body": body,
            "thread_id": thread_id,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
        self.sent_log.append(record)
        return record


class RealGmailService(BaseEmailService):
    """Real Gmail API service using stored Google OAuth 2.0 credentials."""

    provider_name = "gmail"

    def __init__(self):
        self.oauth_service = GoogleOAuthService()

    def _get_service(self, db: Session):
        creds = self.oauth_service.get_valid_credentials(db)
        if not creds:
            raise RuntimeError(
                "Google account is not connected. Please connect Gmail via OAuth 2.0 first."
            )
        return build("gmail", "v1", credentials=creds)

    @staticmethod
    def _decode_body(payload: dict) -> str:
        if "body" in payload and payload["body"].get("data"):
            raw = payload["body"]["data"]
            return base64.urlsafe_b64decode(raw).decode("utf-8", errors="replace")

        for part in payload.get("parts", []):
            mime = part.get("mimeType", "")
            if mime == "text/plain" and part.get("body", {}).get("data"):
                raw = part["body"]["data"]
                return base64.urlsafe_b64decode(raw).decode("utf-8", errors="replace")
            if part.get("parts"):
                nested = RealGmailService._decode_body(part)
                if nested:
                    return nested
        return ""

    @staticmethod
    def _parse_sender(from_header: str) -> tuple[str, str]:
        if "<" in from_header and ">" in from_header:
            name_part, email_part = from_header.split("<", 1)
            return name_part.strip().strip('"'), email_part.strip("> ").strip()
        return from_header.strip(), from_header.strip()

    def sync_emails(self, db: Session, max_results: int = 20) -> List[Email]:
        service = self._get_service(db)
        response = (
            service.users()
            .messages()
            .list(userId="me", maxResults=max_results, labelIds=["INBOX"])
            .execute()
        )
        messages = response.get("messages", [])
        synced: List[Email] = []

        for msg_meta in messages:
            ext_id = msg_meta["id"]
            existing = db.query(Email).filter(Email.external_id == ext_id).first()
            if existing:
                synced.append(existing)
                continue

            full_msg = (
                service.users()
                .messages()
                .get(userId="me", id=ext_id, format="full")
                .execute()
            )
            payload = full_msg.get("payload", {})
            headers = {
                h["name"].lower(): h["value"] for h in payload.get("headers", [])
            }
            sender_name, sender_email = self._parse_sender(headers.get("from", ""))
            subject = headers.get("subject", "(No Subject)")
            body = self._decode_body(payload) or full_msg.get("snippet", "")
            internal_ms = int(full_msg.get("internalDate", "0"))
            received_at = (
                datetime.fromtimestamp(internal_ms / 1000.0, tz=timezone.utc)
                if internal_ms
                else datetime.now(timezone.utc)
            )
            is_read = "UNREAD" not in full_msg.get("labelIds", [])

            email_obj = Email(
                external_id=ext_id,
                thread_id=full_msg.get("threadId", ext_id),
                sender_name=sender_name,
                sender_email=sender_email,
                recipient_email=headers.get("to", "me"),
                subject=subject,
                body=body,
                snippet=full_msg.get("snippet", body[:140]),
                is_read=is_read,
                received_at=received_at,
                source="gmail",
                thread_history=[],
            )
            db.add(email_obj)
            db.flush()
            synced.append(email_obj)

        db.commit()
        return synced

    def send_email(
        self,
        db: Session,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        service = self._get_service(db)
        message = EmailMessage()
        message.set_content(body)
        message["To"] = recipient_email
        message["Subject"] = subject

        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        payload: Dict[str, Any] = {"raw": encoded_message}
        if thread_id:
            payload["threadId"] = thread_id

        sent = (
            service.users()
            .messages()
            .send(userId="me", body=payload)
            .execute()
        )
        return {
            "external_message_id": sent.get("id"),
            "recipient_email": recipient_email,
            "subject": subject,
            "thread_id": sent.get("threadId", thread_id),
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }


def get_email_service(db: Session) -> BaseEmailService:
    """
    Factory returning RealGmailService if mode is 'gmail' and OAuth token exists,
    otherwise falling back cleanly to MockGmailService.
    """
    settings = get_settings()
    if settings.EMAIL_PROVIDER.lower() == "gmail":
        has_token = db.query(OAuthToken).filter(OAuthToken.provider == "google").first()
        if has_token:
            return RealGmailService()
    return MockGmailService()
