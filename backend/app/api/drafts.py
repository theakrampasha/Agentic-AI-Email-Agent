"""
Draft management, human-in-the-loop approval, and protected email sending.
"""

import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.agent.llm_factory import build_llm_from_settings, format_llm_error
from app.agent.prompts import VALID_TONES
from app.agent.tools import build_agent_tools
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import (
    Draft,
    Email,
    EmailAccount,
    EmailApproval,
    EmailSignature,
    SentEmail,
    User,
    compute_draft_hash,
)
from app.schemas.schemas import (
    DraftOut,
    DraftRegenerateRequest,
    DraftUpdateRequest,
    ProtectedSendRequest,
    ProtectedSendResponse,
)
from app.services.email_service import get_email_service
from app.services.kb_service import KnowledgeBaseService
from app.services.providers import get_adapter_for_account
from app.services.safety_engine import assess_email_risk
from app.services.scheduler import format_signature_block, log_activity

router = APIRouter(prefix="/api/drafts", tags=["Drafts & Approval"])


@router.get("", response_model=List[DraftOut])
def list_drafts(
    status: Optional[str] = Query(default=None),
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Draft).filter(Draft.user_id == current_user.id)
    if status:
        query = query.filter(Draft.status == status)
    if account_id is not None:
        query = query.filter(Draft.account_id == account_id)
    return query.order_by(Draft.updated_at.desc()).all()


@router.get("/detailed")
def list_drafts_detailed(
    status: Optional[str] = Query(default=None),
    account_id: Optional[int] = Query(default=None),
    category: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="updated_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-side filtered, sorted, paginated AI Replies & Pending Approvals list."""
    from app.models.models import EmailAnalysis

    q = (
        db.query(Draft, Email)
        .join(Email, Email.id == Draft.email_id)
        .filter(Draft.user_id == current_user.id)
    )
    if status:
        q = q.filter(Draft.status == status)
    if account_id is not None:
        q = q.filter(Draft.account_id == account_id)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            (Draft.recipient_email.ilike(pat))
            | (Draft.subject.ilike(pat))
            | (Email.subject.ilike(pat))
            | (Email.sender_name.ilike(pat))
            | (Draft.body.ilike(pat))
        )
    if date_from:
        try:
            q = q.filter(Draft.created_at >= datetime.fromisoformat(date_from.replace("Z", "+00:00")))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(Draft.created_at <= datetime.fromisoformat(date_to.replace("Z", "+00:00")))
        except ValueError:
            pass
    if category or priority:
        q = q.join(EmailAnalysis, Email.id == EmailAnalysis.email_id)
        if category:
            q = q.filter(EmailAnalysis.category == category)
        if priority:
            q = q.filter(EmailAnalysis.priority == priority)

    sort_col = {
        "updated_at": Draft.updated_at,
        "created_at": Draft.created_at,
        "status": Draft.status,
    }.get(sort_by, Draft.updated_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    total = q.count()
    rows = (
        q.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for dr, em in rows:
        an = em.analysis
        risk_info = assess_email_risk(em, an) if an else {"risk_level": "Low"}
        items.append(
            {
                **DraftOut.model_validate(dr).model_dump(),
                "sender_name": em.sender_name,
                "sender_email": em.sender_email,
                "original_subject": em.subject,
                "original_body": em.body,
                "email_received_at": em.received_at,
                "category": an.category if an else "Uncategorized",
                "priority": an.priority if an else "Medium",
                "risk_level": risk_info["risk_level"],
            }
        )

    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.patch("/{draft_id}", response_model=DraftOut)
def update_draft(
    draft_id: int,
    payload: DraftUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.user_id == current_user.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot edit an already sent draft.")

    changed = False
    if payload.recipient_email is not None and payload.recipient_email.strip() != draft.recipient_email:
        draft.recipient_email = payload.recipient_email.strip()
        changed = True
    if payload.subject is not None and payload.subject.strip() != draft.subject:
        draft.subject = payload.subject.strip()
        changed = True
    if payload.body is not None and payload.body.strip() != draft.body:
        draft.body = payload.body.strip()
        changed = True
    if payload.tone is not None and payload.tone in VALID_TONES and payload.tone != draft.tone:
        draft.tone = payload.tone
        changed = True

    if changed:
        if draft.status == "approved" or draft.approval_hash is not None:
            draft.status = "pending_approval"
            draft.approval_hash = None
            draft.approved_at = None
        draft.version += 1

    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/regenerate", response_model=DraftOut)
def regenerate_draft(
    draft_id: int,
    payload: DraftRegenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.user_id == current_user.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot regenerate an already sent draft.")

    email_obj = db.query(Email).filter(Email.id == draft.email_id).first()
    if not email_obj:
        raise HTTPException(status_code=404, detail="Associated email not found")

    settings = get_settings()
    provider = (settings.LLM_PROVIDER or "mock").strip().lower()
    try:
        llm = build_llm_from_settings(settings)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=format_llm_error(exc, provider))

    kb_results = KnowledgeBaseService().search(
        query=f"{email_obj.subject} {email_obj.body[:200]}",
        category=email_obj.analysis.category if email_obj.analysis else None,
    )
    kb_context = json.dumps(kb_results.get("matches", []), indent=2)

    tools = build_agent_tools(db=db, llm=llm, account_id=draft.account_id)
    gen_tool = next(t for t in tools if t.name == "generate_email_response")
    raw_result = gen_tool.invoke(
        {
            "email_id": email_obj.id,
            "tone": payload.tone,
            "kb_context": kb_context,
            "extra_instructions": payload.instructions or "",
        }
    )
    generated = json.loads(raw_result)
    if "error" in generated:
        err_str = generated["error"]
        status_code = 429 if ("429" in err_str or "resource_exhausted" in err_str.lower()) else 400
        raise HTTPException(status_code=status_code, detail=format_llm_error(RuntimeError(err_str), provider))

    body_text = generated.get("body", draft.body)
    if draft.account_id:
        sig = db.query(EmailSignature).filter(EmailSignature.account_id == draft.account_id).first()
        sig_block = format_signature_block(sig)
        if sig_block and sig_block.strip() not in body_text:
            body_text = f"{body_text.rstrip()}\n{sig_block}"

    draft.subject = generated.get("subject", draft.subject)
    draft.body = body_text
    draft.tone = generated.get("tone", payload.tone)
    draft.status = "pending_approval"
    draft.approval_hash = None
    draft.approved_at = None
    draft.version += 1

    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/approve", response_model=DraftOut)
def approve_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.user_id == current_user.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Draft has already been sent.")

    draft.approval_hash = compute_draft_hash(draft.recipient_email, draft.subject, draft.body)
    draft.status = "approved"
    draft.approved_at = datetime.now(timezone.utc)
    db.add(
        EmailApproval(
            draft_id=draft.id,
            user_id=current_user.id,
            account_id=draft.account_id,
            decision="approved",
            approval_hash=draft.approval_hash,
            reason=draft.approval_reason,
        )
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/reject", response_model=DraftOut)
def reject_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.user_id == current_user.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Draft has already been sent.")

    draft.status = "rejected"
    draft.approval_hash = None
    draft.approved_at = None
    db.add(
        EmailApproval(
            draft_id=draft.id,
            user_id=current_user.id,
            account_id=draft.account_id,
            decision="rejected",
            reason="Rejected by human reviewer",
        )
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/send", response_model=ProtectedSendResponse)
def send_approved_draft(
    draft_id: int,
    payload: ProtectedSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Protected email send endpoint verifying human approval and payload hash."""
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.user_id == current_user.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Draft has already been sent.")
    if draft.status != "approved" or not draft.approval_hash:
        raise HTTPException(
            status_code=403,
            detail="Human approval required: draft is not currently approved.",
        )

    incoming_hash = compute_draft_hash(payload.recipient_email, payload.subject, payload.body)
    if incoming_hash != draft.approval_hash:
        raise HTTPException(
            status_code=409,
            detail="Approval mismatch: recipient, subject, or body differs from the approved version.",
        )

    email_obj = db.query(Email).filter(Email.id == draft.email_id).first()

    # Prevent duplicate sending if already recorded in SentEmail
    if db.query(SentEmail).filter(
        (SentEmail.draft_id == draft.id) | (SentEmail.email_id == draft.email_id)
    ).first():
        raise HTTPException(
            status_code=409,
            detail="Duplicate send prevented: a reply for this email has already been sent.",
        )

    account = (
        db.query(EmailAccount).filter(EmailAccount.id == draft.account_id).first()
        if draft.account_id
        else None
    )

    try:
        if account and account.provider != "mock":
            adapter = get_adapter_for_account(db, account)
            send_result = adapter.send_reply(
                recipient_email=draft.recipient_email,
                subject=draft.subject,
                body=draft.body,
                thread_id=email_obj.thread_id if email_obj else None,
                in_reply_to=email_obj.message_id_header if email_obj else None,
                references=email_obj.references_header if email_obj else None,
            )
            provider_name = account.provider
        else:
            email_service = get_email_service(db)
            send_result = email_service.send_email(
                db=db,
                recipient_email=draft.recipient_email,
                subject=draft.subject,
                body=draft.body,
                thread_id=email_obj.thread_id if email_obj else None,
            )
            provider_name = email_service.provider_name
    except Exception as exc:
        from app.api.failed_routes import classify_failure
        from app.models.models import FailedResponse

        err_str = str(exc)
        f_type, f_code = classify_failure(err_str, "smtp_send")
        uncertain = "timeout" in err_str.lower() or "timed out" in err_str.lower()
        db.add(
            FailedResponse(
                user_id=current_user.id,
                account_id=draft.account_id,
                email_id=draft.email_id,
                draft_id=draft.id,
                sender_or_recipient=draft.recipient_email,
                email_subject=draft.subject,
                email_category=(email_obj.analysis.category if (email_obj and email_obj.analysis) else "Other"),
                failure_stage="smtp_send",
                failure_type=f_type,
                failure_reason=err_str,
                error_code=f_code,
                status="needs_reconciliation" if uncertain else "failed",
                delivery_uncertain=uncertain,
            )
        )
        if draft.account_id:
            log_activity(
                db,
                current_user.id,
                draft.account_id,
                "Failed",
                f"Manual send failed for draft #{draft.id}: {err_str}",
                status="error",
                email_id=draft.email_id,
            )
        db.commit()
        raise HTTPException(
            status_code=502,
            detail=f"Email sending failed ({f_type}): {err_str}",
        )

    draft.status = "sent"
    draft.sent_at = datetime.now(timezone.utc)
    if email_obj:
        email_obj.is_read = True
        email_obj.reply_status = "sent"

    db.add(
        SentEmail(
            user_id=current_user.id,
            account_id=draft.account_id,
            email_id=draft.email_id,
            draft_id=draft.id,
            recipient_email=draft.recipient_email,
            subject=draft.subject,
            body=draft.body,
            provider=provider_name,
            external_message_id=send_result.get("external_message_id"),
            in_reply_to=email_obj.message_id_header if email_obj else None,
            sent_mode="human_approved",
        )
    )
    if draft.account_id:
        log_activity(
            db,
            current_user.id,
            draft.account_id,
            "Email sent",
            f"Sent human-approved reply to {draft.recipient_email}",
            status="success",
            email_id=draft.email_id,
        )

    db.commit()
    db.refresh(draft)

    return ProtectedSendResponse(
        status="sent",
        message="Approved email sent successfully.",
        draft=draft,
        provider=provider_name,
        external_message_id=send_result.get("external_message_id"),
    )
