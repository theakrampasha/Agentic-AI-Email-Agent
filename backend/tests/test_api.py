"""
Integration tests for Dashboard, Inbox, Auth status, and Agent endpoints.
"""


def test_health_and_dashboard_summary(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    dash = client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    data = dash.json()
    assert data["total_emails"] == 8
    assert data["unread_emails"] == 5
    assert "category_distribution" in data
    assert "email_activity" in data
    assert "recent_agent_activities" in data


def test_inbox_list_and_mark_read(client):
    emails = client.get("/api/emails?unread_only=true").json()
    assert len(emails) == 5

    first_id = emails[0]["id"]
    patch_res = client.patch(f"/api/emails/{first_id}/read", json={"is_read": True})
    assert patch_res.status_code == 200
    assert patch_res.json()["is_read"] is True


def test_auth_status_endpoint(client):
    res = client.get("/api/auth/status")
    assert res.status_code == 200
    data = res.json()
    assert data["email_provider_mode"] == "mock"
    assert data["connected"] is False


def test_agent_run_without_api_key_records_graceful_failure(client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    res = client.post(
        "/api/agent/run",
        json={"prompt": "Analyze unread emails", "tone": "Professional"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failed"
    assert "GEMINI_API_KEY" in data["error_message"]


def test_mock_llm_provider_runs_without_gemini_quota(client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    res = client.post(
        "/api/agent/run",
        json={"prompt": "Analyze email 2 and draft a reply", "email_id": 2, "tone": "Professional"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "completed"
    assert "[Mock LLM Mode]" in data["final_response"]
    tool_names = [t["tool_name"] for t in data["tool_calls"]]
    assert "analyze_email" in tool_names
    assert "search_knowledge_base" in tool_names
    assert "generate_email_response" in tool_names
    assert "save_draft" in tool_names


def test_ollama_provider_factory(monkeypatch):
    from app.agent.llm_factory import build_llm_from_settings
    from app.core.config import Settings

    s = Settings(
        LLM_PROVIDER="ollama",
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="qwen2.5:3b",
    )
    llm = build_llm_from_settings(s)
    assert llm is not None
    assert llm.model == "qwen2.5:3b"


def test_429_quota_error_not_retried(client, monkeypatch):
    from app.agent import email_agent

    call_count = 0

    class FakeQuotaAgent:
        def invoke(self, *args, **kwargs):
            nonlocal call_count
            call_count += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded for metric")

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fake_test_key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("AGENT_MAX_RETRIES", "2")
    monkeypatch.setattr(email_agent, "create_agent", lambda **kwargs: FakeQuotaAgent())

    res = client.post(
        "/api/agent/run",
        json={"prompt": "Analyze email 1", "email_id": 1, "tone": "Professional"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failed"
    assert call_count == 1  # Never retried on 429!
    assert "quota exhausted" in data["error_message"].lower()
