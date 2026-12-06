from .models import Notification


def create_notification(
    *,
    user,
    notification_type: str,
    title: str,
    message: str,
    organization=None,
    project=None,
    entity_type: str = "",
    entity_id: str = "",
) -> Notification | None:
    if not user or not user.is_active:
        return None
    prefs = user.notification_preferences or {}
    pref_map = {
        "lead_assigned": "in_app_lead_assigned",
        "lead_reassigned": "in_app_lead_reassigned",
        "followup_reminder": "in_app_followup_reminder",
        "followup_overdue": "in_app_followup_overdue",
    }
    pref_key = pref_map.get(notification_type)
    if pref_key and prefs.get(pref_key) is False:
        return None

    return Notification.objects.create(
        user=user,
        organization=organization,
        project=project,
        notification_type=notification_type,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
    )
