"""
Database models for the Autonomous AI Email Management System.

All column types are chosen for compatibility with both SQLite (development)
and MySQL (production migration).
"""

import hashlib
from datetime import datetime, timezone
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def compute_draft_hash(recipient_email: str, subject: str, body: str) -> str:
    """
    Compute a deterministic SHA-256 fingerprint of the exact email payload.
    Guarantees that the recipient, subject, and body sent match the exact
    content approved by the human reviewer.
    """
    payload = f"{recipient_email.strip()}||{subject.strip()}||{body.strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class User(Base):
    """Authenticated application user."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False, default="Admin User")
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class EmailAccount(Base):
    """Connected email account (Gmail, Outlook, Yahoo, Custom IMAP/SMTP, or Mock)."""

    __tablename__ = "email_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "email_address", name="uq_user_email_address"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name = Column(String(255), nullable=False)
    email_address = Column(String(255), nullable=False, index=True)
    provider = Column(String(50), nullable=False, default="gmail")  # gmail | outlook | yahoo | custom | mock
    auth_method = Column(String(50), nullable=False, default="app_password")  # app_password | oauth2 | mock
    imap_host = Column(String(255), nullable=True)
    imap_port = Column(Integer, nullable=True, default=993)
    imap_security = Column(String(50), nullable=True, default="SSL/TLS")
    smtp_host = Column(String(255), nullable=True)
    smtp_port = Column(Integer, nullable=True, default=587)
    smtp_security = Column(String(50), nullable=True, default="STARTTLS")
    username = Column(String(255), nullable=True)
    connection_status = Column(String(50), nullable=False, default="pending")  # connected | disconnected | error | pending
    last_error = Column(Text, nullable=True)
    is_active = Column(Boolean, default=False, nullable=False)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    monitoring_start_at = Column(DateTime(timezone=True), default=utcnow, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    credential = relationship("EncryptedEmailCredential", back_populates="account", uselist=False, cascade="all, delete-orphan")
    agent_setting = relationship("AgentSetting", back_populates="account", uselist=False, cascade="all, delete-orphan")
    signature = relationship("EmailSignature", back_populates="account", uselist=False, cascade="all, delete-orphan")
    job = relationship("AgentJob", back_populates="account", uselist=False, cascade="all, delete-orphan")


class EncryptedEmailCredential(Base):
    """Fernet-encrypted credentials stored separately from plain account metadata."""

    __tablename__ = "encrypted_email_credentials"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    encrypted_password = Column(Text, nullable=True)
    encrypted_access_token = Column(Text, nullable=True)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_uri = Column(String(500), nullable=True)
    scopes = Column(JSON, default=list, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    account = relationship("EmailAccount", back_populates="credential")


class AgentSetting(Base):
    """Account-specific AI Agent configuration, tone, welcome email, and safety limits."""

    __tablename__ = "agent_settings"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    agent_enabled = Column(Boolean, default=True, nullable=False)
    agent_status = Column(String(50), default="active", nullable=False)  # active | paused | offline | error
    auto_monitoring = Column(Boolean, default=True, nullable=False)
    auto_classification = Column(Boolean, default=True, nullable=False)
    auto_draft_generation = Column(Boolean, default=True, nullable=False)
    rule_based_auto_reply = Column(Boolean, default=False, nullable=False)
    monitoring_interval_minutes = Column(Integer, default=5, nullable=False)
    category_response_modes = Column(JSON, default=dict, nullable=False)

    reply_tone = Column(String(50), default="Professional", nullable=False)
    custom_tone_instructions = Column(Text, nullable=True)
    smart_tone_selection = Column(Boolean, default=True, nullable=False)
    response_length = Column(String(50), default="Medium", nullable=False)  # Very Short | Short | Medium | Detailed
    language = Column(String(100), default="Auto-detect", nullable=False)

    welcome_enabled = Column(Boolean, default=False, nullable=False)
    welcome_config = Column(JSON, default=dict, nullable=False)

    max_auto_replies_per_hour = Column(Integer, default=5, nullable=False)
    max_auto_replies_per_day = Column(Integer, default=20, nullable=False)
    approved_senders = Column(JSON, default=list, nullable=False)
    blocked_senders = Column(JSON, default=list, nullable=False)
    working_hours_only = Column(Boolean, default=False, nullable=False)
    working_hours_start = Column(String(10), default="09:00", nullable=False)
    working_hours_end = Column(String(10), default="18:00", nullable=False)
    reply_on_weekends = Column(Boolean, default=False, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    account = relationship("EmailAccount", back_populates="agent_setting")


class AutomationRule(Base):
    """User-defined condition/action rules for email triage and controlled auto-reply."""

    __tablename__ = "automation_rules"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    priority_order = Column(Integer, default=1, nullable=False)
    conditions = Column(JSON, default=dict, nullable=False)
    action = Column(String(100), default="generate_draft", nullable=False)
    template_body = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Email(Base):
    """Incoming email stored locally for fast indexing and agent processing."""

    __tablename__ = "emails"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    external_id = Column(String(255), unique=True, index=True, nullable=False)
    thread_id = Column(String(255), index=True, nullable=False)
    message_id_header = Column(String(500), nullable=True)
    in_reply_to = Column(String(500), nullable=True)
    references_header = Column(Text, nullable=True)
    sender_name = Column(String(255), nullable=False, default="")
    sender_email = Column(String(255), index=True, nullable=False)
    recipient_email = Column(String(255), nullable=False, default="me@novaflow.io")
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    snippet = Column(String(500), nullable=False, default="")
    is_read = Column(Boolean, default=False, nullable=False)
    received_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    source = Column(String(50), default="mock", nullable=False)
    ai_status = Column(String(50), default="pending", nullable=False)  # pending | analyzed | drafted | skipped | error
    reply_status = Column(String(50), default="unreplied", nullable=False)  # unreplied | draft_pending | approved | auto_replied | sent | ignored
    is_newsletter = Column(Boolean, default=False, nullable=False)
    is_automated = Column(Boolean, default=False, nullable=False)
    injection_suspected = Column(Boolean, default=False, nullable=False)
    thread_history = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    analysis = relationship(
        "EmailAnalysis",
        back_populates="email",
        uselist=False,
        cascade="all, delete-orphan",
    )
    drafts = relationship(
        "Draft",
        back_populates="email",
        cascade="all, delete-orphan",
        order_by="Draft.created_at.desc()",
    )


class EmailAnalysis(Base):
    """Structured AI analysis of an email."""

    __tablename__ = "email_analyses"

    id = Column(Integer, primary_key=True, index=True)
    email_id = Column(
        Integer, ForeignKey("emails.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary = Column(Text, nullable=False)
    category = Column(String(100), nullable=False, index=True)
    sentiment = Column(String(50), nullable=False)
    priority = Column(String(50), nullable=False, index=True)
    sender_intent = Column(String(500), nullable=False)
    response_required = Column(Boolean, default=True, nullable=False)
    recommended_tone = Column(String(50), default="Professional", nullable=True)
    confidence_score = Column(Float, default=0.85, nullable=True)
    recommended_action = Column(String(100), default="generate_draft", nullable=True)
    detected_language = Column(String(50), default="English", nullable=True)
    analyzed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    email = relationship("Email", back_populates="analysis")


class Draft(Base):
    """AI-generated or human-edited email reply awaiting human-in-the-loop approval."""

    __tablename__ = "drafts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    email_id = Column(
        Integer, ForeignKey("emails.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    tone = Column(String(50), default="Professional", nullable=False)
    status = Column(
        String(50), default="pending_approval", nullable=False, index=True
    )  # pending_approval | approved | rejected | sent
    approval_reason = Column(String(255), nullable=True)
    auto_send_eligible = Column(Boolean, default=False, nullable=False)
    approval_hash = Column(String(64), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, default=1, nullable=False)
    agent_run_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    email = relationship("Email", back_populates="drafts")


class EmailApproval(Base):
    """Audit trail of human approval and rejection decisions."""

    __tablename__ = "email_approvals"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("drafts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    decision = Column(String(50), nullable=False)  # approved | rejected
    approval_hash = Column(String(64), nullable=True)
    reason = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SentEmail(Base):
    """Record of all sent emails (both human-approved and rule-authorized)."""

    __tablename__ = "sent_emails"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    email_id = Column(Integer, ForeignKey("emails.id", ondelete="SET NULL"), nullable=True, index=True)
    draft_id = Column(Integer, ForeignKey("drafts.id", ondelete="SET NULL"), nullable=True, index=True)
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    provider = Column(String(50), nullable=False, default="mock")
    external_message_id = Column(String(255), nullable=True)
    in_reply_to = Column(String(500), nullable=True)
    sent_mode = Column(String(50), nullable=False, default="human_approved")  # human_approved | auto_rule
    sent_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AgentActivityLog(Base):
    """Observable execution events for the real-time Agent Activity Monitor."""

    __tablename__ = "agent_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    email_id = Column(Integer, ForeignKey("emails.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type = Column(String(100), nullable=False, index=True)
    status = Column(String(50), nullable=False, default="info")  # success | warning | error | info
    message = Column(Text, nullable=False)
    duration_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmailSignature(Base):
    """Account-specific customizable email signature."""

    __tablename__ = "email_signatures"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(255), nullable=False, default="")
    designation = Column(String(255), nullable=False, default="")
    company_name = Column(String(255), nullable=False, default="NovaFlow Cloud")
    phone = Column(String(100), nullable=False, default="")
    website = Column(String(255), nullable=False, default="")
    email_address = Column(String(255), nullable=False, default="")
    closing_greeting = Column(String(255), nullable=False, default="Best regards,")
    custom_text = Column(Text, nullable=False, default="")
    is_enabled = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    account = relationship("EmailAccount", back_populates="signature")


class KnowledgeBaseEntry(Base):
    """Account-specific or global knowledge base entries."""

    __tablename__ = "knowledge_base"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    entry_type = Column(String(50), nullable=False, default="faq")  # policy | faq | template | company
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, default="General Enquiry")
    keywords = Column(JSON, default=list, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AgentJob(Base):
    """Persistent scheduler job state and execution lock per email account."""

    __tablename__ = "agent_jobs"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(50), nullable=False, default="idle")  # idle | running | paused | error
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    lock_acquired_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    account = relationship("EmailAccount", back_populates="job")


class ApplicationSetting(Base):
    """Global user-level safety switches and UI preferences."""

    __tablename__ = "application_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    emergency_stop = Column(Boolean, default=False, nullable=False)
    all_agents_paused = Column(Boolean, default=False, nullable=False)
    theme = Column(String(20), default="light", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AgentRun(Base):
    """Tracks interactive agent console runs and tool calls."""

    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    email_id = Column(
        Integer, ForeignKey("emails.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_request = Column(Text, nullable=False)
    status = Column(String(50), default="running", nullable=False)
    final_response = Column(Text, nullable=True)
    tool_calls = Column(JSON, default=list, nullable=False)
    iterations_used = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class FailedResponse(Base):
    """Tracks failed email processing, generation, and SMTP sending operations."""

    __tablename__ = "failed_responses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    email_id = Column(Integer, ForeignKey("emails.id", ondelete="SET NULL"), nullable=True, index=True)
    draft_id = Column(Integer, ForeignKey("drafts.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    sender_or_recipient = Column(String(255), nullable=False, default="")
    email_subject = Column(String(500), nullable=False, default="(No Subject)")
    email_category = Column(String(100), nullable=False, default="Other")
    failure_stage = Column(String(50), nullable=False, default="generation")  # analysis | generation | smtp_send | connection | agent_run
    failure_type = Column(String(100), nullable=False, default="AI response generation failure")
    failure_reason = Column(Text, nullable=False)
    error_code = Column(String(50), nullable=True)
    retry_attempts = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="failed", nullable=False, index=True)  # failed | retrying | resolved | needs_reconciliation
    delivery_uncertain = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class OAuthToken(Base):
    """Legacy/standalone Google OAuth 2.0 credentials table (preserved for compatibility)."""

    __tablename__ = "oauth_tokens"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(50), unique=True, nullable=False, default="google")
    account_email = Column(String(255), nullable=True)
    encrypted_access_token = Column(Text, nullable=False)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_uri = Column(String(500), default="https://oauth2.googleapis.com/token")
    scopes = Column(JSON, default=list, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
