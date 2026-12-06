import hashlib
import hmac
import requests
from django.utils import timezone
from apps.common.encryption import decrypt_secret


class WhatsAppCredentialsMissingError(Exception):
    pass


class WhatsAppAPIError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        super().__init__(message)
        self.error_code = error_code


class MetaWhatsAppCloudClient:
    """Official Meta WhatsApp Business Platform Cloud API HTTP client."""

    def __init__(self, account):
        self.account = account

    def get_access_token(self) -> str:
        return decrypt_secret(self.account.encrypted_access_token)

    def get_app_secret(self) -> str:
        return decrypt_secret(self.account.encrypted_app_secret)

    def verify_webhook_signature(self, raw_body: bytes, signature_header: str) -> bool:
        secret = self.get_app_secret()
        if not secret or not signature_header:
            return False
        provided = signature_header.replace("sha256=", "").strip()
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, provided)

    def test_connection(self) -> dict:
        token = self.get_access_token()
        if not token or not self.account.waba_id:
            self.account.status = "awaiting_credentials"
            self.account.last_health_check_at = timezone.now()
            self.account.save(update_fields=["status", "last_health_check_at", "updated_at"])
            raise WhatsAppCredentialsMissingError("Access token and WABA ID are required to test connection.")

        version = self.account.graph_api_version or "v22.0"
        url = f"https://graph.facebook.com/{version}/{self.account.waba_id}"
        try:
            resp = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=15)
            self.account.last_health_check_at = timezone.now()
            if resp.status_code == 401:
                self.account.status = "token_expired"
                self.account.last_error = "Access token expired or invalid."
                self.account.save(update_fields=["status", "last_error", "last_health_check_at", "updated_at"])
                raise WhatsAppAPIError(self.account.last_error, error_code="401")
            if resp.status_code >= 400:
                self.account.status = "error"
                self.account.last_error = resp.text[:300]
                self.account.save(update_fields=["status", "last_error", "last_health_check_at", "updated_at"])
                raise WhatsAppAPIError(self.account.last_error, error_code=str(resp.status_code))
            self.account.status = "connected"
            self.account.last_error = ""
            self.account.save(update_fields=["status", "last_error", "last_health_check_at", "updated_at"])
            return resp.json()
        except requests.RequestException as exc:
            self.account.status = "error"
            self.account.last_error = str(exc)
            self.account.last_health_check_at = timezone.now()
            self.account.save(update_fields=["status", "last_error", "last_health_check_at", "updated_at"])
            raise WhatsAppAPIError(str(exc)) from exc

    def send_message(self, *, phone_number_id: str, payload: dict) -> dict:
        token = self.get_access_token()
        if not token:
            raise WhatsAppCredentialsMissingError("Meta Cloud API access token is not configured.")
        version = self.account.graph_api_version or "v22.0"
        url = f"https://graph.facebook.com/{version}/{phone_number_id}/messages"
        try:
            resp = requests.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=15,
            )
            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err_obj = data.get("error") or {}
                code = str(err_obj.get("code") or resp.status_code)
                msg = err_obj.get("message") or resp.text[:300]
                if resp.status_code == 401:
                    self.account.status = "token_expired"
                    self.account.save(update_fields=["status", "updated_at"])
                raise WhatsAppAPIError(msg, error_code=code)
            return data
        except requests.RequestException as exc:
            raise WhatsAppAPIError(str(exc)) from exc
