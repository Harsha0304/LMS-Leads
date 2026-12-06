from apps.common.utils import get_client_ip
from .models import AuditLog


def record_audit_log(
    *,
    action: str,
    entity_type: str,
    entity_id: str = "",
    actor=None,
    organization=None,
    project=None,
    request=None,
    metadata: dict | None = None,
) -> AuditLog:
    """Persist an audit trail entry for critical operations."""
    if actor is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        actor = request.user

    ip_address = get_client_ip(request) if request else None
    user_agent = (request.META.get("HTTP_USER_AGENT", "")[:512]) if request else ""

    return AuditLog.objects.create(
        actor=actor,
        organization=organization,
        project=project,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        ip_address=ip_address,
        user_agent=user_agent,
        metadata=metadata or {},
    )
