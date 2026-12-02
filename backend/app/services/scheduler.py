"""
Persistent background email monitoring scheduler powered by APScheduler.

Runs in the background even when the frontend browser is closed, using
persistent `agent_jobs` state, execution locks, and idempotency checks.
"""

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import sanitize_untrusted_email_text
from app.models.models import (
    AgentActivityLog,
    AgentJob,
    AgentSetting,
    ApplicationSetting,
    Draft,
    Email,
    EmailAccount,
    EmailSignature,
    FailedResponse,
    SentEmail,
)
from app.services.providers import get_adapter_for_account
from app.services.safety_engine import (
    evaluate_automation_and_safety,
    is_automated_or_bulk_email,
    validate_generated_response,
)

_scheduler: Optional[BackgroundScheduler] = None


def log_activity(
    db: Session,
    user_id: int,
    account_id: int,
    event_type: str,
    message: str,
    status: str = "info",
    email_id: Optional[int] = None,
    duration_ms: Optional[float] = None,
) -> None:
    db.add(
        AgentActivityLog(
            user_id=user_id,
            account_id=account_id,
            email_id=email_id,
            event_type=event_type,
            status=status,
            message=message,
            duration_ms=duration_ms,
        )
    )


def format_signature_block(sig: Optional[EmailSignature]) -> str:
    if not sig or not sig.is_enabled:
        return ""
    lines = ["", sig.closing_greeting or "Best regards,"]
    if sig.full_name:
        lines.append(sig.full_name)
    if sig.designation and sig.company_name:
        lines.append(f"{sig.designation}, {sig.company_name}")
    elif sig.company_name:
        lines.append(sig.company_name)
    if sig.phone:
        lines.append(f"Phone: {sig.phone}")
    if sig.website:
        lines.append(sig.website)
    if sig.email_address:
        lines.append(sig.email_address)
    if sig.custom_text:
        lines.append(sig.custom_text)
    return "\n".join(lines)


def sync_account_emails(db: Session, account: EmailAccount, limit: int = 15) -> int:
    """Fetch new emails for `account` idempotently without duplicating existing ones."""
    adapter = get_adapter_for_account(db, account)
    fetched = adapter.fetch_new_emails(limit=limit)
    new_count = 0

    for item in fetched:
        ext_id = f"acc{account.id}_{item['external_id']}"
        existing = db.query(Email).filter(Email.external_id == ext_id).first()
        if existing:
            continue

        rec_at = item.get("received_at") or datetime.now(timezone.utc)
        if account.monitoring_start_at and rec_at.tzinfo and account.monitoring_start_at.tzinfo:
            if rec_at < account.monitoring_start_at and account.provider != "mock":
                continue

        clean_body, injection_suspected = sanitize_untrusted_email_text(item.get("body", ""))
        email_obj = Email(
            user_id=account.user_id,
            account_id=account.id,
            external_id=ext_id,
            thread_id=item.get("thread_id") or ext_id,
            message_id_header=item.get("message_id_header"),
            in_reply_to=item.get("in_reply_to"),
            references_header=item.get("references_header"),
            sender_name=item.get("sender_name", ""),
            sender_email=item["sender_email"],
            recipient_email=item.get("recipient_email") or account.email_address,
            subject=item.get("subject", "(No Subject)"),
            body=clean_body,
            snippet=(clean_body[:150] if clean_body else item.get("snippet", "")),
            is_read=bool(item.get("is_read", False)),
            received_at=rec_at,
            source=item.get("source", account.provider),
            injection_suspected=injection_suspected,
            thread_history=item.get("thread_history", []),
        )
        is_auto, _ = is_automated_or_bulk_email(email_obj)
        email_obj.is_automated = is_auto
        db.add(email_obj)
        new_count += 1

    account.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    return new_count


def run_account_monitoring_cycle(account_id: int) -> None:
    """
    Execute one full autonomous monitoring cycle for a single EmailAccount
    with execution lock, idempotency, safety evaluation, and activity logging.
    """
    db = SessionLocal()
    start = time.perf_counter()
    job: Optional[AgentJob] = None
    try:
        account = db.query(EmailAccount).filter(EmailAccount.id == account_id).first()
        if not account or not account.is_active or account.connection_status != "connected":
            return

        setting = db.query(AgentSetting).filter(AgentSetting.account_id == account_id).first()
        app_setting = db.query(ApplicationSetting).filter(ApplicationSetting.user_id == account.user_id).first()
        if not setting or not setting.agent_enabled or setting.agent_status == "paused":
            return
        if app_setting and (app_setting.emergency_stop or app_setting.all_agents_paused):
            return

        job = db.query(AgentJob).filter(AgentJob.account_id == account_id).first()
        if not job:
            job = AgentJob(account_id=account_id, user_id=account.user_id, status="idle")
            db.add(job)
            db.flush()

        # Simple stale-lock guard (10 minutes)
        now = datetime.now(timezone.utc)
        if job.status == "running" and job.lock_acquired_at:
            lock_age = now - job.lock_acquired_at.replace(tzinfo=timezone.utc)
            if lock_age < timedelta(minutes=10):
                return

        job.status = "running"
        job.lock_acquired_at = now
        db.commit()

        log_activity(db, account.user_id, account.id, "Checking inbox", f"Checking inbox for {account.email_address}")
        new_count = sync_account_emails(db, account, limit=10)
        if new_count > 0:
            log_activity(db, account.user_id, account.id, "New email detected", f"Detected {new_count} new email(s)", status="info")

        # Process pending unread emails
        pending_emails = (
            db.query(Email)
            .filter(
                Email.account_id == account.id,
                Email.ai_status == "pending",
                Email.is_read.is_(False),
            )
            .order_by(Email.received_at.desc())
            .limit(3)
            .all()
        )

        if pending_emails:
            from app.agent.llm_factory import build_llm_from_settings
            from app.agent.tools import build_agent_tools
            from app.core.config import get_settings

            cfg = get_settings()
            try:
                llm = build_llm_from_settings(cfg)
            except Exception as exc:
                log_activity(db, account.user_id, account.id, "LLM unavailable", str(exc), status="warning")
                llm = None

            tools = {t.name: t for t in build_agent_tools(db=db, llm=llm)}
            sig = db.query(EmailSignature).filter(EmailSignature.account_id == account.id).first()
            sig_text = format_signature_block(sig)

            for em in pending_emails:
                if setting.auto_classification:
                    res_raw = tools["analyze_email"].invoke({"email_id": em.id})
                    res_data = json.loads(res_raw)
                    if "error" in res_data:
                        em.ai_status = "error"
                        continue
                    log_activity(
                        db,
                        account.user_id,
                        account.id,
                        "Email analysis completed",
                        f"Email #{em.id}: {res_data.get('category')} ({res_data.get('priority')})",
                        status="success",
                        email_id=em.id,
                    )
                    em.ai_status = "analyzed"

                db.refresh(em)
                category_name = em.analysis.category if em.analysis else "General Enquiry"
                confidence = f"{round((em.analysis.confidence_score or 0.85) * 100)}%" if em.analysis else "N/A"
                safety = evaluate_automation_and_safety(db, em, em.analysis, setting)
                risk_level = safety.get("risk_level", "Low")
                matched_rule = safety.get("matched_rule") or "None"
                cat_mode = safety.get("category_mode") or "Default"
                policy_result = safety.get("policy_result", "unknown")

                if safety["action"] == "ignore":
                    em.reply_status = "ignored"
                    em.ai_status = "skipped"
                    log_activity(
                        db,
                        account.user_id,
                        account.id,
                        "Ignored",
                        (
                            f"Subject: {em.subject} | Category: {category_name} | Risk: {risk_level} | "
                            f"Confidence: {confidence} | Rule: {matched_rule} | Mode: {cat_mode} | "
                            f"Safety: {policy_result} | Decision: Ignored | Reason: {safety['reason']}"
                        ),
                        status="info",
                        email_id=em.id,
                    )
                    continue

                if not setting.auto_draft_generation:
                    log_activity(
                        db,
                        account.user_id,
                        account.id,
                        "Automation rule evaluated",
                        (
                            f"Email #{em.id} | Category: {category_name} | Risk: {risk_level} | "
                            f"Rule: {matched_rule} | Policy: {policy_result} | "
                            f"Generation: disabled | Auto-Send: disabled"
                        ),
                        status="info",
                        email_id=em.id,
                    )
                    continue

                kb_raw = tools["search_knowledge_base"].invoke(
                    {"query": em.subject, "category": category_name}
                )
                kb_matches = json.loads(kb_raw).get("matches", [])
                tone = setting.reply_tone
                if setting.smart_tone_selection and em.analysis and em.analysis.recommended_tone:
                    tone = em.analysis.recommended_tone

                extra_instr = setting.custom_tone_instructions or ""
                if safety.get("acknowledgement_only"):
                    extra_instr = (
                        f"{extra_instr}\n"
                        "IMPORTANT: Write a polite, non-committal acknowledgement ONLY. "
                        "Do NOT accept job offers, negotiate salaries, confirm interview availability, "
                        "authorize payments, renew subscriptions, or disclose financial details."
                    ).strip()

                if safety.get("template_body"):
                    body_text = safety["template_body"]
                    subject_text = em.subject if em.subject.lower().startswith("re:") else f"Re: {em.subject}"
                    gen_status = "template_used"
                else:
                    gen_raw = tools["generate_email_response"].invoke(
                        {
                            "email_id": em.id,
                            "tone": tone,
                            "kb_context": json.dumps(kb_matches),
                            "extra_instructions": extra_instr,
                        }
                    )
                    gen_data = json.loads(gen_raw)
                    if "error" in gen_data:
                        from app.api.failed_routes import classify_failure

                        f_type, f_code = classify_failure(gen_data["error"], "generation")
                        db.add(
                            FailedResponse(
                                user_id=account.user_id,
                                account_id=account.id,
                                email_id=em.id,
                                sender_or_recipient=em.sender_email,
                                email_subject=em.subject,
                                email_category=category_name,
                                failure_stage="generation",
                                failure_type=f_type,
                                failure_reason=gen_data["error"],
                                error_code=f_code,
                                status="failed",
                            )
                        )
                        log_activity(
                            db,
                            account.user_id,
                            account.id,
                            "Generation error",
                            (
                                f"Email #{em.id} | Category: {category_name} | Risk: {risk_level} | "
                                f"Rule: {matched_rule} | Policy: {policy_result} | "
                                f"Generation: failed ({gen_data['error']}) | Auto-Send: skipped"
                            ),
                            status="error",
                            email_id=em.id,
                        )
                        continue
                    body_text = gen_data["body"]
                    subject_text = gen_data["subject"]
                    gen_status = "generated"

                if sig_text and sig_text.strip() not in body_text:
                    body_text = f"{body_text.rstrip()}\n{sig_text}"

                # Step 10: Validate generated response against safety policies
                resp_valid, resp_reason = validate_generated_response(
                    body_text, safety.get("acknowledgement_only", False)
                )
                auto_send_ok = bool(safety["auto_send_authorized"]) and resp_valid
                approval_reason = safety["reason"] if resp_valid else resp_reason
                safety_result = policy_result if resp_valid else "generated_response_blocked"

                draft = Draft(
                    user_id=account.user_id,
                    account_id=account.id,
                    email_id=em.id,
                    recipient_email=em.sender_email,
                    subject=subject_text,
                    body=body_text,
                    tone=tone,
                    status="pending_approval",
                    approval_reason=approval_reason,
                    auto_send_eligible=auto_send_ok,
                )
                db.add(draft)
                db.flush()

                # Never send mock responses to real recipients; only auto-send if explicitly authorized
                if auto_send_ok and account.provider != "mock" and llm is not None:
                    try:
                        adapter = get_adapter_for_account(db, account)
                        sent_res = adapter.send_reply(
                            recipient_email=draft.recipient_email,
                            subject=draft.subject,
                            body=draft.body,
                            thread_id=em.thread_id,
                            in_reply_to=em.message_id_header,
                            references=em.references_header,
                        )
                        draft.status = "sent"
                        draft.sent_at = datetime.now(timezone.utc)
                        em.reply_status = "auto_replied"
                        decision_label = (
                            "Auto-Acknowledged"
                            if safety.get("acknowledgement_only")
                            else "Auto-Replied"
                        )
                        db.add(
                            SentEmail(
                                user_id=account.user_id,
                                account_id=account.id,
                                email_id=em.id,
                                draft_id=draft.id,
                                recipient_email=draft.recipient_email,
                                subject=draft.subject,
                                body=draft.body,
                                provider=account.provider,
                                external_message_id=sent_res.get("external_message_id"),
                                in_reply_to=em.message_id_header,
                                sent_mode="auto_rule",
                            )
                        )
                        log_activity(
                            db,
                            account.user_id,
                            account.id,
                            decision_label,
                            (
                                f"Subject: {em.subject} | Category: {category_name} | Risk: {risk_level} | "
                                f"Confidence: {confidence} | Rule: {matched_rule} | Mode: {cat_mode} | "
                                f"Safety: {safety_result} | Decision: {decision_label} | Auto-Send: sent to {em.sender_email}"
                            ),
                            status="success",
                            email_id=em.id,
                        )
                    except Exception as smtp_exc:
                        from app.api.failed_routes import classify_failure

                        em.reply_status = "draft_pending"
                        em.ai_status = "drafted"
                        err_str = str(smtp_exc)
                        f_type, f_code = classify_failure(err_str, "smtp_send")
                        uncertain = "timeout" in err_str.lower() or "timed out" in err_str.lower()
                        db.add(
                            FailedResponse(
                                user_id=account.user_id,
                                account_id=account.id,
                                email_id=em.id,
                                draft_id=draft.id,
                                sender_or_recipient=draft.recipient_email,
                                email_subject=draft.subject,
                                email_category=category_name,
                                failure_stage="smtp_send",
                                failure_type=f_type,
                                failure_reason=err_str,
                                error_code=f_code,
                                status="needs_reconciliation" if uncertain else "failed",
                                delivery_uncertain=uncertain,
                            )
                        )
                        log_activity(
                            db,
                            account.user_id,
                            account.id,
                            "Failed",
                            (
                                f"Subject: {em.subject} | Category: {category_name} | Risk: {risk_level} | "
                                f"Rule: {matched_rule} | Mode: {cat_mode} | Safety: {safety_result} | "
                                f"Decision: Failed | Auto-Send: failed | Failure: {err_str}"
                            ),
                            status="error",
                            email_id=em.id,
                        )
                else:
                    em.reply_status = "draft_pending"
                    em.ai_status = "drafted"
                    decision_label = (
                        "Draft Generated"
                        if safety["action"] == "generate_draft" and safety_result == "draft_only"
                        else "Pending Approval"
                    )
                    log_activity(
                        db,
                        account.user_id,
                        account.id,
                        decision_label,
                        (
                            f"Subject: {em.subject} | Category: {category_name} | Risk: {risk_level} | "
                            f"Confidence: {confidence} | Rule: {matched_rule} | Mode: {cat_mode} | "
                            f"Safety: {safety_result} | Decision: {decision_label} | Auto-Send: not sent | "
                            f"Approval Reason: {approval_reason}"
                        ),
                        status="info",
                        email_id=em.id,
                    )

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        job.status = "idle"
        job.last_run_at = datetime.now(timezone.utc)
        job.next_run_at = datetime.now(timezone.utc) + timedelta(minutes=setting.monitoring_interval_minutes)
        job.lock_acquired_at = None
        job.last_error = None
        db.commit()
    except Exception as exc:
        if job:
            job.status = "error"
            job.last_error = str(exc)
            job.lock_acquired_at = None
            db.commit()
    finally:
        db.close()


def _poll_due_accounts() -> None:
    """Periodic tick checking which active accounts are due for monitoring."""
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        active_accounts = (
            db.query(EmailAccount)
            .filter(EmailAccount.is_active.is_(True), EmailAccount.connection_status == "connected")
            .all()
        )
        for acc in active_accounts:
            setting = db.query(AgentSetting).filter(AgentSetting.account_id == acc.id).first()
            if not setting or not setting.agent_enabled or not setting.auto_monitoring or setting.agent_status == "paused":
                continue
            job = db.query(AgentJob).filter(AgentJob.account_id == acc.id).first()
            if job and job.next_run_at:
                next_dt = job.next_run_at if job.next_run_at.tzinfo else job.next_run_at.replace(tzinfo=timezone.utc)
                if now < next_dt:
                    continue
            run_account_monitoring_cycle(acc.id)
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(_poll_due_accounts, "interval", seconds=60, id="email_monitoring_tick", replace_existing=True)
    _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
