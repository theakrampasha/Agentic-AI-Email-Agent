"""
Application configuration using Pydantic Settings.

Reads environment variables from `.env` (if present) and provides
sensible defaults for local development.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "AI Email Response Agent"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database: SQLite by default; change to MySQL URL when migrating
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'email_agent.db').as_posix()}"

    # LLM Provider: "gemini" | "ollama" | "mock"
    LLM_PROVIDER: str = "gemini"

    # Google Gemini API (loaded strictly from .env; no hardcoded model name)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""

    # Ollama Configuration (local open-source LLM)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"

    # Controlled agent execution limits
    AGENT_MAX_ITERATIONS: int = 4
    AGENT_MAX_RETRIES: int = 0

    # Email provider: "mock" (default, works offline) or "gmail" (Google OAuth 2.0)
    EMAIL_PROVIDER: str = "mock"

    # Google OAuth 2.0
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/google/callback"

    # Symmetric master key for encrypting email & OAuth credentials at rest (separate from DB)
    TOKEN_ENCRYPTION_KEY: str = ""
    CREDENTIAL_MASTER_KEY: str = ""

    # JWT Session Authentication
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Microsoft Outlook / M365 OAuth 2.0 (Optional)
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_REDIRECT_URI: str = "http://localhost:8000/api/auth/microsoft/callback"

    # Security / Safety Defaults
    ALLOW_PRIVATE_IMAP_HOSTS: bool = False

    # Frontend URL for CORS and OAuth callback redirects
    FRONTEND_URL: str = "http://localhost:5173"

    # Local data files
    KNOWLEDGE_BASE_PATH: str = str(BASE_DIR / "data" / "knowledge_base.json")
    MOCK_EMAILS_PATH: str = str(BASE_DIR / "data" / "mock_emails.json")


def get_settings() -> Settings:
    """Return Settings instance reading current `.env` configuration."""
    return Settings()
