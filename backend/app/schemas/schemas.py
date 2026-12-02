"""
Pydantic v2 request and response schemas for the AI Email Response Agent API.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Email & Analysis Schemas
# ---------------------------------------------------------------------------

class ThreadMessage(BaseModel):
    sender: str
    timestamp: str
    body: str


class EmailAnalysisOut(BaseModel):
    id: int
    email_id: int
    summary: str
    category: str
    sentiment: str
    priority: str
    sender_intent: str
    response_required: bool
    recommended_tone: Optional[str] = "Professional"
    confidence_score: Optional[float] = 0.85
    recommended_action: Optional[str] = "generate_draft"
    detected_language: Optional[str] = "English"
    analyzed_at: datetime

    model_config = {"from_attributes": True}


class DraftOut(BaseModel):
    id: int
    email_id: int
    account_id: Optional[int] = None
    recipient_email: str
    subject: str
    body: str
    tone: str
    status: str
    approval_reason: Optional[str] = None
    auto_send_eligible: bool = False
    approval_hash: Optional[str] = None
    approved_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    version: int
    agent_run_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EmailOut(BaseModel):
    id: int
    account_id: Optional[int] = None
    external_id: str
    thread_id: str
    sender_name: str
    sender_email: str
    recipient_email: str
    subject: str
    body: str
    snippet: str
    is_read: bool
    received_at: datetime
    source: str
    ai_status: str = "pending"
    reply_status: str = "unreplied"
    is_newsletter: bool = False
    is_automated: bool = False
    injection_suspected: bool = False
    thread_history: List[ThreadMessage] = Field(default_factory=list)
    analysis: Optional[EmailAnalysisOut] = None
    drafts: List[DraftOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class EmailReadUpdate(BaseModel):
    is_read: bool


# ---------------------------------------------------------------------------
# Draft & Protected Send Schemas
# ---------------------------------------------------------------------------

class DraftUpdateRequest(BaseModel):
    recipient_email: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    tone: Optional[str] = None


class DraftRegenerateRequest(BaseModel):
    tone: str = "Professional"
    instructions: Optional[str] = None


class ProtectedSendRequest(BaseModel):
    """
    Requires the exact recipient, subject, and body to be echoed and verified
    against the approved draft's stored approval_hash before sending.
    """
    recipient_email: str
    subject: str
    body: str


class ProtectedSendResponse(BaseModel):
    status: str
    message: str
    draft: DraftOut
    provider: str
    external_message_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Agent Execution Schemas
# ---------------------------------------------------------------------------

class AgentRunRequest(BaseModel):
    prompt: str = Field(
        ...,
        description="Natural language instruction for the Email Response Agent.",
        min_length=2,
    )
    email_id: Optional[int] = Field(
        default=None,
        description="Optional email ID to focus the agent on.",
    )
    tone: str = Field(
        default="Professional",
        description="Preferred reply tone: Professional, Friendly, Formal, Concise, or Detailed.",
    )


class ToolCallTrace(BaseModel):
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    result_summary: str
    duration_ms: float
    status: str = "success"


class AgentRunOut(BaseModel):
    id: int
    email_id: Optional[int] = None
    user_request: str
    status: str
    final_response: Optional[str] = None
    tool_calls: List[ToolCallTrace] = Field(default_factory=list)
    iterations_used: int
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Dashboard Schemas
# ---------------------------------------------------------------------------

class CategoryCount(BaseModel):
    category: str
    count: int


class ActivityPoint(BaseModel):
    date: str
    received: int
    drafted: int
    sent: int


class DashboardSummaryOut(BaseModel):
    connected_accounts: int = 0
    total_emails: int
    unread_emails: int
    emails_analyzed: int = 0
    high_priority_emails: int
    ai_generated_responses: int
    auto_replied_emails: int = 0
    pending_approvals: int
    failed_responses: int = 0
    active_agents: int = 0
    sent_emails: int
    category_distribution: List[CategoryCount]
    priority_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    email_activity: List[ActivityPoint]
    auto_vs_manual: List[Dict[str, Any]] = Field(default_factory=list)
    agent_success_rate: List[Dict[str, Any]] = Field(default_factory=list)
    agent_status_summary: Dict[str, Any] = Field(default_factory=dict)
    recent_agent_activities: List[AgentRunOut]


# ---------------------------------------------------------------------------
# OAuth & Settings Schemas
# ---------------------------------------------------------------------------

class OAuthStatusOut(BaseModel):
    connected: bool
    provider: str
    email_provider_mode: str
    account_email: Optional[str] = None
    oauth_configured: bool
    llm_provider: str
    gemini_configured: bool
    gemini_model: str
    ollama_model: str
