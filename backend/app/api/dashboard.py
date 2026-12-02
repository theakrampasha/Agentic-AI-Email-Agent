"""
Dashboard analytics endpoints scoped to the authenticated user.
"""

from collections import defaultdict
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.failed_routes import ACTIVE_FAILURE_STATUSES
from app.core.database import get_db
from app.models.models import (
    AgentJob,
    AgentRun,
    AgentSetting,
    Draft,
    Email,
    EmailAccount,
    EmailAnalysis,
    FailedResponse,
    SentEmail,
    User,
)
from app.schemas.schemas import ActivityPoint, CategoryCount, DashboardSummaryOut

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregated KPIs, charts, and agent status for the Dashboard."""
    conn_q = db.query(EmailAccount).filter(
        EmailAccount.user_id == current_user.id,
        EmailAccount.connection_status == "connected",
    )
    if account_id is not None:
        conn_q = conn_q.filter(EmailAccount.id == account_id)
    connected_accounts = conn_q.count()

    email_q = db.query(Email).filter(Email.user_id == current_user.id)
    draft_q = db.query(Draft).filter(Draft.user_id == current_user.id)
    sent_q = db.query(SentEmail).filter(SentEmail.user_id == current_user.id)
    if account_id is not None:
        email_q = email_q.filter(Email.account_id == account_id)
        draft_q = draft_q.filter(Draft.account_id == account_id)
        sent_q = sent_q.filter(SentEmail.account_id == account_id)

    total_emails = email_q.count()
    unread_emails = email_q.filter(Email.is_read.is_(False)).count()

    analysis_q = (
        db.query(EmailAnalysis)
        .join(Email, Email.id == EmailAnalysis.email_id)
        .filter(Email.user_id == current_user.id)
    )
    if account_id is not None:
        analysis_q = analysis_q.filter(Email.account_id == account_id)

    emails_analyzed = analysis_q.count()
    high_priority_emails = analysis_q.filter(EmailAnalysis.priority == "High").count()

    ai_generated_responses = draft_q.count()
    pending_approvals = draft_q.filter(Draft.status == "pending_approval").count()
    sent_emails = draft_q.filter(Draft.status == "sent").count()
    auto_replied_emails = sent_q.filter(SentEmail.sent_mode == "auto_rule").count()
    manual_sent = sent_q.filter(SentEmail.sent_mode == "human_approved").count()

    runs_q = db.query(AgentRun).filter(
        (AgentRun.user_id == current_user.id) | (AgentRun.user_id.is_(None))
    )
    if account_id is not None:
        runs_q = runs_q.filter(AgentRun.account_id == account_id)
    completed_runs = runs_q.filter(AgentRun.status == "completed").count()
    failed_runs_count = runs_q.filter(AgentRun.status == "failed").count()

    failed_q = db.query(FailedResponse).filter(
        FailedResponse.user_id == current_user.id,
        FailedResponse.status.in_(ACTIVE_FAILURE_STATUSES),
    )
    if account_id is not None:
        failed_q = failed_q.filter(FailedResponse.account_id == account_id)
    failed_responses = failed_q.count()

    settings_q = db.query(AgentSetting).filter(AgentSetting.user_id == current_user.id)
    if account_id is not None:
        settings_q = settings_q.filter(AgentSetting.account_id == account_id)
    settings_rows = settings_q.all()
    active_agents = sum(1 for s in settings_rows if s.agent_enabled and s.agent_status == "active")
    paused_agents = sum(1 for s in settings_rows if s.agent_status == "paused")
    offline_agents = sum(1 for s in settings_rows if not s.agent_enabled or s.agent_status == "offline")

    jobs = (
        db.query(AgentJob)
        .filter(AgentJob.user_id == current_user.id)
        .order_by(AgentJob.updated_at.desc())
        .all()
    )
    last_exec = max((j.last_run_at for j in jobs if j.last_run_at), default=None)
    next_exec = min((j.next_run_at for j in jobs if j.next_run_at), default=None)
    processing_status = "running" if any(j.status == "running" for j in jobs) else "idle"

    # Category distribution
    cat_q = (
        db.query(EmailAnalysis.category, func.count(EmailAnalysis.id))
        .join(Email, Email.id == EmailAnalysis.email_id)
        .filter(Email.user_id == current_user.id)
    )
    if account_id is not None:
        cat_q = cat_q.filter(Email.account_id == account_id)
    category_distribution = [
        CategoryCount(category=cat, count=cnt)
        for cat, cnt in cat_q.group_by(EmailAnalysis.category).all()
    ]

    # Priority distribution
    prio_q = (
        db.query(EmailAnalysis.priority, func.count(EmailAnalysis.id))
        .join(Email, Email.id == EmailAnalysis.email_id)
        .filter(Email.user_id == current_user.id)
    )
    if account_id is not None:
        prio_q = prio_q.filter(Email.account_id == account_id)
    priority_distribution = [
        {"priority": p, "count": cnt}
        for p, cnt in prio_q.group_by(EmailAnalysis.priority).all()
    ]

    # Activity grouped by date
    activity_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"received": 0, "drafted": 0, "sent": 0}
    )
    for (rec_at,) in email_q.with_entities(Email.received_at).all():
        if rec_at:
            activity_map[rec_at.strftime("%Y-%m-%d")]["received"] += 1
    for created_at, status, sent_at in draft_q.with_entities(
        Draft.created_at, Draft.status, Draft.sent_at
    ).all():
        if created_at:
            activity_map[created_at.strftime("%Y-%m-%d")]["drafted"] += 1
        if status == "sent" and sent_at:
            activity_map[sent_at.strftime("%Y-%m-%d")]["sent"] += 1

    email_activity = [
        ActivityPoint(
            date=day,
            received=vals["received"],
            drafted=vals["drafted"],
            sent=vals["sent"],
        )
        for day, vals in sorted(activity_map.items())
    ]

    recent_runs = runs_q.order_by(AgentRun.created_at.desc()).limit(10).all()

    return DashboardSummaryOut(
        connected_accounts=connected_accounts,
        total_emails=total_emails,
        unread_emails=unread_emails,
        emails_analyzed=emails_analyzed,
        high_priority_emails=high_priority_emails,
        ai_generated_responses=ai_generated_responses,
        auto_replied_emails=auto_replied_emails,
        pending_approvals=pending_approvals,
        failed_responses=failed_responses,
        active_agents=active_agents,
        sent_emails=sent_emails,
        category_distribution=category_distribution,
        priority_distribution=priority_distribution,
        email_activity=email_activity,
        auto_vs_manual=[
            {"name": "Manual Approved", "value": manual_sent},
            {"name": "Auto-Rule Sent", "value": auto_replied_emails},
        ],
        agent_success_rate=[
            {"name": "Completed", "value": completed_runs},
            {"name": "Failed", "value": failed_runs_count},
        ],
        agent_status_summary={
            "active": active_agents,
            "paused": paused_agents,
            "offline": offline_agents,
            "last_execution": last_exec.isoformat() if last_exec else None,
            "next_execution": next_exec.isoformat() if next_exec else None,
            "processing_status": processing_status,
        },
        recent_agent_activities=recent_runs,
    )
