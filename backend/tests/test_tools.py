"""
Unit tests for all 5 LangChain tools (`fetch_emails`, `analyze_email`,
`search_knowledge_base`, `generate_email_response`, `save_draft`).
"""

import json
from app.agent.tools import build_agent_tools
from app.models.models import Draft, Email


def _get_tool(tools, name):
    return next(t for t in tools if t.name == name)


def test_fetch_emails_filters(db_session):
    tracker = []
    tools = build_agent_tools(db=db_session, llm=None, tracker=tracker)
    fetch_tool = _get_tool(tools, "fetch_emails")

    all_res = json.loads(fetch_tool.invoke({"limit": 20}))
    assert all_res["count"] == 8

    unread_res = json.loads(fetch_tool.invoke({"unread_only": True}))
    assert unread_res["count"] > 0
    assert all(e["is_read"] is False for e in unread_res["emails"])

    sender_res = json.loads(fetch_tool.invoke({"sender": "elena"}))
    assert sender_res["count"] == 1
    assert "Elena Rostova" in sender_res["emails"][0]["sender_name"]

    subject_res = json.loads(fetch_tool.invoke({"subject": "SOC 2"}))
    assert subject_res["count"] == 1
    assert len(tracker) == 4


def test_analyze_email_and_persist(db_session):
    tracker = []
    tools = build_agent_tools(db=db_session, llm=None, tracker=tracker)
    analyze_tool = _get_tool(tools, "analyze_email")

    email_obj = db_session.query(Email).filter(Email.external_id == "msg_001").first()
    res = json.loads(analyze_tool.invoke({"email_id": email_obj.id}))

    assert res["category"] == "Customer Support"
    assert res["priority"] == "High"
    assert res["response_required"] is True
    assert res["cached"] is False
    assert len(tracker) == 1
    assert tracker[0]["tool_name"] == "analyze_email"

    # Second call should return cached analysis without re-invoking LLM
    cached_res = json.loads(analyze_tool.invoke({"email_id": email_obj.id}))
    assert cached_res["cached"] is True
    assert cached_res["category"] == "Customer Support"


def test_search_knowledge_base(db_session):
    tools = build_agent_tools(db=db_session, llm=None)
    kb_tool = _get_tool(tools, "search_knowledge_base")

    res = json.loads(kb_tool.invoke({"query": "duplicate charge refund", "category": "Customer inquiry"}))
    assert res["total_matches"] >= 1
    assert any("Refund" in m["title"] for m in res["matches"])


def test_generate_and_save_draft(db_session):
    tools = build_agent_tools(db=db_session, llm=None)
    gen_tool = _get_tool(tools, "generate_email_response")
    save_tool = _get_tool(tools, "save_draft")

    email_obj = db_session.query(Email).first()
    generated = json.loads(
        gen_tool.invoke({"email_id": email_obj.id, "tone": "Friendly"})
    )
    assert generated["tone"] == "Friendly"
    assert generated["subject"].startswith("Re:")

    saved = json.loads(
        save_tool.invoke(
            {
                "email_id": email_obj.id,
                "recipient_email": generated["recipient_email"],
                "subject": generated["subject"],
                "body": generated["body"],
                "tone": "Friendly",
            }
        )
    )
    assert saved["status"] == "pending_approval"

    draft_row = db_session.query(Draft).filter(Draft.id == saved["draft_id"]).first()
    assert draft_row is not None
    assert draft_row.approval_hash is None
