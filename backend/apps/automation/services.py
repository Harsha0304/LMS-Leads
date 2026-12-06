from datetime import timedelta
import ipaddress
import socket
from urllib.parse import urlparse
import requests
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.ai_engine.providers import AIBudgetExceededError, AICredentialsMissingError, AIProviderRequestError
from apps.ai_engine.services import analyze_and_score_lead, calculate_ai_lead_score
from apps.assignment.services import auto_assign_lead
from apps.audit_logs.services import record_audit_log
from apps.billing.services import consume_automation_quota
from apps.compliance.services import can_place_voice_call, can_send_whatsapp
from apps.followups.models import FollowUpTask
from apps.notifications.services import create_notification
from apps.whatsapp.models import WhatsAppConversation, WhatsAppPhoneNumber, WhatsAppTemplate
from apps.whatsapp.services import get_or_create_conversation, send_whatsapp_message
from .models import AutomationExecution, AutomationRule

WORKFLOW_TEMPLATES = [
    {
        "code": "instant_qualification_sla",
        "name": "Instant AI Qualification + WhatsApp + 2h Follow-up",
        "category": "Lead Intake",
        "trigger_event": "lead_created",
        "description": "AI qualifies new leads, branches on score >= 50, sends approved WhatsApp intro, and creates SLA follow-up.",
        "actions": [
            {"id": "step_1", "type": "ai_score_and_summary", "label": "AI Score & Summarize"},
            {"id": "step_2", "type": "condition", "label": "Score >= 50?", "field": "qualification_score", "operator": ">=", "value": 50},
            {"id": "step_3", "type": "send_whatsapp_template", "label": "Send Approved WhatsApp"},
            {"id": "step_4", "type": "create_followup", "label": "Schedule 2h Follow-up", "hours": 2},
        ],
    },
    {
        "code": "hot_lead_approval_gate",
        "name": "High-Value Deal Manager Approval + Webhook CRM Sync",
        "category": "Governance",
        "trigger_event": "lead_qualified",
        "description": "Assigns round-robin owner, requests Sales Manager approval, then notifies owner.",
        "actions": [
            {"id": "step_1", "type": "assign_lead", "label": "Round-Robin Assign AE"},
            {"id": "step_2", "type": "human_approval", "label": "Manager Deal Approval"},
            {"id": "step_3", "type": "notify_owner", "label": "Notify AE Approved"},
        ],
    },
    {
        "code": "missed_call_delayed_recovery",
        "name": "Missed Call 15-Min Delay + WhatsApp Recovery",
        "category": "Recovery",
        "trigger_event": "call_missed",
        "description": "Waits 15 minutes after a missed call before checking compliance and sending callback WhatsApp template.",
        "actions": [
            {"id": "step_1", "type": "delay", "label": "Wait 15 Minutes", "delay_minutes": 15},
            {"id": "step_2", "type": "send_whatsapp_template", "label": "Send Callback Template"},
            {"id": "step_3", "type": "create_followup", "label": "Callback Follow-up", "hours": 1},
        ],
    },
]


def is_safe_webhook_url(url: str) -> tuple[bool, str]:
    """Validate webhook URL against SSRF by blocking private, loopback, link-local, and metadata hosts."""
    if not url:
        return False, "Missing URL."
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "Malformed URL."
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        return False, "Only http/https URLs with valid hostname are allowed."
    host = parsed.hostname.lower()
    if host in ("localhost", "metadata.google.internal") or host.endswith(".local"):
        return False, f"Blocked local/internal host '{host}'."
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        return False, f"Unable to resolve host '{host}'."
    for info in infos:
        ip_str = info[4][0].split("%")[0]
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            return False, f"SSRF protection blocked non-public IP '{ip_str}'."
    return True, "safe"


def _evaluate_condition(lead, action: dict) -> bool:
    if lead is None:
        return False
    field = str(action.get("field") or "qualification_score")
    op = str(action.get("operator") or ">=")
    target = action.get("value", 0)
    if field.startswith("custom_data."):
        actual = (lead.custom_data or {}).get(field.split(".", 1)[1])
    else:
        actual = getattr(lead, field, None)
    try:
        if op in (">=", ">", "<=", "<"):
            a_num = float(actual or 0)
            t_num = float(target or 0)
            return {">=": a_num >= t_num, ">": a_num > t_num, "<=": a_num <= t_num, "<": a_num < t_num}[op]
        if op == "==":
            return str(actual or "").lower() == str(target or "").lower()
        if op == "!=":
            return str(actual or "").lower() != str(target or "").lower()
        if op == "contains":
            return str(target or "").lower() in str(actual or "").lower()
    except (TypeError, ValueError):
        return False
    return False


def execute_automation_rule(
    *,
    rule: AutomationRule,
    lead,
    idempotency_key: str,
    payload: dict | None = None,
) -> AutomationExecution | None:
    """Execute an automation rule idempotently, enforcing tenant quota and capturing per-step results."""
    if not rule.is_active:
        return None

    existing = AutomationExecution.objects.filter(rule=rule, idempotency_key=idempotency_key).first()
    if existing:
        return existing

    consume_automation_quota(project=rule.project)

    try:
        with transaction.atomic():
            execution = AutomationExecution.objects.create(
                organization=rule.organization,
                project=rule.project,
                rule=rule,
                lead=lead,
                idempotency_key=idempotency_key,
                trigger_payload=payload or {},
                status="running",
                started_at=timezone.now(),
            )
    except IntegrityError:
        return AutomationExecution.objects.filter(rule=rule, idempotency_key=idempotency_key).first()

    return _run_execution_steps(execution)


def _run_execution_steps(execution: AutomationExecution) -> AutomationExecution:
    lead = execution.lead
    rule = execution.rule
    steps_log = list(execution.step_results or [])
    actions = list(rule.actions or [])
    start_idx = int(execution.next_step_index or 0)

    try:
        for idx in range(start_idx, len(actions)):
            action = actions[idx]
            action_cfg = action if isinstance(action, dict) else {"type": str(action)}
            action_name = action_cfg.get("type", "")

            if action_name == "condition":
                passed = _evaluate_condition(lead, action_cfg)
                steps_log.append(
                    {
                        "step": idx,
                        "action": "condition",
                        "field": action_cfg.get("field"),
                        "passed": passed,
                        "status": "true_branch" if passed else "false_branch_stopped",
                    }
                )
                if not passed:
                    break

            elif action_name == "delay":
                delay_min = max(1, int(action_cfg.get("delay_minutes") or 15))
                resume_at = timezone.now() + timedelta(minutes=delay_min)
                steps_log.append({"step": idx, "action": "delay", "delay_minutes": delay_min, "resume_at": resume_at.isoformat(), "status": "scheduled"})
                execution.step_results = steps_log
                execution.next_step_index = idx + 1
                execution.scheduled_resume_at = resume_at
                execution.status = "scheduled_delay"
                execution.save(update_fields=["step_results", "next_step_index", "scheduled_resume_at", "status", "updated_at"])
                return execution

            elif action_name == "human_approval":
                steps_log.append({"step": idx, "action": "human_approval", "status": "awaiting_approval"})
                execution.step_results = steps_log
                execution.next_step_index = idx + 1
                execution.status = "awaiting_approval"
                execution.save(update_fields=["step_results", "next_step_index", "status", "updated_at"])
                if lead and lead.owner:
                    create_notification(
                        user=lead.owner,
                        organization=rule.organization,
                        project=rule.project,
                        notification_type="system",
                        title=f"Approval Needed: {rule.name}",
                        message=f"Workflow step requires human approval for lead {lead.full_name}.",
                        entity_type="AutomationExecution",
                        entity_id=str(execution.id),
                    )
                return execution

            elif action_name == "ai_score_and_summary" and lead:
                try:
                    analyze_and_score_lead(lead=lead)
                    steps_log.append({"step": idx, "action": action_name, "status": "ok"})
                except (AICredentialsMissingError, AIBudgetExceededError, AIProviderRequestError) as exc:
                    calculate_ai_lead_score(lead=lead)
                    steps_log.append({"step": idx, "action": action_name, "status": "fallback_rule_scored", "detail": str(exc)})

            elif action_name == "assign_lead" and lead:
                updated_lead = auto_assign_lead(lead=lead)
                steps_log.append(
                    {
                        "step": idx,
                        "action": action_name,
                        "status": "ok" if updated_lead.owner else "no_assignee",
                        "owner_id": str(updated_lead.owner_id) if updated_lead.owner_id else None,
                    }
                )

            elif action_name == "send_whatsapp_template" and lead:
                allowed, reason = can_send_whatsapp(project=rule.project, lead=lead)
                if not allowed:
                    steps_log.append({"step": idx, "action": action_name, "status": "skipped_compliance", "reason": reason})
                else:
                    phone_obj = WhatsAppPhoneNumber.objects.filter(project=rule.project, is_active=True).first()
                    tpl = WhatsAppTemplate.objects.filter(project=rule.project, status="APPROVED").first()
                    if phone_obj and tpl and lead.phone:
                        conv = get_or_create_conversation(phone_number=phone_obj, lead=lead)
                        msg = send_whatsapp_message(
                            conversation=conv,
                            message_type="template",
                            template=tpl,
                            template_params={"1": lead.full_name},
                            sender_type="system",
                        )
                        steps_log.append({"step": idx, "action": action_name, "status": msg.status})
                    else:
                        steps_log.append({"step": idx, "action": action_name, "status": "skipped_unconfigured"})

            elif action_name == "check_voice_call_eligibility" and lead:
                allowed, reason = can_place_voice_call(project=rule.project, lead=lead)
                steps_log.append({"step": idx, "action": action_name, "allowed": allowed, "reason": reason})

            elif action_name == "create_followup" and lead:
                hours = int(action_cfg.get("hours") or 2)
                FollowUpTask.objects.create(
                    organization=rule.organization,
                    project=rule.project,
                    lead=lead,
                    assigned_to=lead.owner,
                    title=f"Automated Follow-up: {lead.full_name}",
                    description=f"Triggered by automation rule '{rule.name}'.",
                    due_at=timezone.now() + timedelta(hours=hours),
                    reminder_at=timezone.now() + timedelta(hours=max(1, hours - 1)),
                    status="pending",
                )
                steps_log.append({"step": idx, "action": action_name, "status": "ok"})

            elif action_name == "notify_owner" and lead and lead.owner:
                create_notification(
                    user=lead.owner,
                    organization=rule.organization,
                    project=rule.project,
                    notification_type="system",
                    title=f"Automation Alert: {lead.full_name}",
                    message=f"Workflow '{rule.name}' completed for {lead.full_name}.",
                    entity_type="Lead",
                    entity_id=str(lead.id),
                )
                steps_log.append({"step": idx, "action": action_name, "status": "ok"})

            elif action_name == "human_takeover" and lead:
                WhatsAppConversation.objects.filter(lead=lead, project=rule.project).update(
                    human_takeover=True, ai_mode="off"
                )
                steps_log.append({"step": idx, "action": action_name, "status": "ok"})

            elif action_name == "http_webhook":
                url = str(action_cfg.get("url") or "").strip()
                safe, reason = is_safe_webhook_url(url)
                if not safe:
                    steps_log.append({"step": idx, "action": action_name, "status": "blocked_ssrf", "reason": reason})
                else:
                    body = {
                        "event": rule.trigger_event,
                        "rule": rule.name,
                        "lead_id": str(lead.id) if lead else None,
                        "lead_name": lead.full_name if lead else None,
                    }
                    resp = requests.post(url, json=body, timeout=8)
                    steps_log.append({"step": idx, "action": action_name, "status": "ok" if resp.ok else "http_error", "http_status": resp.status_code})

            execution.next_step_index = idx + 1

        execution.step_results = steps_log
        execution.status = "completed"
        execution.error_message = ""
        execution.completed_at = timezone.now()
        execution.save()

        record_audit_log(
            organization=rule.organization,
            project=rule.project,
            action="automation.executed",
            entity_type="AutomationExecution",
            entity_id=str(execution.id),
            metadata={"rule": rule.name, "trigger": rule.trigger_event},
        )
    except Exception as exc:
        execution.step_results = steps_log
        execution.status = "failed"
        execution.error_message = str(exc)
        execution.save()

    return execution


def dispatch_automation_trigger(*, project, trigger_event: str, lead=None, idempotency_suffix: str = "", payload: dict | None = None) -> list[AutomationExecution]:
    rules = AutomationRule.objects.filter(project=project, trigger_event=trigger_event, is_active=True)
    executions = []
    for rule in rules:
        key = f"{trigger_event}:{lead.id if lead else 'none'}:{idempotency_suffix or 'default'}"
        ex = execute_automation_rule(rule=rule, lead=lead, idempotency_key=key, payload=payload)
        if ex:
            executions.append(ex)
    return executions
