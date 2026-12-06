from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .models import CustomFieldDefinition
from .serializers import CustomFieldDefinitionSerializer
from .services import create_definition_version


class CustomFieldDefinitionViewSet(viewsets.ModelViewSet):
    serializer_class = CustomFieldDefinitionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "is_active", "field_type"]
    pagination_class = None

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return CustomFieldDefinition.objects.prefetch_related("versions").filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "custom_field.configure")
        defn = serializer.save(organization=project.organization, current_version_number=1)
        create_definition_version(defn)
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="custom_field.created",
            entity_type="CustomFieldDefinition",
            entity_id=str(defn.id),
            request=self.request,
            metadata={"field_key": defn.field_key, "field_type": defn.field_type},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "custom_field.configure")
        next_version = instance.current_version_number + 1
        defn = serializer.save(current_version_number=next_version)
        create_definition_version(defn)
        record_audit_log(
            actor=self.request.user,
            organization=instance.organization,
            project=instance.project,
            action="custom_field.updated",
            entity_type="CustomFieldDefinition",
            entity_id=str(defn.id),
            request=self.request,
            metadata={"field_key": defn.field_key, "version": next_version},
        )
