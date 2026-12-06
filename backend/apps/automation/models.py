from django.conf import settings as django_settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class AutomationRule(UUIDTimeStampedModel):
    """Project-configurable AI & sales automation workflow rule."""

    TRIGGER_CHOICES = [
        ("lead_created", "New Lead Entered CRM"),
        ("call_missed", "Missed / Unanswered Call"),
        ("lead_qualified", "AI Identified Qualified Lead"),
        ("human_requested", "Customer Requested Human Support"),
        ("whatsapp_inbound", "Inbound WhatsApp Message"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="automation_rules")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="automation_rules")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    trigger_event = models.CharField(max_length=32, choices=TRIGGER_CHOICES, db_index=True)
    conditions = models.JSONField(default=dict, blank=True)
    actions = models.JSONField(default=list, blank=True)
    workflow_graph = models.JSONField(default=dict, blank=True)
    is_template = models.BooleanField(default=False)
    template_category = models.CharField(max_length=60, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    priority = models.PositiveIntegerField(default=10)
    created_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "automation_rule"
        ordering = ["priority", "name"]
        indexes = [
            models.Index(fields=["project", "trigger_event", "is_active"]),
        ]


class AutomationExecution(UUIDTimeStampedModel):
    """Idempotent execution log for automation rules with retry and pause controls."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("running", "Running"),
        ("awaiting_approval", "Awaiting Human Approval"),
        ("scheduled_delay", "Delayed (Scheduled Resume)"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("paused", "Paused"),
        ("rejected", "Rejected"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="automation_executions")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="automation_executions")
    rule = models.ForeignKey(AutomationRule, on_delete=models.CASCADE, related_name="executions")
    lead = models.ForeignKey("leads.Lead", null=True, blank=True, on_delete=models.SET_NULL, related_name="automation_executions")
    idempotency_key = models.CharField(max_length=180)
    trigger_payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="pending", db_index=True)
    step_results = models.JSONField(default=list, blank=True)
    next_step_index = models.PositiveIntegerField(default=0)
    scheduled_resume_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_executions"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approval_notes = models.TextField(blank=True, default="")
    retry_count = models.PositiveIntegerField(default=0)
    max_retries = models.PositiveIntegerField(default=3)
    error_message = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "automation_execution"
        unique_together = [("rule", "idempotency_key")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status", "created_at"]),
        ]
