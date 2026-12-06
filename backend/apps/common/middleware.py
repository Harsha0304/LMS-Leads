import logging
import threading
import time
import uuid

logger = logging.getLogger("bizentrix.observability")

_LOCK = threading.Lock()
_METRICS = {
    "requests_total": 0,
    "errors_5xx": 0,
    "latency_total_ms": 0.0,
    "slow_requests": 0,
}


def get_metrics_snapshot() -> dict:
    with _LOCK:
        total = _METRICS["requests_total"]
        avg_ms = round(_METRICS["latency_total_ms"] / total, 2) if total else 0.0
        return {
            "requests_total": total,
            "errors_5xx": _METRICS["errors_5xx"],
            "avg_latency_ms": avg_ms,
            "slow_requests_gt_500ms": _METRICS["slow_requests"],
        }


class RequestObservabilityMiddleware:
    """Attach correlation ID, measure request latency, log slow endpoints, and aggregate in-process metrics."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.request_id = req_id
        start = time.monotonic()

        response = self.get_response(request)

        elapsed_ms = (time.monotonic() - start) * 1000.0
        response["X-Request-ID"] = req_id
        response["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"

        with _LOCK:
            _METRICS["requests_total"] += 1
            _METRICS["latency_total_ms"] += elapsed_ms
            if response.status_code >= 500:
                _METRICS["errors_5xx"] += 1
            if elapsed_ms > 500.0:
                _METRICS["slow_requests"] += 1

        if elapsed_ms > 500.0:
            logger.warning(
                "slow_request request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
                req_id,
                request.method,
                request.path,
                response.status_code,
                elapsed_ms,
            )
        return response
