"""
Automation Rules, Safety Controls, Agent Activity Monitor, Sent Emails,
and Knowledge Base Management endpoints.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.prompts import (
    TONE_SAMPLE_RESPONSES,
    VALID_EMAIL_CATEGORIES,
    VALID_LENGTHS,
    VALID_TONES,
)
from app.api.deps import get_current_user, get_owned_account
from app.core.database import get_db
from app.models.models import (
    AgentActivityLog,
    AgentSetting,
    ApplicationSetting,
    AutomationRule,
    KnowledgeBaseEntry,
    SentEmail,
    User,
)
from app.services.kb_service import KnowledgeBaseService

router = APIRouter(tags=["Automation, Safety & Monitoring"])


class RuleCreateRequest(BaseModel):
    account_id: int
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    is_enabled: bool = True
    priority_order: int = 1
    conditions: Dict[str, Any] = Field(default_factory=dict)
    action: str = "generate_draft"
    template_body: Optional[str] = None


class RuleUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None
    priority_order: Optional[int] = None
    conditions: Optional[Dict[str, Any]] = None
    action: Optional[str] = None
    template_body: Optional[str] = None


class KBCreateRequest(BaseModel):
    account_id: Optional[int] = None
    entry_type: str = "faq"
    title: str = Field(..., min_length=2, max_length=255)
    category: str = "General Enquiry"
    keywords: List[str] = Field(default_factory=list)
    content: str = Field(..., min_length=2)


class ThemeUpdate(BaseModel):
    theme: str = "light"


# ---------------------------------------------------------------------------
# Automation Rules CRUD
# ---------------------------------------------------------------------------

@router.get("/api/rules")
def list_rules(
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AutomationRule).filter(AutomationRule.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(AutomationRule.account_id == account_id)
    return q.order_by(AutomationRule.priority_order.asc()).all()


@router.post("/api/rules")
def create_rule(
    payload: RuleCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_account(payload.account_id, current_user, db)
    rule = AutomationRule(
        user_id=current_user.id,
        account_id=payload.account_id,
        name=payload.name.strip(),
        description=payload.description,
        is_enabled=payload.is_enabled,
        priority_order=payload.priority_order,
        conditions=payload.conditions,
        action=payload.action,
        template_body=payload.template_body,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/api/rules/{rule_id}")
def update_rule(
    rule_id: int,
    payload: RuleUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/api/rules/{rule_id}/enable")
def enable_rule(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    rule.is_enabled = True
    db.commit()
    return rule


@router.post("/api/rules/{rule_id}/disable")
def disable_rule(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    rule.is_enabled = False
    db.commit()
    return rule


@router.delete("/api/rules/{rule_id}")
def delete_rule(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    db.delete(rule)
    db.commit()
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Global Safety Controls (Emergency Stop, Pause All, Theme)
# ---------------------------------------------------------------------------

@router.get("/api/safety/global")
def get_global_safety(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == current_user.id)
        .first()
    )
    if not s:
        s = ApplicationSetting(user_id=current_user.id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


@router.post("/api/safety/emergency-stop")
def trigger_emergency_stop(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == current_user.id)
        .first()
    )
    if not s:
        s = ApplicationSetting(user_id=current_user.id)
        db.add(s)
    s.emergency_stop = True
    s.all_agents_paused = True
    db.query(AgentSetting).filter(AgentSetting.user_id == current_user.id).update(
        {AgentSetting.agent_status: "paused", AgentSetting.rule_based_auto_reply: False},
        synchronize_session=False,
    )
    db.commit()
    return {"emergency_stop": True, "all_agents_paused": True}


@router.post("/api/safety/pause-all")
def pause_all_agents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == current_user.id)
        .first()
    )
    if not s:
        s = ApplicationSetting(user_id=current_user.id)
        db.add(s)
    s.all_agents_paused = True
    db.query(AgentSetting).filter(AgentSetting.user_id == current_user.id).update(
        {AgentSetting.agent_status: "paused"},
        synchronize_session=False,
    )
    db.commit()
    return {"all_agents_paused": True}


@router.post("/api/safety/resume-all")
def resume_all_agents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == current_user.id)
        .first()
    )
    if s:
        s.emergency_stop = False
        s.all_agents_paused = False
    db.query(AgentSetting).filter(
        AgentSetting.user_id == current_user.id,
        AgentSetting.agent_enabled.is_(True),
    ).update({AgentSetting.agent_status: "active"}, synchronize_session=False)
    db.commit()
    return {"emergency_stop": False, "all_agents_paused": False}


@router.patch("/api/safety/theme")
def update_theme(
    payload: ThemeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == current_user.id)
        .first()
    )
    if not s:
        s = ApplicationSetting(user_id=current_user.id)
        db.add(s)
    s.theme = "dark" if payload.theme == "dark" else "light"
    db.commit()
    return {"theme": s.theme}


# ---------------------------------------------------------------------------
# Activity Monitor, Sent Emails & Knowledge Base
# ---------------------------------------------------------------------------

@router.get("/api/activity")
def list_activity_logs(
    account_id: Optional[int] = Query(default=None),
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AgentActivityLog).filter(AgentActivityLog.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(AgentActivityLog.account_id == account_id)
    return q.order_by(AgentActivityLog.created_at.desc()).limit(min(limit, 100)).all()


@router.get("/api/sent-emails")
def list_sent_emails(
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(SentEmail).filter(SentEmail.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(SentEmail.account_id == account_id)
    return q.order_by(SentEmail.sent_at.desc()).all()


@router.get("/api/sent-emails/detailed")
def list_sent_emails_detailed(
    account_id: Optional[int] = Query(default=None),
    sent_mode: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="sent_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-side filtered, sorted, paginated Sent & Auto-Replied emails."""
    from datetime import datetime
    from sqlalchemy import asc, desc
    from app.models.models import Draft, Email

    q = db.query(SentEmail).filter(SentEmail.user_id == current_user.id)
    if account_id is not None:
        q = q.filter(SentEmail.account_id == account_id)
    if sent_mode:
        q = q.filter(SentEmail.sent_mode == sent_mode)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            (SentEmail.recipient_email.ilike(pat))
            | (SentEmail.subject.ilike(pat))
            | (SentEmail.body.ilike(pat))
        )
    if date_from:
        try:
            q = q.filter(SentEmail.sent_at >= datetime.fromisoformat(date_from.replace("Z", "+00:00")))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(SentEmail.sent_at <= datetime.fromisoformat(date_to.replace("Z", "+00:00")))
        except ValueError:
            pass

    sort_col = {
        "sent_at": SentEmail.sent_at,
        "recipient_email": SentEmail.recipient_email,
    }.get(sort_by, SentEmail.sent_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    rows = q.order_by(order_fn(sort_col)).all()
    enriched = []
    for item in rows:
        em = db.query(Email).filter(Email.id == item.email_id).first() if item.email_id else None
        dr = db.query(Draft).filter(Draft.id == item.draft_id).first() if item.draft_id else None
        cat = em.analysis.category if (em and em.analysis) else "General Enquiry"
        if category and cat != category:
            continue
        enriched.append(
            {
                "id": item.id,
                "account_id": item.account_id,
                "email_id": item.email_id,
                "draft_id": item.draft_id,
                "recipient_name": em.sender_name if em else item.recipient_email.split("@")[0],
                "recipient_email": item.recipient_email,
                "original_subject": em.subject if em else item.subject,
                "original_body": em.body if em else None,
                "subject": item.subject,
                "body": item.body,
                "category": cat,
                "tone": dr.tone if dr else "Professional",
                "matched_rule": dr.approval_reason if dr else None,
                "provider": item.provider,
                "external_message_id": item.external_message_id,
                "sent_mode": item.sent_mode,
                "sending_status": "Sent",
                "sent_at": item.sent_at,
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


@router.get("/api/knowledge-base")
def list_knowledge_base(
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(KnowledgeBaseEntry).filter(
        (KnowledgeBaseEntry.user_id == current_user.id) | (KnowledgeBaseEntry.user_id.is_(None))
    )
    if account_id is not None:
        q = q.filter(
            (KnowledgeBaseEntry.account_id == account_id) | (KnowledgeBaseEntry.account_id.is_(None))
        )
    db_items = q.order_by(KnowledgeBaseEntry.created_at.desc()).all()
    json_kb = KnowledgeBaseService().load()
    return {
        "custom_entries": db_items,
        "default_kb": json_kb,
    }


@router.post("/api/knowledge-base")
def create_kb_entry(
    payload: KBCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.account_id is not None:
        get_owned_account(payload.account_id, current_user, db)
    entry = KnowledgeBaseEntry(
        user_id=current_user.id,
        account_id=payload.account_id,
        entry_type=payload.entry_type,
        title=payload.title.strip(),
        category=payload.category,
        keywords=payload.keywords,
        content=payload.content.strip(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/api/knowledge-base/{entry_id}")
def delete_kb_entry(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entry = (
        db.query(KnowledgeBaseEntry)
        .filter(
            KnowledgeBaseEntry.id == entry_id,
            KnowledgeBaseEntry.user_id == current_user.id,
        )
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Knowledge base entry not found.")
    db.delete(entry)
    db.commit()
    return {"deleted": True}


@router.get("/api/agent/tones")
def get_tone_and_classification_options(current_user: User = Depends(get_current_user)):
    """Return supported tones (with sample responses), lengths, response modes, and 21 categories."""
    return {
        "tones": VALID_TONES,
        "tone_samples": TONE_SAMPLE_RESPONSES,
        "lengths": VALID_LENGTHS,
        "categories": VALID_EMAIL_CATEGORIES,
        "response_modes": [
            "Automatic Low-Risk Reply",
            "Automatic Acknowledgement",
            "Human Approval Required",
            "Draft Only",
            "Ignore",
        ],
    }
