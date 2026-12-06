import hashlib
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .adapters import get_adapter, process_webhook_event
from .models import IntegrationConnection, WebhookEvent
from .serializers import IntegrationConnectionSerializer, WebhookEventSerializer


class IntegrationConnectionViewSet(viewsets.ModelViewSet):
    serializer_class = IntegrationConnectionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "provider", "status", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return IntegrationConnection.objects.select_related("project").filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "integration.manage")
        conn = serializer.save(organization=project.organization)
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="integration.created",
            entity_type="IntegrationConnection",
            entity_id=str(conn.id),
            request=self.request,
            metadata={"provider": conn.provider, "status": conn.status},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "integration.manage")
        conn = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=instance.organization,
            project=instance.project,
            action="integration.updated",
            entity_type="IntegrationConnection",
            entity_id=str(conn.id),
            request=self.request,
        )


class WebhookEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WebhookEventSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "connection", "status"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return WebhookEvent.objects.select_related("connection", "project").filter(project__in=projects)

    @action(detail=True, methods=["post"])
    def replay(self, request, pk=None):
        event = self.get_object()
        require_project_permission(request.user, event.project, "integration.manage")
        event.retry_count += 1
        event.status = "retrying"
        event.save(update_fields=["retry_count", "status", "updated_at"])
        process_webhook_event(event)
        return Response(WebhookEventSerializer(event).data)


class InboundWebhookView(APIView):
    """Receives inbound integration webhooks with signature verification and idempotency."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, connection_id: str):
        connection = IntegrationConnection.objects.select_related("project", "organization").filter(
            id=connection_id, is_active=True
        ).first()
        if not connection:
            return Response({"detail": "Integration connection not found."}, status=status.HTTP_404_NOT_FOUND)

        adapter = get_adapter(connection)
        creds = adapter.get_credentials()
        if adapter.required_credential_keys and not adapter.has_required_credentials():
            return Response(
                {"detail": "Connector is awaiting configuration."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        sig_header = request.META.get("HTTP_X_WEBHOOK_SIGNATURE", "") or request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
        if creds.get("webhook_secret"):
            if not adapter.verify_signature(request.body, sig_header):
                return Response({"detail": "Invalid webhook signature."}, status=status.HTTP_401_UNAUTHORIZED)
            sig_valid = True
        else:
            sig_valid = False

        idempotency_key = (
            request.META.get("HTTP_X_IDEMPOTENCY_KEY")
            or request.data.get("idempotency_key")
            or hashlib.sha256(request.body).hexdigest()
        )

        existing = WebhookEvent.objects.filter(connection=connection, idempotency_key=idempotency_key).first()
        if existing:
            return Response(
                {
                    "status": "duplicate_ignored",
                    "event_id": str(existing.id),
                    "event_status": existing.status,
                },
                status=status.HTTP_200_OK,
            )

        event = WebhookEvent.objects.create(
            organization=connection.organization,
            project=connection.project,
            connection=connection,
            idempotency_key=idempotency_key,
            event_type=request.data.get("event_type", "lead.inbound"),
            payload=request.data if isinstance(request.data, dict) else {},
            signature_valid=sig_valid,
            status="received",
        )
        process_webhook_event(event)
        return Response(
            {
                "status": event.status,
                "event_id": str(event.id),
                "created_lead_id": str(event.created_lead_id) if event.created_lead_id else None,
            },
            status=status.HTTP_202_ACCEPTED if event.status == "processed" else status.HTTP_200_OK,
        )
