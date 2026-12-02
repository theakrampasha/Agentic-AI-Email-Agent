"""
Custom LangChain tools for the Autonomous AI Email Management System.

Implements all 13 agent tools plus backwards-compatible aliases (`fetch_emails`, `save_draft`):
1. fetch_new_emails (and fetch_emails)
2. get_email_details
3. analyze_email (with DB caching)
4. classify_email
5. detect_email_intent
6. search_knowledge_base (DB + JSON)
7. select_reply_tone
8. generate_email_response
9. evaluate_automation_rules
10. save_email_draft (and save_draft)
11. request_human_approval
12. check_reply_history
13. log_agent_activity
"""

import json
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Literal, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.prompts import (
    ANALYSIS_PROMPT_TEMPLATE,
    RESPONSE_GENERATION_PROMPT_TEMPLATE,
    VALID_EMAIL_CATEGORIES,
    VALID_LENGTHS,
    VALID_TONES,
    normalize_category,
)
from app.core.security import sanitize_untrusted_email_text
from app.models.models import (
    AgentActivityLog,
    AgentSetting,
    Draft,
    Email,
    EmailAnalysis,
    KnowledgeBaseEntry,
    SentEmail,
)
from app.services.email_service import get_email_service
from app.services.kb_service import KnowledgeBaseService
from app.services.safety_engine import evaluate_automation_and_safety


class StructuredEmailAnalysis(BaseModel):
    """Pydantic schema for structured LLM output in `analyze_email`."""

    summary: str = Field(..., description="1-2 sentence summary of the email")
    category: str = Field(..., description="Canonical category from VALID_EMAIL_CATEGORIES")
    sentiment: Literal["Positive", "Neutral", "Negative", "Urgent/Frustrated"]
    priority: Literal["High", "Medium", "Low"]
    sender_intent: str
    response_required: bool
    recommended_tone: str = "Professional"
    confidence_score: float = 0.85
    recommended_action: str = "generate_draft"
    detected_language: str = "English"


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts).strip()
    return str(content).strip()


def _format_thread_history(thread_history: list) -> str:
    if not thread_history:
        return "(No prior messages in thread)"
    return "\n".join(
        f"- [{m.get('timestamp', '')}] {m.get('sender', 'unknown')}: {m.get('body', '')}"
        for m in thread_history
    )


def _heuristic_analyze(email: Email) -> StructuredEmailAnalysis:
    """Deterministic offline analyzer used when `LLM_PROVIDER=mock`."""
    text = f"{email.subject} {email.body}".lower()
    if any(w in text for w in ["502", "error", "outage", "api key", "bug", "webhook"]):
        cat, prio, sent, resp, tone = "Customer Support", "High", "Urgent/Frustrated", True, "Apologetic"
    elif any(w in text for w in ["duplicate charge", "frustrating", "complaint", "unacceptable"]):
        cat, prio, sent, resp, tone = "Complaint", "High", "Negative", True, "Empathetic"
    elif any(w in text for w in ["pricing", "enterprise", "soc 2", "quote", "trial"]):
        cat, prio, sent, resp, tone = "Sales Enquiry", "High", "Positive", True, "Business"
    elif any(w in text for w in ["interview", "candidate", "recruiter", "role"]):
        cat, prio, sent, resp, tone = "Recruitment", "Medium", "Neutral", True, "Professional"
    elif any(w in text for w in ["meeting", "call", "sync", "tuesday", "demo"]):
        cat, prio, sent, resp, tone = "Meeting Request", "Medium", "Positive", True, "Friendly"
    elif any(w in text for w in ["early bird", "50% off", "newsletter", "register before"]):
        cat, prio, sent, resp, tone = "Promotional Email", "Low", "Neutral", False, "Concise"
    elif any(w in text for w in ["seat", "billing", "invoice", "refund", "plan"]):
        cat, prio, sent, resp, tone = "General Enquiry", "Medium", "Neutral", True, "Professional"
    elif any(w in text for w in ["welcome", "interested in your services", "new customer"]):
        cat, prio, sent, resp, tone = "New Customer", "Medium", "Positive", True, "Welcoming"
    else:
        cat, prio, sent, resp, tone = "General Enquiry", "Low", "Neutral", True, "Professional"

    return StructuredEmailAnalysis(
        summary=f"Email from {email.sender_name or email.sender_email} regarding '{email.subject}'.",
        category=cat,
        sentiment=sent,
        priority=prio,
        sender_intent=f"Seeking assistance or information about: {email.subject}",
        response_required=resp,
        recommended_tone=tone,
        confidence_score=0.88,
        recommended_action="generate_draft" if resp else "ignore",
        detected_language="English",
    )


def _record_trace(
    tracker: List[Dict[str, Any]],
    tool_name: str,
    args: Dict[str, Any],
    fn: Callable[[], str],
) -> str:
    start = time.perf_counter()
    try:
        output = fn()
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        tracker.append(
            {
                "tool_name": tool_name,
                "args": args,
                "result_summary": output[:220] + ("..." if len(output) > 220 else ""),
                "duration_ms": duration_ms,
                "status": "success",
            }
        )
        return output
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        err_msg = json.dumps({"error": str(exc)})
        tracker.append(
            {
                "tool_name": tool_name,
                "args": args,
                "result_summary": f"Error: {exc}",
                "duration_ms": duration_ms,
                "status": "error",
            }
        )
        return err_msg


def build_agent_tools(
    db: Session,
    llm: Optional[Any] = None,
    tracker: Optional[List[Dict[str, Any]]] = None,
    agent_run_id: Optional[int] = None,
    account_id: Optional[int] = None,
) -> list:
    """Build all 13 LangChain tools (+ backwards-compatible aliases)."""
    tool_tracker = tracker if tracker is not None else []
    kb_service = KnowledgeBaseService()

    def _fetch_impl(
        unread_only: Optional[bool] = None,
        sender: Optional[str] = None,
        date_from: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 10,
    ) -> str:
        if db.query(Email).count() == 0:
            get_email_service(db).sync_emails(db, max_results=20)

        query = db.query(Email)
        if account_id is not None:
            query = query.filter(Email.account_id == account_id)
        if unread_only is True:
            query = query.filter(Email.is_read.is_(False))
        elif unread_only is False:
            query = query.filter(Email.is_read.is_(True))
        if sender:
            pat = f"%{sender}%"
            query = query.filter((Email.sender_email.ilike(pat)) | (Email.sender_name.ilike(pat)))
        if subject:
            query = query.filter(Email.subject.ilike(f"%{subject}%"))
        if date_from:
            try:
                dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                query = query.filter(Email.received_at >= dt)
            except ValueError:
                pass

        emails = query.order_by(Email.received_at.desc()).limit(max(1, min(limit, 25))).all()
        result = [
            {
                "id": e.id,
                "account_id": e.account_id,
                "sender_name": e.sender_name,
                "sender_email": e.sender_email,
                "subject": e.subject,
                "is_read": e.is_read,
                "received_at": e.received_at.isoformat(),
                "snippet": e.snippet,
                "has_analysis": e.analysis is not None,
            }
            for e in emails
        ]
        return json.dumps({"count": len(result), "emails": result}, indent=2)

    @tool
    def fetch_new_emails(
        unread_only: Optional[bool] = None,
        sender: Optional[str] = None,
        date_from: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 10,
    ) -> str:
        """Retrieve incoming emails with optional filters (unread_only, sender, date_from, subject)."""
        return _record_trace(
            tool_tracker,
            "fetch_new_emails",
            {"unread_only": unread_only, "sender": sender, "subject": subject, "limit": limit},
            lambda: _fetch_impl(unread_only, sender, date_from, subject, limit),
        )

    @tool
    def fetch_emails(
        unread_only: Optional[bool] = None,
        sender: Optional[str] = None,
        date_from: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 10,
    ) -> str:
        """Alias for fetch_new_emails."""
        return _record_trace(
            tool_tracker,
            "fetch_emails",
            {"unread_only": unread_only, "sender": sender, "subject": subject, "limit": limit},
            lambda: _fetch_impl(unread_only, sender, date_from, subject, limit),
        )

    @tool
    def get_email_details(email_id: int) -> str:
        """Return sanitized full email details and conversation history for `email_id`."""
        def _run() -> str:
            em = db.query(Email).filter(Email.id == email_id).first()
            if not em:
                return json.dumps({"error": f"Email {email_id} not found."})
            clean_body, suspected = sanitize_untrusted_email_text(em.body)
            return json.dumps(
                {
                    "id": em.id,
                    "sender_name": em.sender_name,
                    "sender_email": em.sender_email,
                    "subject": em.subject,
                    "received_at": em.received_at.isoformat(),
                    "body": clean_body,
                    "injection_suspected": suspected,
                    "thread_history": em.thread_history,
                },
                indent=2,
            )

        return _record_trace(tool_tracker, "get_email_details", {"email_id": email_id}, _run)

    @tool
    def analyze_email(email_id: int, force_refresh: bool = False) -> str:
        """
        Analyze an email by `email_id` and return structured metadata.
        Uses cached analysis if already analyzed unless `force_refresh=True`.
        """
        def _run() -> str:
            email_obj = db.query(Email).filter(Email.id == email_id).first()
            if not email_obj:
                return json.dumps({"error": f"Email with id {email_id} not found."})

            existing = db.query(EmailAnalysis).filter(EmailAnalysis.email_id == email_id).first()
            if existing and not force_refresh:
                return json.dumps(
                    {
                        "email_id": email_id,
                        "summary": existing.summary,
                        "category": existing.category,
                        "sentiment": existing.sentiment,
                        "priority": existing.priority,
                        "sender_intent": existing.sender_intent,
                        "response_required": existing.response_required,
                        "recommended_tone": existing.recommended_tone,
                        "confidence_score": existing.confidence_score,
                        "recommended_action": existing.recommended_action,
                        "detected_language": existing.detected_language,
                        "cached": True,
                    },
                    indent=2,
                )

            clean_body, suspected = sanitize_untrusted_email_text(email_obj.body)
            if suspected and not email_obj.injection_suspected:
                email_obj.injection_suspected = True

            if llm is not None:
                structured_llm = llm.with_structured_output(StructuredEmailAnalysis)
                prompt = ANALYSIS_PROMPT_TEMPLATE.format(
                    subject=email_obj.subject,
                    sender_name=email_obj.sender_name,
                    sender_email=email_obj.sender_email,
                    received_at=email_obj.received_at.isoformat(),
                    thread_history=_format_thread_history(email_obj.thread_history),
                    body=clean_body,
                    categories=", ".join(VALID_EMAIL_CATEGORIES),
                    tones=", ".join(VALID_TONES),
                )
                analysis_data = structured_llm.invoke(prompt)
            else:
                analysis_data = _heuristic_analyze(email_obj)

            normalized_cat = normalize_category(analysis_data.category)
            if existing:
                existing.summary = analysis_data.summary
                existing.category = normalized_cat
                existing.sentiment = analysis_data.sentiment
                existing.priority = analysis_data.priority
                existing.sender_intent = analysis_data.sender_intent
                existing.response_required = analysis_data.response_required
                existing.recommended_tone = analysis_data.recommended_tone
                existing.confidence_score = analysis_data.confidence_score
                existing.recommended_action = analysis_data.recommended_action
                existing.detected_language = analysis_data.detected_language
                existing.analyzed_at = datetime.now(timezone.utc)
            else:
                existing = EmailAnalysis(
                    email_id=email_id,
                    summary=analysis_data.summary,
                    category=normalized_cat,
                    sentiment=analysis_data.sentiment,
                    priority=analysis_data.priority,
                    sender_intent=analysis_data.sender_intent,
                    response_required=analysis_data.response_required,
                    recommended_tone=analysis_data.recommended_tone,
                    confidence_score=analysis_data.confidence_score,
                    recommended_action=analysis_data.recommended_action,
                    detected_language=analysis_data.detected_language,
                )
                db.add(existing)

            email_obj.ai_status = "analyzed"
            db.commit()
            db.refresh(existing)
            return json.dumps(
                {
                    "email_id": email_id,
                    "summary": existing.summary,
                    "category": existing.category,
                    "sentiment": existing.sentiment,
                    "priority": existing.priority,
                    "sender_intent": existing.sender_intent,
                    "response_required": existing.response_required,
                    "recommended_tone": existing.recommended_tone,
                    "confidence_score": existing.confidence_score,
                    "recommended_action": existing.recommended_action,
                    "detected_language": existing.detected_language,
                    "cached": False,
                },
                indent=2,
            )

        return _record_trace(
            tool_tracker, "analyze_email", {"email_id": email_id, "force_refresh": force_refresh}, _run
        )

    @tool
    def classify_email(email_id: int) -> str:
        """Classify an email into one of the 21 categories (uses cached analysis if present)."""
        return analyze_email.invoke({"email_id": email_id})

    @tool
    def detect_email_intent(email_id: int) -> str:
        """Detect sender intent and whether a response is required for `email_id`."""
        return analyze_email.invoke({"email_id": email_id})

    @tool
    def search_knowledge_base(query: str, category: Optional[str] = None) -> str:
        """Search both account-specific DB knowledge base entries and the local JSON knowledge base."""
        def _run() -> str:
            json_res = kb_service.search(query=query, category=category, limit=5)
            db_entries = db.query(KnowledgeBaseEntry)
            if account_id is not None:
                db_entries = db_entries.filter(
                    (KnowledgeBaseEntry.account_id == account_id) | (KnowledgeBaseEntry.account_id.is_(None))
                )
            q_low = query.lower()
            extra = []
            for entry in db_entries.all():
                if any(w in f"{entry.title} {entry.content}".lower() for w in q_low.split() if len(w) > 2):
                    extra.append(
                        {
                            "type": entry.entry_type,
                            "id": f"KB-{entry.id}",
                            "title": entry.title,
                            "category": entry.category,
                            "content": entry.content,
                            "relevance_score": 5.0,
                        }
                    )
            json_res["matches"] = (extra + json_res.get("matches", []))[:5]
            json_res["total_matches"] = len(json_res["matches"])
            return json.dumps(json_res, indent=2)

        return _record_trace(
            tool_tracker, "search_knowledge_base", {"query": query, "category": category}, _run
        )

    @tool
    def select_reply_tone(email_id: int, preferred_tone: str = "Professional") -> str:
        """Select the best reply tone based on email category and account Smart Tone settings."""
        def _run() -> str:
            em = db.query(Email).filter(Email.id == email_id).first()
            tone = preferred_tone if preferred_tone in VALID_TONES else "Professional"
            if em and em.analysis and em.analysis.recommended_tone in VALID_TONES:
                setting = (
                    db.query(AgentSetting)
                    .filter(AgentSetting.account_id == em.account_id)
                    .first()
                )
                if not setting or setting.smart_tone_selection:
                    tone = em.analysis.recommended_tone
            return json.dumps({"email_id": email_id, "selected_tone": tone})

        return _record_trace(tool_tracker, "select_reply_tone", {"email_id": email_id}, _run)

    @tool
    def generate_email_response(
        email_id: int,
        tone: str = "Professional",
        kb_context: str = "",
        extra_instructions: str = "",
        length: str = "Medium",
        language: str = "Auto-detect",
    ) -> str:
        """Generate a grounded email reply for `email_id` respecting tone, length, and language."""
        normalized_tone = tone if tone in VALID_TONES else "Professional"
        normalized_len = length if length in VALID_LENGTHS else "Medium"

        def _run() -> str:
            email_obj = db.query(Email).filter(Email.id == email_id).first()
            if not email_obj:
                return json.dumps({"error": f"Email with id {email_id} not found."})

            clean_body, _ = sanitize_untrusted_email_text(email_obj.body)
            analysis_summary = "Not yet analyzed."
            if email_obj.analysis:
                analysis_summary = (
                    f"Category: {email_obj.analysis.category} | "
                    f"Priority: {email_obj.analysis.priority} | "
                    f"Intent: {email_obj.analysis.sender_intent}"
                )

            if llm is not None:
                prompt = RESPONSE_GENERATION_PROMPT_TEMPLATE.format(
                    sender_name=email_obj.sender_name or email_obj.sender_email,
                    sender_email=email_obj.sender_email,
                    subject=email_obj.subject,
                    body=clean_body,
                    thread_history=_format_thread_history(email_obj.thread_history),
                    analysis_summary=analysis_summary,
                    kb_context=kb_context or "(No additional knowledge base context provided)",
                    tone=normalized_tone,
                    length=normalized_len,
                    language=language,
                    extra_instructions=extra_instructions or "None",
                )
                ai_msg = llm.invoke(prompt)
                reply_body = _extract_text(ai_msg.content)
            else:
                sender_first = (email_obj.sender_name or "there").split()[0]
                if normalized_tone == "Welcoming":
                    reply_body = (
                        f"Dear {sender_first},\n\n"
                        "Thank you for reaching out to us. We are delighted to hear from you "
                        "and appreciate your interest in our services.\n\n"
                        "Our team will be happy to assist you with your requirements. "
                        "Please let us know how we can help.\n\n"
                        "Best regards,\nSupport Team"
                    )
                elif normalized_tone == "Formal":
                    reply_body = (
                        f"Dear {email_obj.sender_name or email_obj.sender_email},\n\n"
                        f"Thank you for your correspondence regarding \"{email_obj.subject}\". "
                        "We have carefully reviewed your inquiry and will follow up with the relevant details.\n\n"
                        "Sincerely,\nNovaFlow Cloud Support"
                    )
                elif normalized_tone == "Casual":
                    reply_body = (
                        f"Hey {sender_first}!\n\n"
                        f"Thanks for reaching out about \"{email_obj.subject}\"! "
                        "We're on it and will get back to you shortly.\n\n"
                        "Cheers,\nNovaFlow Cloud Support"
                    )
                else:
                    reply_body = (
                        f"Hi {sender_first},\n\n"
                        f"Thank you for reaching out regarding \"{email_obj.subject}\".\n"
                        "We have reviewed your message and relevant policy details. "
                        "Our team is looking into this and will follow up with you promptly.\n\n"
                        "Best regards,\nNovaFlow Cloud Support"
                    )

            reply_subject = (
                email_obj.subject
                if email_obj.subject.lower().startswith("re:")
                else f"Re: {email_obj.subject}"
            )
            return json.dumps(
                {
                    "email_id": email_id,
                    "recipient_email": email_obj.sender_email,
                    "subject": reply_subject,
                    "tone": normalized_tone,
                    "body": reply_body,
                },
                indent=2,
            )

        return _record_trace(
            tool_tracker,
            "generate_email_response",
            {"email_id": email_id, "tone": normalized_tone, "length": normalized_len},
            _run,
        )

    @tool
    def evaluate_automation_rules(email_id: int) -> str:
        """Evaluate automation rules and safety guardrails for `email_id`."""
        def _run() -> str:
            em = db.query(Email).filter(Email.id == email_id).first()
            if not em:
                return json.dumps({"error": f"Email {email_id} not found."})
            setting = db.query(AgentSetting).filter(AgentSetting.account_id == em.account_id).first()
            if not setting:
                return json.dumps({"action": "request_human_approval", "auto_send_authorized": False, "reason": "No account settings found"})
            res = evaluate_automation_and_safety(db, em, em.analysis, setting)
            return json.dumps(res, indent=2)

        return _record_trace(tool_tracker, "evaluate_automation_rules", {"email_id": email_id}, _run)

    def _save_draft_impl(
        email_id: int,
        recipient_email: str,
        subject: str,
        body: str,
        tone: str = "Professional",
        approval_reason: str = "Human-in-the-loop review required",
    ) -> str:
        email_obj = db.query(Email).filter(Email.id == email_id).first()
        if not email_obj:
            return json.dumps({"error": f"Email with id {email_id} not found."})

        existing_count = db.query(Draft).filter(Draft.email_id == email_id).count()
        draft = Draft(
            user_id=email_obj.user_id,
            account_id=email_obj.account_id,
            email_id=email_id,
            recipient_email=recipient_email.strip(),
            subject=subject.strip(),
            body=body.strip(),
            tone=tone if tone in VALID_TONES else "Professional",
            status="pending_approval",
            approval_reason=approval_reason,
            approval_hash=None,
            approved_at=None,
            version=existing_count + 1,
            agent_run_id=agent_run_id,
        )
        db.add(draft)
        email_obj.reply_status = "draft_pending"
        email_obj.ai_status = "drafted"
        db.commit()
        db.refresh(draft)
        return json.dumps(
            {
                "draft_id": draft.id,
                "email_id": draft.email_id,
                "status": draft.status,
                "version": draft.version,
                "message": "Draft saved for human-in-the-loop review.",
            },
            indent=2,
        )

    @tool
    def save_email_draft(
        email_id: int,
        recipient_email: str,
        subject: str,
        body: str,
        tone: str = "Professional",
    ) -> str:
        """Save a generated email reply to the database with status `pending_approval`."""
        return _record_trace(
            tool_tracker,
            "save_email_draft",
            {"email_id": email_id, "recipient_email": recipient_email, "subject": subject, "tone": tone},
            lambda: _save_draft_impl(email_id, recipient_email, subject, body, tone),
        )

    @tool
    def save_draft(
        email_id: int,
        recipient_email: str,
        subject: str,
        body: str,
        tone: str = "Professional",
    ) -> str:
        """Alias for save_email_draft."""
        return _record_trace(
            tool_tracker,
            "save_draft",
            {"email_id": email_id, "recipient_email": recipient_email, "subject": subject, "tone": tone},
            lambda: _save_draft_impl(email_id, recipient_email, subject, body, tone),
        )

    @tool
    def request_human_approval(draft_id: int, reason: str = "Manual review required") -> str:
        """Flag an existing draft for human approval with an explicit reason."""
        def _run() -> str:
            draft = db.query(Draft).filter(Draft.id == draft_id).first()
            if not draft:
                return json.dumps({"error": f"Draft {draft_id} not found."})
            draft.status = "pending_approval"
            draft.approval_reason = reason
            draft.approval_hash = None
            db.commit()
            return json.dumps({"draft_id": draft_id, "status": "pending_approval", "reason": reason})

        return _record_trace(
            tool_tracker, "request_human_approval", {"draft_id": draft_id, "reason": reason}, _run
        )

    @tool
    def check_reply_history(email_id: int) -> str:
        """Check if a reply has already been sent for `email_id` to prevent duplicates."""
        def _run() -> str:
            sent = db.query(SentEmail).filter(SentEmail.email_id == email_id).all()
            return json.dumps(
                {
                    "email_id": email_id,
                    "already_replied": len(sent) > 0,
                    "sent_count": len(sent),
                }
            )

        return _record_trace(tool_tracker, "check_reply_history", {"email_id": email_id}, _run)

    @tool
    def log_agent_activity(event_type: str, message: str, email_id: Optional[int] = None) -> str:
        """Record an observable event in the Agent Activity Monitor."""
        def _run() -> str:
            db.add(
                AgentActivityLog(
                    account_id=account_id,
                    email_id=email_id,
                    event_type=event_type,
                    status="info",
                    message=message,
                )
            )
            db.commit()
            return json.dumps({"logged": True, "event_type": event_type})

        return _record_trace(
            tool_tracker, "log_agent_activity", {"event_type": event_type}, _run
        )

    return [
        fetch_new_emails,
        fetch_emails,
        get_email_details,
        analyze_email,
        classify_email,
        detect_email_intent,
        search_knowledge_base,
        select_reply_tone,
        generate_email_response,
        evaluate_automation_rules,
        save_email_draft,
        save_draft,
        request_human_approval,
        check_reply_history,
        log_agent_activity,
    ]
