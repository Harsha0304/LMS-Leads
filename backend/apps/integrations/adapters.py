import hashlib
import hmac
import json
from abc import ABC, abstractmethod
from django.utils import timezone
from apps.common.encryption import decrypt_secret
from apps.lead_sources.models import LeadSource
from apps.leads.services import create_lead_record


class BaseIntegrationAdapter(ABC):
    """Base provider adapter interface for external lead & marketing integrations."""

    provider_code: str = ""
    required_credential_keys: tuple[str, ...] = ()

    def __init__(self, connection):
        self.connection = connection

    def get_credentials(self) -> dict:
        raw = decrypt_secret(self.connection.encrypted_credentials)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def has_required_credentials(self) -> bool:
        creds = self.get_credentials()
        if not self.required_credential_keys:
            return True
        return all(bool(creds.get(k)) for k in self.required_credential_keys)

    def verify_signature(self, raw_body: bytes, signature_header: str) -> bool:
        creds = self.get_credentials()
        secret = creds.get("webhook_secret", "")
        if not secret:
            return False
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        provided = (signature_header or "").replace("sha256=", "").strip()
        return hmac.compare_digest(expected, provided)

    @abstractmethod
    def parse_inbound_lead(self, payload: dict) -> dict:
        """Transform provider payload into standard lead creation fields."""


class WebsiteFormsAdapter(BaseIntegrationAdapter):
    provider_code = "website_forms"
    required_credential_keys = ()

    def parse_inbound_lead(self, payload: dict) -> dict:
        return {
            "full_name": payload.get("full_name") or payload.get("name") or "Website Lead",
            "phone": payload.get("phone", ""),
            "email": payload.get("email", ""),
            "company": payload.get("company", ""),
            "notes": payload.get("notes", ""),
            "utm_source": payload.get("utm_source", ""),
            "utm_medium": payload.get("utm_medium", ""),
            "utm_campaign": payload.get("utm_campaign", ""),
        }


class MetaLeadAdsAdapter(BaseIntegrationAdapter):
    provider_code = "meta_lead_ads"
    required_credential_keys = ("app_secret", "page_access_token", "webhook_secret")

    def parse_inbound_lead(self, payload: dict) -> dict:
        field_data = {item.get("name"): (item.get("values") or [""])[0] for item in payload.get("field_data", [])}
        return {
            "full_name": field_data.get("full_name") or payload.get("full_name") or "Meta Lead",
            "phone": field_data.get("phone_number") or payload.get("phone", ""),
            "email": field_data.get("email") or payload.get("email", ""),
            "company": field_data.get("company_name") or payload.get("company", ""),
            "utm_source": "meta",
            "utm_medium": "paid_social",
            "utm_campaign": payload.get("campaign_name", ""),
        }


class GoogleAdsAdapter(BaseIntegrationAdapter):
    provider_code = "google_ads"
    required_credential_keys = ("webhook_secret",)

    def parse_inbound_lead(self, payload: dict) -> dict:
        cols = {c.get("column_id"): c.get("string_value", "") for c in payload.get("user_column_data", [])}
        return {
            "full_name": cols.get("FULL_NAME") or payload.get("full_name") or "Google Ads Lead",
            "phone": cols.get("PHONE_NUMBER") or payload.get("phone", ""),
            "email": cols.get("EMAIL") or payload.get("email", ""),
            "company": cols.get("COMPANY_NAME") or payload.get("company", ""),
            "utm_source": "google",
            "utm_medium": "cpc",
            "utm_campaign": payload.get("campaign_id", ""),
        }


class WhatsAppAdapter(BaseIntegrationAdapter):
    provider_code = "whatsapp"
    required_credential_keys = ("phone_number_id", "access_token", "webhook_secret")

    def parse_inbound_lead(self, payload: dict) -> dict:
        return {
            "full_name": payload.get("profile_name") or payload.get("full_name") or "WhatsApp Contact",
            "phone": payload.get("from") or payload.get("phone", ""),
            "email": payload.get("email", ""),
            "notes": payload.get("message_body", ""),
            "utm_source": "whatsapp",
            "utm_medium": "messaging",
        }


class EmailProviderAdapter(BaseIntegrationAdapter):
    provider_code = "email"
    required_credential_keys = ("api_key", "webhook_secret")

    def parse_inbound_lead(self, payload: dict) -> dict:
        return {
            "full_name": payload.get("from_name") or payload.get("full_name") or "Email Inquiry",
            "email": payload.get("from_email") or payload.get("email", ""),
            "phone": payload.get("phone", ""),
            "notes": payload.get("subject", ""),
            "utm_source": "email",
        }


class RestApiAdapter(BaseIntegrationAdapter):
    provider_code = "rest_api"
    required_credential_keys = ("webhook_secret",)

    def parse_inbound_lead(self, payload: dict) -> dict:
        return {
            "full_name": payload.get("full_name") or "API Lead",
            "phone": payload.get("phone", ""),
            "email": payload.get("email", ""),
            "company": payload.get("company", ""),
            "notes": payload.get("notes", ""),
            "utm_source": payload.get("utm_source", "api"),
            "utm_medium": payload.get("utm_medium", ""),
            "utm_campaign": payload.get("utm_campaign", ""),
        }


ADAPTER_REGISTRY = {
    "website_forms": WebsiteFormsAdapter,
    "meta_lead_ads": MetaLeadAdsAdapter,
    "google_ads": GoogleAdsAdapter,
    "whatsapp": WhatsAppAdapter,
    "email": EmailProviderAdapter,
    "rest_api": RestApiAdapter,
}


def get_adapter(connection) -> BaseIntegrationAdapter:
    cls = ADAPTER_REGISTRY.get(connection.provider, RestApiAdapter)
    return cls(connection)


def process_webhook_event(event) -> None:
    """Execute inbound webhook payload through provider adapter into Lead creation."""
    connection = event.connection
    adapter = get_adapter(connection)
    try:
        lead_fields = adapter.parse_inbound_lead(event.payload)
        if not lead_fields.get("phone") and not lead_fields.get("email"):
            raise ValueError("Inbound payload missing both email and phone.")

        source_code = "api" if connection.provider == "rest_api" else connection.provider.replace("_forms", "").replace("_lead_ads", "_ads")
        lead_source = LeadSource.objects.filter(project=connection.project, code=source_code).first()

        lead = create_lead_record(
            project=connection.project,
            validated_data={
                **lead_fields,
                "lead_source": lead_source,
            },
            actor=None,
            enforce_required_custom=False,
            auto_assign=True,
        )
        event.status = "processed"
        event.error_message = ""
        event.processed_at = timezone.now()
        event.created_lead_id = lead.id
        event.save(update_fields=["status", "error_message", "processed_at", "created_lead_id", "updated_at"])

        connection.last_synced_at = timezone.now()
        connection.last_error = ""
        connection.save(update_fields=["last_synced_at", "last_error", "updated_at"])
    except Exception as exc:
        event.status = "failed"
        event.error_message = str(exc)
        event.save(update_fields=["status", "error_message", "updated_at"])
        connection.last_error = str(exc)
        connection.status = "error"
        connection.save(update_fields=["last_error", "status", "updated_at"])
