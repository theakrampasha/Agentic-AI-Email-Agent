"""
Provider adapter factory for EmailAccount records.
"""

from typing import Optional
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.models import EmailAccount, EncryptedEmailCredential
from app.services.providers.base import PROVIDER_PRESETS, ConnectionTestResult, EmailProviderAdapter
from app.services.providers.imap_smtp_adapter import ImapSmtpAdapter
from app.services.providers.mock_adapter import MockProviderAdapter


def build_adapter_for_params(
    provider: str,
    auth_method: str,
    email_address: str,
    password: str = "",
    imap_host: str = "",
    imap_port: int = 993,
    imap_security: str = "SSL/TLS",
    smtp_host: str = "",
    smtp_port: int = 587,
    smtp_security: str = "STARTTLS",
    username: str = "",
    has_oauth_token: bool = False,
) -> tuple[Optional[EmailProviderAdapter], Optional[ConnectionTestResult]]:
    """
    Validate provider + auth_method combination and return either an
    EmailProviderAdapter or an immediate ConnectionTestResult error.
    """
    prov = (provider or "").strip().lower()
    auth = (auth_method or "").strip().lower()

    if prov not in PROVIDER_PRESETS:
        return None, ConnectionTestResult(
            success=False,
            status_code="unsupported_provider",
            message=f"Unsupported email provider: {provider}",
        )

    preset = PROVIDER_PRESETS[prov]
    if auth not in preset["supported_auth_methods"]:
        return None, ConnectionTestResult(
            success=False,
            status_code="auth_not_supported",
            message="Authentication method not supported",
        )

    if prov == "mock":
        return MockProviderAdapter(email_address=email_address, password=password), None

    if auth == "oauth2":
        if not has_oauth_token:
            return None, ConnectionTestResult(
                success=False,
                status_code="oauth_required",
                message="OAuth authorization required",
            )
        # OAuth-backed sending/fetching uses RealGmailService or Graph/OAuth
        return MockProviderAdapter(email_address=email_address), None

    # App Password / IMAP-SMTP
    if not password:
        return None, ConnectionTestResult(
            success=False,
            status_code="app_password_required",
            message="App Password required",
        )

    resolved_imap_host = imap_host or preset["imap_host"]
    resolved_smtp_host = smtp_host or preset["smtp_host"]
    return (
        ImapSmtpAdapter(
            email_address=email_address,
            username=username or email_address,
            password=password,
            imap_host=resolved_imap_host,
            imap_port=imap_port or preset["imap_port"],
            imap_security=imap_security or preset["imap_security"],
            smtp_host=resolved_smtp_host,
            smtp_port=smtp_port or preset["smtp_port"],
            smtp_security=smtp_security or preset["smtp_security"],
        ),
        None,
    )


def get_adapter_for_account(db: Session, account: EmailAccount) -> EmailProviderAdapter:
    """Resolve the active EmailProviderAdapter for a persisted EmailAccount."""
    cred = (
        db.query(EncryptedEmailCredential)
        .filter(EncryptedEmailCredential.account_id == account.id)
        .first()
    )
    password = decrypt_secret(cred.encrypted_password) if cred and cred.encrypted_password else ""
    has_oauth = bool(cred and cred.encrypted_access_token)
    adapter, err = build_adapter_for_params(
        provider=account.provider,
        auth_method=account.auth_method,
        email_address=account.email_address,
        password=password or "",
        imap_host=account.imap_host or "",
        imap_port=account.imap_port or 993,
        imap_security=account.imap_security or "SSL/TLS",
        smtp_host=account.smtp_host or "",
        smtp_port=account.smtp_port or 587,
        smtp_security=account.smtp_security or "STARTTLS",
        username=account.username or account.email_address,
        has_oauth_token=has_oauth,
    )
    if err or adapter is None:
        raise ValueError(err.message if err else "Could not initialize email adapter.")
    return adapter
