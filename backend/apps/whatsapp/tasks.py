from celery import shared_task
from django.utils import timezone
from .client import MetaWhatsAppCloudClient, WhatsAppAPIError, WhatsAppCredentialsMissingError
from .models import WhatsAppMessage


@shared_task
def retry_failed_whatsapp_messages() -> int:
    """Safely retry transiently failed outbound WhatsApp messages (skipping missing credentials)."""
    failed_msgs = WhatsAppMessage.objects.select_related(
        "conversation", "conversation__phone_number", "conversation__phone_number__account"
    ).filter(direction="outbound", status="failed", retry_count__lt=3).exclude(error_code="awaiting_credentials")

    retried = 0
    for msg in failed_msgs:
        phone_obj = msg.conversation.phone_number
        client = MetaWhatsAppCloudClient(phone_obj.account)
        to_number = msg.conversation.customer_phone.lstrip("+")
        payload = {
            "messaging_product": "whatsapp",
            "to": to_number,
            "type": "text",
            "text": {"body": msg.body},
        }
        msg.retry_count += 1
        try:
            resp = client.send_message(phone_number_id=phone_obj.phone_number_id, payload=payload)
            msg.meta_message_id = ((resp.get("messages") or [{}])[0]).get("id", "")
            msg.status = "sent"
            msg.sent_at = timezone.now()
            msg.error_message = ""
        except (WhatsAppCredentialsMissingError, WhatsAppAPIError) as exc:
            msg.error_message = str(exc)
        msg.save()
        retried += 1
    return retried
