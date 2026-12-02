"""
Mock IMAP/SMTP provider adapter for offline development and Pytest suites.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.providers.base import ConnectionTestResult, EmailProviderAdapter


class MockProviderAdapter(EmailProviderAdapter):
    """Simulates IMAP/SMTP connection testing, fetching, and sending without network calls."""

    def __init__(self, email_address: str, password: Optional[str] = None):
        self.email_address = email_address
        self.password = password

    def test_connection(self) -> ConnectionTestResult:
        if self.password == "invalid_test_pass":
            return ConnectionTestResult(
                success=False,
                status_code="invalid_credentials",
                message="Invalid credentials",
            )
        return ConnectionTestResult(
            success=True,
            status_code="connected",
            message="Connection successful",
            imap_ok=True,
            smtp_ok=True,
        )

    def fetch_new_emails(self, limit: int = 20) -> List[Dict[str, Any]]:
        settings = get_settings()
        path = Path(settings.MOCK_EMAILS_PATH)
        if not path.exists():
            return []
        with open(path, "r", encoding="utf-8") as f:
            raw_list = json.load(f)[:limit]

        normalized = []
        for item in raw_list:
            rec_dt = datetime.fromisoformat(item["received_at"].replace("Z", "+00:00"))
            normalized.append(
                {
                    "external_id": item["external_id"],
                    "thread_id": item["thread_id"],
                    "message_id_header": f"<{item['external_id']}@mock.novaflow.io>",
                    "in_reply_to": None,
                    "references_header": None,
                    "sender_name": item.get("sender_name", ""),
                    "sender_email": item["sender_email"],
                    "recipient_email": self.email_address,
                    "subject": item["subject"],
                    "body": item["body"],
                    "snippet": item.get("snippet") or item["body"][:140],
                    "is_read": bool(item.get("is_read", False)),
                    "received_at": rec_dt,
                    "source": "mock",
                    "thread_history": item.get("thread_history", []),
                }
            )
        return normalized

    def send_reply(
        self,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
        references: Optional[str] = None,
    ) -> Dict[str, Any]:
        return {
            "external_message_id": f"mock_sent_{int(datetime.now(timezone.utc).timestamp())}",
            "recipient_email": recipient_email,
            "subject": subject,
            "in_reply_to": in_reply_to,
        }
