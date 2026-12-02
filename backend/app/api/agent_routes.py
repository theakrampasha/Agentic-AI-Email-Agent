"""
Agent execution endpoints with user & account isolation.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agent.email_agent import EmailResponseAgent
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import AgentRun, Email, User
from app.schemas.schemas import AgentRunOut, AgentRunRequest

router = APIRouter(prefix="/api/agent", tags=["AI Agent"])


@router.post("/run", response_model=AgentRunOut)
def run_agent(
    payload: AgentRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.email_id is not None:
        em = (
            db.query(Email)
            .filter(Email.id == payload.email_id, Email.user_id == current_user.id)
            .first()
        )
        if not em:
            raise HTTPException(status_code=404, detail="Email not found.")

    agent = EmailResponseAgent(db=db)
    run_record = agent.run(
        user_request=payload.prompt,
        email_id=payload.email_id,
        tone=payload.tone,
    )
    run_record.user_id = current_user.id
    db.commit()
    db.refresh(run_record)
    return run_record


@router.get("/runs", response_model=List[AgentRunOut])
def list_agent_runs(
    limit: int = 20,
    account_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AgentRun).filter(
        (AgentRun.user_id == current_user.id) | (AgentRun.user_id.is_(None))
    )
    if account_id is not None:
        q = q.filter(AgentRun.account_id == account_id)
    return q.order_by(AgentRun.created_at.desc()).limit(max(1, min(limit, 50))).all()


@router.get("/runs/{run_id}", response_model=AgentRunOut)
def get_agent_run(
    run_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = (
        db.query(AgentRun)
        .filter(
            AgentRun.id == run_id,
            (AgentRun.user_id == current_user.id) | (AgentRun.user_id.is_(None)),
        )
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.delete("/runs")
def clear_failed_agent_runs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(AgentRun)
        .filter(
            AgentRun.status == "failed",
            (AgentRun.user_id == current_user.id) | (AgentRun.user_id.is_(None)),
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"deleted": deleted}
