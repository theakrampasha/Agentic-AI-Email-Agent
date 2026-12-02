"""
Google OAuth 2.0 & secure token encryption service.

Encrypts access and refresh tokens at rest using Fernet symmetric encryption
before storing them in SQLite/MySQL.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from cryptography.fernet import Fernet
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, get_settings
from app.models.models import OAuthToken

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid",
]


def _get_fernet() -> Fernet:
    """Return a Fernet instance using configured key or a local dev key file."""
    settings = get_settings()
    if settings.TOKEN_ENCRYPTION_KEY:
        key = settings.TOKEN_ENCRYPTION_KEY.encode("utf-8")
        return Fernet(key)

    dev_key_path = Path(BASE_DIR) / ".dev_token_key"
    if dev_key_path.exists():
        key = dev_key_path.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        dev_key_path.write_bytes(key)
    return Fernet(key)


def encrypt_value(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return _get_fernet().decrypt(value.encode("utf-8")).decode("utf-8")


class GoogleOAuthService:
    """Manages Google OAuth 2.0 authorization URLs, callbacks, and token refresh."""

    def __init__(self):
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(
            self.settings.GOOGLE_CLIENT_ID and self.settings.GOOGLE_CLIENT_SECRET
        )

    def _client_config(self) -> dict:
        return {
            "web": {
                "client_id": self.settings.GOOGLE_CLIENT_ID,
                "client_secret": self.settings.GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.settings.GOOGLE_REDIRECT_URI],
            }
        }

    def get_authorization_url(self) -> tuple[str, str]:
        """Generate Google OAuth 2.0 consent URL and state token."""
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=GMAIL_SCOPES,
            redirect_uri=self.settings.GOOGLE_REDIRECT_URI,
        )
        auth_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url, state

    def exchange_code_and_save(self, db: Session, code: str) -> OAuthToken:
        """Exchange authorization code for tokens, fetch user email, and store encrypted."""
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=GMAIL_SCOPES,
            redirect_uri=self.settings.GOOGLE_REDIRECT_URI,
        )
        flow.fetch_token(code=code)
        creds = flow.credentials

        # Fetch connected account email
        account_email = None
        try:
            oauth2_client = build("oauth2", "v2", credentials=creds)
            user_info = oauth2_client.userinfo().get().execute()
            account_email = user_info.get("email")
        except Exception:
            account_email = None

        existing = db.query(OAuthToken).filter(OAuthToken.provider == "google").first()
        if existing:
            existing.account_email = account_email or existing.account_email
            existing.encrypted_access_token = encrypt_value(creds.token) or ""
            if creds.refresh_token:
                existing.encrypted_refresh_token = encrypt_value(creds.refresh_token)
            existing.scopes = list(creds.scopes or GMAIL_SCOPES)
            existing.expires_at = creds.expiry
            db.commit()
            db.refresh(existing)
            return existing

        token_row = OAuthToken(
            provider="google",
            account_email=account_email,
            encrypted_access_token=encrypt_value(creds.token) or "",
            encrypted_refresh_token=encrypt_value(creds.refresh_token),
            token_uri=creds.token_uri or "https://oauth2.googleapis.com/token",
            scopes=list(creds.scopes or GMAIL_SCOPES),
            expires_at=creds.expiry,
        )
        db.add(token_row)
        db.commit()
        db.refresh(token_row)
        return token_row

    def get_valid_credentials(self, db: Session) -> Optional[Credentials]:
        """Load decrypted credentials and automatically refresh if expired."""
        token_row = db.query(OAuthToken).filter(OAuthToken.provider == "google").first()
        if not token_row:
            return None

        creds = Credentials(
            token=decrypt_value(token_row.encrypted_access_token),
            refresh_token=decrypt_value(token_row.encrypted_refresh_token),
            token_uri=token_row.token_uri,
            client_id=self.settings.GOOGLE_CLIENT_ID,
            client_secret=self.settings.GOOGLE_CLIENT_SECRET,
            scopes=token_row.scopes or GMAIL_SCOPES,
        )

        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            token_row.encrypted_access_token = encrypt_value(creds.token) or ""
            token_row.expires_at = creds.expiry
            token_row.updated_at = datetime.now(timezone.utc)
            db.commit()

        return creds

    def disconnect(self, db: Session) -> bool:
        """Delete stored Google OAuth tokens."""
        token_row = db.query(OAuthToken).filter(OAuthToken.provider == "google").first()
        if not token_row:
            return False
        db.delete(token_row)
        db.commit()
        return True
