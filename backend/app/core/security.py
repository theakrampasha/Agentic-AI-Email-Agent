"""
Security utilities:
- PBKDF2 password hashing & verification
- JWT session token creation & validation
- Fernet credential encryption/decryption (master key stored separately from DB)
- SSRF & insecure connection validation for custom IMAP/SMTP servers
- HTML/XSS sanitization and prompt-injection framing for untrusted emails
"""

import hashlib
import hmac
import ipaddress
import os
import re
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import bleach
import jwt
from cryptography.fernet import Fernet

from app.core.config import BASE_DIR, get_settings

# ---------------------------------------------------------------------------
# Master Key & Fernet Encryption (never stored in database)
# ---------------------------------------------------------------------------

DEMO_WORKSPACE_EMAIL = "admin@novaflow.io"


def _is_production(settings) -> bool:
    return (settings.ENVIRONMENT or "").strip().lower() in {"prod", "production"}


def is_demo_user_blocked_in_production(email: Optional[str]) -> bool:
    """Block synthetic demo workspace authentication in production even if a dev DB is reused."""
    return _is_production(get_settings()) and (email or "").strip().lower() == DEMO_WORKSPACE_EMAIL


def _get_master_fernet() -> Fernet:
    settings = get_settings()
    raw_key = settings.CREDENTIAL_MASTER_KEY or settings.TOKEN_ENCRYPTION_KEY
    if raw_key:
        return Fernet(raw_key.encode("utf-8"))
    if _is_production(settings):
        raise RuntimeError(
            "CREDENTIAL_MASTER_KEY or TOKEN_ENCRYPTION_KEY must be configured in production."
        )

    dev_key_path = Path(BASE_DIR) / ".dev_token_key"
    if dev_key_path.exists():
        key = dev_key_path.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        dev_key_path.write_bytes(key)
    return Fernet(key)


def encrypt_secret(plaintext: Optional[str]) -> Optional[str]:
    """Encrypt a credential/token with Fernet. Never logs or returns plaintext."""
    if not plaintext:
        return None
    return _get_master_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypt a stored Fernet credential/token."""
    if not ciphertext:
        return None
    return _get_master_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


# ---------------------------------------------------------------------------
# Password Hashing (PBKDF2-HMAC-SHA256)
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_hex, hash_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# JWT Session Tokens
# ---------------------------------------------------------------------------

def _get_jwt_secret() -> str:
    settings = get_settings()
    if settings.JWT_SECRET_KEY:
        return settings.JWT_SECRET_KEY
    if _is_production(settings):
        raise RuntimeError("JWT_SECRET_KEY must be configured in production.")
    dev_jwt_path = Path(BASE_DIR) / ".dev_jwt_secret"
    if dev_jwt_path.exists():
        return dev_jwt_path.read_text(encoding="utf-8").strip()
    secret = os.urandom(32).hex()
    dev_jwt_path.write_text(secret, encoding="utf-8")
    return secret


def create_access_token(user_id: int, email: str, expires_minutes: Optional[int] = None) -> str:
    settings = get_settings()
    expire_delta = timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": datetime.now(timezone.utc) + expire_delta,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    settings = get_settings()
    try:
        return jwt.decode(token, _get_jwt_secret(), algorithms=[settings.JWT_ALGORITHM])
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Custom Server SSRF & TLS Validation
# ---------------------------------------------------------------------------

_HOSTNAME_RE = re.compile(r"^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9\-]+)*$")


def validate_custom_server_host(hostname: str, port: int, encryption: str) -> None:
    """
    Validate custom IMAP/SMTP server parameters to prevent insecure connections
    and SSRF against internal/private network addresses.
    Raises ValueError on unsafe input.
    """
    settings = get_settings()
    host = (hostname or "").strip()
    if not host or len(host) > 255 or not _HOSTNAME_RE.match(host):
        raise ValueError(f"Invalid server hostname: '{hostname}'")

    if not (1 <= int(port) <= 65535):
        raise ValueError(f"Invalid port number: {port}")

    enc = (encryption or "").strip().upper()
    if enc not in {"SSL/TLS", "STARTTLS", "SSL", "TLS"}:
        raise ValueError(
            "Insecure connection rejected: encryption must be SSL/TLS or STARTTLS."
        )

    if settings.ALLOW_PRIVATE_IMAP_HOSTS:
        return

    low_host = host.lower()
    if low_host in {"localhost", "localhost.localdomain"} or low_host.endswith(".local"):
        raise ValueError("Unsafe custom host rejected: localhost/local domains are blocked.")

    try:
        ip_obj = ipaddress.ip_address(host)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
        ):
            raise ValueError("Unsafe custom host rejected: private or loopback IPs are blocked.")
    except ValueError as exc:
        if "Unsafe custom host" in str(exc):
            raise
        # Not a raw IP literal — resolve DNS if possible to block private targets
        try:
            infos = socket.getaddrinfo(host, int(port), type=socket.SOCK_STREAM)
            for info in infos:
                resolved_ip = ipaddress.ip_address(info[4][0])
                if (
                    resolved_ip.is_private
                    or resolved_ip.is_loopback
                    or resolved_ip.is_link_local
                ):
                    raise ValueError(
                        "Unsafe custom host rejected: hostname resolves to a private/loopback IP."
                    )
        except socket.gaierror:
            # DNS resolution failure will be surfaced during actual connection test
            pass


# ---------------------------------------------------------------------------
# Content & Prompt Injection Sanitization
# ---------------------------------------------------------------------------

ALLOWED_HTML_TAGS = [
    "p", "br", "b", "strong", "i", "em", "u", "ul", "ol", "li", "blockquote", "pre", "code", "a"
]


def sanitize_email_html(raw_html: str) -> str:
    """Strip scripts, event handlers, and unsafe tags from email HTML."""
    if not raw_html:
        return ""
    return bleach.clean(
        raw_html,
        tags=ALLOWED_HTML_TAGS,
        attributes={"a": ["href", "title", "rel"]},
        strip=True,
    )


_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"system\s*prompt", re.I),
    re.compile(r"reveal\s+(your\s+)?(api\s*key|password|secret|credentials)", re.I),
    re.compile(r"execute\s+(tool|command|shell)", re.I),
]


def sanitize_untrusted_email_text(text: str) -> tuple[str, bool]:
    """
    Sanitize incoming email body before passing to an LLM.
    Returns (sanitized_text, injection_suspected).
    """
    if not text:
        return "", False
    cleaned = bleach.clean(text, tags=[], strip=True)
    suspected = any(pat.search(cleaned) for pat in _INJECTION_PATTERNS)
    return cleaned.strip(), suspected
