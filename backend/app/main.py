"""
FastAPI application entry point for the Autonomous AI Email Management System.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    accounts_routes,
    agent_routes,
    auth_routes,
    automation_routes,
    dashboard,
    drafts,
    emails,
    failed_routes,
    users_routes,
)
from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.migrations import ensure_default_user_and_account, run_migrations
from app.models.models import Email
from app.services.email_service import MockGmailService
from app.services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run non-destructive migrations, seed default workspace, and start APScheduler."""
    run_migrations(engine)
    db = SessionLocal()
    try:
        user, account = ensure_default_user_and_account(db)
        if user and account and db.query(Email).count() == 0:
            synced = MockGmailService().sync_emails(db, max_results=20)
            for em in synced:
                em.user_id = user.id
                em.account_id = account.id
            db.commit()
    finally:
        db.close()

    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description="Autonomous AI Email Management & Human-in-the-Loop Response System",
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(users_routes.router)
    app.include_router(accounts_routes.router)
    app.include_router(failed_routes.router)
    app.include_router(automation_routes.router)
    app.include_router(dashboard.router)
    app.include_router(emails.router)
    app.include_router(drafts.router)
    app.include_router(agent_routes.router)
    app.include_router(auth_routes.router)

    @app.get("/api/health", tags=["Health"])
    def health_check():
        return {"status": "healthy", "app": settings.APP_NAME, "version": "2.0.0"}

    return app


app = create_app()
