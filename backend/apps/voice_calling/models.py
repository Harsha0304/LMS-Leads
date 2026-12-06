from django.conf import settings as django_settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class TelephonyProvider(UUIDTimeStampedModel):
    """Provider-independent cloud telephony configuration (Exotel, Twilio, Knowlarity, SIP)."""

    PROVIDER_CHOICES = [
        ("exotel", "Exotel (India UL-VNO)"),
        ("twilio", "Twilio Programmable Voice"),
        ("knowlarity", "Knowlarity"),
        ("sip", "Generic SIP / WebSocket"),
    ]
    STATUS_CHOICES = [
        ("awaiting_credentials", "Awaiting Credentials"),
        ("connected", "Connected"),
        ("error", "Error"),
        ("disabled", "Disabled"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="telephony_providers")
    project = models.ForeignKey("projects.Project", null=True, blank=True, on_delete=models.CASCADE, related_name="telephony_providers")
    provider = models.CharField(max_length=32, choices=PROVIDER_CHOICES, default="exotel")
    name = models.CharField(max_length=120)
    encrypted_credentials = models.TextField(blank=True, default="")
    caller_id = models.CharField(max_length=40, blank=True, default="")
    webhook_secret = models.CharField(max_length=120, blank=True, default="")
    rate_per_minute_usd = models.DecimalField(max_digits=8, decimal_places=4, default="0.0150")
    calling_hours_start = models.CharField(max_length=8, default="09:00")
    calling_hours_end = models.CharField(max_length=8, default="21:00")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    enforce_trai_hours = models.BooleanField(default=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="awaiting_credentials")
    last_error = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "voice_calling_telephony_provider"
        ordering = ["-created_at"]


class CallingCampaign(UUIDTimeStampedModel):
    """Outbound AI qualification calling campaign with schedule, retry, and kill switch."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("running", "Running"),
        ("paused", "Paused"),
        ("stopped", "Stopped"),
        ("completed", "Completed"),
    ]
    LANGUAGE_CHOICES = [("en", "English"), ("hi", "Hindi"), ("kn", "Kannada")]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="calling_campaigns")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="calling_campaigns")
    telephony_provider = models.ForeignKey(
        TelephonyProvider, null=True, blank=True, on_delete=models.SET_NULL, related_name="campaigns"
    )
    ai_agent = models.ForeignKey(
        "ai_engine.AIAgent", null=True, blank=True, on_delete=models.SET_NULL, related_name="calling_campaigns"
    )
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    script_intro = models.TextField(blank=True, default="")
    qualification_questions = models.JSONField(default=list, blank=True)
    language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default="en")
    schedule_start = models.DateTimeField(null=True, blank=True)
    schedule_end = models.DateTimeField(null=True, blank=True)
    max_attempts = models.PositiveIntegerField(default=3)
    retry_interval_minutes = models.PositiveIntegerField(default=120)
    escalation_conditions = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="draft", db_index=True)
    kill_switch_triggered = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "voice_calling_campaign"
        ordering = ["-created_at"]


class CallRecord(UUIDTimeStampedModel):
    """Individual voice call session with status, outcome, cost, and handover tracking."""

    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("initiated", "Initiated"),
        ("ringing", "Ringing"),
        ("connected", "Connected"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]
    OUTCOME_CHOICES = [
        ("qualified", "Qualified"),
        ("interested", "Interested"),
        ("not_interested", "Not Interested"),
        ("callback_requested", "Callback Requested"),
        ("meeting_requested", "Meeting Requested"),
        ("no_answer", "No Answer"),
        ("busy", "Busy"),
        ("invalid_number", "Invalid Number"),
        ("customer_declined", "Customer Declined"),
        ("failed", "Failed"),
        ("requires_human", "Requires Human Assistance"),
    ]
    HANDOVER_STATUS_CHOICES = [
        ("none", "None"),
        ("queued", "Queued for Transfer"),
        ("transferred", "Transferred to Human"),
        ("callback_scheduled", "Callback Scheduled"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="call_records")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="call_records")
    lead = models.ForeignKey("leads.Lead", on_delete=models.CASCADE, related_name="call_records")
    telephony_provider = models.ForeignKey(
        TelephonyProvider, null=True, blank=True, on_delete=models.SET_NULL, related_name="call_records"
    )
    campaign = models.ForeignKey(
        CallingCampaign, null=True, blank=True, on_delete=models.SET_NULL, related_name="call_records"
    )
    ai_agent = models.ForeignKey(
        "ai_engine.AIAgent", null=True, blank=True, on_delete=models.SET_NULL, related_name="call_records"
    )
    assigned_human = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="handled_calls"
    )
    direction = models.CharField(max_length=16, default="outbound")
    to_number = models.CharField(max_length=40)
    from_number = models.CharField(max_length=40, blank=True, default="")
    provider_call_sid = models.CharField(max_length=120, blank=True, default="", db_index=True)
    language = models.CharField(max_length=10, default="en")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="queued", db_index=True)
    outcome = models.CharField(max_length=32, choices=OUTCOME_CHOICES, blank=True, default="")
    duration_seconds = models.PositiveIntegerField(default=0)
    attempt_number = models.PositiveIntegerField(default=1)
    estimated_cost_usd = models.DecimalField(max_digits=10, decimal_places=4, default="0.0000")
    recording_consent_granted = models.BooleanField(default=False)
    recording_url = models.URLField(blank=True, default="")
    recording_retention_until = models.DateTimeField(null=True, blank=True)
    handover_requested = models.BooleanField(default=False)
    handover_status = models.CharField(max_length=24, choices=HANDOVER_STATUS_CHOICES, default="none")
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        db_table = "voice_calling_call_record"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status", "created_at"]),
            models.Index(fields=["lead", "created_at"]),
        ]


class CallTranscript(UUIDTimeStampedModel):
    """Turn-by-turn call transcript stored strictly under recording/transcript consent policies."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="call_transcripts")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="call_transcripts")
    call_record = models.OneToOneField(CallRecord, on_delete=models.CASCADE, related_name="transcript")
    turns = models.JSONField(default=list)
    full_text = models.TextField(blank=True, default="")
    language = models.CharField(max_length=10, default="en")

    class Meta:
        db_table = "voice_calling_call_transcript"


class CallSummary(UUIDTimeStampedModel):
    """Structured AI post-call qualification summary linked to CallRecord and Lead."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="call_summaries")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="call_summaries")
    call_record = models.OneToOneField(CallRecord, on_delete=models.CASCADE, related_name="summary")
    customer_name = models.CharField(max_length=160, blank=True, default="")
    enquiry = models.TextField(blank=True, default="")
    requirements = models.TextField(blank=True, default="")
    budget = models.CharField(max_length=120, blank=True, default="")
    timeline = models.CharField(max_length=120, blank=True, default="")
    location = models.CharField(max_length=120, blank=True, default="")
    interest_level = models.CharField(max_length=32, blank=True, default="")
    objections = models.TextField(blank=True, default="")
    next_action = models.CharField(max_length=160, blank=True, default="")
    recommended_owner = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    outcome = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        db_table = "voice_calling_call_summary"
