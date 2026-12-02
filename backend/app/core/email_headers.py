"""
RFC 5322 email header unfolding, normalization, and CRLF injection protection.

Compatible with Python 3.14's strict `email.message.EmailMessage` header policy,
which rejects any raw `\r` or `\n` characters in header values.
"""

import re
from email.utils import parseaddr
from typing import List, Optional

# Matches legitimate RFC 5322 header folding: CRLF or LF followed by space/tab
_FOLDING_WS_RE = re.compile(r"(?:\r\n|\r|\n)[ \t]+")
_ANY_NEWLINE_RE = re.compile(r"[\r\n\x00]")
_MSG_ID_RE = re.compile(r"^<[^<>\s@]+@[^<>\s@]+>$")
_EMAIL_ADDR_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")


def unfold_and_validate_header(value: Optional[str], header_name: str = "Header") -> str:
    """
    Unfold legitimate multiline RFC 5322 folded headers (`\\r\\n\\t` or `\\n `)
    and reject any remaining CR/LF/NUL characters (CRLF header injection).
    """
    if value is None:
        return ""
    unfolded = _FOLDING_WS_RE.sub(" ", str(value))
    if _ANY_NEWLINE_RE.search(unfolded):
        raise ValueError(
            f"Invalid {header_name} header: unescaped newline or CR/LF injection detected."
        )
    return re.sub(r"[ \t]{2,}", " ", unfolded).strip()


def validate_email_address_header(value: Optional[str], header_name: str = "Address") -> str:
    """Validate and normalize From / To / Reply-To headers."""
    cleaned = unfold_and_validate_header(value, header_name)
    if not cleaned:
        raise ValueError(f"{header_name} header cannot be empty.")
    _, addr = parseaddr(cleaned)
    if not addr or not _EMAIL_ADDR_RE.match(addr):
        raise ValueError(f"Invalid {header_name} email address: '{cleaned}'")
    return cleaned


def normalize_message_id(
    value: Optional[str], header_name: str = "Message-ID", strict: bool = True
) -> Optional[str]:
    """
    Unfold and validate a single RFC 5322 Message-ID (`<id@domain>`).
    Returns None if empty; raises ValueError on CRLF injection or invalid format (when strict).
    """
    cleaned = unfold_and_validate_header(value, header_name)
    if not cleaned:
        return None
    if not cleaned.startswith("<") and "@" in cleaned and " " not in cleaned:
        cleaned = f"<{cleaned}>"
    if not _MSG_ID_RE.match(cleaned):
        if strict:
            raise ValueError(f"Invalid {header_name} format: '{cleaned}'")
        return None
    return cleaned


def normalize_references(
    references: Optional[str],
    in_reply_to: Optional[str] = None,
    strict: bool = True,
) -> Optional[str]:
    """
    Unfold multiline `References` headers, validate each Message-ID token,
    reject CRLF injection, and append `in_reply_to` if not already present
    to preserve complete conversation threading.
    """
    valid_ids: List[str] = []

    if references is not None and str(references).strip():
        unfolded = unfold_and_validate_header(references, "References")
        tokens = [t.strip() for t in unfolded.split() if t.strip()]
        for tok in tokens:
            if not _MSG_ID_RE.match(tok):
                if strict:
                    raise ValueError(f"Invalid Message-ID in References header: '{tok}'")
                continue
            if tok not in valid_ids:
                valid_ids.append(tok)

    norm_reply_to = normalize_message_id(in_reply_to, "In-Reply-To", strict=strict)
    if norm_reply_to and norm_reply_to not in valid_ids:
        valid_ids.append(norm_reply_to)

    if not valid_ids:
        return None
    return " ".join(valid_ids)
