import os
from django.conf import settings as django_settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


def knowledge_upload_path(instance, filename: str) -> str:
    safe_name = os.path.basename(filename)
    return f"ai_knowledge/{instance.organization_id}/{instance.project_id}/{safe_name}"


class AIProviderConfiguration(UUIDTimeStampedModel):
    """Organization/project AI provider credentials, model defaults, and budget caps."""

    PROVIDER_CHOICES = [
        ("openai", "OpenAI API"),
        ("anthropic", "Anthropic (Adapter Ready)"),
        ("azure_openai", "Azure OpenAI (Adapter Ready)"),
    ]
    STATUS_CHOICES = [
        ("awaiting_credentials", "Awaiting Credentials"),
        ("connected", "Connected"),
        ("budget_paused", "Paused (Budget Reached)"),
        ("error", "Error"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="ai_provider_configs",
    )
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="ai_provider_configs",
    )
    provider = models.CharField(max_length=32, choices=PROVIDER_CHOICES, default="openai")
    name = models.CharField(max_length=120)
    encrypted_api_key = models.TextField(blank=True, default="")
    api_base_url = models.URLField(blank=True, default="https://api.openai.com/v1")
    default_model = models.CharField(max_length=80, default="gpt-4o-mini")
    temperature = models.FloatField(default=0.3)
    max_tokens = models.PositiveIntegerField(default=600)
    timeout_seconds = models.PositiveIntegerField(default=25)
    max_retries = models.PositiveIntegerField(default=2)
    rate_limit_rpm = models.PositiveIntegerField(default=60)
    input_cost_per_1m = models.DecimalField(max_digits=10, decimal_places=4, default="0.1500")
    output_cost_per_1m = models.DecimalField(max_digits=10, decimal_places=4, default="0.6000")
    daily_budget_usd = models.DecimalField(max_digits=10, decimal_places=4, default="10.0000")
    monthly_budget_usd = models.DecimalField(max_digits=10, decimal_places=4, default="150.0000")
    auto_pause_on_budget = models.BooleanField(default=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="awaiting_credentials")
    last_error = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ai_engine_provider_config"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "project", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.provider})"


class AIAgent(UUIDTimeStampedModel):
    """Configurable AI assistant bound to a specific organization and project."""

    AGENT_TYPE_CHOICES = [
        ("lead_qualification", "Lead Qualification Agent"),
        ("whatsapp_support", "WhatsApp Support Agent"),
        ("voice_calling", "Voice Calling Agent"),
        ("appointment_scheduling", "Appointment Scheduling Agent"),
        ("product_enquiry", "Product Enquiry Agent"),
    ]
    MODE_CHOICES = [
        ("off", "AI OFF"),
        ("assist", "AI ASSIST"),
        ("auto", "AI AUTO"),
    ]
    LANGUAGE_CHOICES = [
        ("en", "English"),
        ("hi", "Hindi"),
        ("kn", "Kannada"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="ai_agents",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="ai_agents",
    )
    provider_config = models.ForeignKey(
        AIProviderConfiguration,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="agents",
    )
    name = models.CharField(max_length=120)
    agent_type = models.CharField(max_length=32, choices=AGENT_TYPE_CHOICES, default="lead_qualification")
    description = models.TextField(blank=True, default="")
    model_override = models.CharField(max_length=80, blank=True, default="")
    system_instructions = models.TextField(blank=True, default="")
    qualification_questions = models.JSONField(default=list, blank=True)
    language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default="en")
    operating_mode = models.CharField(max_length=16, choices=MODE_CHOICES, default="assist")
    allowed_actions = models.JSONField(default=list, blank=True)
    blocked_fields = models.JSONField(default=list, blank=True)
    daily_token_limit = models.PositiveIntegerField(default=100000)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "ai_engine_agent"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["project", "agent_type", "is_active"]),
        ]


class AIAgentKnowledge(UUIDTimeStampedModel):
    """Project-isolated RAG knowledge document with extracted text and indexed chunks."""

    DOC_TYPE_CHOICES = [
        ("pdf", "PDF Document"),
        ("docx", "Word Document"),
        ("txt", "Text / Markdown"),
        ("catalogue", "Product Catalogue"),
        ("faq", "FAQ"),
        ("pricing", "Pricing Document"),
        ("script", "Sales Script"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="ai_knowledge_docs",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="ai_knowledge_docs",
    )
    agent = models.ForeignKey(
        AIAgent,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="knowledge_docs",
    )
    title = models.CharField(max_length=200)
    doc_type = models.CharField(max_length=24, choices=DOC_TYPE_CHOICES, default="txt")
    file = models.FileField(upload_to=knowledge_upload_path, max_length=500, null=True, blank=True)
    raw_text = models.TextField(blank=True, default="")
    chunks = models.JSONField(default=list, blank=True)
    version_number = models.PositiveIntegerField(default=1)
    is_indexed = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    uploaded_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        db_table = "ai_engine_agent_knowledge"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["organization", "project", "is_active"]),
        ]


class AIConversation(UUIDTimeStampedModel):
    """Stores AI playground and multi-turn conversation traces."""

    CHANNEL_CHOICES = [
        ("playground", "Admin Playground"),
        ("whatsapp", "WhatsApp"),
        ("voice", "Voice Call"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="ai_conversations")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="ai_conversations")
    agent = models.ForeignKey(AIAgent, on_delete=models.CASCADE, related_name="conversations")
    lead = models.ForeignKey("leads.Lead", null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_conversations")
    channel = models.CharField(max_length=24, choices=CHANNEL_CHOICES, default="playground")
    messages = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ai_engine_conversation"
        ordering = ["-updated_at"]


class AIUsageLog(UUIDTimeStampedModel):
    """Tracks every AI invocation, token counts, estimated costs, latency, and failures."""

    STATUS_CHOICES = [
        ("success", "Success"),
        ("error", "Error"),
        ("rate_limited", "Rate Limited"),
        ("budget_blocked", "Blocked (Budget Limit)"),
        ("awaiting_credentials", "Awaiting Credentials"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="ai_usage_logs")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="ai_usage_logs")
    provider_config = models.ForeignKey(
        AIProviderConfiguration, null=True, blank=True, on_delete=models.SET_NULL, related_name="usage_logs"
    )
    agent = models.ForeignKey(AIAgent, null=True, blank=True, on_delete=models.SET_NULL, related_name="usage_logs")
    lead = models.ForeignKey("leads.Lead", null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_usage_logs")
    model = models.CharField(max_length=80, blank=True, default="")
    operation = models.CharField(max_length=40, db_index=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    total_tokens = models.PositiveIntegerField(default=0)
    estimated_cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default="0.000000")
    cost_is_estimated = models.BooleanField(default=True)
    latency_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="success", db_index=True)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ai_engine_usage_log"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "created_at"]),
            models.Index(fields=["project", "created_at"]),
        ]


class AILeadAnalysis(UUIDTimeStampedModel):
    """Structured AI summarization, intent detection, and next best action per lead."""

    INTENT_CHOICES = [
        ("interested", "Interested"),
        ("not_interested", "Not Interested"),
        ("needs_info", "Needs More Information"),
        ("price_enquiry", "Price Enquiry"),
        ("callback_requested", "Callback Requested"),
        ("meeting_requested", "Meeting Requested"),
        ("complaint", "Complaint"),
        ("unavailable", "Unavailable"),
        ("invalid_contact", "Invalid Contact"),
        ("do_not_contact", "Do Not Contact"),
    ]
    ACTION_CHOICES = [
        ("call_immediately", "Call Immediately"),
        ("send_whatsapp_info", "Send WhatsApp Information"),
        ("schedule_followup", "Schedule Follow-up"),
        ("arrange_meeting", "Arrange Meeting"),
        ("send_quotation", "Send Quotation"),
        ("escalate_manager", "Escalate to Manager"),
        ("close_lost", "Close as Lost"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="ai_lead_analyses")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="ai_lead_analyses")
    lead = models.OneToOneField("leads.Lead", on_delete=models.CASCADE, related_name="ai_analysis")
    requirement = models.TextField(blank=True, default="")
    product_interest = models.CharField(max_length=200, blank=True, default="")
    budget = models.CharField(max_length=120, blank=True, default="")
    timeline = models.CharField(max_length=120, blank=True, default="")
    location = models.CharField(max_length=120, blank=True, default="")
    concerns = models.TextField(blank=True, default="")
    interaction_summary = models.TextField(blank=True, default="")
    intent = models.CharField(max_length=32, choices=INTENT_CHOICES, default="needs_info")
    next_best_action = models.CharField(max_length=32, choices=ACTION_CHOICES, default="schedule_followup")
    recommended_reply = models.TextField(blank=True, default="")
    confidence = models.FloatField(default=0.0)
    source_references = models.JSONField(default=list, blank=True)
    analyzed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ai_engine_lead_analysis"


class AIScoringRuleConfig(UUIDTimeStampedModel):
    """Configurable AI lead qualification scoring rule weights per project."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="ai_scoring_rules")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="ai_scoring_rules")
    code = models.SlugField(max_length=64)
    label = models.CharField(max_length=140)
    points = models.IntegerField(default=10)
    rule_version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ai_engine_scoring_rule_config"
        unique_together = [("project", "code")]
        ordering = ["-points", "label"]


class AILeadScoreHistory(UUIDTimeStampedModel):
    """Auditable AI scoring snapshots with classification (Hot/Warm/Cold) and reasoning."""

    CLASSIFICATION_CHOICES = [
        ("hot", "Hot (75-100)"),
        ("warm", "Warm (40-74)"),
        ("cold", "Cold (0-39)"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="ai_score_history")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="ai_score_history")
    lead = models.ForeignKey("leads.Lead", on_delete=models.CASCADE, related_name="ai_score_history")
    score = models.PositiveIntegerField(default=0)
    classification = models.CharField(max_length=16, choices=CLASSIFICATION_CHOICES, default="cold")
    reasoning_summary = models.TextField(blank=True, default="")
    rule_version = models.PositiveIntegerField(default=1)
    applied_rules = models.JSONField(default=list, blank=True)
    explainability = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "ai_engine_lead_score_history"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["lead", "created_at"]),
        ]
