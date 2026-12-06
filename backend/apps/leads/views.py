import csv
import io
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.assignment.services import assign_lead
from apps.audit_logs.services import record_audit_log
from apps.common.utils import sanitize_csv_cell
from apps.custom_fields.services import save_lead_custom_fields, validate_custom_field_payload
from apps.pipeline.models import PipelineStage
from apps.pipeline.services import move_lead_to_stage
from apps.projects.models import Project
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_projects,
    is_platform_admin,
    require_project_permission,
)
from apps.scoring.services import calculate_lead_score
from .filters import LeadFilter
from .models import CSVImportJob, Lead
from .serializers import CSVImportJobSerializer, LeadDetailSerializer, LeadListSerializer, LeadWriteSerializer
from .services import (
    create_lead_record,
    find_potential_duplicate,
    parse_csv_preview,
    process_csv_import_job,
)

User = get_user_model()


class LeadViewSet(viewsets.ModelViewSet):
    """Complete multi-tenant Lead management API with strict RBAC and isolation."""

    permission_classes = [IsAuthenticated]
    filterset_class = LeadFilter
    search_fields = ["full_name", "email", "phone", "company", "notes"]
    ordering_fields = ["created_at", "updated_at", "qualification_score", "next_followup_at", "full_name"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return LeadDetailSerializer
        if self.action in ("create", "update", "partial_update"):
            return LeadWriteSerializer
        return LeadListSerializer

    def get_queryset(self):
        user = self.request.user
        base_qs = Lead.objects.select_related(
            "organization",
            "project",
            "owner",
            "stage",
            "lead_source",
            "campaign",
            "duplicate_of",
        ).prefetch_related("field_values__definition", "field_values__definition_version")

        # Exclude archived by default unless explicitly requested
        include_archived = self.request.query_params.get("include_archived") == "true"
        is_archived_param = self.request.query_params.get("is_archived")
        if not include_archived and is_archived_param is None:
            base_qs = base_qs.filter(is_archived=False)

        if is_platform_admin(user):
            return base_qs

        accessible_projects = list(get_accessible_projects(user))
        if not accessible_projects:
            return Lead.objects.none()

        full_view_project_ids = []
        own_only_project_ids = []
        for proj in accessible_projects:
            if can_view_all_project_leads(user, proj):
                full_view_project_ids.append(proj.id)
            else:
                own_only_project_ids.append(proj.id)

        q = Q()
        if full_view_project_ids:
            q |= Q(project_id__in=full_view_project_ids)
        if own_only_project_ids:
            q |= Q(project_id__in=own_only_project_ids, owner=user)

        return base_qs.filter(q)

    def create(self, request, *args, **kwargs):
        serializer = LeadWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.validated_data["project"]
        require_project_permission(request.user, project, "lead.create")

        data = dict(serializer.validated_data)
        data.pop("project", None)
        custom_fields_payload = data.pop("custom_fields", {})
        lead_source = data.get("lead_source")
        if lead_source and lead_source.project_id != project.id:
            raise ValidationError({"lead_source": "Lead source does not belong to this project."})
        campaign = data.get("campaign")
        if campaign and campaign.project_id != project.id:
            raise ValidationError({"campaign": "Campaign does not belong to this project."})
        stage = data.get("stage")
        if stage and stage.project_id != project.id:
            raise ValidationError({"stage": "Pipeline stage does not belong to this project."})

        lead = create_lead_record(
            project=project,
            validated_data=data,
            custom_fields_payload=custom_fields_payload,
            actor=request.user,
            request=request,
        )
        return Response(LeadDetailSerializer(lead).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        lead = self.get_object()
        require_project_permission(request.user, lead.project, "lead.update")
        if not can_view_all_project_leads(request.user, lead.project) and lead.owner_id != request.user.id:
            raise PermissionDenied("You can only update leads assigned to you.")

        serializer = LeadWriteSerializer(lead, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("project", None)
        custom_fields_payload = data.pop("custom_fields", None)
        new_owner = data.pop("owner", serializers_sentinel := object())

        if custom_fields_payload is not None:
            validated_custom = validate_custom_field_payload(
                lead.project, custom_fields_payload, enforce_required=False
            )
            merged_custom = {**(lead.custom_data or {}), **validated_custom}
            lead.custom_data = merged_custom
            save_lead_custom_fields(lead, validated_custom)

        for attr, value in data.items():
            setattr(lead, attr, value)

        lead.qualification_score = calculate_lead_score(lead)
        lead.save()

        if new_owner is not serializers_sentinel:
            require_project_permission(request.user, lead.project, "lead.assign")
            assign_lead(lead=lead, new_owner=new_owner, assigned_by=request.user, request=request)

        record_audit_log(
            actor=request.user,
            organization=lead.organization,
            project=lead.project,
            action="lead.updated",
            entity_type="Lead",
            entity_id=str(lead.id),
            request=request,
        )
        lead.refresh_from_db()
        return Response(LeadDetailSerializer(lead).data)

    def destroy(self, request, *args, **kwargs):
        lead = self.get_object()
        require_project_permission(request.user, lead.project, "lead.archive")
        lead.archive(user=request.user)
        record_audit_log(
            actor=request.user,
            organization=lead.organization,
            project=lead.project,
            action="lead.archived",
            entity_type="Lead",
            entity_id=str(lead.id),
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        lead = self.get_object()
        require_project_permission(request.user, lead.project, "lead.archive")
        lead.archive(user=request.user)
        record_audit_log(
            actor=request.user,
            organization=lead.organization,
            project=lead.project,
            action="lead.archived",
            entity_type="Lead",
            entity_id=str(lead.id),
            request=request,
        )
        return Response({"status": "archived"})

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        lead = self.get_object()
        require_project_permission(request.user, lead.project, "lead.assign")
        owner_id = request.data.get("owner_id")
        reason = request.data.get("reason", "")
        new_owner = User.objects.filter(id=owner_id).first() if owner_id else None
        if owner_id and not new_owner:
            raise ValidationError({"owner_id": "User not found."})
        assign_lead(
            lead=lead,
            new_owner=new_owner,
            assigned_by=request.user,
            assignment_type="manual",
            reason=reason,
            request=request,
        )
        return Response(LeadDetailSerializer(lead).data)

    @action(detail=True, methods=["post"], url_path="move-stage")
    def move_stage(self, request, pk=None):
        lead = self.get_object()
        require_project_permission(request.user, lead.project, "pipeline.move_stage")
        if not can_view_all_project_leads(request.user, lead.project) and lead.owner_id != request.user.id:
            raise PermissionDenied("You can only move stages for leads assigned to you.")
        stage_id = request.data.get("stage_id")
        note = request.data.get("note", "")
        lost_reason = request.data.get("lost_reason", "")
        stage = PipelineStage.objects.filter(id=stage_id).first()
        if not stage:
            raise ValidationError({"stage_id": "Pipeline stage not found."})
        move_lead_to_stage(
            lead=lead,
            to_stage=stage,
            user=request.user,
            note=note,
            lost_reason=lost_reason,
            request=request,
        )
        return Response(LeadDetailSerializer(lead).data)

    @action(detail=False, methods=["post"], url_path="bulk-assign")
    def bulk_assign(self, request):
        lead_ids = request.data.get("lead_ids", [])
        owner_id = request.data.get("owner_id")
        reason = request.data.get("reason", "Bulk assignment")
        if not lead_ids:
            raise ValidationError({"lead_ids": "Provide at least one lead ID."})

        new_owner = User.objects.filter(id=owner_id).first() if owner_id else None
        if owner_id and not new_owner:
            raise ValidationError({"owner_id": "User not found."})

        leads = list(self.get_queryset().filter(id__in=lead_ids))
        if len(leads) != len(set(str(i) for i in lead_ids)):
            raise PermissionDenied("One or more leads do not exist or are outside your permitted scope.")

        for lead in leads:
            require_project_permission(request.user, lead.project, "lead.assign")
            assign_lead(
                lead=lead,
                new_owner=new_owner,
                assigned_by=request.user,
                assignment_type="manual",
                reason=reason,
                request=request,
            )
        return Response({"updated_count": len(leads)})

    @action(detail=False, methods=["post"], url_path="bulk-status")
    def bulk_status(self, request):
        lead_ids = request.data.get("lead_ids", [])
        new_status = request.data.get("status")
        valid_statuses = {c[0] for c in Lead.STATUS_CHOICES}
        if new_status not in valid_statuses:
            raise ValidationError({"status": "Invalid lead status."})

        leads = list(self.get_queryset().filter(id__in=lead_ids))
        if len(leads) != len(set(str(i) for i in lead_ids)):
            raise PermissionDenied("One or more leads are outside your permitted scope.")

        for lead in leads:
            require_project_permission(request.user, lead.project, "lead.update")
            lead.status = new_status
            lead.save(update_fields=["status", "updated_at"])
        return Response({"updated_count": len(leads)})

    @action(detail=False, methods=["get"], url_path="check-duplicate")
    def check_duplicate(self, request):
        project_id = request.query_params.get("project_id")
        project = get_accessible_projects(request.user).filter(id=project_id).first()
        if not project:
            raise PermissionDenied("Project not found or inaccessible.")
        dup = find_potential_duplicate(
            project,
            email=request.query_params.get("email", ""),
            phone=request.query_params.get("phone", ""),
        )
        if dup:
            return Response({"is_duplicate": True, "duplicate_lead": LeadListSerializer(dup).data})
        return Response({"is_duplicate": False, "duplicate_lead": None})

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        project_id = request.query_params.get("project")
        proj = None
        if project_id:
            proj = Project.objects.select_related("organization").filter(id=project_id).first()
            if not proj:
                raise PermissionDenied("Project not found.")
            require_project_permission(request.user, proj, "lead.export")
        else:
            accessible = list(get_accessible_projects(request.user))
            if not accessible:
                raise PermissionDenied("No accessible projects.")
            for p in accessible:
                require_project_permission(request.user, p, "lead.export")

        qs = self.filter_queryset(self.get_queryset())
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "ID",
                "Full Name",
                "Phone",
                "Email",
                "Company",
                "Project",
                "Stage",
                "Status",
                "Priority",
                "Score",
                "Owner",
                "Source",
                "Campaign",
                "Created At",
            ]
        )
        count = 0
        for lead in qs.iterator(chunk_size=500):
            count += 1
            writer.writerow(
                [
                    sanitize_csv_cell(lead.id),
                    sanitize_csv_cell(lead.full_name),
                    sanitize_csv_cell(lead.phone),
                    sanitize_csv_cell(lead.email),
                    sanitize_csv_cell(lead.company),
                    sanitize_csv_cell(lead.project.name),
                    sanitize_csv_cell(lead.stage.name if lead.stage else ""),
                    sanitize_csv_cell(lead.status),
                    sanitize_csv_cell(lead.priority),
                    sanitize_csv_cell(lead.qualification_score),
                    sanitize_csv_cell(lead.owner.full_name if lead.owner else "Unassigned"),
                    sanitize_csv_cell(lead.lead_source.name if lead.lead_source else ""),
                    sanitize_csv_cell(lead.campaign.name if lead.campaign else ""),
                    sanitize_csv_cell(lead.created_at.isoformat()),
                ]
            )

        record_audit_log(
            actor=request.user,
            organization=proj.organization if proj else None,
            project=proj,
            action="lead.exported_csv",
            entity_type="Lead",
            request=request,
            metadata={"exported_count": count},
        )
        resp = HttpResponse(buffer.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="bizentrix_leads_export.csv"'
        return resp

    @action(detail=False, methods=["post"], url_path="import-preview")
    def import_preview(self, request):
        project_id = request.data.get("project_id")
        project = get_accessible_projects(request.user).filter(id=project_id).first()
        if not project:
            raise PermissionDenied("Project not found or inaccessible.")
        require_project_permission(request.user, project, "lead.import")

        upload = request.FILES.get("file")
        csv_text = request.data.get("csv_text")
        file_name = "upload.csv"
        if upload:
            if not upload.name.lower().endswith(".csv"):
                raise ValidationError({"file": "Only .csv files are permitted."})
            file_name = upload.name
            csv_text = upload.read().decode("utf-8-sig", errors="replace")
        elif not csv_text:
            raise ValidationError({"file": "Provide a CSV file or csv_text."})

        headers, preview_rows, total_rows = parse_csv_preview(csv_text)
        if not headers:
            raise ValidationError({"file": "CSV file has no header row."})

        job = CSVImportJob.objects.create(
            organization=project.organization,
            project=project,
            uploaded_by=request.user,
            file_name=file_name,
            raw_csv_text=csv_text,
            headers=headers,
            total_rows=total_rows,
            status="previewed",
        )
        return Response(
            {
                "job_id": str(job.id),
                "file_name": file_name,
                "headers": headers,
                "preview_rows": preview_rows,
                "total_rows": total_rows,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="import-confirm")
    def import_confirm(self, request):
        job_id = request.data.get("job_id")
        column_mapping = request.data.get("column_mapping", {})
        skip_duplicates = bool(request.data.get("skip_duplicates", False))

        job = CSVImportJob.objects.select_related("project", "organization").filter(id=job_id).first()
        if not job or not get_accessible_projects(request.user).filter(id=job.project_id).exists():
            raise PermissionDenied("Import job not found or inaccessible.")
        require_project_permission(request.user, job.project, "lead.import")

        job.column_mapping = column_mapping
        job.save(update_fields=["column_mapping", "updated_at"])

        process_csv_import_job(job, actor=request.user, skip_duplicates=skip_duplicates)
        record_audit_log(
            actor=request.user,
            organization=job.organization,
            project=job.project,
            action="lead.imported_csv",
            entity_type="CSVImportJob",
            entity_id=str(job.id),
            request=request,
            metadata={
                "created": job.created_count,
                "duplicates": job.duplicate_count,
                "failed": job.failed_count,
            },
        )
        return Response(CSVImportJobSerializer(job).data)

    @action(detail=False, methods=["get"], url_path="import-failed-csv")
    def import_failed_csv(self, request):
        job_id = request.query_params.get("job_id")
        job = CSVImportJob.objects.select_related("project").filter(id=job_id).first()
        if not job or not get_accessible_projects(request.user).filter(id=job.project_id).exists():
            raise PermissionDenied("Import job not found or inaccessible.")
        require_project_permission(request.user, job.project, "lead.import")

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        headers = ["Row Number", "Error"] + list(job.headers or [])
        writer.writerow(headers)
        for item in job.failed_rows or []:
            row_data = item.get("data", {})
            writer.writerow(
                [item.get("row_number"), sanitize_csv_cell(item.get("error"))]
                + [sanitize_csv_cell(row_data.get(h, "")) for h in (job.headers or [])]
            )
        resp = HttpResponse(buffer.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="failed_rows_{job.id}.csv"'
        return resp
