from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.activities.models import Activity
from apps.ai_engine.models import AIAgent, AILeadAnalysis
from apps.ai_engine.providers import AIBudgetExceededError, AICredentialsMissingError, AIProviderRequestError
from apps.ai_engine.services import calculate_ai_lead_score, generate_grounded_agent_reply
from apps.audit_logs.services import record_audit_log
from apps.common.utils import normalize_phone
from apps.compliance.services import can_send_whatsapp, get_or_create_preference, record_opt_out
from apps.lead_sources.models import LeadSource
from apps.leads.models import Lead
from apps.leads.services import create_lead_record
from apps.notifications.services import create_notification
from .client import MetaWhatsAppCloudClient, WhatsAppAPIError, WhatsAppCredentialsMissingError
from .models import (
    WhatsAppConversation,
    WhatsAppMessage,
    WhatsAppPhoneNumber,
    WhatsAppTemplate,
)

STOP_KEYWORDS = {"stop", "unsubscribe", "opt out", "optout", "cancel", "do not message", "dnd"}


def get_or_create_conversation(*, phone_number: WhatsAppPhoneNumber, lead: Lead) -> WhatsAppConversation:
    conv, created = WhatsAppConversation.objects.get_or_create(
        phone_number=phone_number,
        lead=lead,
        defaults={
            "organization": phone_number.organization,
            "project": phone_number.project,
            "assigned_to": lead.owner,
            "customer_phone": lead.phone,
            "customer_name": lead.full_name,
        },
    )
    if created:
        # Inherit default WhatsApp AI agent operating mode if configured on project
        wa_agent = AIAgent.objects.filter(
            project=phone_number.project, agent_type="whatsapp_support", is_active=True
        ).first()
        if wa_agent:
            conv.ai_mode = wa_agent.operating_mode
            conv.save(update_fields=["ai_mode"])
    return conv


def send_whatsapp_message(
    *,
    conversation: WhatsAppConversation,
    body: str = "",
    message_type: str = "text",
    template: WhatsAppTemplate | None = None,
    template_params: dict | None = None,
    media_url: str = "",
    media_filename: str = "",
    sender_type: str = "human_agent",
    sender_user=None,
    request=None,
) -> WhatsAppMessage:
    """Send an outbound WhatsApp message enforcing opt-in, suppression, and Meta 24h policy."""
    allowed, reason = can_send_whatsapp(project=conversation.project, lead=conversation.lead, phone=conversation.customer_phone)
    if not allowed:
        raise ValidationError({"compliance": reason})

    if message_type != "template" and not conversation.is_within_service_window():
        raise ValidationError(
            {
                "policy": "Outside the 24-hour Meta customer service window. Only an APPROVED WhatsApp template message may be sent."
            }
        )

    if message_type == "template":
        if not template or template.status != "APPROVED":
            raise ValidationError({"template": "An APPROVED WhatsApp template is required."})
        if template.project_id != conversation.project_id:
            raise ValidationError({"template": "Template does not belong to this project."})

    phone_obj = conversation.phone_number
    to_number = normalize_phone(conversation.customer_phone).lstrip("+")
    if not to_number:
        raise ValidationError({"customer_phone": "Lead does not have a valid phone number."})

    if message_type == "template" and template:
        params_list = [{"type": "text", "text": str(v)} for v in (template_params or {}).values()]
        api_payload = {
            "messaging_product": "whatsapp",
            "to": to_number,
            "type": "template",
            "template": {
                "name": template.name,
                "language": {"code": template.language},
                "components": [{"type": "body", "parameters": params_list}] if params_list else [],
            },
        }
        rendered_body = body or template.body_text or f"[Template: {template.name}]"
    elif message_type in ("image", "document") and media_url:
        media_block = {"link": media_url}
        if body:
            media_block["caption"] = body
        if message_type == "document" and media_filename:
            media_block["filename"] = media_filename
        api_payload = {
            "messaging_product": "whatsapp",
            "to": to_number,
            "type": message_type,
            message_type: media_block,
        }
        rendered_body = body or f"[{message_type.title()}: {media_filename or media_url}]"
    else:
        if not body.strip():
            raise ValidationError({"body": "Message text cannot be empty."})
        api_payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_number,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        rendered_body = body

    msg = WhatsAppMessage.objects.create(
        organization=conversation.organization,
        project=conversation.project,
        conversation=conversation,
        sender_type=sender_type,
        sender_user=sender_user,
        direction="outbound",
        message_type=message_type,
        body=rendered_body,
        template_name=template.name if template else "",
        template_params=template_params or {},
        media_url=media_url,
        media_filename=media_filename,
        status="queued",
    )

    client = MetaWhatsAppCloudClient(phone_obj.account)
    try:
        resp_data = client.send_message(phone_number_id=phone_obj.phone_number_id, payload=api_payload)
        meta_id = ((resp_data.get("messages") or [{}])[0]).get("id", "")
        now = timezone.now()
        msg.meta_message_id = meta_id
        msg.status = "sent"
        msg.sent_at = now
        msg.save(update_fields=["meta_message_id", "status", "sent_at", "updated_at"])
    except WhatsAppCredentialsMissingError as exc:
        msg.status = "failed"
        msg.error_code = "awaiting_credentials"
        msg.error_message = str(exc)
        msg.save(update_fields=["status", "error_code", "error_message", "updated_at"])
    except WhatsAppAPIError as exc:
        msg.status = "failed"
        msg.error_code = exc.error_code
        msg.error_message = str(exc)
        msg.save(update_fields=["status", "error_code", "error_message", "updated_at"])

    conversation.last_message_at = timezone.now()
    conversation.last_message_preview = rendered_body[:255]
    conversation.save(update_fields=["last_message_at", "last_message_preview", "updated_at"])

    Activity.objects.create(
        organization=conversation.organization,
        project=conversation.project,
        lead=conversation.lead,
        actor=sender_user,
        activity_type="other",
        subject=f"WhatsApp Outbound ({sender_type})",
        description=rendered_body,
        outcome=f"Status: {msg.status}",
    )

    record_audit_log(
        actor=sender_user,
        organization=conversation.organization,
        project=conversation.project,
        action="whatsapp.message_sent",
        entity_type="WhatsAppMessage",
        entity_id=str(msg.id),
        request=request,
        metadata={"status": msg.status, "message_type": message_type},
    )
    return msg


def suggest_ai_reply_for_conversation(conversation: WhatsAppConversation) -> dict:
    """Generate an AI Assist reply suggestion grounded in project knowledge."""
    wa_agent = (
        AIAgent.objects.filter(project=conversation.project, agent_type="whatsapp_support", is_active=True).first()
        or AIAgent.objects.filter(project=conversation.project, is_active=True).first()
    )
    recent_msgs = list(conversation.messages.order_by("-created_at")[:8])
    recent_msgs.reverse()
    last_inbound = next((m.body for m in reversed(recent_msgs) if m.direction == "inbound"), "")
    history = [
        {"role": "user" if m.direction == "inbound" else "assistant", "content": m.body}
        for m in recent_msgs[:-1]
    ]
    return generate_grounded_agent_reply(
        organization=conversation.organization,
        project=conversation.project,
        user_message=last_inbound or "Hello, please assist this customer.",
        agent=wa_agent,
        lead=conversation.lead,
        conversation_history=history,
        operation="whatsapp_reply",
    )


@transaction.atomic
def process_meta_webhook_payload(payload: dict) -> dict:
    """Process inbound messages and delivery status updates from Meta Cloud API webhook."""
    processed_messages = 0
    processed_statuses = 0

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value") or {}
            metadata = value.get("metadata") or {}
            phone_number_id = metadata.get("phone_number_id")
            phone_obj = (
                WhatsAppPhoneNumber.objects.select_related("account", "project", "organization")
                .filter(phone_number_id=phone_number_id, is_active=True)
                .first()
            )
            if not phone_obj:
                continue

            contacts_map = {
                c.get("wa_id"): (c.get("profile") or {}).get("name", "")
                for c in value.get("contacts", [])
            }

            # 1. Process Inbound Messages
            for msg_obj in value.get("messages", []):
                meta_msg_id = msg_obj.get("id", "")
                if meta_msg_id and WhatsAppMessage.objects.filter(meta_message_id=meta_msg_id).exists():
                    continue

                from_raw = msg_obj.get("from", "")
                norm_from = normalize_phone(f"+{from_raw.lstrip('+')}")
                sender_name = contacts_map.get(from_raw) or f"WhatsApp {norm_from}"
                msg_type = msg_obj.get("type", "text")
                body = ""
                if msg_type == "text":
                    body = (msg_obj.get("text") or {}).get("body", "")
                elif msg_type == "button":
                    body = (msg_obj.get("button") or {}).get("text", "")
                elif msg_type == "interactive":
                    inter = msg_obj.get("interactive") or {}
                    body = (inter.get("button_reply") or inter.get("list_reply") or {}).get("title", "")
                else:
                    body = f"[{msg_type} attachment received]"

                # Match or create Lead within project
                lead = Lead.objects.filter(
                    project=phone_obj.project, normalized_phone=norm_from, is_archived=False
                ).first()
                if not lead:
                    wa_source = LeadSource.objects.filter(project=phone_obj.project, code="whatsapp").first()
                    lead = create_lead_record(
                        project=phone_obj.project,
                        validated_data={
                            "full_name": sender_name,
                            "phone": norm_from,
                            "lead_source": wa_source,
                            "consent_given": True,
                            "consent_timestamp": timezone.now(),
                            "consent_text": "Inbound WhatsApp customer initiation",
                        },
                        actor=None,
                        enforce_required_custom=False,
                        auto_assign=True,
                    )

                pref = get_or_create_preference(lead)
                if not pref.whatsapp_opt_in and body.strip().lower() not in STOP_KEYWORDS:
                    pref.whatsapp_opt_in = True
                    pref.whatsapp_opt_in_at = timezone.now()
                    pref.save(update_fields=["whatsapp_opt_in", "whatsapp_opt_in_at"])

                conv = get_or_create_conversation(phone_number=phone_obj, lead=lead)
                now = timezone.now()
                WhatsAppMessage.objects.create(
                    organization=phone_obj.organization,
                    project=phone_obj.project,
                    conversation=conv,
                    sender_type="customer",
                    direction="inbound",
                    message_type=msg_type if msg_type in {"text", "image", "document", "audio", "interactive"} else "text",
                    body=body,
                    meta_message_id=meta_msg_id,
                    status="delivered",
                    delivered_at=now,
                )
                conv.last_inbound_at = now
                conv.last_message_at = now
                conv.last_message_preview = body[:255]
                conv.unread_count += 1
                conv.status = "open"
                conv.save(
                    update_fields=[
                        "last_inbound_at",
                        "last_message_at",
                        "last_message_preview",
                        "unread_count",
                        "status",
                        "updated_at",
                    ]
                )
                processed_messages += 1

                # Opt-out handling (STOP / UNSUBSCRIBE)
                if body.strip().lower() in STOP_KEYWORDS:
                    record_opt_out(
                        organization=phone_obj.organization,
                        project=phone_obj.project,
                        lead=lead,
                        phone=norm_from,
                        channel="whatsapp",
                        reason="user_stop",
                        notes=f"Inbound keyword: {body}",
                    )
                    conv.human_takeover = True
                    conv.ai_mode = "off"
                    conv.save(update_fields=["human_takeover", "ai_mode"])
                    continue

                # AI AUTO response when enabled & not taken over by a human
                if conv.ai_mode == "auto" and not conv.human_takeover:
                    try:
                        ai_out = suggest_ai_reply_for_conversation(conv)
                        if ai_out.get("escalate_to_human") or ai_out.get("intent") in ("complaint", "do_not_contact"):
                            conv.human_takeover = True
                            conv.save(update_fields=["human_takeover"])
                            if conv.assigned_to:
                                create_notification(
                                    user=conv.assigned_to,
                                    organization=conv.organization,
                                    project=conv.project,
                                    notification_type="system",
                                    title=f"WhatsApp Handover Required: {lead.full_name}",
                                    message=ai_out.get("escalation_reason") or "Customer requested human assistance.",
                                    entity_type="WhatsAppConversation",
                                    entity_id=str(conv.id),
                                )
                        else:
                            # Update AI analysis if extraction present
                            ext = ai_out.get("extracted") or {}
                            analysis, _ = AILeadAnalysis.objects.update_or_create(
                                lead=lead,
                                defaults={
                                    "organization": lead.organization,
                                    "project": lead.project,
                                    "requirement": ext.get("requirement", ""),
                                    "budget": ext.get("budget", ""),
                                    "timeline": ext.get("timeline", ""),
                                    "location": ext.get("location", ""),
                                    "intent": ai_out.get("intent", "needs_info"),
                                    "recommended_reply": ai_out.get("reply", ""),
                                    "source_references": ai_out.get("source_references", []),
                                },
                            )
                            calculate_ai_lead_score(lead=lead, analysis=analysis)
                            if ai_out.get("reply"):
                                send_whatsapp_message(
                                    conversation=conv,
                                    body=ai_out["reply"],
                                    message_type="text",
                                    sender_type="ai_agent",
                                )
                    except (AICredentialsMissingError, AIBudgetExceededError, AIProviderRequestError):
                        pass

            # 2. Process Delivery / Read / Failed Status Updates
            for st_obj in value.get("statuses", []):
                meta_id = st_obj.get("id", "")
                new_status = st_obj.get("status", "")
                msg = WhatsAppMessage.objects.filter(meta_message_id=meta_id).first()
                if not msg:
                    continue
                now = timezone.now()
                if new_status == "sent":
                    msg.status = "sent"
                    msg.sent_at = msg.sent_at or now
                elif new_status == "delivered":
                    msg.status = "delivered"
                    msg.delivered_at = msg.delivered_at or now
                elif new_status == "read":
                    msg.status = "read"
                    msg.read_at = msg.read_at or now
                elif new_status == "failed":
                    msg.status = "failed"
                    errs = st_obj.get("errors") or [{}]
                    msg.error_code = str(errs[0].get("code", ""))
                    msg.error_message = str(errs[0].get("title") or errs[0].get("message") or "Delivery failed")
                msg.save()
                processed_statuses += 1

    return {"processed_messages": processed_messages, "processed_statuses": processed_statuses}
