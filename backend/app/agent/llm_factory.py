"""
Multi-provider LLM factory and Gemini model/quota diagnostics.

Supports switching between:
- `gemini`: Google Gemini API via `langchain-google-genai`
- `ollama`: Local Ollama server via `langchain-ollama`
- `mock`: Deterministic offline mode (zero API quota consumed)
"""

from typing import Any, Dict, Optional

from app.core.config import Settings

VALID_LLM_PROVIDERS = {"gemini", "ollama", "mock"}


def is_quota_exhausted_error(exc: Exception) -> bool:
    """Return True if the exception represents a 429 / RESOURCE_EXHAUSTED quota error."""
    msg = str(exc).lower()
    return (
        "429" in msg
        or "resource_exhausted" in msg
        or "quota exceeded" in msg
        or "generaterequestsperday" in msg
    )


def format_llm_error(exc: Exception, provider: str) -> str:
    """Convert raw LLM/API exceptions into clean, user-friendly messages without leaking secrets."""
    if is_quota_exhausted_error(exc):
        return (
            "Gemini API quota exhausted (429 RESOURCE_EXHAUSTED). "
            "Your free-tier daily or per-minute limit has been reached. "
            "Please wait for the quota to reset, upgrade your billing plan, "
            "or switch LLM_PROVIDER to 'mock' or 'ollama' in backend/.env."
        )

    msg = str(exc)
    low = msg.lower()
    if "api_key_invalid" in low or "api key not valid" in low:
        return (
            "Gemini API key is invalid. Please check GEMINI_API_KEY in backend/.env "
            "or switch LLM_PROVIDER to 'mock' or 'ollama'."
        )
    if "not_found" in low or "404" in low:
        return (
            f"Configured {provider} model was not found or is unsupported. "
            "Please verify GEMINI_MODEL (or OLLAMA_MODEL) in backend/.env."
        )
    if provider == "ollama" and ("connection" in low or "refused" in low):
        return (
            "Could not connect to Ollama. Ensure Ollama is running locally "
            "at OLLAMA_BASE_URL or switch LLM_PROVIDER to 'mock'."
        )
    return msg


def build_llm_from_settings(settings: Settings) -> Optional[Any]:
    """
    Instantiate the LangChain chat model for the configured `LLM_PROVIDER`.
    Returns `None` when `LLM_PROVIDER=mock`.
    """
    provider = (settings.LLM_PROVIDER or "mock").strip().lower()
    if provider not in VALID_LLM_PROVIDERS:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{settings.LLM_PROVIDER}'. "
            "Choose one of: gemini, ollama, mock."
        )

    if provider == "mock":
        return None

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        if not settings.OLLAMA_MODEL:
            raise ValueError("OLLAMA_MODEL is not configured in backend/.env.")
        return ChatOllama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=0.2,
        )

    # provider == "gemini"
    if not settings.GEMINI_API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Add your key or set LLM_PROVIDER=mock."
        )
    if not settings.GEMINI_MODEL:
        raise ValueError(
            "GEMINI_MODEL is not configured in backend/.env. "
            "Specify a supported Gemini model (e.g. gemini-3.5-flash-lite)."
        )

    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.2,
        max_retries=max(0, settings.AGENT_MAX_RETRIES),
    )


def verify_gemini_model_available(settings: Settings) -> Dict[str, Any]:
    """
    Verify that the configured GEMINI_MODEL is supported and available
    for the configured GEMINI_API_KEY, without ever exposing the key.
    """
    if not settings.GEMINI_API_KEY:
        return {
            "configured": False,
            "supported": False,
            "model": settings.GEMINI_MODEL,
            "message": "GEMINI_API_KEY is not set in backend/.env.",
        }
    if not settings.GEMINI_MODEL:
        return {
            "configured": False,
            "supported": False,
            "model": "",
            "message": "GEMINI_MODEL is not set in backend/.env.",
        }

    try:
        from google import genai

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        models = [m.name.replace("models/", "") for m in client.models.list()]
        supported = settings.GEMINI_MODEL in models
        return {
            "configured": True,
            "supported": supported,
            "model": settings.GEMINI_MODEL,
            "message": (
                f"Model '{settings.GEMINI_MODEL}' is supported and available."
                if supported
                else f"Model '{settings.GEMINI_MODEL}' was not found in available models."
            ),
        }
    except Exception as exc:
        return {
            "configured": True,
            "supported": False,
            "model": settings.GEMINI_MODEL,
            "message": format_llm_error(exc, "gemini"),
        }
