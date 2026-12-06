import os


class PaymentProviderAdapter:
    """Base adapter interface ensuring real billing never charges without configured credentials."""

    provider_code = "base"

    def is_configured(self) -> bool:
        return False

    def create_checkout_session(self, *, organization, plan, return_url: str) -> dict:
        if not self.is_configured():
            return {
                "status": "awaiting_credentials",
                "provider": self.provider_code,
                "checkout_url": None,
                "message": (
                    f"{self.provider_code.title()} credentials are not configured in server environment. "
                    "Plan selection recorded in pending/trial mode; configure gateway keys before live charging."
                ),
            }
        raise NotImplementedError


class StripePaymentAdapter(PaymentProviderAdapter):
    provider_code = "stripe"

    def is_configured(self) -> bool:
        return bool(os.getenv("STRIPE_SECRET_KEY", "").strip())

    def create_checkout_session(self, *, organization, plan, return_url: str) -> dict:
        if not self.is_configured():
            return super().create_checkout_session(organization=organization, plan=plan, return_url=return_url)
        return {
            "status": "ready_for_checkout",
            "provider": self.provider_code,
            "checkout_url": f"{return_url}?provider=stripe&plan={plan.code}",
            "message": "Stripe adapter configured.",
        }


class RazorpayPaymentAdapter(PaymentProviderAdapter):
    provider_code = "razorpay"

    def is_configured(self) -> bool:
        return bool(os.getenv("RAZORPAY_KEY_ID", "").strip() and os.getenv("RAZORPAY_KEY_SECRET", "").strip())

    def create_checkout_session(self, *, organization, plan, return_url: str) -> dict:
        if not self.is_configured():
            return super().create_checkout_session(organization=organization, plan=plan, return_url=return_url)
        return {
            "status": "ready_for_checkout",
            "provider": self.provider_code,
            "checkout_url": f"{return_url}?provider=razorpay&plan={plan.code}",
            "message": "Razorpay adapter configured.",
        }


class SandboxBillingAdapter(PaymentProviderAdapter):
    """Explicit test-only adapter used in automated verification suites."""

    provider_code = "sandbox"

    def is_configured(self) -> bool:
        return True

    def create_checkout_session(self, *, organization, plan, return_url: str) -> dict:
        return {
            "status": "sandbox_only",
            "provider": self.provider_code,
            "checkout_url": None,
            "message": "Sandbox billing adapter active for non-production validation only.",
        }


def get_payment_adapter(provider_code: str) -> PaymentProviderAdapter:
    adapters = {
        "stripe": StripePaymentAdapter(),
        "razorpay": RazorpayPaymentAdapter(),
        "sandbox": SandboxBillingAdapter(),
    }
    return adapters.get(provider_code, StripePaymentAdapter())
