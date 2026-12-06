from datetime import timedelta
from decimal import Decimal
import json
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.activities.models import Activity
from apps.ai_engine.models import AIAgent, AILeadAnalysis
from apps.ai_engine.providers import AIBudgetExceededError, AICredentialsMissingError, AIProviderRequestError, invoke_ai_completion
from apps.ai_engine.services import calculate_ai_lead_score, generate_grounded_agent_reply
from apps.audit_logs.services import record_audit_log
from apps.compliance.models import CallConsent
from apps.compliance.services import can_place_voice_call, record_opt_out
from apps.followups.models import FollowUpTask
from apps.notifications.services import create_notification
from .adapters import TelephonyAPIError, TelephonyCredentialsMissingError, get_telephony_adapter
from .models import CallRecord, CallSummary, CallTranscript, CallingCampaign, TelephonyProvider

HONEST_AI_INTRO_TEMPLATES = {
    "en": "Hello {customer_name}, I'm the AI calling assistant from {company_name}. You recently submitted an enquiry regarding {project_name}. Is this a convenient time for a short conversation?",
    "hi": "नमस्ते {customer_name}, मैं {company_name} की ओर से AI कॉलिंग असिस्टेंट बात कर रहा हूँ। आपने हाल ही में {project_name} के बारे में जानकारी मांगी थी। क्या अभी थोड़ी बात करने के लिए सही समय है?",
    "kn": "ನಮಸ್ಕಾರ {customer_name}, ನಾನು {company_name} ನಿಂದ AI ಕಾಲಿಂಗ್ ಅಸಿಸ್ಟೆಂಟ್ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ. ನೀವು ಇತ್ತೀಚೆಗೆ {project_name} ಕುರಿತು ವಿಚಾರಿಸಿದ್ದೀರಿ. ಈಗ ಸ್ವಲ್ಪ ಮಾತನಾಡಲು ಅನುಕೂಲಕರ ಸಮಯವೇ?",
}


def build_honest_ai_introduction(*, lead, language: str = "en") -> str:
    tpl = HONEST_AI_INTRO_TEMPLATES.get(language, HONEST_AI_INTRO_TEMPLATES["en"])
    return tpl.format(
        customer_name=lead.full_name,
        company_name=lead.organization.name,
        project_name=lead.project.name,
    )


@transaction.atomic
def initiate_ai_voice_call(
    *,
    lead,
    provider: TelephonyProvider | None = None,
    campaign: CallingCampaign | None = None,
    ai_agent: AIAgent | None = None,
    language: str = "",
    recording_consent: bool = False,
    callback_url: str = "",
    actor=None,
    request=None,
    now=None,
) -> CallRecord:
    """Validate compliance/TRAI/DND rules and initiate an outbound AI qualification call."""
    if not lead.phone:
        raise ValidationError({"phone": "Lead does not have a phone number."})

    if provider is None:
        provider = (
            campaign.telephony_provider if campaign and campaign.telephony_provider else None
        ) or TelephonyProvider.objects.filter(organization=lead.organization, is_active=True).first()

    if not provider:
        raise ValidationError({"telephony_provider": "No active telephony provider configured for this organization."})

    allowed, reason = can_place_voice_call(
        project=lead.project,
        lead=lead,
        phone=lead.phone,
        calling_hours_start=provider.calling_hours_start,
        calling_hours_end=provider.calling_hours_end,
        tz_name=provider.timezone,
        enforce_calling_hours=provider.enforce_trai_hours,
        now=now,
    )
    if not allowed:
        raise ValidationError({"compliance": reason})

    chosen_lang = language or (campaign.language if campaign else "") or (ai_agent.language if ai_agent else "en")
    prior_attempts = CallRecord.objects.filter(lead=lead, campaign=campaign).count()

    call = CallRecord.objects.create(
        organization=lead.organization,
        project=lead.project,
        lead=lead,
        telephony_provider=provider,
        campaign=campaign,
        ai_agent=ai_agent or (campaign.ai_agent if campaign else None),
        assigned_human=lead.owner,
        direction="outbound",
        to_number=lead.phone,
        from_number=provider.caller_id,
        language=chosen_lang,
        status="queued",
        attempt_number=prior_attempts + 1,
        recording_consent_granted=recording_consent,
        started_at=timezone.now(),
    )

    CallConsent.objects.create(
        organization=lead.organization,
        project=lead.project,
        lead=lead,
        consent_type="calling",
        granted=True,
        disclosure_text=build_honest_ai_introduction(lead=lead, language=chosen_lang),
        retention_until=timezone.now() + timedelta(days=90),
    )

    adapter = get_telephony_adapter(provider)
    try:
        res = adapter.initiate_outbound_call(
            to_number=lead.phone,
            from_number=provider.caller_id,
            callback_url=callback_url or f"/api/v1/voice/webhook/{provider.id}/",
            metadata={"call_id": str(call.id), "lead_id": str(lead.id), "project_id": str(lead.project_id)},
        )
        call.provider_call_sid = res.get("provider_call_sid", "")
        call.status = "initiated"
        call.save(update_fields=["provider_call_sid", "status", "updated_at"])
    except TelephonyCredentialsMissingError as exc:
        call.status = "failed"
        call.outcome = "failed"
        call.error_message = str(exc)
        call.ended_at = timezone.now()
        call.save(update_fields=["status", "outcome", "error_message", "ended_at", "updated_at"])
    except TelephonyAPIError as exc:
        call.status = "failed"
        call.outcome = "failed"
        call.error_message = str(exc)
        call.ended_at = timezone.now()
        call.save(update_fields=["status", "outcome", "error_message", "ended_at", "updated_at"])

    record_audit_log(
        actor=actor,
        organization=lead.organization,
        project=lead.project,
        action="voice.call_initiated",
        entity_type="CallRecord",
        entity_id=str(call.id),
        request=request,
        metadata={"status": call.status, "language": chosen_lang},
    )
    return call


def handle_voice_turn(*, call: CallRecord, customer_utterance: str, silence_or_interrupted: bool = False) -> dict:
    """Process one live conversational turn for STT -> LLM -> TTS voice pipeline."""
    transcript, _ = CallTranscript.objects.get_or_create(
        call_record=call,
        defaults={
            "organization": call.organization,
            "project": call.project,
            "language": call.language,
            "turns": [{"speaker": "ai", "text": build_honest_ai_introduction(lead=call.lead, language=call.language)}],
        },
    )
    turns = list(transcript.turns or [])

    if silence_or_interrupted and not customer_utterance.strip():
        prompt_text = "I didn't quite catch that—are you still there? No worries if now isn't a good time."
        turns.append({"speaker": "ai", "text": prompt_text})
        transcript.turns = turns
        transcript.save(update_fields=["turns", "updated_at"])
        return {"reply": prompt_text, "action": "continue", "handover": False}

    turns.append({"speaker": "customer", "text": customer_utterance})
    lower = customer_utterance.lower()

    # Immediate refusal / STOP / DND compliance
    if any(kw in lower for kw in ("stop calling", "do not call", "dnd", "unsubscribe", "remove my number")):
        record_opt_out(
            organization=call.organization,
            project=call.project,
            lead=call.lead,
            phone=call.to_number,
            channel="voice",
            reason="user_stop",
            notes=f"Voice opt-out: {customer_utterance}",
        )
        goodbye = "Understood. I have removed your number from our calling list immediately. Have a good day."
        turns.append({"speaker": "ai", "text": goodbye})
        transcript.turns = turns
        transcript.full_text = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
        transcript.save()
        complete_voice_call(call=call, outcome="customer_declined", duration_seconds=call.duration_seconds or 25)
        return {"reply": goodbye, "action": "end_call", "handover": False, "outcome": "customer_declined"}

    # Immediate polite respect for refusal ("not interested", "busy right now", "no thanks")
    if any(kw in lower for kw in ("not convenient", "busy now", "call later", "no thanks")):
        reply = "Of course, I completely respect your time. Thank you and have a great day!"
        turns.append({"speaker": "ai", "text": reply})
        transcript.turns = turns
        transcript.full_text = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
        transcript.save()
        outcome = "callback_requested" if "later" in lower else "customer_declined"
        complete_voice_call(call=call, outcome=outcome, duration_seconds=call.duration_seconds or 30)
        return {"reply": reply, "action": "end_call", "handover": False, "outcome": outcome}

    # Explicit human handover request
    if any(kw in lower for kw in ("human", "real person", "representative", "manager", "speak to someone", "agent")):
        handover_res = trigger_human_handover(call=call, reason="Customer requested human representative")
        turns.append({"speaker": "ai", "text": handover_res["message"]})
        transcript.turns = turns
        transcript.full_text = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
        transcript.save()
        return {"reply": handover_res["message"], "action": "transfer", "handover": True, **handover_res}

    ai_reply = generate_grounded_agent_reply(
        organization=call.organization,
        project=call.project,
        user_message=customer_utterance,
        agent=call.ai_agent,
        lead=call.lead,
        conversation_history=[
            {"role": "assistant" if t["speaker"] == "ai" else "user", "content": t["text"]}
            for t in turns[:-1]
        ],
        operation="voice_turn",
    )

    if ai_reply.get("escalate_to_human") or ai_reply.get("intent") in ("complaint",):
        handover_res = trigger_human_handover(call=call, reason=ai_reply.get("escalation_reason") or "AI escalation condition triggered")
        turns.append({"speaker": "ai", "text": handover_res["message"]})
        transcript.turns = turns
        transcript.save()
        return {"reply": handover_res["message"], "action": "transfer", "handover": True, **handover_res}

    reply_text = ai_reply.get("reply") or "Thank you for sharing that. Could you let me know if you'd like to schedule a brief consultation with our team?"
    turns.append({"speaker": "ai", "text": reply_text})
    transcript.turns = turns
    transcript.full_text = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
    transcript.save()
    return {"reply": reply_text, "action": "continue", "handover": False, "intent": ai_reply.get("intent")}


def trigger_human_handover(*, call: CallRecord, reason: str = "") -> dict:
    """Transfer call to an available human sales executive, or schedule callback + follow-up + notification."""
    call.handover_requested = True
    target_exec = call.assigned_human or call.lead.owner
    if target_exec and target_exec.is_active and target_exec.phone and call.provider_call_sid and call.telephony_provider:
        adapter = get_telephony_adapter(call.telephony_provider)
        try:
            adapter.transfer_call(provider_call_sid=call.provider_call_sid, target_number=target_exec.phone)
            call.handover_status = "transferred"
            call.outcome = "requires_human"
            call.save(update_fields=["handover_requested", "handover_status", "outcome", "updated_at"])
            return {
                "handover_status": "transferred",
                "message": f"Certainly—I am transferring you to {target_exec.full_name} now. Please hold for a moment.",
            }
        except (TelephonyCredentialsMissingError, TelephonyAPIError):
            pass

    # Fallback when live transfer isn't available: schedule callback + follow-up + notify owner
    call.handover_status = "callback_scheduled"
    call.outcome = "requires_human"
    call.save(update_fields=["handover_requested", "handover_status", "outcome", "updated_at"])

    due_at = timezone.now() + timedelta(minutes=30)
    FollowUpTask.objects.create(
        organization=call.organization,
        project=call.project,
        lead=call.lead,
        assigned_to=target_exec,
        title=f"Human Handover Callback: {call.lead.full_name}",
        description=reason or "AI Voice Call escalated to human sales representative.",
        due_at=due_at,
        reminder_at=timezone.now() + timedelta(minutes=5),
        status="pending",
    )
    if target_exec:
        create_notification(
            user=target_exec,
            organization=call.organization,
            project=call.project,
            notification_type="system",
            title=f"Voice Call Handover Needed: {call.lead.full_name}",
            message=reason or "Customer requested to speak with a sales executive.",
            entity_type="CallRecord",
            entity_id=str(call.id),
        )
    return {
        "handover_status": "callback_scheduled",
        "message": "Our specialist is currently assisting another client. I have scheduled an immediate priority callback and notified our team to reach out shortly.",
    }


@transaction.atomic
def complete_voice_call(*, call: CallRecord, outcome: str, duration_seconds: int = 0, recording_url: str = "") -> CallRecord:
    """Finalize CallRecord, compute estimated cost, generate CallSummary, and update Lead/CRM."""
    valid_outcomes = {c[0] for c in CallRecord.OUTCOME_CHOICES}
    if outcome not in valid_outcomes:
        outcome = "completed" if outcome == "completed" else "failed"

    call.status = "failed" if outcome == "failed" else "completed"
    call.outcome = outcome
    call.duration_seconds = max(0, int(duration_seconds))
    call.ended_at = timezone.now()
    if call.recording_consent_granted and recording_url:
        call.recording_url = recording_url
        call.recording_retention_until = timezone.now() + timedelta(days=90)

    if call.telephony_provider and call.duration_seconds > 0:
        mins = Decimal(call.duration_seconds) / Decimal("60")
        call.estimated_cost_usd = (mins * call.telephony_provider.rate_per_minute_usd).quantize(Decimal("0.0001"))

    call.save()

    # Delete transcript if recording/transcript consent was explicitly denied and retention requires removal
    transcript_obj = getattr(call, "transcript", None)
    transcript_text = transcript_obj.full_text if transcript_obj else ""

    summary_data = {
        "enquiry": call.project.name,
        "requirements": "",
        "budget": "",
        "timeline": "",
        "location": "",
        "interest_level": "High" if outcome in ("qualified", "meeting_requested") else ("Medium" if outcome in ("interested", "callback_requested") else "Low"),
        "objections": "",
        "next_action": "Follow up with sales executive" if outcome in ("qualified", "interested", "callback_requested", "meeting_requested", "requires_human") else "No immediate action",
    }

    if transcript_text:
        try:
            ai_res = invoke_ai_completion(
                organization=call.organization,
                project=call.project,
                operation="voice_summary",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Summarize this sales qualification call transcript into strict JSON: "
                            '{"enquiry": str, "requirements": str, "budget": str, "timeline": str, "location": str, "interest_level": str, "objections": str, "next_action": str}.'
                        ),
                    },
                    {"role": "user", "content": transcript_text[:5000]},
                ],
                agent=call.ai_agent,
                lead=call.lead,
                response_format={"type": "json_object"},
            )
            parsed = json.loads(ai_res["content"])
            for k in summary_data:
                if parsed.get(k):
                    summary_data[k] = str(parsed[k])
        except (AICredentialsMissingError, AIBudgetExceededError, AIProviderRequestError, json.JSONDecodeError):
            pass

    CallSummary.objects.update_or_create(
        call_record=call,
        defaults={
            "organization": call.organization,
            "project": call.project,
            "customer_name": call.lead.full_name,
            "enquiry": summary_data["enquiry"],
            "requirements": summary_data["requirements"],
            "budget": summary_data["budget"][:120],
            "timeline": summary_data["timeline"][:120],
            "location": summary_data["location"][:120],
            "interest_level": summary_data["interest_level"][:32],
            "objections": summary_data["objections"],
            "next_action": summary_data["next_action"][:160],
            "recommended_owner": call.assigned_human or call.lead.owner,
            "outcome": outcome,
        },
    )

    # Sync lead score & activity log
    Activity.objects.create(
        organization=call.organization,
        project=call.project,
        lead=call.lead,
        actor=call.assigned_human,
        activity_type="call",
        subject=f"AI Voice Qualification Call ({outcome.replace('_', ' ').title()})",
        description=summary_data["requirements"] or f"AI Voice Call duration: {call.duration_seconds}s",
        outcome=outcome,
        duration_minutes=max(1, call.duration_seconds // 60) if call.duration_seconds else None,
    )

    if outcome in ("qualified", "interested", "meeting_requested"):
        intent_map = {
            "qualified": "interested",
            "interested": "interested",
            "meeting_requested": "meeting_requested",
        }
        analysis, _ = AILeadAnalysis.objects.update_or_create(
            lead=call.lead,
            defaults={
                "organization": call.organization,
                "project": call.project,
                "requirement": summary_data["requirements"],
                "budget": summary_data["budget"][:120],
                "timeline": summary_data["timeline"][:120],
                "location": summary_data["location"][:120],
                "intent": intent_map.get(outcome, "interested"),
                "next_best_action": "arrange_meeting" if outcome == "meeting_requested" else "call_immediately",
            },
        )
        calculate_ai_lead_score(lead=call.lead, analysis=analysis)

    return call
