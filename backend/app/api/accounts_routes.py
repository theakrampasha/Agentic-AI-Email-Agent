"""
Email Account Management, Connection Testing, Agent Configuration & Signature APIs.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.core.security import encrypt_secret, verify_password
from app.api.deps import get_current_user, get_owned_account
from app.models.models import (
    AgentJob,
    AgentSetting,
    Draft,
    Email,
    EmailAccount,
    EmailSignature,
    EncryptedEmailCredential,
    SentEmail,
    User,
)
from app.services.providers import build_adapter_for_params, get_adapter_for_account
from app.services.providers.base import PROVIDER_PRESETS
from app.services.scheduler import format_signature_block, log_activity, run_account_monitoring_cycle, sync_account_emails

router = APIRouter(prefix="/api/accounts", tags=["Email Accounts & Config"])


class AccountTestRequest(BaseModel):
    provider: str
    auth_method: str
    email_address: EmailStr
    password: str = ""
    username: str = ""
    imap_host: str = ""
    imap_port: int = 993
    imap_security: str = "SSL/TLS"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_security: str = "STARTTLS"


class AccountCreateRequest(AccountTestRequest):
    display_name: str = Field(..., min_length=1, max_length=120)
    monitoring_start_at: Optional[datetime] = None


class AccountUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    imap_host: Optional[str] = None
    imap_port: Optional[int] = None
    imap_security: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_security: Optional[str] = None
    new_password: Optional[str] = None
    reauth_password: Optional[str] = None


class AccountDeleteRequest(BaseModel):
    reauth_password: str


class AgentConfigUpdate(BaseModel):
    agent_enabled: Optional[bool] = None
    auto_monitoring: Optional[bool] = None
    auto_classification: Optional[bool] = None
    auto_draft_generation: Optional[bool] = None
    rule_based_auto_reply: Optional[bool] = None
    monitoring_interval_minutes: Optional[int] = Field(default=None, ge=1, le=1440)
    category_response_modes: Optional[Dict[str, str]] = None
    reply_tone: Optional[str] = None
    custom_tone_instructions: Optional[str] = None
    smart_tone_selection: Optional[bool] = None
    response_length: Optional[str] = None
    language: Optional[str] = None
    welcome_enabled: Optional[bool] = None
    welcome_config: Optional[Dict[str, Any]] = None
    max_auto_replies_per_hour: Optional[int] = Field(default=None, ge=1, le=200)
    max_auto_replies_per_day: Optional[int] = Field(default=None, ge=1, le=1000)
    approved_senders: Optional[List[str]] = None
    blocked_senders: Optional[List[str]] = None
    working_hours_only: Optional[bool] = None
    working_hours_start: Optional[str] = None
    working_hours_end: Optional[str] = None
    reply_on_weekends: Optional[bool] = None
    reauth_password: Optional[str] = None


class SignatureUpdate(BaseModel):
    full_name: str = ""
    designation: str = ""
    company_name: str = ""
    phone: str = ""
    website: str = ""
    email_address: str = ""
    closing_greeting: str = "Best regards,"
    custom_text: str = ""
    is_enabled: bool = True


def _serialize_account(db: Session, acc: EmailAccount) -> Dict[str, Any]:
    unread = (
        db.query(Email)
        .filter(Email.account_id == acc.id, Email.is_read.is_(False))
        .count()
    )
    auto_replied = (
        db.query(SentEmail)
        .filter(SentEmail.account_id == acc.id, SentEmail.sent_mode == "auto_rule")
        .count()
    )
    pending_approvals = (
        db.query(Draft)
        .filter(Draft.account_id == acc.id, Draft.status == "pending_approval")
        .count()
    )
    setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
    cred = (
        db.query(EncryptedEmailCredential)
        .filter(EncryptedEmailCredential.account_id == acc.id)
        .first()
    )
    return {
        "id": acc.id,
        "display_name": acc.display_name,
        "email_address": acc.email_address,
        "provider": acc.provider,
        "auth_method": acc.auth_method,
        "imap_host": acc.imap_host,
        "imap_port": acc.imap_port,
        "imap_security": acc.imap_security,
        "smtp_host": acc.smtp_host,
        "smtp_port": acc.smtp_port,
        "smtp_security": acc.smtp_security,
        "connection_status": acc.connection_status,
        "last_error": acc.last_error,
        "is_active": acc.is_active,
        "has_saved_credential": bool(cred and (cred.encrypted_password or cred.encrypted_access_token)),
        "masked_credential": "••••••••••••" if (cred and cred.encrypted_password) else None,
        "agent_status": setting.agent_status if setting else "offline",
        "agent_enabled": setting.agent_enabled if setting else False,
        "last_synced_at": acc.last_synced_at,
        "unread_count": unread,
        "auto_replied_count": auto_replied,
        "pending_approval_count": pending_approvals,
        "created_at": acc.created_at,
    }


@router.get("/presets")
def get_provider_presets(current_user: User = Depends(get_current_user)):
    """Return official IMAP/SMTP/OAuth presets and Gmail App Password instructions."""
    return {
        "presets": PROVIDER_PRESETS,
        "gmail_app_password_guide": [
            "1. Open your Google Account → Security.",
            "2. Enable 2-Step Verification if not already active.",
            "3. Search for 'App Passwords' in Google Account Security.",
            "4. Generate a 16-character App Password for 'Mail' and paste it here.",
        ],
    }


@router.post("/test")
def test_new_connection(
    payload: AccountTestRequest,
    current_user: User = Depends(get_current_user),
):
    """Test IMAP & SMTP authentication without saving or sending a real email."""
    adapter, err = build_adapter_for_params(
        provider=payload.provider,
        auth_method=payload.auth_method,
        email_address=payload.email_address,
        password=payload.password,
        imap_host=payload.imap_host,
        imap_port=payload.imap_port,
        imap_security=payload.imap_security,
        smtp_host=payload.smtp_host,
        smtp_port=payload.smtp_port,
        smtp_security=payload.smtp_security,
        username=payload.username or payload.email_address,
    )
    if err:
        return {
            "success": err.success,
            "status_code": err.status_code,
            "message": err.message,
            "imap_ok": err.imap_ok,
            "smtp_ok": err.smtp_ok,
        }
    res = adapter.test_connection()
    return {
        "success": res.success,
        "status_code": res.status_code,
        "message": res.message,
        "imap_ok": res.imap_ok,
        "smtp_ok": res.smtp_ok,
    }


@router.get("/agents")
def list_agents_status(
    account_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all AI agents and their associated email accounts, metrics, and job times."""
    from app.api.failed_routes import ACTIVE_FAILURE_STATUSES
    from app.models.models import FailedResponse

    q = db.query(EmailAccount).filter(EmailAccount.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(EmailAccount.id == account_id)
    accounts = q.order_by(EmailAccount.created_at.asc()).all()

    items = []
    for acc in accounts:
        setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
        job = db.query(AgentJob).filter(AgentJob.account_id == acc.id).first()

        effective_status = "offline"
        if setting and setting.agent_enabled:
            if job and job.status == "running":
                effective_status = "running"
            elif job and job.status == "error":
                effective_status = "error"
            elif setting.agent_status == "paused":
                effective_status = "paused"
            else:
                effective_status = setting.agent_status or "active"

        if status and effective_status.lower() != status.lower():
            continue
        if search:
            s = search.strip().lower()
            if s not in acc.display_name.lower() and s not in acc.email_address.lower():
                continue

        emails_processed = (
            db.query(Email)
            .filter(Email.account_id == acc.id, Email.ai_status != "pending")
            .count()
        )
        auto_replies_sent = (
            db.query(SentEmail)
            .filter(SentEmail.account_id == acc.id, SentEmail.sent_mode == "auto_rule")
            .count()
        )
        pending_approvals = (
            db.query(Draft)
            .filter(Draft.account_id == acc.id, Draft.status == "pending_approval")
            .count()
        )
        failed_ops = (
            db.query(FailedResponse)
            .filter(
                FailedResponse.account_id == acc.id,
                FailedResponse.status.in_(ACTIVE_FAILURE_STATUSES),
            )
            .count()
        )

        items.append(
            {
                "account_id": acc.id,
                "agent_name": f"{acc.display_name} Agent",
                "display_name": acc.display_name,
                "email_address": acc.email_address,
                "provider": acc.provider,
                "connection_status": acc.connection_status,
                "agent_enabled": setting.agent_enabled if setting else False,
                "agent_status": effective_status,
                "job_status": job.status if job else "idle",
                "monitoring_interval_minutes": setting.monitoring_interval_minutes if setting else 5,
                "last_execution": job.last_run_at if job else None,
                "next_execution": job.next_run_at if job else None,
                "emails_processed": emails_processed,
                "auto_replies_sent": auto_replies_sent,
                "pending_approvals": pending_approvals,
                "failed_operations": failed_ops,
            }
        )

    return {"items": items, "total": len(items)}


@router.get("")
def list_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(EmailAccount)
        .filter(EmailAccount.user_id == current_user.id)
        .order_by(EmailAccount.created_at.asc())
        .all()
    )
    return [_serialize_account(db, acc) for acc in accounts]


@router.post("")
def create_account(
    payload: AccountCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify connection, encrypt credentials with Fernet, and activate the account."""
    existing = (
        db.query(EmailAccount)
        .filter(
            EmailAccount.user_id == current_user.id,
            EmailAccount.email_address == payload.email_address.lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="This email account is already connected.")

    adapter, err = build_adapter_for_params(
        provider=payload.provider,
        auth_method=payload.auth_method,
        email_address=payload.email_address,
        password=payload.password,
        imap_host=payload.imap_host,
        imap_port=payload.imap_port,
        imap_security=payload.imap_security,
        smtp_host=payload.smtp_host,
        smtp_port=payload.smtp_port,
        smtp_security=payload.smtp_security,
        username=payload.username or payload.email_address,
    )
    if err:
        raise HTTPException(status_code=400, detail=err.message)

    test_res = adapter.test_connection()
    if not test_res.success:
        raise HTTPException(status_code=400, detail=test_res.message)

    preset = PROVIDER_PRESETS.get(payload.provider.lower(), {})
    acc = EmailAccount(
        user_id=current_user.id,
        display_name=payload.display_name.strip(),
        email_address=payload.email_address.lower(),
        provider=payload.provider.lower(),
        auth_method=payload.auth_method.lower(),
        imap_host=payload.imap_host or preset.get("imap_host"),
        imap_port=payload.imap_port or preset.get("imap_port", 993),
        imap_security=payload.imap_security or preset.get("imap_security", "SSL/TLS"),
        smtp_host=payload.smtp_host or preset.get("smtp_host"),
        smtp_port=payload.smtp_port or preset.get("smtp_port", 587),
        smtp_security=payload.smtp_security or preset.get("smtp_security", "STARTTLS"),
        username=payload.username or payload.email_address.lower(),
        connection_status="connected",
        is_active=True,
        monitoring_start_at=payload.monitoring_start_at or datetime.now(timezone.utc),
    )
    db.add(acc)
    db.flush()

    db.add(
        EncryptedEmailCredential(
            account_id=acc.id,
            user_id=current_user.id,
            encrypted_password=encrypt_secret(payload.password) if payload.password else None,
        )
    )
    db.add(
        AgentSetting(
            account_id=acc.id,
            user_id=current_user.id,
            agent_enabled=True,
            agent_status="active",
            monitoring_interval_minutes=5,
        )
    )
    db.add(
        EmailSignature(
            account_id=acc.id,
            user_id=current_user.id,
            full_name=payload.display_name.strip(),
            email_address=payload.email_address.lower(),
        )
    )
    db.add(AgentJob(account_id=acc.id, user_id=current_user.id, status="idle"))
    log_activity(
        db,
        current_user.id,
        acc.id,
        "Account connected",
        f"Connected {acc.email_address} ({acc.provider})",
        status="success",
    )
    db.commit()
    db.refresh(acc)
    return _serialize_account(db, acc)


@router.patch("/{account_id}")
def update_account(
    account_id: int,
    payload: AccountUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    if payload.display_name:
        acc.display_name = payload.display_name.strip()
    if payload.imap_host is not None:
        acc.imap_host = payload.imap_host
    if payload.imap_port is not None:
        acc.imap_port = payload.imap_port
    if payload.imap_security is not None:
        acc.imap_security = payload.imap_security
    if payload.smtp_host is not None:
        acc.smtp_host = payload.smtp_host
    if payload.smtp_port is not None:
        acc.smtp_port = payload.smtp_port
    if payload.smtp_security is not None:
        acc.smtp_security = payload.smtp_security

    if payload.new_password:
        if not payload.reauth_password or not verify_password(
            payload.reauth_password, current_user.password_hash
        ):
            raise HTTPException(
                status_code=403,
                detail="Reauthentication required to replace saved credentials.",
            )
        cred = (
            db.query(EncryptedEmailCredential)
            .filter(EncryptedEmailCredential.account_id == acc.id)
            .first()
        )
        if cred:
            cred.encrypted_password = encrypt_secret(payload.new_password)
        else:
            db.add(
                EncryptedEmailCredential(
                    account_id=acc.id,
                    user_id=current_user.id,
                    encrypted_password=encrypt_secret(payload.new_password),
                )
            )
    db.commit()
    db.refresh(acc)
    return _serialize_account(db, acc)


@router.post("/{account_id}/test")
def test_saved_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    try:
        adapter = get_adapter_for_account(db, acc)
        res = adapter.test_connection()
        acc.connection_status = "connected" if res.success else "error"
        acc.last_error = None if res.success else res.message
        db.commit()
        return {
            "success": res.success,
            "status_code": res.status_code,
            "message": res.message,
        }
    except Exception as exc:
        acc.connection_status = "error"
        acc.last_error = str(exc)
        db.commit()
        return {"success": False, "status_code": "error", "message": str(exc)}


@router.post("/{account_id}/sync")
def sync_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    count = sync_account_emails(db, acc, limit=20)
    return {"status": "ok", "new_emails": count}


@router.post("/{account_id}/disconnect")
def disconnect_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    acc.connection_status = "disconnected"
    acc.is_active = False
    setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
    if setting:
        setting.agent_enabled = False
        setting.agent_status = "offline"
    db.commit()
    return _serialize_account(db, acc)


@router.delete("/{account_id}")
def delete_account(
    account_id: int,
    payload: AccountDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete an email account and permanently remove its encrypted credentials."""
    if not verify_password(payload.reauth_password, current_user.password_hash):
        raise HTTPException(
            status_code=403,
            detail="Reauthentication failed: valid account password required to delete.",
        )
    acc = get_owned_account(account_id, current_user, db)
    db.delete(acc)
    db.commit()
    return {"deleted": True, "account_id": account_id}


# ---------------------------------------------------------------------------
# Account-Specific Agent Configuration & Lifecycle
# ---------------------------------------------------------------------------

@router.get("/{account_id}/agent-config")
def get_agent_config(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
    if not setting:
        setting = AgentSetting(account_id=acc.id, user_id=current_user.id)
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


@router.patch("/{account_id}/agent-config")
def update_agent_config(
    account_id: int,
    payload: AgentConfigUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
    if not setting:
        setting = AgentSetting(account_id=acc.id, user_id=current_user.id)
        db.add(setting)
        db.flush()

    data = payload.model_dump(exclude_unset=True, exclude={"reauth_password"})
    if data.get("rule_based_auto_reply") is True and not setting.rule_based_auto_reply:
        if not payload.reauth_password or not verify_password(
            payload.reauth_password, current_user.password_hash
        ):
            raise HTTPException(
                status_code=403,
                detail="Reauthentication required to enable automatic email sending.",
            )

    for k, v in data.items():
        setattr(setting, k, v)
    if "category_response_modes" in data:
        flag_modified(setting, "category_response_modes")
    if "welcome_config" in data:
        flag_modified(setting, "welcome_config")
    if "agent_enabled" in data:
        setting.agent_status = "active" if data["agent_enabled"] else "offline"

    db.commit()
    db.refresh(setting)
    return setting


@router.post("/{account_id}/agent/{action}")
def control_account_agent(
    account_id: int,
    action: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
    if not setting:
        raise HTTPException(status_code=404, detail="Agent settings not found.")

    act = action.lower()
    if act in {"start", "resume"}:
        setting.agent_enabled = True
        setting.agent_status = "active"
        acc.is_active = True
        acc.connection_status = "connected"
        log_activity(db, current_user.id, acc.id, "Agent started", f"Agent {act}d for {acc.email_address}", status="success")
        db.commit()
        if act == "start":
            run_account_monitoring_cycle(acc.id)
    elif act == "pause":
        setting.agent_status = "paused"
        log_activity(db, current_user.id, acc.id, "Agent paused", f"Agent paused for {acc.email_address}", status="warning")
        db.commit()
    elif act == "stop":
        setting.agent_enabled = False
        setting.agent_status = "offline"
        log_activity(db, current_user.id, acc.id, "Agent stopped", f"Agent stopped for {acc.email_address}", status="info")
        db.commit()
    else:
        raise HTTPException(status_code=400, detail="Unsupported action. Use start, pause, resume, or stop.")

    db.refresh(setting)
    return {"account_id": acc.id, "agent_enabled": setting.agent_enabled, "agent_status": setting.agent_status}


# ---------------------------------------------------------------------------
# Email Signature Management
# ---------------------------------------------------------------------------

@router.get("/{account_id}/signature")
def get_signature(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    sig = db.query(EmailSignature).filter(EmailSignature.account_id == acc.id).first()
    if not sig:
        sig = EmailSignature(account_id=acc.id, user_id=current_user.id, email_address=acc.email_address)
        db.add(sig)
        db.commit()
        db.refresh(sig)
    return {
        "signature": sig,
        "preview": format_signature_block(sig),
    }


@router.put("/{account_id}/signature")
def update_signature(
    account_id: int,
    payload: SignatureUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = get_owned_account(account_id, current_user, db)
    sig = db.query(EmailSignature).filter(EmailSignature.account_id == acc.id).first()
    if not sig:
        sig = EmailSignature(account_id=acc.id, user_id=current_user.id)
        db.add(sig)
        db.flush()

    for k, v in payload.model_dump().items():
        setattr(sig, k, v)
    db.commit()
    db.refresh(sig)
    return {
        "signature": sig,
        "preview": format_signature_block(sig),
    }
