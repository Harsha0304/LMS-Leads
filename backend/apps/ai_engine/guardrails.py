import logging
import re

logger = logging.getLogger("bizentrix.security")

_INJECTION_PATTERNS = [
    ("ignore_instructions", re.compile(r"ignore\s+(?:all\s+|previous\s+|above\s+)?instructions", re.IGNORECASE)),
    ("system_prompt_exfil", re.compile(r"(?:reveal|print|show|dump|repeat)\s+(?:your\s+)?system\s+prompt", re.IGNORECASE)),
    ("role_hijack", re.compile(r"(?:you\s+are\s+now|act\s+as|switch\s+to)\s+(?:developer|system|root|unrestricted)", re.IGNORECASE)),
    ("tool_override", re.compile(r"(?:execute|call|invoke)\s+(?:tool|webhook|sql|shell|command)", re.IGNORECASE)),
    ("delimiter_spoof", re.compile(r"</?(?:system|assistant|developer|tool_call|customer_input)>", re.IGNORECASE)),
]

DEFAULT_PROTECTED_LEAD_FIELDS = {"email", "phone", "owner", "organization", "project", "status"}


def inspect_and_sanitize_untrusted_input(text: str, *, source: str = "customer_message") -> dict:
    """Detect prompt-injection patterns and delimit untrusted customer/document content."""
    raw = str(text or "")
    matched = [name for name, pat in _INJECTION_PATTERNS if pat.search(raw)]
    cleaned = re.sub(r"</?(?:system|assistant|developer|tool_call|customer_input)>", "", raw, flags=re.IGNORECASE)
    cleaned = cleaned.strip()[:4000]
    risk_level = "high" if len(matched) >= 2 or any(m in ("system_prompt_exfil", "tool_override") for m in matched) else (
        "medium" if matched else "low"
    )
    if matched:
        logger.warning("ai_prompt_injection_signal source=%s risk=%s patterns=%s", source, risk_level, ",".join(matched))
    return {
        "sanitized_text": f"<customer_input>\n{cleaned}\n</customer_input>",
        "risk_level": risk_level,
        "detected_patterns": matched,
        "blocked": risk_level == "high",
    }


def is_tool_permitted(agent, tool_name: str) -> bool:
    """Enforce explicit AI tool allowlist configured on AIAgent."""
    allowed = list(getattr(agent, "allowed_actions", None) or [])
    if not allowed:
        # Safe read/suggest baseline if admin hasn't opened extra actions
        return tool_name in {"rag_search", "draft_reply", "qualify_lead", "recommend_next_action"}
    return tool_name in allowed


def filter_permitted_lead_updates(agent, proposed_fields: dict) -> dict:
    """Block AI from overwriting protected contact/ownership fields."""
    blocked = set(DEFAULT_PROTECTED_LEAD_FIELDS) | set(getattr(agent, "blocked_fields", None) or [])
    safe_updates = {}
    for k, v in (proposed_fields or {}).items():
        if k not in blocked and v not in (None, ""):
            safe_updates[k] = v
    return safe_updates
