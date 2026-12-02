"""
Inbox and email management endpoints with user & account isolation.
"""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_owned_account
from app.core.database import get_db
from app.models.models import Email, EmailAccount, EmailAnalysis, User
from app.schemas.schemas import EmailOut, EmailReadUpdate
from app.services.email_service import get_email_service
from app.services.safety_engine import assess_email_risk
from app.services.scheduler import sync_account_emails

router = APIRouter(prefix="/api/emails", tags=["Emails"])


@router.get("", response_model=List[EmailOut])
def list_emails(
    account_id: Optional[int] = Query(default=None),
    unread_only: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List inbox emails scoped to the authenticated user (and optional account_id)."""
    query = (
        db.query(Email)
        .options(joinedload(Email.analysis), joinedload(Email.drafts))
        .filter(Email.user_id == current_user.id)
    )

    if account_id is not None:
        query = query.filter(Email.account_id == account_id)

    if unread_only is True:
        query = query.filter(Email.is_read.is_(False))
    elif unread_only is False:
        query = query.filter(Email.is_read.is_(True))

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            (Email.subject.ilike(pattern))
            | (Email.sender_name.ilike(pattern))
            | (Email.sender_email.ilike(pattern))
            | (Email.body.ilike(pattern))
        )

    if category or priority:
        query = query.join(EmailAnalysis, Email.id == EmailAnalysis.email_id)
        if category:
            query = query.filter(EmailAnalysis.category == category)
        if priority:
            query = query.filter(EmailAnalysis.priority == priority)

    return query.order_by(Email.received_at.desc()).all()


@router.post("/sync")
def sync_emails(
    account_id: Optional[int] = Query(default=None),
    max_results: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Sync emails for the specified account (or all connected accounts of the user)."""
    if account_id is not None:
        acc = get_owned_account(account_id, current_user, db)
        count = sync_account_emails(db, acc, limit=max_results)
        return {"status": "ok", "provider": acc.provider, "synced_count": count}

    accounts = (
        db.query(EmailAccount)
        .filter(EmailAccount.user_id == current_user.id, EmailAccount.connection_status == "connected")
        .all()
    )
    if not accounts:
        service = get_email_service(db)
        synced = service.sync_emails(db, max_results=max_results)
        return {"status": "ok", "provider": service.provider_name, "synced_count": len(synced)}

    total = sum(sync_account_emails(db, acc, limit=max_results) for acc in accounts)
    return {"status": "ok", "provider": accounts[0].provider, "synced_count": total}


@router.get("/query")
def query_emails_paginated(
    account_id: Optional[int] = Query(default=None),
    unread_only: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    ai_status: Optional[str] = Query(default=None),
    reply_status: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="received_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-side filtered, sorted, paginated inbox query matching Dashboard counts."""
    q = (
        db.query(Email)
        .options(joinedload(Email.analysis), joinedload(Email.drafts))
        .filter(Email.user_id == current_user.id)
    )
    if account_id is not None:
        q = q.filter(Email.account_id == account_id)
    if unread_only is True:
        q = q.filter(Email.is_read.is_(False))
    elif unread_only is False:
        q = q.filter(Email.is_read.is_(True))
    if ai_status:
        q = q.filter(Email.ai_status == ai_status)
    if reply_status:
        q = q.filter(Email.reply_status == reply_status)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            (Email.subject.ilike(pat))
            | (Email.sender_name.ilike(pat))
            | (Email.sender_email.ilike(pat))
            | (Email.body.ilike(pat))
        )
    if date_from:
        try:
            q = q.filter(Email.received_at >= datetime.fromisoformat(date_from.replace("Z", "+00:00")))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(Email.received_at <= datetime.fromisoformat(date_to.replace("Z", "+00:00")))
        except ValueError:
            pass
    if category or priority:
        q = q.join(EmailAnalysis, Email.id == EmailAnalysis.email_id)
        if category:
            q = q.filter(EmailAnalysis.category == category)
        if priority:
            q = q.filter(EmailAnalysis.priority == priority)

    sort_col = {
        "received_at": Email.received_at,
        "sender_name": Email.sender_name,
        "subject": Email.subject,
    }.get(sort_by, Email.received_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    total = q.count()
    items = (
        q.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [EmailOut.model_validate(e).model_dump() for e in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/analyzed")
def list_analyzed_emails(
    account_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="analyzed_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all analyzed emails with risk assessment, matching Dashboard `emails_analyzed` count."""
    q = (
        db.query(EmailAnalysis, Email)
        .join(Email, Email.id == EmailAnalysis.email_id)
        .filter(Email.user_id == current_user.id)
    )
    if account_id is not None:
        q = q.filter(Email.account_id == account_id)
    if category:
        q = q.filter(EmailAnalysis.category == category)
    if priority:
        q = q.filter(EmailAnalysis.priority == priority)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            (Email.subject.ilike(pat))
            | (Email.sender_name.ilike(pat))
            | (Email.sender_email.ilike(pat))
            | (EmailAnalysis.summary.ilike(pat))
        )
    if date_from:
        try:
            q = q.filter(EmailAnalysis.analyzed_at >= datetime.fromisoformat(date_from.replace("Z", "+00:00")))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(EmailAnalysis.analyzed_at <= datetime.fromisoformat(date_to.replace("Z", "+00:00")))
        except ValueError:
            pass

    sort_col = {
        "analyzed_at": EmailAnalysis.analyzed_at,
        "priority": EmailAnalysis.priority,
        "category": EmailAnalysis.category,
    }.get(sort_by, EmailAnalysis.analyzed_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    rows = q.order_by(order_fn(sort_col)).all()
    enriched = []
    for an, em in rows:
        risk_info = assess_email_risk(em, an)
        if risk_level and risk_info["risk_level"].lower() != risk_level.lower():
            continue
        enriched.append(
            {
                "id": an.id,
                "email_id": em.id,
                "account_id": em.account_id,
                "subject": em.subject,
                "sender_name": em.sender_name,
                "sender_email": em.sender_email,
                "received_at": em.received_at,
                "body": em.body,
                "summary": an.summary,
                "category": an.category,
                "sentiment": an.sentiment,
                "priority": an.priority,
                "risk_level": risk_info["risk_level"],
                "sender_intent": an.sender_intent,
                "response_required": an.response_required,
                "recommended_tone": an.recommended_tone,
                "recommended_action": an.recommended_action,
                "confidence_score": an.confidence_score,
                "detected_language": an.detected_language,
                "analyzed_at": an.analyzed_at,
            }
        )

    total = len(enriched)
    start = (page - 1) * page_size
    return {
        "items": enriched[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{email_id}", response_model=EmailOut)
def get_email(
    email_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email_obj = (
        db.query(Email)
        .options(joinedload(Email.analysis), joinedload(Email.drafts))
        .filter(Email.id == email_id, Email.user_id == current_user.id)
        .first()
    )
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found")
    return email_obj


@router.patch("/{email_id}/read", response_model=EmailOut)
def update_read_status(
    email_id: int,
    payload: EmailReadUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email_obj = (
        db.query(Email)
        .filter(Email.id == email_id, Email.user_id == current_user.id)
        .first()
    )
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found")
    email_obj.is_read = payload.is_read
    db.commit()
    db.refresh(email_obj)
    return email_obj
