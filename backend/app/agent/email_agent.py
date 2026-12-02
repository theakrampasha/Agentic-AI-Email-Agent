"""
Email Response Agent supporting Gemini, Ollama, and Mock LLM providers.

Features:
- Loads LLM_PROVIDER, GEMINI_MODEL, OLLAMA_MODEL, AGENT_MAX_ITERATIONS, and
  AGENT_MAX_RETRIES from `.env` with zero hardcoded Gemini model names.
- Never retries 429 RESOURCE_EXHAUSTED quota errors.
- Supports offline Mock LLM mode using the exact same 5 LangChain tools.
"""

import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from sqlalchemy.orm import Session

from app.agent.llm_factory import (
    build_llm_from_settings,
    format_llm_error,
    is_quota_exhausted_error,
)
from app.agent.prompts import AGENT_SYSTEM_PROMPT
from app.agent.tools import _extract_text, build_agent_tools
from app.core.config import get_settings
from app.models.models import AgentRun, Email, FailedResponse


class EmailResponseAgent:
    """
    Autonomous AI Email Response Agent.

    Selects and executes tools (`fetch_emails`, `analyze_email`,
    `search_knowledge_base`, `generate_email_response`, `save_draft`)
    based on the user's natural language request.
    """

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def _build_user_prompt(
        self,
        user_request: str,
        email_id: Optional[int],
        tone: str,
    ) -> str:
        parts = [f"User Request: {user_request}"]
        parts.append(f"Preferred Reply Tone: {tone}")

        if email_id is not None:
            email_obj = self.db.query(Email).filter(Email.id == email_id).first()
            if email_obj:
                parts.append(
                    f"\nFocused Email Context (email_id={email_obj.id}):\n"
                    f"- From: {email_obj.sender_name} <{email_obj.sender_email}>\n"
                    f"- Subject: {email_obj.subject}\n"
                    f"- Received: {email_obj.received_at.isoformat()}\n"
                    f"- Body:\n{email_obj.body}"
                )
        return "\n".join(parts)

    def _run_mock_agent(
        self,
        tools: list,
        email_id: Optional[int],
        tone: str,
    ) -> tuple[str, int]:
        """
        Execute the 5 LangChain tools deterministically when `LLM_PROVIDER=mock`,
        consuming zero external API quota.
        """
        tool_map = {t.name: t for t in tools}
        target_ids: List[int] = []

        if email_id is not None:
            target_ids = [email_id]
        else:
            fetched = json.loads(
                tool_map["fetch_emails"].invoke({"unread_only": True, "limit": 3})
            )
            target_ids = [e["id"] for e in fetched.get("emails", [])]

        summaries = []
        for eid in target_ids[: self.settings.AGENT_MAX_ITERATIONS]:
            analysis = json.loads(tool_map["analyze_email"].invoke({"email_id": eid}))
            if "error" in analysis:
                summaries.append(analysis["error"])
                continue

            email_obj = self.db.query(Email).filter(Email.id == eid).first()
            kb_query = f"{email_obj.subject if email_obj else ''} {analysis.get('sender_intent', '')}"
            kb_res = json.loads(
                tool_map["search_knowledge_base"].invoke(
                    {"query": kb_query, "category": analysis.get("category")}
                )
            )

            if not analysis.get("response_required", True):
                summaries.append(
                    f"Email #{eid} ({analysis['category']}, {analysis['priority']}): "
                    "No response required."
                )
                continue

            kb_context = json.dumps(kb_res.get("matches", []), indent=2)
            gen = json.loads(
                tool_map["generate_email_response"].invoke(
                    {"email_id": eid, "tone": tone, "kb_context": kb_context}
                )
            )
            saved = json.loads(
                tool_map["save_draft"].invoke(
                    {
                        "email_id": eid,
                        "recipient_email": gen["recipient_email"],
                        "subject": gen["subject"],
                        "body": gen["body"],
                        "tone": tone,
                    }
                )
            )
            summaries.append(
                f"Email #{eid} ({analysis['category']}, {analysis['priority']}): "
                f"Draft #{saved.get('draft_id')} saved as `pending_approval`."
            )

        final_text = (
            "[Mock LLM Mode] Completed without consuming Gemini API quota:\n"
            + "\n".join(f"- {s}" for s in summaries)
        )
        return final_text, len(target_ids)

    def run(
        self,
        user_request: str,
        email_id: Optional[int] = None,
        tone: str = "Professional",
    ) -> AgentRun:
        """
        Execute the agent with retry limits and 429 quota protection.
        Persists and returns the `AgentRun` record.
        """
        run_record = AgentRun(
            email_id=email_id,
            user_request=user_request,
            status="running",
            tool_calls=[],
            iterations_used=0,
        )
        self.db.add(run_record)
        self.db.commit()
        self.db.refresh(run_record)

        tracker: List[Dict[str, Any]] = []
        provider = (self.settings.LLM_PROVIDER or "mock").strip().lower()
        max_retries = max(0, self.settings.AGENT_MAX_RETRIES)

        try:
            llm = build_llm_from_settings(self.settings)
            tools = build_agent_tools(
                db=self.db,
                llm=llm,
                tracker=tracker,
                agent_run_id=run_record.id,
            )

            # Offline Mock LLM mode (zero external API calls)
            if llm is None:
                final_text, turns = self._run_mock_agent(tools, email_id, tone)
                run_record.status = "completed"
                run_record.final_response = final_text
                run_record.tool_calls = tracker
                run_record.iterations_used = turns
                run_record.completed_at = datetime.now(timezone.utc)
                self.db.commit()
                self.db.refresh(run_record)
                return run_record

            agent_graph = create_agent(
                model=llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
                name="EmailResponseAgent",
            )
            full_prompt = self._build_user_prompt(user_request, email_id, tone)
            recursion_limit = max(2, self.settings.AGENT_MAX_ITERATIONS * 2)

            for attempt in range(max_retries + 1):
                try:
                    result = agent_graph.invoke(
                        {"messages": [{"role": "user", "content": full_prompt}]},
                        config={"recursion_limit": recursion_limit},
                    )
                    messages = result.get("messages", [])
                    ai_turns = sum(1 for m in messages if isinstance(m, AIMessage))
                    final_text = _extract_text(messages[-1].content) if messages else ""

                    run_record.status = "completed"
                    run_record.final_response = final_text
                    run_record.tool_calls = tracker
                    run_record.iterations_used = ai_turns
                    run_record.completed_at = datetime.now(timezone.utc)
                    self.db.commit()
                    self.db.refresh(run_record)
                    return run_record
                except Exception as exc:
                    # Never retry exhausted daily/per-minute quotas (429 RESOURCE_EXHAUSTED)
                    if is_quota_exhausted_error(exc) or attempt >= max_retries:
                        raise exc
                    time.sleep(1.0 * (attempt + 1))

        except Exception as exc:
            safe_err = format_llm_error(exc, provider)
            run_record.status = "failed"
            run_record.error_message = safe_err
            run_record.tool_calls = tracker
            run_record.completed_at = datetime.now(timezone.utc)
            em = self.db.query(Email).filter(Email.id == email_id).first() if email_id else None
            if em and em.user_id:
                from app.api.failed_routes import classify_failure

                f_type, f_code = classify_failure(safe_err, "agent_run")
                self.db.add(
                    FailedResponse(
                        user_id=em.user_id,
                        account_id=em.account_id,
                        email_id=em.id,
                        agent_run_id=run_record.id,
                        sender_or_recipient=em.sender_email,
                        email_subject=em.subject,
                        email_category=em.analysis.category if em.analysis else "Other",
                        failure_stage="agent_run",
                        failure_type=f_type,
                        failure_reason=safe_err,
                        error_code=f_code,
                        status="failed",
                    )
                )
            self.db.commit()
            self.db.refresh(run_record)
            return run_record

        return run_record
