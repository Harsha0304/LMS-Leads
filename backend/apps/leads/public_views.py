from datetime import timedelta
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.campaigns.models import Campaign
from apps.custom_fields.models import CustomFieldDefinition
from apps.custom_fields.serializers import CustomFieldDefinitionSerializer
from apps.followups.models import FollowUpTask
from apps.lead_sources.models import LeadSource
from apps.projects.models import Project
from .services import create_lead_record


class PublicLeadFormConfigView(APIView):
    """Public metadata endpoint allowing embedded web forms to render dynamic fields."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Get public lead capture form configuration")
    def get(self, request, public_key: str):
        project = (
            Project.objects.select_related("organization")
            .filter(public_key=public_key, is_active=True, organization__is_active=True)
            .first()
        )
        if not project:
            return Response({"detail": "Form not found."}, status=status.HTTP_404_NOT_FOUND)

        capture_cfg = project.lead_capture_settings or {}
        if not capture_cfg.get("enabled", True):
            return Response({"detail": "Public form is disabled for this project."}, status=status.HTTP_403_FORBIDDEN)

        custom_fields = CustomFieldDefinition.objects.filter(
            project=project, is_active=True, show_in_public_form=True
        ).order_by("display_order")

        return Response(
            {
                "project_name": project.name,
                "organization_name": project.organization.name,
                "require_consent": capture_cfg.get("require_consent", True),
                "consent_text": capture_cfg.get("consent_text", "I agree to be contacted regarding this inquiry."),
                "required_fields": capture_cfg.get("required_fields", ["full_name", "phone"]),
                "custom_fields": CustomFieldDefinitionSerializer(custom_fields, many=True).data,
            }
        )


class PublicLeadCaptureView(APIView):
    """Public lead intake API with rate limiting, bot honeypot, UTM attribution, and auto-assignment."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public_form"

    @extend_schema(summary="Submit public lead capture form")
    def post(self, request, public_key: str):
        project = (
            Project.objects.select_related("organization")
            .filter(public_key=public_key, is_active=True, organization__is_active=True)
            .first()
        )
        if not project:
            return Response({"detail": "Invalid form key."}, status=status.HTTP_404_NOT_FOUND)

        capture_cfg = project.lead_capture_settings or {}
        if not capture_cfg.get("enabled", True):
            return Response({"detail": "Public lead capture is disabled."}, status=status.HTTP_403_FORBIDDEN)

        # Bot protection honeypot hook
        honeypot_field = capture_cfg.get("honeypot_field", "website_hp")
        if request.data.get(honeypot_field):
            return Response({"detail": "Submission rejected."}, status=status.HTTP_400_BAD_REQUEST)

        full_name = str(request.data.get("full_name", "")).strip()
        phone = str(request.data.get("phone", "")).strip()
        email = str(request.data.get("email", "")).strip()
        company = str(request.data.get("company", "")).strip()
        notes = str(request.data.get("notes", "")).strip()
        consent_given = bool(request.data.get("consent_given", False))

        errors = {}
        if not full_name:
            errors["full_name"] = "Full name is required."
        required_fields = capture_cfg.get("required_fields", [])
        if "phone" in required_fields and not phone:
            errors["phone"] = "Phone number is required."
        if "email" in required_fields and not email:
            errors["email"] = "Email address is required."
        if not phone and not email:
            errors["contact"] = "Please provide either a phone number or email address."
        if email:
            try:
                validate_email(email)
            except DjangoValidationError:
                errors["email"] = "Enter a valid email address."
        if capture_cfg.get("require_consent", True) and not consent_given:
            errors["consent_given"] = "Consent is required to submit this form."

        if errors:
            return Response(
                {"error": {"code": "validation_error", "message": "Validation failed.", "details": errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        utm_source = str(request.data.get("utm_source", "")).strip()
        utm_medium = str(request.data.get("utm_medium", "")).strip()
        utm_campaign = str(request.data.get("utm_campaign", "")).strip()
        utm_term = str(request.data.get("utm_term", "")).strip()
        utm_content = str(request.data.get("utm_content", "")).strip()

        source_code = request.data.get("source_code") or "website"
        lead_source = (
            LeadSource.objects.filter(project=project, code=source_code, is_active=True).first()
            or LeadSource.objects.filter(project=project, channel="website", is_active=True).first()
        )
        campaign = None
        if utm_campaign:
            campaign = Campaign.objects.filter(project=project, utm_campaign=utm_campaign).first()

        lead = create_lead_record(
            project=project,
            validated_data={
                "full_name": full_name,
                "phone": phone,
                "email": email,
                "company": company,
                "notes": notes,
                "lead_source": lead_source,
                "campaign": campaign,
                "consent_given": consent_given,
                "consent_timestamp": timezone.now() if consent_given else None,
                "consent_text": capture_cfg.get("consent_text", ""),
                "utm_source": utm_source,
                "utm_medium": utm_medium,
                "utm_campaign": utm_campaign,
                "utm_term": utm_term,
                "utm_content": utm_content,
            },
            custom_fields_payload=request.data.get("custom_fields", {}),
            actor=None,
            request=request,
            enforce_required_custom=True,
            public_only_custom=True,
            auto_assign=True,
        )

        # Create first-contact follow-up task when configured
        if capture_cfg.get("auto_create_followup", True):
            hours = int(capture_cfg.get("first_followup_hours", 4))
            due_at = timezone.now() + timedelta(hours=hours)
            FollowUpTask.objects.create(
                organization=project.organization,
                project=project,
                lead=lead,
                assigned_to=lead.owner,
                title=f"First contact call with {lead.full_name}",
                description="Auto-generated first-contact follow-up from public lead form.",
                due_at=due_at,
                reminder_at=due_at - timedelta(minutes=30),
                status="pending",
            )
            lead.next_followup_at = due_at
            lead.save(update_fields=["next_followup_at", "updated_at"])

        return Response(
            {
                "status": "submitted",
                "lead_id": str(lead.id),
                "is_potential_duplicate": lead.is_potential_duplicate,
                "assigned_to_id": str(lead.owner_id) if lead.owner_id else None,
            },
            status=status.HTTP_201_CREATED,
        )
