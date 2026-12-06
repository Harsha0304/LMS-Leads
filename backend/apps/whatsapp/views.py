import hashlib
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_engine.providers import AIBudgetExceededError, AICredentialsMissingError, AIProviderRequestError
from apps.assignment.services import validate_eligible_owner
from apps.audit_logs.services import record_audit_log
from apps.leads.models import Lead
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_organizations,
    get_accessible_projects,
    is_platform_admin,
    require_org_permission,
    require_project_permission,
)
from .client import MetaWhatsAppCloudClient, WhatsAppAPIError, WhatsAppCredentialsMissingError
from .models import (
    WhatsAppAccount,
    WhatsAppConversation,
    WhatsAppPhoneNumber,
    WhatsAppTemplate,
    WhatsAppWebhookEvent,
)
from .serializers import (
    WhatsAppAccountSerializer,
    WhatsAppConversationSerializer,
    WhatsAppMessageSerializer,
    WhatsAppPhoneNumberSerializer,
    WhatsAppTemplateSerializer,
    WhatsAppWebhookEventSerializer,
)
from .services import (
    get_or_create_conversation,
    process_meta_webhook_payload,
    send_whatsapp_message,
    suggest_ai_reply_for_conversation,
)

User = get_user_model()


class WhatsAppAccountViewSet(viewsets.ModelViewSet):
    serializer_class = WhatsAppAccountSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "project", "status", "is_active"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return WhatsAppAccount.objects.filter(organization__in=orgs)

    def perform_create(self, serializer):
        project = serializer.validated_data.get("project")
        org = project.organization if project else serializer.validated_data.get("organization")
        if project:
            require_project_permission(self.request.user, project, "whatsapp.manage")
        elif org:
            require_org_permission(self.request.user, org, "whatsapp.manage")
        else:
            orgs = list(get_accessible_organizations(self.request.user))
            if not orgs:
                raise PermissionDenied("No accessible organization.")
            org = orgs[0]
            require_org_permission(self.request.user, org, "whatsapp.manage")
        acc = serializer.save(organization=org)
        record_audit_log(
            actor=self.request.user,
            organization=org,
            project=project,
            action="whatsapp.account_created",
            entity_type="WhatsAppAccount",
            entity_id=str(acc.id),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="test-connection")
    def test_connection(self, request, pk=None):
        account = self.get_object()
        require_org_permission(request.user, account.organization, "whatsapp.manage")
        client = MetaWhatsAppCloudClient(account)
        try:
            data = client.test_connection()
            return Response({"status": "connected", "details": data})
        except WhatsAppCredentialsMissingError as exc:
            return Response({"status": "awaiting_credentials", "detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except WhatsAppAPIError as exc:
            return Response({"status": account.status, "detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    @action(detail=True, methods=["post"])
    def disconnect(self, request, pk=None):
        account = self.get_object()
        require_org_permission(request.user, account.organization, "whatsapp.manage")
        account.status = "disconnected"
        account.is_active = False
        account.save(update_fields=["status", "is_active", "updated_at"])
        return Response({"status": "disconnected"})


class WhatsAppPhoneNumberViewSet(viewsets.ModelViewSet):
    serializer_class = WhatsAppPhoneNumberSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "account", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return WhatsAppPhoneNumber.objects.select_related("account", "project").filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        account = serializer.validated_data["account"]
        require_project_permission(self.request.user, project, "whatsapp.manage")
        if account.organization_id != project.organization_id:
            raise ValidationError({"account": "WhatsApp account belongs to another organization."})
        serializer.save(organization=project.organization)


class WhatsAppTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = WhatsAppTemplateSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "account", "status", "category"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return WhatsAppTemplate.objects.filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "whatsapp.manage")
        serializer.save(organization=project.organization)


class WhatsAppConversationViewSet(viewsets.ModelViewSet):
    serializer_class = WhatsAppConversationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "status", "assigned_to", "ai_mode", "human_takeover", "lead"]
    search_fields = ["customer_name", "customer_phone", "last_message_preview"]

    def get_queryset(self):
        user = self.request.user
        projects = get_accessible_projects(user)
        qs = WhatsAppConversation.objects.select_related("lead", "lead__stage", "assigned_to", "project", "phone_number").filter(
            project__in=projects
        )
        if not is_platform_admin(user):
            view_all_ids = [p.id for p in projects if can_view_all_project_leads(user, p)]
            own_ids = [p.id for p in projects if p.id not in view_all_ids]
            if own_ids:
                from django.db.models import Q
                qs = qs.filter(Q(project_id__in=view_all_ids) | (Q(project_id__in=own_ids) & (Q(assigned_to=user) | Q(lead__owner=user))))
        return qs

    @action(detail=False, methods=["post"], url_path="start")
    def start_for_lead(self, request):
        lead_id = request.data.get("lead_id")
        lead = Lead.objects.select_related("project", "organization").filter(id=lead_id).first()
        if not lead or not get_accessible_projects(request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead not found or inaccessible.")
        require_project_permission(request.user, lead.project, "whatsapp.view")
        phone_obj = (
            WhatsAppPhoneNumber.objects.filter(project=lead.project, is_active=True, is_default=True).first()
            or WhatsAppPhoneNumber.objects.filter(project=lead.project, is_active=True).first()
        )
        if not phone_obj:
            raise ValidationError({"phone_number": "No active WhatsApp phone number configured for this project."})
        conv = get_or_create_conversation(phone_number=phone_obj, lead=lead)
        return Response(WhatsAppConversationSerializer(conv).data)

    @action(detail=True, methods=["get"])
    def messages(self, request, pk=None):
        conv = self.get_object()
        if conv.unread_count > 0:
            conv.unread_count = 0
            conv.save(update_fields=["unread_count"])
        msgs = conv.messages.select_related("sender_user").all()
        return Response(WhatsAppMessageSerializer(msgs, many=True).data)

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "whatsapp.send")
        msg_type = request.data.get("message_type", "text")
        template_id = request.data.get("template_id")
        template = WhatsAppTemplate.objects.filter(id=template_id).first() if template_id else None
        msg = send_whatsapp_message(
            conversation=conv,
            body=request.data.get("body", ""),
            message_type=msg_type,
            template=template,
            template_params=request.data.get("template_params", {}),
            media_url=request.data.get("media_url", ""),
            media_filename=request.data.get("media_filename", ""),
            sender_type="human_agent",
            sender_user=request.user,
            request=request,
        )
        return Response(WhatsAppMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "whatsapp.send")
        user_id = request.data.get("assigned_to")
        target = User.objects.filter(id=user_id).first() if user_id else None
        if target:
            validate_eligible_owner(conv.project, target)
        conv.assigned_to = target
        conv.save(update_fields=["assigned_to", "updated_at"])
        return Response(WhatsAppConversationSerializer(conv).data)

    @action(detail=True, methods=["post"])
    def takeover(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "whatsapp.send")
        conv.human_takeover = True
        conv.human_takeover_at = timezone.now()
        conv.human_takeover_by = request.user
        conv.ai_mode = "off"
        conv.assigned_to = conv.assigned_to or request.user
        conv.save(update_fields=["human_takeover", "human_takeover_at", "human_takeover_by", "ai_mode", "assigned_to", "updated_at"])
        record_audit_log(
            actor=request.user,
            organization=conv.organization,
            project=conv.project,
            action="whatsapp.human_takeover",
            entity_type="WhatsAppConversation",
            entity_id=str(conv.id),
            request=request,
        )
        return Response(WhatsAppConversationSerializer(conv).data)

    @action(detail=True, methods=["post"], url_path="enable-ai")
    def enable_ai(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "whatsapp.send")
        mode = request.data.get("ai_mode", "assist")
        if mode not in ("off", "assist", "auto"):
            raise ValidationError({"ai_mode": "Invalid AI mode."})
        conv.human_takeover = False
        conv.ai_mode = mode
        conv.save(update_fields=["human_takeover", "ai_mode", "updated_at"])
        return Response(WhatsAppConversationSerializer(conv).data)

    @action(detail=True, methods=["post"], url_path="add-note")
    def add_note(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "whatsapp.send")
        note_text = str(request.data.get("note", "")).strip()
        if not note_text:
            raise ValidationError({"note": "Note text is required."})
        notes = list(conv.internal_notes or [])
        notes.append({
            "author": request.user.full_name,
            "note": note_text,
            "created_at": timezone.now().isoformat(),
        })
        conv.internal_notes = notes
        conv.save(update_fields=["internal_notes", "updated_at"])
        return Response(WhatsAppConversationSerializer(conv).data)

    @action(detail=True, methods=["post"], url_path="suggest-reply")
    def suggest_reply(self, request, pk=None):
        conv = self.get_object()
        require_project_permission(request.user, conv.project, "ai.use")
        try:
            suggestion = suggest_ai_reply_for_conversation(conv)
            return Response(suggestion)
        except AICredentialsMissingError as exc:
            return Response({"detail": str(exc), "status": "awaiting_credentials"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except AIBudgetExceededError as exc:
            return Response({"detail": str(exc), "status": "budget_blocked"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except AIProviderRequestError as exc:
            return Response({"detail": str(exc), "status": "provider_error"}, status=status.HTTP_502_BAD_GATEWAY)


class WhatsAppWebhookEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WhatsAppWebhookEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return WhatsAppWebhookEvent.objects.filter(organization__in=orgs)


class MetaWhatsAppWebhookView(APIView):
    """Official Meta Cloud API webhook verification handshake (GET) & event receiver (POST)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        mode = request.query_params.get("hub.mode")
        token = request.query_params.get("hub.verify_token")
        challenge = request.query_params.get("hub.challenge", "")
        if mode == "subscribe" and token and WhatsAppAccount.objects.filter(webhook_verify_token=token, is_active=True).exists():
            return HttpResponse(challenge, status=200, content_type="text/plain")
        return HttpResponse("Forbidden", status=403)

    def post(self, request):
        sig_header = request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
        payload = request.data if isinstance(request.data, dict) else {}

        # Identify phone_number_id to verify account App Secret signature
        phone_number_id = None
        for entry in payload.get("entry", []):
            for ch in entry.get("changes", []):
                phone_number_id = ((ch.get("value") or {}).get("metadata") or {}).get("phone_number_id")
                if phone_number_id:
                    break

        phone_obj = (
            WhatsAppPhoneNumber.objects.select_related("account", "organization")
            .filter(phone_number_id=phone_number_id)
            .first()
            if phone_number_id
            else None
        )
        account = phone_obj.account if phone_obj else None

        sig_valid = False
        if account and account.encrypted_app_secret:
            client = MetaWhatsAppCloudClient(account)
            if not client.verify_webhook_signature(request.body, sig_header):
                return Response({"detail": "Invalid X-Hub-Signature-256."}, status=status.HTTP_403_FORBIDDEN)
            sig_valid = True

        idemp_key = hashlib.sha256(request.body).hexdigest()
        existing = WhatsAppWebhookEvent.objects.filter(idempotency_key=idemp_key).first()
        if existing:
            return Response({"status": "duplicate_ignored", "event_id": str(existing.id)}, status=status.HTTP_200_OK)

        evt = WhatsAppWebhookEvent.objects.create(
            organization=account.organization if account else None,
            account=account,
            idempotency_key=idemp_key,
            payload=payload,
            signature_valid=sig_valid,
            status="received",
        )
        try:
            summary = process_meta_webhook_payload(payload)
            evt.status = "processed"
            evt.processed_at = timezone.now()
            evt.save(update_fields=["status", "processed_at"])
            return Response({"status": "processed", **summary}, status=status.HTTP_200_OK)
        except Exception as exc:
            evt.status = "failed"
            evt.error_message = str(exc)
            evt.save(update_fields=["status", "error_message"])
            return Response({"status": "error", "detail": str(exc)}, status=status.HTTP_200_OK)
