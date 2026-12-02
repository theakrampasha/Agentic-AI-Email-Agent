"""
Google OAuth 2.0 authentication and integration status endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.agent.llm_factory import verify_gemini_model_available
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import OAuthToken
from app.schemas.schemas import OAuthStatusOut
from app.services.oauth_service import GoogleOAuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication & Settings"])


@router.get("/status", response_model=OAuthStatusOut)
def get_auth_status(db: Session = Depends(get_db)):
    """Return current Google OAuth 2.0, LLM_PROVIDER, and Gemini configuration status."""
    settings = get_settings()
    oauth_service = GoogleOAuthService()
    token_row = db.query(OAuthToken).filter(OAuthToken.provider == "google").first()

    return OAuthStatusOut(
        connected=token_row is not None,
        provider="google",
        email_provider_mode=settings.EMAIL_PROVIDER,
        account_email=token_row.account_email if token_row else None,
        oauth_configured=oauth_service.is_configured(),
        llm_provider=(settings.LLM_PROVIDER or "mock").strip().lower(),
        gemini_configured=bool(settings.GEMINI_API_KEY),
        gemini_model=settings.GEMINI_MODEL,
        ollama_model=settings.OLLAMA_MODEL,
    )


@router.get("/verify-gemini")
def verify_gemini():
    """Verify that the configured GEMINI_MODEL is supported and available."""
    settings = get_settings()
    return verify_gemini_model_available(settings)


@router.get("/google/login")
def google_login():
    """Return the Google OAuth 2.0 consent URL."""
    oauth_service = GoogleOAuthService()
    if not oauth_service.is_configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "Google OAuth 2.0 is not configured. Set GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET in backend/.env."
            ),
        )
    auth_url, state = oauth_service.get_authorization_url()
    return {"auth_url": auth_url, "state": state}


@router.get("/google/callback")
def google_callback(code: str, db: Session = Depends(get_db)):
    """Handle Google OAuth 2.0 callback, store encrypted tokens, and redirect to UI."""
    settings = get_settings()
    oauth_service = GoogleOAuthService()
    if not oauth_service.is_configured():
        raise HTTPException(status_code=400, detail="Google OAuth is not configured.")

    oauth_service.exchange_code_and_save(db, code)
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?connected=true")


@router.post("/google/disconnect")
def google_disconnect(db: Session = Depends(get_db)):
    """Disconnect Google account by removing stored OAuth tokens."""
    oauth_service = GoogleOAuthService()
    removed = oauth_service.disconnect(db)
    return {"disconnected": removed}
