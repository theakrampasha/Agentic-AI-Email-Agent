"""
Secure IMAP + SMTP email provider adapter.

Supports Gmail, Yahoo Mail, and validated Custom IMAP/SMTP servers.
Never logs credentials and enforces TLS + SSRF validation.
"""

import email as py_email
import imaplib
import smtplib
import socket
import ssl
from email.header import decode_header
from email.message import EmailMessage
from email.utils import make_msgid, parsedate_to_datetime
from typing import Any, Dict, List, Optional

from app.core.email_headers import (
    normalize_message_id,
    normalize_references,
    unfold_and_validate_header,
    validate_email_address_header,
)
from app.core.security import validate_custom_server_host
from app.services.providers.base import ConnectionTestResult, EmailProviderAdapter


def _decode_mime_header(value: Optional[str]) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded = []
    for text, charset in parts:
        if isinstance(text, bytes):
            decoded.append(text.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(str(text))
    return "".join(decoded).strip()


def _parse_sender(from_header: str) -> tuple[str, str]:
    decoded = _decode_mime_header(from_header)
    if "<" in decoded and ">" in decoded:
        name_part, email_part = decoded.split("<", 1)
        return name_part.strip().strip('"'), email_part.strip("> ").strip()
    return decoded, decoded


class ImapSmtpAdapter(EmailProviderAdapter):
    """Adapter for IMAP incoming mail and SMTP outgoing mail."""

    def __init__(
        self,
        email_address: str,
        username: str,
        password: str,
        imap_host: str,
        imap_port: int,
        imap_security: str,
        smtp_host: str,
        smtp_port: int,
        smtp_security: str,
        timeout: int = 10,
    ):
        self.email_address = email_address
        self.username = username or email_address
        self.password = password
        self.imap_host = imap_host
        self.imap_port = int(imap_port or 993)
        self.imap_security = (imap_security or "SSL/TLS").upper()
        self.smtp_host = smtp_host
        self.smtp_port = int(smtp_port or 587)
        self.smtp_security = (smtp_security or "STARTTLS").upper()
        self.timeout = timeout

    def _validate_hosts(self) -> None:
        validate_custom_server_host(self.imap_host, self.imap_port, self.imap_security)
        validate_custom_server_host(self.smtp_host, self.smtp_port, self.smtp_security)

    def _connect_imap(self):
        ctx = ssl.create_default_context()
        if self.imap_security in {"SSL/TLS", "SSL"}:
            client = imaplib.IMAP4_SSL(
                self.imap_host, self.imap_port, ssl_context=ctx, timeout=self.timeout
            )
        else:
            client = imaplib.IMAP4(self.imap_host, self.imap_port, timeout=self.timeout)
            client.starttls(ssl_context=ctx)
        client.login(self.username, self.password)
        return client

    def _connect_smtp(self):
        ctx = ssl.create_default_context()
        if self.smtp_security in {"SSL/TLS", "SSL"}:
            client = smtplib.SMTP_SSL(
                self.smtp_host, self.smtp_port, context=ctx, timeout=self.timeout
            )
        else:
            client = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout)
            client.ehlo()
            client.starttls(context=ctx)
            client.ehlo()
        client.login(self.username, self.password)
        return client

    def test_connection(self) -> ConnectionTestResult:
        if not self.password:
            return ConnectionTestResult(
                success=False,
                status_code="app_password_required",
                message="App Password required",
            )

        try:
            self._validate_hosts()
        except ValueError as exc:
            return ConnectionTestResult(
                success=False,
                status_code="invalid_host",
                message=str(exc),
            )

        imap_ok = False
        try:
            imap = self._connect_imap()
            status, _ = imap.select("INBOX", readonly=True)
            imap.logout()
            if status != "OK":
                return ConnectionTestResult(
                    success=False,
                    status_code="imap_unavailable",
                    message="IMAP access unavailable",
                )
            imap_ok = True
        except imaplib.IMAP4.error as exc:
            err_low = str(exc).lower()
            if "application-specific" in err_low or "app password" in err_low:
                return ConnectionTestResult(
                    success=False,
                    status_code="app_password_required",
                    message="App Password required",
                )
            return ConnectionTestResult(
                success=False,
                status_code="invalid_credentials",
                message="Invalid credentials",
            )
        except (socket.timeout, TimeoutError):
            return ConnectionTestResult(
                success=False,
                status_code="timeout",
                message="Connection timeout",
            )
        except Exception:
            return ConnectionTestResult(
                success=False,
                status_code="imap_unavailable",
                message="IMAP access unavailable",
            )

        try:
            smtp = self._connect_smtp()
            smtp.noop()
            smtp.quit()
        except smtplib.SMTPAuthenticationError:
            return ConnectionTestResult(
                success=False,
                status_code="smtp_auth_failed",
                message="SMTP authentication failed",
                imap_ok=imap_ok,
                smtp_ok=False,
            )
        except (socket.timeout, TimeoutError):
            return ConnectionTestResult(
                success=False,
                status_code="timeout",
                message="Connection timeout",
                imap_ok=imap_ok,
                smtp_ok=False,
            )
        except Exception:
            return ConnectionTestResult(
                success=False,
                status_code="smtp_auth_failed",
                message="SMTP authentication failed",
                imap_ok=imap_ok,
                smtp_ok=False,
            )

        return ConnectionTestResult(
            success=True,
            status_code="connected",
            message="Connection successful",
            imap_ok=True,
            smtp_ok=True,
        )

    def fetch_new_emails(self, limit: int = 20) -> List[Dict[str, Any]]:
        self._validate_hosts()
        imap = self._connect_imap()
        results: List[Dict[str, Any]] = []
        try:
            imap.select("INBOX", readonly=True)
            status, data = imap.search(None, "ALL")
            if status != "OK" or not data or not data[0]:
                return []

            msg_ids = data[0].split()[-limit:]
            for uid in reversed(msg_ids):
                res_status, msg_data = imap.fetch(uid, "(RFC822 FLAGS)")
                if res_status != "OK" or not msg_data:
                    continue
                raw_bytes = None
                flags_str = ""
                for part in msg_data:
                    if isinstance(part, tuple):
                        flags_str = part[0].decode("utf-8", errors="ignore")
                        raw_bytes = part[1]
                if not raw_bytes:
                    continue

                msg = py_email.message_from_bytes(raw_bytes)
                sender_name, sender_email = _parse_sender(msg.get("From", ""))
                subject = _decode_mime_header(msg.get("Subject", "(No Subject)"))
                message_id = normalize_message_id(msg.get("Message-ID", ""), "Message-ID", strict=False) or ""
                in_reply_to = normalize_message_id(msg.get("In-Reply-To", ""), "In-Reply-To", strict=False) or ""
                references = normalize_references(msg.get("References", ""), None, strict=False) or ""
                date_hdr = msg.get("Date")
                try:
                    received_at = parsedate_to_datetime(date_hdr) if date_hdr else None
                except Exception:
                    received_at = None

                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain" and "attachment" not in str(
                            part.get("Content-Disposition", "")
                        ):
                            payload = part.get_payload(decode=True)
                            if payload:
                                body = payload.decode(
                                    part.get_content_charset() or "utf-8", errors="replace"
                                )
                                break
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body = payload.decode(
                            msg.get_content_charset() or "utf-8", errors="replace"
                        )

                ext_id = message_id or f"imap_{self.email_address}_{uid.decode()}"
                results.append(
                    {
                        "external_id": ext_id,
                        "thread_id": in_reply_to or message_id or ext_id,
                        "message_id_header": message_id,
                        "in_reply_to": in_reply_to,
                        "references_header": references,
                        "sender_name": sender_name,
                        "sender_email": sender_email,
                        "recipient_email": self.email_address,
                        "subject": subject,
                        "body": body.strip(),
                        "snippet": body.strip()[:160],
                        "is_read": "\\Seen" in flags_str,
                        "received_at": received_at,
                        "source": "imap",
                    }
                )
        finally:
            try:
                imap.logout()
            except Exception:
                pass
        return results

    def send_reply(
        self,
        recipient_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
        references: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._validate_hosts()

        clean_from = validate_email_address_header(self.email_address, "From")
        clean_to = validate_email_address_header(recipient_email, "To")
        clean_subject = unfold_and_validate_header(subject, "Subject")
        clean_reply_to = (
            validate_email_address_header(reply_to, "Reply-To") if reply_to else None
        )
        clean_in_reply_to = normalize_message_id(in_reply_to, "In-Reply-To", strict=False)
        clean_references = normalize_references(references, clean_in_reply_to, strict=False)
        out_msg_id = normalize_message_id(make_msgid(), "Message-ID", strict=True)

        msg = EmailMessage()
        msg["From"] = clean_from
        msg["To"] = clean_to
        msg["Subject"] = clean_subject
        if out_msg_id:
            msg["Message-ID"] = out_msg_id
        if clean_reply_to:
            msg["Reply-To"] = clean_reply_to
        if clean_in_reply_to:
            msg["In-Reply-To"] = clean_in_reply_to
        if clean_references:
            msg["References"] = clean_references
        msg.set_content(body)

        smtp = self._connect_smtp()
        try:
            smtp.send_message(msg)
        finally:
            try:
                smtp.quit()
            except Exception:
                pass

        return {
            "external_message_id": out_msg_id or f"smtp_{clean_to}",
            "recipient_email": clean_to,
            "subject": clean_subject,
            "in_reply_to": clean_in_reply_to,
            "references": clean_references,
        }
