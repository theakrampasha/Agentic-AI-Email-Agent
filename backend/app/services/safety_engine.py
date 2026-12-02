"""
Safety Controls & Automation Rule Evaluation Engine.

Fixes & Features:
- Whole-word & phrase regex matching (`\\b...\\b`) so substrings like 'agenda'
  never false-positive on 'nda'.
- Fixes weekend/working-hours check: when `working_hours_only` is False,
  24/7 operation is allowed without blocking weekends.
- Normalizes equivalent category names (`General Inquiry` -> `General Enquiry`, etc.).
- Supports all 5 category response modes (`Automatic Low-Risk Reply`,
  `Automatic Acknowledgement`, `Human Approval Required`, `Draft Only`, `Ignore`).
- Validates generated responses post-generation to prevent secret/OTP disclosure
  or unauthorized commitments.
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from app.agent.prompts import normalize_category
from app.models.models import (
    AgentSetting,
    ApplicationSetting,
    AutomationRule,
    Email,
    EmailAccount,
    EmailAnalysis,
    SentEmail,
)

_SENSITIVE_PHRASES = [
    r"bank\s+account",
    r"routing\s+number",
    r"iban",
    r"swift\s*(?:code|bic)?",
    r"wire\s+transfer",
    r"credit\s+card",
    r"cvv",
    r"otp",
    r"one[- ]time\s+password",
    r"passwords?",
    r"secret\s+key",
    r"api\s+key",
    r"legal\s+agreement",
    r"contracts?",
    r"nda",
    r"non[- ]disclosure\s+agreement",
    r"lawsuit",
    r"subpoena",
    r"offer\s+letter",
    r"employment\s+offer",
    r"salary\s+negotiation",
    r"compensation\s+package",
    r"security\s+breach",
    r"unauthorized\s+access",
    r"vulnerability",
    r"refunds?",
    r"chargebacks?",
    r"payment\s+commitment",
    r"ssn",
    r"social\s+security",
]

SENSITIVE_REGEXES = [
    (phrase.replace(r"\s+", " ").replace(r"\s*", " "), re.compile(rf"\b{phrase}\b", re.I))
    for phrase in _SENSITIVE_PHRASES
]

HARD_SENSITIVE_CATEGORIES = {
    "Complaint",
    "Legal Related",
    "Security Alert",
}

LOW_RISK_ELIGIBLE_CATEGORIES = {
    "General Enquiry",
    "Sales Enquiry",
    "Product Enquiry",
    "Business Enquiry",
    "Business Opportunity",
    "Service Enquiry",
    "Information Request",
    "New Customer",
    "Welcome Email",
    "Customer Support",
    "Greetings",
    "Personal Email",
    "Feedback",
    "Thank You Email",
    "Follow-up",
}

ACKNOWLEDGEMENT_ELIGIBLE_CATEGORIES = {
    "Recruitment",
    "Job Application",
    "Meeting Request",
    "Appointment Enquiry",
}

SUBSCRIPTION_REMINDER_RE = re.compile(
    r"\b(subscription\s+(expir\w+|renewal\s+reminder|ending|about\s+to\s+expire)|"
    r"plan\s+expir\w+|trial\s+expir\w+|renew\s+your\s+subscription)\b",
    re.I,
)

RECRUITMENT_INTRO_RE = re.compile(
    r"\b(interview\s+invitation|schedule\s+an?\s+interview|job\s+opportunity|"
    r"recruitment|recruiter|candidate|application\s+received|role\s+at)\b",
    re.I,
)

NO_REPLY_PATTERNS = re.compile(
    r"^(no-?reply|do-?not-?reply|mailer-daemon|postmaster|notifications?|newsletter|bounces?|automated)@",
    re.I,
)

_COMMITMENT_PATTERNS = [
    re.compile(r"\b(we\s+accept\s+the\s+offer|accepting\s+your\s+offer|salary\s+is\s+approved)\b", re.I),
    re.compile(r"\b(payment\s+(is\s+)?authorized|we\s+have\s+renewed\s+your\s+subscription|charge\s+approved)\b", re.I),
]

_SECRET_LEAK_PATTERNS = [
    re.compile(r"\b(your\s+otp\s+is|your\s+password\s+is|api[_\s]?key\s*[:=])\b", re.I),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
]


def is_automated_or_bulk_email(
    email_obj: Email, analysis: Optional[EmailAnalysis] = None
) -> Tuple[bool, str]:
    """Detect newsletters, no-reply senders, bounces, spam, and auto-responders."""
    sender = (email_obj.sender_email or "").strip()
    if NO_REPLY_PATTERNS.match(sender):
        return True, f"Automated/no-reply sender detected ({sender})"

    text = f"{email_obj.subject} {email_obj.body}".lower()
    if any(
        kw in text
        for kw in [
            "unsubscribe",
            "delivery status notification",
            "undeliverable",
            "out of office",
            "automatic reply",
            "auto-reply",
        ]
    ):
        return True, "Bulk/newsletter or auto-responder content detected"

    cat = normalize_category(analysis.category) if analysis else ""
    if cat in {"Newsletter", "Spam", "Promotional Email"}:
        return True, f"Classified as {cat}"

    return False, ""


def assess_email_risk(
    email_obj: Email, analysis: Optional[EmailAnalysis] = None
) -> Dict[str, Any]:
    """
    Context-aware risk and sensitivity evaluation using whole-word regexes
    and normalized categories.
    """
    if email_obj.injection_suspected:
        return {
            "risk_level": "High",
            "requires_human_approval": True,
            "acknowledgement_only": False,
            "reason": "Mandatory safety approval required: potential prompt-injection detected",
        }

    text = f"{email_obj.subject or ''} {email_obj.body or ''}"

    for _, pattern in SENSITIVE_REGEXES:
        match = pattern.search(text)
        if match:
            return {
                "risk_level": "High",
                "requires_human_approval": True,
                "acknowledgement_only": False,
                "reason": f"Mandatory safety approval required: sensitive term '{match.group(0)}' detected",
            }

    category = normalize_category(analysis.category) if analysis else "General Enquiry"

    if category in HARD_SENSITIVE_CATEGORIES:
        return {
            "risk_level": "High",
            "requires_human_approval": True,
            "acknowledgement_only": False,
            "reason": f"Mandatory safety approval required: category '{category}'",
        }

    if category == "Payment Related":
        if SUBSCRIPTION_REMINDER_RE.search(text):
            return {
                "risk_level": "Low",
                "requires_human_approval": False,
                "acknowledgement_only": True,
                "reason": "Subscription expiry/renewal reminder — non-committal acknowledgement permitted",
            }
        return {
            "risk_level": "High",
            "requires_human_approval": True,
            "acknowledgement_only": False,
            "reason": "Mandatory safety approval required: payment-related transaction",
        }

    if category in {"Recruitment", "Job Application"}:
        if RECRUITMENT_INTRO_RE.search(text) or category == "Recruitment":
            return {
                "risk_level": "Low",
                "requires_human_approval": False,
                "acknowledgement_only": True,
                "reason": "Recruitment/interview enquiry — non-committal acknowledgement permitted",
            }
        return {
            "risk_level": "Medium",
            "requires_human_approval": True,
            "acknowledgement_only": False,
            "reason": "High-risk email detected: job application requires human review",
        }

    if analysis and analysis.confidence_score is not None and analysis.confidence_score < 0.55:
        return {
            "risk_level": "Medium",
            "requires_human_approval": True,
            "acknowledgement_only": False,
            "reason": "Classification confidence is insufficient",
        }

    ack_only = category in ACKNOWLEDGEMENT_ELIGIBLE_CATEGORIES
    return {
        "risk_level": "Low",
        "requires_human_approval": False,
        "acknowledgement_only": ack_only,
        "reason": f"Low-risk category '{category}'",
    }


def contains_sensitive_content(
    email_obj: Email, analysis: Optional[EmailAnalysis] = None
) -> Tuple[bool, str]:
    res = assess_email_risk(email_obj, analysis)
    return res["requires_human_approval"], res["reason"]


def validate_generated_response(body: str, acknowledgement_only: bool = False) -> Tuple[bool, str]:
    """Step 10: Validate generated response against safety policies before sending."""
    text = body or ""
    for pat in _SECRET_LEAK_PATTERNS:
        if pat.search(text):
            return False, "Generated response contains potential sensitive data or credentials"
    if acknowledgement_only:
        for pat in _COMMITMENT_PATTERNS:
            if pat.search(text):
                return False, "Generated response contains an unauthorized commitment"
    return True, "Passed final safety validation"


def is_within_working_hours(setting: AgentSetting, now: Optional[datetime] = None) -> bool:
    """Only enforce working-hours & weekend restrictions when `working_hours_only` is True."""
    if not setting.working_hours_only:
        return True
    now = now or datetime.now(timezone.utc)
    if not setting.reply_on_weekends and now.weekday() >= 5:
        return False
    try:
        sh, sm = map(int, setting.working_hours_start.split(":"))
        eh, em = map(int, setting.working_hours_end.split(":"))
        current_mins = now.hour * 60 + now.minute
        return (sh * 60 + sm) <= current_mins <= (eh * 60 + em)
    except Exception:
        return True


def check_rate_limits(db: Session, account_id: int, setting: AgentSetting) -> Tuple[bool, str]:
    now = datetime.now(timezone.utc)
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)

    hour_count = (
        db.query(SentEmail)
        .filter(
            SentEmail.account_id == account_id,
            SentEmail.sent_mode == "auto_rule",
            SentEmail.sent_at >= hour_ago,
        )
        .count()
    )
    if hour_count >= setting.max_auto_replies_per_hour:
        return False, f"Automatic reply limit reached ({setting.max_auto_replies_per_hour}/hr)"

    day_count = (
        db.query(SentEmail)
        .filter(
            SentEmail.account_id == account_id,
            SentEmail.sent_mode == "auto_rule",
            SentEmail.sent_at >= day_ago,
        )
        .count()
    )
    if day_count >= setting.max_auto_replies_per_day:
        return False, f"Automatic reply limit reached ({setting.max_auto_replies_per_day}/day)"

    return True, ""


def _rule_matches(
    rule: AutomationRule,
    email_obj: Email,
    analysis: Optional[EmailAnalysis],
    risk_level: str,
    setting: AgentSetting,
) -> bool:
    cond = rule.conditions or {}
    sender_low = (email_obj.sender_email or "").lower()

    if cond.get("sender_email") and cond["sender_email"].strip().lower() != sender_low:
        return False

    if cond.get("sender_domain"):
        dom = cond["sender_domain"].strip().lower().lstrip("@")
        if dom and not sender_low.endswith("@" + dom):
            return False

    if cond.get("subject_contains"):
        kw = cond["subject_contains"].strip().lower()
        if kw and kw not in (email_obj.subject or "").lower():
            return False

    cat_cond = (cond.get("category") or "").strip()
    if cat_cond and cat_cond.lower() not in {"any", "any category", "all"}:
        norm_rule_cat = normalize_category(cat_cond)
        norm_email_cat = normalize_category(analysis.category) if analysis else ""
        if not analysis or norm_email_cat.lower() != norm_rule_cat.lower():
            return False

    risk_cond = (cond.get("risk_level") or "").strip()
    if risk_cond and risk_cond.lower() != risk_level.lower():
        return False

    if cond.get("is_unread") is True and email_obj.is_read:
        return False

    if cond.get("response_required") is True and analysis and not analysis.response_required:
        return False

    if cond.get("during_working_hours") is True and not is_within_working_hours(setting):
        return False

    return True


def evaluate_automation_and_safety(
    db: Session,
    email_obj: Email,
    analysis: Optional[EmailAnalysis],
    setting: AgentSetting,
) -> Dict[str, Any]:
    """
    Unified automation decision pipeline used by scheduler and services.
    """
    risk_info = assess_email_risk(email_obj, analysis)
    risk_level = risk_info["risk_level"]
    category = normalize_category(analysis.category) if analysis else "General Enquiry"

    # Normalized category mode lookup
    raw_modes = setting.category_response_modes or {}
    norm_modes = {normalize_category(k): v for k, v in raw_modes.items()}
    cat_mode = norm_modes.get(category)

    app_setting = (
        db.query(ApplicationSetting)
        .filter(ApplicationSetting.user_id == setting.user_id)
        .first()
    )
    if app_setting and (app_setting.emergency_stop or app_setting.all_agents_paused):
        return {
            "action": "request_human_approval",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": risk_info["acknowledgement_only"],
            "policy_result": "blocked_global_stop",
            "reason": "Global Emergency Stop / Pause All Agents is active",
            "matched_rule": None,
        }

    # Prevent replying to the connected account's own outgoing emails
    sender_low = (email_obj.sender_email or "").strip().lower()
    account = db.query(EmailAccount).filter(EmailAccount.id == setting.account_id).first()
    if account and sender_low == (account.email_address or "").strip().lower():
        return {
            "action": "ignore",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": False,
            "policy_result": "self_email_ignored",
            "reason": "Own outgoing email ignored to prevent loop",
            "matched_rule": None,
        }

    # Duplicate reply prevention
    if db.query(SentEmail).filter(SentEmail.email_id == email_obj.id).first():
        return {
            "action": "ignore",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": False,
            "policy_result": "duplicate_skipped",
            "reason": "Duplicate reply prevented: email already replied to",
            "matched_rule": None,
        }
    if email_obj.message_id_header:
        msg_dup = (
            db.query(SentEmail)
            .filter(
                SentEmail.account_id == setting.account_id,
                SentEmail.in_reply_to == email_obj.message_id_header,
            )
            .first()
        )
        if msg_dup:
            return {
                "action": "ignore",
                "auto_send_authorized": False,
                "risk_level": risk_level,
                "category_mode": cat_mode or "Default",
                "acknowledgement_only": False,
                "policy_result": "duplicate_skipped",
                "reason": "Duplicate reply prevented: message ID already replied to",
                "matched_rule": None,
            }

    # Blocked sender check
    blocked = [s.lower() for s in (setting.blocked_senders or [])]
    if sender_low in blocked:
        return {
            "action": "ignore",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": False,
            "policy_result": "blocked_sender",
            "reason": f"Sender {sender_low} is on the blocked sender list",
            "matched_rule": None,
        }

    # Newsletter / automated / no-reply / spam check
    is_auto, auto_reason = is_automated_or_bulk_email(email_obj, analysis)
    if is_auto:
        return {
            "action": "ignore",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": False,
            "policy_result": "automated_ignored",
            "reason": auto_reason,
            "matched_rule": None,
        }

    # Evaluate enabled Automation Rules
    rules = (
        db.query(AutomationRule)
        .filter(
            AutomationRule.account_id == setting.account_id,
            AutomationRule.is_enabled.is_(True),
        )
        .order_by(AutomationRule.priority_order.asc())
        .all()
    )

    matched_rule: Optional[AutomationRule] = None
    for rule in rules:
        if _rule_matches(rule, email_obj, analysis, risk_level, setting):
            matched_rule = rule
            break

    # Determine desired action: category mode or matched rule
    if cat_mode == "Ignore":
        return {
            "action": "ignore",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode,
            "acknowledgement_only": False,
            "policy_result": "category_ignored",
            "reason": f"Category '{category}' configured to Ignore",
            "matched_rule": matched_rule.name if matched_rule else None,
        }

    if matched_rule:
        desired_action = matched_rule.action
    elif cat_mode == "Automatic Low-Risk Reply":
        desired_action = "auto_send_ai_low_risk"
    elif cat_mode == "Automatic Acknowledgement":
        desired_action = "auto_acknowledge"
    elif cat_mode == "Human Approval Required":
        desired_action = "request_human_approval"
    elif cat_mode == "Draft Only":
        desired_action = "generate_draft"
    else:
        desired_action = "generate_draft"

    # Mandatory safety guardrails (always override rules & category modes!)
    if risk_info["requires_human_approval"]:
        return {
            "action": "request_human_approval",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Default",
            "acknowledgement_only": False,
            "policy_result": "mandatory_human_approval",
            "reason": risk_info["reason"],
            "matched_rule": matched_rule.name if matched_rule else None,
        }

    if cat_mode == "Human Approval Required" and not matched_rule:
        return {
            "action": "request_human_approval",
            "auto_send_authorized": False,
            "risk_level": risk_level,
            "category_mode": cat_mode,
            "acknowledgement_only": risk_info["acknowledgement_only"],
            "policy_result": "category_manual_approval",
            "reason": "Category configured for manual approval",
            "matched_rule": None,
        }

    if desired_action in {"auto_send_template", "auto_send_ai_low_risk", "auto_acknowledge"}:
        if not setting.rule_based_auto_reply and cat_mode not in {
            "Automatic Low-Risk Reply",
            "Automatic Acknowledgement",
        }:
            return {
                "action": "request_human_approval",
                "auto_send_authorized": False,
                "risk_level": risk_level,
                "category_mode": cat_mode or "Default",
                "acknowledgement_only": risk_info["acknowledgement_only"],
                "policy_result": "auto_reply_disabled",
                "reason": "Rule-based automatic reply is disabled in Agent Configuration",
                "matched_rule": matched_rule.name if matched_rule else None,
            }
        if not is_within_working_hours(setting):
            return {
                "action": "request_human_approval",
                "auto_send_authorized": False,
                "risk_level": risk_level,
                "category_mode": cat_mode or "Default",
                "acknowledgement_only": risk_info["acknowledgement_only"],
                "policy_result": "outside_working_hours",
                "reason": "Outside configured working hours / weekend policy",
                "matched_rule": matched_rule.name if matched_rule else None,
            }
        within_limits, limit_reason = check_rate_limits(db, setting.account_id, setting)
        if not within_limits:
            return {
                "action": "request_human_approval",
                "auto_send_authorized": False,
                "risk_level": risk_level,
                "category_mode": cat_mode or "Default",
                "acknowledgement_only": risk_info["acknowledgement_only"],
                "policy_result": "rate_limited",
                "reason": limit_reason,
                "matched_rule": matched_rule.name if matched_rule else None,
            }

        ack_only = risk_info["acknowledgement_only"] or desired_action == "auto_acknowledge"
        return {
            "action": desired_action,
            "auto_send_authorized": True,
            "risk_level": risk_level,
            "category_mode": cat_mode or "Rule-Based",
            "acknowledgement_only": ack_only,
            "policy_result": "auto_send_authorized",
            "reason": (
                f"Authorized by rule '{matched_rule.name}'"
                if matched_rule
                else f"Authorized by category mode '{cat_mode}'"
            ),
            "matched_rule": matched_rule.name if matched_rule else None,
            "template_body": matched_rule.template_body if matched_rule else None,
        }

    return {
        "action": desired_action,
        "auto_send_authorized": False,
        "risk_level": risk_level,
        "category_mode": cat_mode or "Default",
        "acknowledgement_only": risk_info["acknowledgement_only"],
        "policy_result": "no_matching_rule" if not matched_rule else "draft_only",
        "reason": (
            f"Matched rule '{matched_rule.name}' (human approval required)"
            if matched_rule
            else "No matching automation rule"
        ),
        "matched_rule": matched_rule.name if matched_rule else None,
    }
