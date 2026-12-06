from abc import ABC, abstractmethod
from decimal import Decimal
import time
import requests
from django.db.models import Sum
from django.utils import timezone

from apps.common.encryption import decrypt_secret
from .models import AIProviderConfiguration, AIUsageLog


class AIBudgetExceededError(Exception):
    pass


class AICredentialsMissingError(Exception):
    pass


class AIProviderRequestError(Exception):
    pass


class BaseAIProviderAdapter(ABC):
    """Provider-independent interface for server-side LLM API integrations."""

    def __init__(self, config: AIProviderConfiguration):
        self.config = config

    def get_api_key(self) -> str:
        return decrypt_secret(self.config.encrypted_api_key)

    @abstractmethod
    def chat_completion(
        self,
        *,
        messages: list[dict],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> dict:
        """Execute a chat completion and return normalized text + token usage."""


class OpenAIProviderAdapter(BaseAIProviderAdapter):
    """Official OpenAI Chat Completions REST adapter (server-side only)."""

    def chat_completion(
        self,
        *,
        messages: list[dict],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> dict:
        api_key = self.get_api_key()
        if not api_key:
            raise AICredentialsMissingError("OpenAI API key is not configured.")

        base_url = (self.config.api_base_url or "https://api.openai.com/v1").rstrip("/")
        url = f"{base_url}/chat/completions"
        chosen_model = model or self.config.default_model or "gpt-4o-mini"

        payload: dict = {
            "model": chosen_model,
            "messages": messages,
            "max_tokens": max_tokens or self.config.max_tokens or 600,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        elif self.config.temperature is not None:
            payload["temperature"] = self.config.temperature
        if response_format:
            payload["response_format"] = response_format

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        last_err = None
        attempts = max(1, int(self.config.max_retries or 1) + 1)
        for attempt in range(attempts):
            req_timeout = int(self.config.timeout_seconds or 25)
            try:
                resp = requests.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=req_timeout,
                )
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_err = AIProviderRequestError(f"Provider returned HTTP {resp.status_code}: {resp.text[:300]}")
                    if attempt < attempts - 1:
                        time.sleep(min(2 ** attempt, 4))
                        continue
                    raise last_err
                if resp.status_code >= 400:
                    raise AIProviderRequestError(f"OpenAI API error {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                content = (choice.get("message") or {}).get("content", "")
                usage = data.get("usage") or {}
                return {
                    "content": content,
                    "model": data.get("model", chosen_model),
                    "input_tokens": int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0),
                    "output_tokens": int(usage.get("completion_tokens") or usage.get("output_tokens") or 0),
                }
            except requests.Timeout as exc:
                last_err = AIProviderRequestError(f"AI provider request timed out: {exc}")
                if attempt < attempts - 1:
                    continue
                raise last_err from exc
            except requests.RequestException as exc:
                last_err = AIProviderRequestError(f"AI provider connection error: {exc}")
                if attempt < attempts - 1:
                    continue
                raise last_err from exc

        raise last_err or AIProviderRequestError("Unknown AI provider error")


PROVIDER_ADAPTERS = {
    "openai": OpenAIProviderAdapter,
}


def get_ai_adapter(config: AIProviderConfiguration) -> BaseAIProviderAdapter:
    cls = PROVIDER_ADAPTERS.get(config.provider, OpenAIProviderAdapter)
    return cls(config)


def check_budget_and_rate_limit(config: AIProviderConfiguration) -> None:
    """Enforce daily/monthly budget caps and per-minute rate limits."""
    now = timezone.now()
    one_minute_ago = now - timezone.timedelta(minutes=1)
    recent_rpm = AIUsageLog.objects.filter(
        provider_config=config,
        created_at__gte=one_minute_ago,
        status="success",
    ).count()
    if config.rate_limit_rpm and recent_rpm >= config.rate_limit_rpm:
        raise AIBudgetExceededError("Per-minute AI rate limit reached. Please retry shortly.")

    today_spend = (
        AIUsageLog.objects.filter(
            provider_config=config,
            created_at__date=now.date(),
            status="success",
        ).aggregate(total=Sum("estimated_cost_usd"))["total"]
        or Decimal("0")
    )
    daily_budget = Decimal(str(config.daily_budget_usd)) if config.daily_budget_usd is not None else None
    if daily_budget and today_spend >= daily_budget:
        if config.auto_pause_on_budget and config.status != "budget_paused":
            config.status = "budget_paused"
            config.save(update_fields=["status", "updated_at"])
        raise AIBudgetExceededError("Daily AI spending budget limit reached.")

    month_spend = (
        AIUsageLog.objects.filter(
            provider_config=config,
            created_at__year=now.year,
            created_at__month=now.month,
            status="success",
        ).aggregate(total=Sum("estimated_cost_usd"))["total"]
        or Decimal("0")
    )
    monthly_budget = Decimal(str(config.monthly_budget_usd)) if config.monthly_budget_usd is not None else None
    if monthly_budget and month_spend >= monthly_budget:
        if config.auto_pause_on_budget and config.status != "budget_paused":
            config.status = "budget_paused"
            config.save(update_fields=["status", "updated_at"])
        raise AIBudgetExceededError("Monthly AI spending budget limit reached.")


def compute_estimated_cost(config: AIProviderConfiguration, input_tokens: int, output_tokens: int) -> Decimal:
    in_rate = Decimal(str(config.input_cost_per_1m)) if config.input_cost_per_1m is not None else Decimal("0")
    out_rate = Decimal(str(config.output_cost_per_1m)) if config.output_cost_per_1m is not None else Decimal("0")
    in_cost = (Decimal(input_tokens) / Decimal("1000000")) * in_rate
    out_cost = (Decimal(output_tokens) / Decimal("1000000")) * out_rate
    return (in_cost + out_cost).quantize(Decimal("0.000001"))


def invoke_ai_completion(
    *,
    organization,
    project,
    operation: str,
    messages: list[dict],
    config: AIProviderConfiguration | None = None,
    agent=None,
    lead=None,
    model_override: str = "",
    response_format: dict | None = None,
) -> dict:
    """Centralized AI invocation with budget check, error handling, and AIUsageLog persistence."""
    if config is None:
        config = (
            AIProviderConfiguration.objects.filter(
                organization=organization, project=project, is_active=True
            ).first()
            or AIProviderConfiguration.objects.filter(
                organization=organization, project__isnull=True, is_active=True
            ).first()
        )

    if not config:
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            agent=agent,
            lead=lead,
            operation=operation,
            status="awaiting_credentials",
            error_message="No AI provider configuration found for this organization/project.",
        )
        raise AICredentialsMissingError("No AI provider configuration found. Configure an AI provider first.")

    if config.status == "budget_paused":
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            provider_config=config,
            agent=agent,
            lead=lead,
            operation=operation,
            status="budget_blocked",
            error_message="AI provider is paused due to spending budget limit.",
        )
        raise AIBudgetExceededError("AI provider is paused because the configured budget cap was reached.")

    try:
        check_budget_and_rate_limit(config)
    except AIBudgetExceededError as exc:
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            provider_config=config,
            agent=agent,
            lead=lead,
            operation=operation,
            status="budget_blocked" if "budget" in str(exc).lower() else "rate_limited",
            error_message=str(exc),
        )
        raise

    adapter = get_ai_adapter(config)
    start_ts = time.monotonic()
    try:
        result = adapter.chat_completion(
            messages=messages,
            model=model_override or (agent.model_override if agent else "") or config.default_model,
            response_format=response_format,
        )
        elapsed_ms = int((time.monotonic() - start_ts) * 1000)
        in_tok = result["input_tokens"]
        out_tok = result["output_tokens"]
        est_cost = compute_estimated_cost(config, in_tok, out_tok)
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            provider_config=config,
            agent=agent,
            lead=lead,
            model=result["model"],
            operation=operation,
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=in_tok + out_tok,
            estimated_cost_usd=est_cost,
            cost_is_estimated=True,
            latency_ms=elapsed_ms,
            status="success",
        )
        if config.status != "connected":
            config.status = "connected"
            config.last_error = ""
            config.save(update_fields=["status", "last_error", "updated_at"])
        return {**result, "estimated_cost_usd": str(est_cost), "latency_ms": elapsed_ms}
    except AICredentialsMissingError as exc:
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            provider_config=config,
            agent=agent,
            lead=lead,
            operation=operation,
            status="awaiting_credentials",
            error_message=str(exc),
        )
        config.status = "awaiting_credentials"
        config.last_error = str(exc)
        config.save(update_fields=["status", "last_error", "updated_at"])
        raise
    except Exception as exc:
        elapsed_ms = int((time.monotonic() - start_ts) * 1000)
        AIUsageLog.objects.create(
            organization=organization,
            project=project,
            provider_config=config,
            agent=agent,
            lead=lead,
            operation=operation,
            latency_ms=elapsed_ms,
            status="error",
            error_message=str(exc),
        )
        config.last_error = str(exc)
        config.save(update_fields=["last_error", "updated_at"])
        raise
