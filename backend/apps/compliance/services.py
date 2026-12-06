from datetime import time
from zoneinfo import ZoneInfo
from django.db.models import Q
from django.utils import timezone

from apps.audit_logs.services import record_audit_log
from apps.common.utils import normalize_email, normalize_phone
from .models import CommunicationPreference, SuppressionList


def is_suppressed(*, organization, project=None, phone: str = "", email: str = "", channel: str = "all") -> bool:
    norm_phone = normalize_phone(phone)
    norm_email = normalize_email(email)
    if not norm_phone and not norm_email:
        return False

    q = Q()
    if norm_phone:
        q |= Q(normalized_phone=norm_phone)
    if norm_email:
        q |= Q(normalized_email=norm_email)

    channels = ["all"]
    if channel and channel != "all":
        channels.append(channel)

    qs = SuppressionList.objects.filter(
        organization=organization,
        is_active=True,
        channel__in=channels,
    ).filter(q)

    if project is not None:
        qs = qs.filter(Q(project__isnull=True) | Q(project=project))

    return qs.exists()


def get_or_create_preference(lead) -> CommunicationPreference:
    pref, _ = CommunicationPreference.objects.get_or_create(
        lead=lead,
        defaults={
            "organization": lead.organization,
            "project": lead.project,
            "whatsapp_opt_in": bool(lead.consent_given),
            "whatsapp_opt_in_at": lead.consent_timestamp if lead.consent_given else None,
            "voice_call_opt_in": bool(lead.consent_given),
            "voice_call_opt_in_at": lead.consent_timestamp if lead.consent_given else None,
        },
    )
    return pref


def can_send_whatsapp(*, project, lead=None, phone: str = "") -> tuple[bool, str]:
    target_phone = phone or (lead.phone if lead else "")
    target_email = lead.email if lead else ""
    if is_suppressed(organization=project.organization, project=project, phone=target_phone, email=target_email, channel="whatsapp"):
        return False, "Recipient is on the WhatsApp/Global suppression list."

    if lead is not None:
        pref = get_or_create_preference(lead)
        if pref.opted_out_all:
            return False, "Customer has opted out of all communications."
        if not pref.whatsapp_opt_in:
            return False, "Customer has not opted in to WhatsApp communication."
    return True, "Permitted"


def is_within_calling_hours(start_str: str = "09:00", end_str: str = "21:00", tz_name: str = "Asia/Kolkata", now=None) -> bool:
    current = now or timezone.now()
    try:
        local_dt = current.astimezone(ZoneInfo(tz_name))
    except Exception:
        local_dt = current
    sh, sm = [int(x) for x in start_str.split(":")]
    eh, em = [int(x) for x in end_str.split(":")]
    local_time = local_dt.time()
    return time(sh, sm) <= local_time <= time(eh, em)


def can_place_voice_call(
    *,
    project,
    lead=None,
    phone: str = "",
    calling_hours_start: str = "09:00",
    calling_hours_end: str = "21:00",
    tz_name: str = "Asia/Kolkata",
    enforce_calling_hours: bool = True,
    now=None,
) -> tuple[bool, str]:
    target_phone = phone or (lead.phone if lead else "")
    target_email = lead.email if lead else ""
    if is_suppressed(organization=project.organization, project=project, phone=target_phone, email=target_email, channel="voice"):
        return False, "Recipient is on the Voice/DND suppression list."

    if lead is not None:
        pref = get_or_create_preference(lead)
        if pref.opted_out_all:
            return False, "Customer has opted out of all communications."
        if not pref.voice_call_opt_in:
            return False, "Customer has not granted voice calling consent/opt-in."

    if enforce_calling_hours and not is_within_calling_hours(calling_hours_start, calling_hours_end, tz_name, now=now):
        return False, f"Outside TRAI permitted commercial calling window ({calling_hours_start}-{calling_hours_end} {tz_name})."

    return True, "Permitted"


def record_opt_out(
    *,
    organization,
    project=None,
    lead=None,
    phone: str = "",
    email: str = "",
    channel: str = "all",
    reason: str = "user_stop",
    notes: str = "",
    actor=None,
    request=None,
) -> SuppressionList:
    target_phone = phone or (lead.phone if lead else "")
    target_email = email or (lead.email if lead else "")
    entry, _ = SuppressionList.objects.update_or_create(
        organization=organization,
        normalized_phone=normalize_phone(target_phone),
        channel=channel,
        defaults={
            "project": project,
            "phone": target_phone,
            "email": target_email,
            "reason": reason,
            "notes": notes,
            "is_active": True,
            "added_by": actor,
        },
    )

    if lead is not None:
        pref = get_or_create_preference(lead)
        now = timezone.now()
        if channel in ("all", "whatsapp"):
            pref.whatsapp_opt_in = False
        if channel in ("all", "voice"):
            pref.voice_call_opt_in = False
        if channel == "all":
            pref.opted_out_all = True
            pref.opted_out_at = now
            pref.opt_out_reason = reason
        pref.save()

    record_audit_log(
        actor=actor,
        organization=organization,
        project=project,
        action="compliance.opt_out_recorded",
        entity_type="SuppressionList",
        entity_id=str(entry.id),
        request=request,
        metadata={"channel": channel, "reason": reason},
    )
    return entry
