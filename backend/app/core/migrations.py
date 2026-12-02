"""
Non-destructive database migration & default tenant seeding.

- Creates any new tables via `Base.metadata.create_all`.
- Safely adds new columns to existing tables (`emails`, `email_analyses`, `drafts`, `agent_runs`)
  so existing local data is preserved.
- Ensures a default demo user and default Mock Email Account exist for seamless
  out-of-the-box usage and backwards-compatible API calls.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.security import hash_password
from app.models.models import (
    AgentJob,
    AgentSetting,
    ApplicationSetting,
    Draft,
    Email,
    EmailAccount,
    EmailSignature,
    FailedResponse,
    User,
)

_COLUMN_PATCHES = {
    "emails": [
        ("user_id", "INTEGER"),
        ("account_id", "INTEGER"),
        ("message_id_header", "VARCHAR(500)"),
        ("in_reply_to", "VARCHAR(500)"),
        ("references_header", "TEXT"),
        ("ai_status", "VARCHAR(50) NOT NULL DEFAULT 'pending'"),
        ("reply_status", "VARCHAR(50) NOT NULL DEFAULT 'unreplied'"),
        ("is_newsletter", "BOOLEAN NOT NULL DEFAULT 0"),
        ("is_automated", "BOOLEAN NOT NULL DEFAULT 0"),
        ("injection_suspected", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
    "email_analyses": [
        ("recommended_tone", "VARCHAR(50) DEFAULT 'Professional'"),
        ("confidence_score", "FLOAT DEFAULT 0.85"),
        ("recommended_action", "VARCHAR(100) DEFAULT 'generate_draft'"),
        ("detected_language", "VARCHAR(50) DEFAULT 'English'"),
    ],
    "drafts": [
        ("user_id", "INTEGER"),
        ("account_id", "INTEGER"),
        ("approval_reason", "VARCHAR(255)"),
        ("auto_send_eligible", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
    "agent_runs": [
        ("user_id", "INTEGER"),
        ("account_id", "INTEGER"),
    ],
    "agent_settings": [
        ("category_response_modes", "JSON NOT NULL DEFAULT '{}'"),
    ],
}


def run_migrations(engine: Engine) -> None:
    """Create missing tables and add any new columns to existing tables."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)

    with engine.begin() as conn:
        for table_name, cols in _COLUMN_PATCHES.items():
            if not inspector.has_table(table_name):
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
            for col_name, col_def in cols:
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")
                    )


def ensure_default_user_and_account(db: Session) -> tuple[User | None, EmailAccount | None]:
    """
    Ensure a default user (`admin@novaflow.io`) and default Mock Email Account exist
    in local development/testing, and attach any legacy unowned emails/drafts.
    Disabled in production environments so demo credentials cannot grant access.
    """
    from app.core.config import get_settings

    env = (get_settings().ENVIRONMENT or "").strip().lower()
    if env in {"prod", "production"}:
        return None, None

    user = db.query(User).order_by(User.id.asc()).first()
    if not user:
        user = User(
            email="admin@novaflow.io",
            full_name="Workspace Admin",
            password_hash=hash_password("DemoPass123!"),
            is_active=True,
        )
        db.add(user)
        db.flush()

    app_setting = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == user.id)
        .first()
    )
    if not app_setting:
        db.add(ApplicationSetting(user_id=user.id))

    account = (
        db.query(EmailAccount)
        .filter(EmailAccount.user_id == user.id)
        .order_by(EmailAccount.id.asc())
        .first()
    )
    if not account:
        account = EmailAccount(
            user_id=user.id,
            display_name="NovaFlow Demo Inbox",
            email_address="me@novaflow.io",
            provider="mock",
            auth_method="mock",
            connection_status="connected",
            is_active=True,
        )
        db.add(account)
        db.flush()

        db.add(
            AgentSetting(
                account_id=account.id,
                user_id=user.id,
                agent_enabled=True,
                agent_status="active",
                monitoring_interval_minutes=5,
                welcome_config={
                    "greeting": "Dear Customer,",
                    "welcome_message": (
                        "Thank you for reaching out to us. We are delighted to hear "
                        "from you and appreciate your interest in our services."
                    ),
                    "company_intro": "NovaFlow Cloud provides reliable workflow automation.",
                    "product_info": "Starter, Pro, and Enterprise cloud plans.",
                    "contact_details": "support@novaflow.io",
                    "closing_message": "Our team will be happy to assist you with your requirements.",
                },
            )
        )
        db.add(
            EmailSignature(
                account_id=account.id,
                user_id=user.id,
                full_name="Support Team",
                company_name="NovaFlow Cloud",
                email_address="support@novaflow.io",
                closing_greeting="Best regards,",
            )
        )
        db.add(AgentJob(account_id=account.id, user_id=user.id, status="idle"))

    # Attach any legacy records without user_id / account_id
    db.query(Email).filter(Email.user_id.is_(None)).update(
        {Email.user_id: user.id, Email.account_id: account.id},
        synchronize_session=False,
    )
    db.query(Draft).filter(Draft.user_id.is_(None)).update(
        {Draft.user_id: user.id, Draft.account_id: account.id},
        synchronize_session=False,
    )
    # Backfill any legacy failed AgentRuns into FailedResponse once if empty
    from app.models.models import AgentRun
    if db.query(FailedResponse).count() == 0:
        legacy_failed = db.query(AgentRun).filter(AgentRun.status == "failed").all()
        for run in legacy_failed:
            em = db.query(Email).filter(Email.id == run.email_id).first() if run.email_id else None
            db.add(
                FailedResponse(
                    user_id=run.user_id or user.id,
                    account_id=run.account_id or (em.account_id if em else account.id),
                    email_id=run.email_id,
                    agent_run_id=run.id,
                    sender_or_recipient=em.sender_email if em else "",
                    email_subject=em.subject if em else run.user_request[:120],
                    email_category=em.analysis.category if (em and em.analysis) else "Other",
                    failure_stage="agent_run",
                    failure_type="AI response generation failure",
                    failure_reason=run.error_message or "Agent execution failed",
                    status="failed",
                )
            )
    db.commit()
    db.refresh(user)
    db.refresh(account)
    return user, account
