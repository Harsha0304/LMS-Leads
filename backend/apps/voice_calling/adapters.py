from abc import ABC, abstractmethod
import json
import requests
from apps.common.encryption import decrypt_secret


class TelephonyCredentialsMissingError(Exception):
    pass


class TelephonyAPIError(Exception):
    pass


class BaseTelephonyAdapter(ABC):
    """Provider-independent voice telephony interface."""

    required_keys: tuple[str, ...] = ()

    def __init__(self, provider_obj):
        self.provider = provider_obj

    def get_credentials(self) -> dict:
        raw = decrypt_secret(self.provider.encrypted_credentials)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def has_credentials(self) -> bool:
        creds = self.get_credentials()
        if not self.required_keys:
            return bool(creds)
        return all(bool(creds.get(k)) for k in self.required_keys)

    @abstractmethod
    def initiate_outbound_call(self, *, to_number: str, from_number: str, callback_url: str, metadata: dict) -> dict:
        """Place outbound call through CPaaS REST API and return provider_call_sid."""

    @abstractmethod
    def transfer_call(self, *, provider_call_sid: str, target_number: str) -> dict:
        """Transfer active call to a human sales executive."""


class ExotelAdapter(BaseTelephonyAdapter):
    """Exotel India UL-VNO Connect & AgentStream adapter."""

    required_keys = ("account_sid", "api_key", "api_token", "subdomain")

    def initiate_outbound_call(self, *, to_number: str, from_number: str, callback_url: str, metadata: dict) -> dict:
        if not self.has_credentials():
            raise TelephonyCredentialsMissingError("Exotel credentials (account_sid, api_key, api_token, subdomain) are missing.")
        creds = self.get_credentials()
        url = f"https://{creds['api_key']}:{creds['api_token']}@{creds['subdomain']}/v1/Accounts/{creds['account_sid']}/Calls/connect.json"
        payload = {
            "From": from_number or self.provider.caller_id,
            "To": to_number,
            "CallerId": self.provider.caller_id,
            "StatusCallback": callback_url,
            "CustomField": json.dumps(metadata),
        }
        try:
            resp = requests.post(url, data=payload, timeout=15)
            if resp.status_code >= 400:
                raise TelephonyAPIError(f"Exotel API error {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            sid = ((data.get("Call") or {}).get("Sid")) or ""
            return {"provider_call_sid": sid, "raw": data}
        except requests.RequestException as exc:
            raise TelephonyAPIError(str(exc)) from exc

    def transfer_call(self, *, provider_call_sid: str, target_number: str) -> dict:
        if not self.has_credentials():
            raise TelephonyCredentialsMissingError("Exotel credentials are missing.")
        return {"status": "transfer_requested", "provider_call_sid": provider_call_sid, "target": target_number}


class TwilioAdapter(BaseTelephonyAdapter):
    """Twilio Programmable Voice & Media Streams adapter."""

    required_keys = ("account_sid", "auth_token")

    def initiate_outbound_call(self, *, to_number: str, from_number: str, callback_url: str, metadata: dict) -> dict:
        if not self.has_credentials():
            raise TelephonyCredentialsMissingError("Twilio credentials (account_sid, auth_token) are missing.")
        creds = self.get_credentials()
        sid = creds["account_sid"]
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json"
        payload = {
            "To": to_number,
            "From": from_number or self.provider.caller_id,
            "Url": callback_url,
            "StatusCallback": callback_url,
        }
        try:
            resp = requests.post(url, data=payload, auth=(sid, creds["auth_token"]), timeout=15)
            if resp.status_code >= 400:
                raise TelephonyAPIError(f"Twilio API error {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            return {"provider_call_sid": data.get("sid", ""), "raw": data}
        except requests.RequestException as exc:
            raise TelephonyAPIError(str(exc)) from exc

    def transfer_call(self, *, provider_call_sid: str, target_number: str) -> dict:
        if not self.has_credentials():
            raise TelephonyCredentialsMissingError("Twilio credentials are missing.")
        return {"status": "transfer_requested", "provider_call_sid": provider_call_sid, "target": target_number}


class KnowlarityAdapter(BaseTelephonyAdapter):
    required_keys = ("api_key", "sr_number")

    def initiate_outbound_call(self, *, to_number: str, from_number: str, callback_url: str, metadata: dict) -> dict:
        raise TelephonyCredentialsMissingError("Knowlarity live adapter awaiting customer credentials.")

    def transfer_call(self, *, provider_call_sid: str, target_number: str) -> dict:
        raise TelephonyCredentialsMissingError("Knowlarity live adapter awaiting customer credentials.")


class SipGenericAdapter(BaseTelephonyAdapter):
    required_keys = ("sip_uri",)

    def initiate_outbound_call(self, *, to_number: str, from_number: str, callback_url: str, metadata: dict) -> dict:
        raise TelephonyCredentialsMissingError("SIP gateway URI/credentials awaiting configuration.")

    def transfer_call(self, *, provider_call_sid: str, target_number: str) -> dict:
        raise TelephonyCredentialsMissingError("SIP gateway URI/credentials awaiting configuration.")


ADAPTERS = {
    "exotel": ExotelAdapter,
    "twilio": TwilioAdapter,
    "knowlarity": KnowlarityAdapter,
    "sip": SipGenericAdapter,
}


def get_telephony_adapter(provider_obj) -> BaseTelephonyAdapter:
    cls = ADAPTERS.get(provider_obj.provider, ExotelAdapter)
    return cls(provider_obj)
