"""
Base provider adapter interface and official provider presets.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

PROVIDER_PRESETS: Dict[str, Dict[str, Any]] = {
    "gmail": {
        "label": "Gmail",
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "imap_security": "SSL/TLS",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "supported_auth_methods": ["app_password", "oauth2"],
    },
    "yahoo": {
        "label": "Yahoo Mail",
        "imap_host": "imap.mail.yahoo.com",
        "imap_port": 993,
        "imap_security": "SSL/TLS",
        "smtp_host": "smtp.mail.yahoo.com",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "supported_auth_methods": ["app_password"],
    },
    "outlook": {
        "label": "Outlook / Microsoft 365",
        "imap_host": "outlook.office365.com",
        "imap_port": 993,
        "imap_security": "SSL/TLS",
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "supported_auth_methods": ["oauth2"],
    },
    "custom": {
        "label": "Custom IMAP/SMTP",
        "imap_host": "",
        "imap_port": 993,
        "imap_security": "SSL/TLS",
        "smtp_host": "",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "supported_auth_methods": ["app_password"],
    },
    "mock": {
        "label": "Mock Email Server",
        "imap_host": "mock.local",
        "imap_port": 993,
        "imap_security": "SSL/TLS",
        "smtp_host": "mock.local",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "supported_auth_methods": ["mock", "app_password"],
    },
}


@dataclass
class ConnectionTestResult:
    success: bool
    status_code: str
    message: str
    imap_ok: bool = False
    smtp_ok: bool = False


class EmailProviderAdapter(ABC):
    """Unified interface for testing, fetching, and sending emails for an account."""

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        """Verify incoming (IMAP/API) and outgoing (SMTP/API) auth without sending an email."""

    @abstractmethod
    def fetch_new_emails(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Fetch recent incoming emails as normalized dictionaries."""

    @abstractmethod
    def send_reply(
        self,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
        references: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send an email reply preserving threading headers."""
