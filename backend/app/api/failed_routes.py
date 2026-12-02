"""
Failed Responses management, diagnostics, safe retry, and resolution endpoints.
"""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.agent.email_agent import EmailResponseAgent
from app.agent.llm_factory import build_llm_from_settings, format_llm_error
from app.agent.tools import build_agent_tools
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import (
    AgentSetting,
    Draft,
    Email,
    EmailAccount,
    FailedResponse,
    SentEmail,
    User,
    compute_draft_hash,
)
from app.services.kb_service import KnowledgeBaseService
from app.services.providers import get_adapter_for_account
from app.services.safety_engine import evaluate_automation_and_safety
from app.services.scheduler import format_signature_block, log_activity

router = APIRouter(prefix="/api/failed-responses", tags=["Failed Responses"])

ACTIVE_FAILURE_STATUSES = ("failed", "retrying", "needs_reconciliation")


def classify_failure(error_text: str, stage: str) -> tuple[str, Optional[str]]:
    """Classify failure type and safe error code without exposing secrets."""
    low = (error_text or "").lower()
    if "429" in low or "resource_exhausted" in low or "quota" in low:
        return "API rate limit exceeded", "429"
    if "gemini" in low or "api_key" in low or "invalid_argument" in low:
        return "Gemini API error", "400" if "400" in low else None
    if "timeout" in low or "timed out" in low:
        return "Network timeout", "TIMEOUT"
    if stage == "smtp_send" and ("auth" in low or "535" in low):
        return "SMTP authentication failure", "535"
    if stage == "smtp_send" and ("connect" in low or "refused" in low or "smtp" in low):
        return "SMTP connection failure", "SMTP_CONN"
    if stage == "smtp_send":
        return "Email sending failure", "SEND_ERR"
    if "database" in low or "sqlite" in low or "sqlalchemy" in low:
        return "Database processing failure", "DB_ERR"
    return "AI response generation failure", None


@router.get("")
def list_failed_responses(
    account_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    failure_stage: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(FailedResponse).filter(FailedResponse.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(FailedResponse.account_id == account_id)

    if status:
        if status == "active":
            q = q.filter(FailedResponse.status.in_(ACTIVE_FAILURE_STATUSES))
        else:
            q = q.filter(FailedResponse.status == status)
    if failure_stage:
        q = q.filter(FailedResponse.failure_stage == failure_stage)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            (FailedResponse.sender_or_recipient.ilike(pat))
            | (FailedResponse.email_subject.ilike(pat))
            | (FailedResponse.failure_reason.ilike(pat))
        )
    if date_from:
        try:
            dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
            q = q.filter(FailedResponse.created_at >= dt)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
            q = q.filter(FailedResponse.created_at <= dt)
        except ValueError:
            pass

    sort_col = {
        "created_at": FailedResponse.created_at,
        "retry_attempts": FailedResponse.retry_attempts,
        "status": FailedResponse.status,
    }.get(sort_by, FailedResponse.created_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    total = q.count()
    items = (
        q.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    enriched = []
    for item in items:
        em = db.query(Email).filter(Email.id == item.email_id).first() if item.email_id else None
        dr = db.query(Draft).filter(Draft.id == item.draft_id).first() if item.draft_id else None
        enriched.append(
            {
                "id": item.id,
                "account_id": item.account_id,
                "email_id": item.email_id,
                "draft_id": item.draft_id,
                "agent_run_id": item.agent_run_id,
                "sender_or_recipient": item.sender_or_recipient,
                "email_subject": item.email_subject,
                "email_category": item.email_category,
                "failure_stage": item.failure_stage,
                "failure_type": item.failure_type,
                "failure_reason": item.failure_reason,
                "error_code": item.error_code,
                "retry_attempts": item.retry_attempts,
                "status": item.status,
                "delivery_uncertain": item.delivery_uncertain,
                "created_at": item.created_at,
                "resolved_at": item.resolved_at,
                "original_email_body": em.body if em else None,
                "generated_response_body": dr.body if dr else None,
            }
        )

    return {"items": enriched, "total": total, "page": page, "page_size": page_size}


@router.post("/{failure_id}/resolve")
def mark_failure_resolved(
    failure_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(FailedResponse)
        .filter(FailedResponse.id == failure_id, FailedResponse.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Failed response record not found.")
    item.status = "resolved"
    item.delivery_uncertain = False
    item.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return item


@router.post("/{failure_id}/retry")
def retry_failed_operation(
    failure_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Safely retry only the failed stage.
    - Blocks retry if `delivery_uncertain=True` (requires manual reconciliation).
    - Blocks duplicate email sending if `SentEmail` already exists for `email_id`.
    - Verifies approval status & automation policy before retrying SMTP send.
    """
    item = (
        db.query(FailedResponse)
        .filter(FailedResponse.id == failure_id, FailedResponse.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Failed response record not found.")
    if item.status == "resolved":
        raise HTTPException(status_code=400, detail="This failure is already resolved.")

    if item.delivery_uncertain:
        item.status = "needs_reconciliation"
        db.commit()
        raise HTTPException(
            status_code=409,
            detail=(
                "Previous SMTP delivery result is uncertain. Please verify your Sent folder "
                "and mark as resolved or reconcile manually before retrying."
            ),
        )

    # Duplicate send guard
    if item.email_id:
        already_sent = (
            db.query(SentEmail).filter(SentEmail.email_id == item.email_id).first()
        )
        if already_sent:
            item.status = "resolved"
            item.resolved_at = datetime.now(timezone.utc)
            db.commit()
            raise HTTPException(
                status_code=409,
                detail="Duplicate send prevented: a reply for this email has already been sent.",
            )

    item.retry_attempts += 1
    item.status = "retrying"
    db.commit()

    try:
        if item.failure_stage == "smtp_send":
            draft = db.query(Draft).filter(Draft.id == item.draft_id).first() if item.draft_id else None
            em = db.query(Email).filter(Email.id == item.email_id).first() if item.email_id else None
            if not draft or not em:
                raise HTTPException(status_code=404, detail="Draft or email missing for SMTP retry.")

            setting = (
                db.query(AgentSetting)
                .filter(AgentSetting.account_id == item.account_id)
                .first()
            )
            safety = (
                evaluate_automation_and_safety(db, em, em.analysis, setting)
                if setting
                else {"auto_send_authorized": False, "reason": "No settings"}
            )
            is_human_approved = draft.status == "approved" and bool(draft.approval_hash)
            if not is_human_approved and not safety.get("auto_send_authorized"):
                raise HTTPException(
                    status_code=403,
                    detail="Retry blocked: draft is neither human-approved nor authorized by current automation policy.",
                )

            acc = db.query(EmailAccount).filter(EmailAccount.id == item.account_id).first()
            if not acc:
                raise HTTPException(status_code=404, detail="Email account not found.")

            adapter = get_adapter_for_account(db, acc)
            sent_res = adapter.send_reply(
                recipient_email=draft.recipient_email,
                subject=draft.subject,
                body=draft.body,
                thread_id=em.thread_id,
                in_reply_to=em.message_id_header,
                references=em.references_header,
            )
            draft.status = "sent"
            draft.sent_at = datetime.now(timezone.utc)
            em.reply_status = "sent" if is_human_approved else "auto_replied"
            db.add(
                SentEmail(
                    user_id=current_user.id,
                    account_id=acc.id,
                    email_id=em.id,
                    draft_id=draft.id,
                    recipient_email=draft.recipient_email,
                    subject=draft.subject,
                    body=draft.body,
                    provider=acc.provider,
                    external_message_id=sent_res.get("external_message_id"),
                    in_reply_to=em.message_id_header,
                    sent_mode="human_approved" if is_human_approved else "auto_rule",
                )
            )
        elif item.failure_stage in {"analysis", "generation"} and item.email_id:
            import json

            em = db.query(Email).filter(Email.id == item.email_id).first()
            if not em:
                raise HTTPException(status_code=404, detail="Email not found for retry.")
            settings = get_settings()
            llm = build_llm_from_settings(settings)
            tools = {t.name: t for t in build_agent_tools(db=db, llm=llm, account_id=item.account_id)}
            if item.failure_stage == "analysis":
                res = json.loads(tools["analyze_email"].invoke({"email_id": em.id, "force_refresh": True}))
                if "error" in res:
                    raise RuntimeError(res["error"])
            else:
                kb_raw = tools["search_knowledge_base"].invoke({"query": em.subject})
                gen = json.loads(
                    tools["generate_email_response"].invoke(
                        {"email_id": em.id, "tone": "Professional", "kb_context": kb_raw}
                    )
                )
                if "error" in gen:
                    raise RuntimeError(gen["error"])
                db.add(
                    Draft(
                        user_id=current_user.id,
                        account_id=em.account_id,
                        email_id=em.id,
                        recipient_email=gen["recipient_email"],
                        subject=gen["subject"],
                        body=gen["body"],
                        tone=gen["tone"],
                        status="pending_approval",
                        approval_reason="Retried generation — human approval required",
                    )
                )
        else:
            # agent_run retry
            agent = EmailResponseAgent(db=db)
            run = agent.run(
                user_request=f"Analyze and draft reply for email {item.email_id or ''}".strip(),
                email_id=item.email_id,
            )
            if run.status == "failed":
                raise RuntimeError(run.error_message or "Retry failed")

        item.status = "resolved"
        item.resolved_at = datetime.now(timezone.utc)
        if item.account_id:
            log_activity(
                db,
                current_user.id,
                item.account_id,
                "Failure resolved",
                f"Retried {item.failure_stage} for '{item.email_subject}' successfully.",
                status="success",
                email_id=item.email_id,
            )
        db.commit()
        db.refresh(item)
        return {"status": "resolved", "item": item}

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        safe_err = format_llm_error(exc, get_settings().LLM_PROVIDER)
        f_type, f_code = classify_failure(safe_err, item.failure_stage)
        item.status = "failed"
        item.failure_type = f_type
        item.error_code = f_code
        item.failure_reason = safe_err
        if item.failure_stage == "smtp_send" and "timeout" in safe_err.lower():
            item.delivery_uncertain = True
            item.status = "needs_reconciliation"
        db.commit()
        raise HTTPException(status_code=400, detail=safe_err)
