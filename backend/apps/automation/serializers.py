from rest_framework import serializers
from .models import AutomationExecution, AutomationRule


class AutomationRuleSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    execution_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = AutomationRule
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "name",
            "description",
            "trigger_event",
            "conditions",
            "actions",
            "workflow_graph",
            "is_template",
            "template_category",
            "is_active",
            "priority",
            "execution_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]


class AutomationExecutionSerializer(serializers.ModelSerializer):
    rule_name = serializers.CharField(source="rule.name", read_only=True)
    lead_name = serializers.CharField(source="lead.full_name", read_only=True, default="")

    class Meta:
        model = AutomationExecution
        fields = [
            "id",
            "organization",
            "project",
            "rule",
            "rule_name",
            "lead",
            "lead_name",
            "idempotency_key",
            "trigger_payload",
            "status",
            "step_results",
            "next_step_index",
            "scheduled_resume_at",
            "approved_by",
            "approved_at",
            "approval_notes",
            "retry_count",
            "max_retries",
            "error_message",
            "started_at",
            "completed_at",
            "created_at",
        ]
