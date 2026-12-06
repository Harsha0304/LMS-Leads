import csv
import io
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.assignment.services import assign_lead, auto_assign_lead
from apps.audit_logs.services import record_audit_log
from apps.common.utils import normalize_email, normalize_phone
from apps.custom_fields.services import save_lead_custom_fields, validate_custom_field_payload
from apps.lead_sources.models import LeadSource
from apps.pipeline.models import LeadStageHistory, PipelineStage
from apps.scoring.services import calculate_lead_score
from .models import CSVImportJob, Lead


def find_potential_duplicate(project, *, email: str = "", phone: str = "", exclude_lead_id=None) -> Lead | None:
    """Detect existing non-archived lead in the same project matching normalized email or phone."""
    norm_email = normalize_email(email)
    norm_phone = normalize_phone(phone)
    if not norm_email and not norm_phone:
        return None

    q = Q()
    if norm_email:
        q |= Q(normalized_email=norm_email)
    if norm_phone:
        q |= Q(normalized_phone=norm_phone)

    qs = Lead.objects.filter(project=project, is_archived=False).filter(q)
    if exclude_lead_id:
        qs = qs.exclude(id=exclude_lead_id)
    return qs.order_by("created_at").first()


@transaction.atomic
def create_lead_record(
    *,
    project,
    validated_data: dict,
    custom_fields_payload: dict | None = None,
    actor=None,
    request=None,
    enforce_required_custom: bool = True,
    public_only_custom: bool = False,
    auto_assign: bool = True,
) -> Lead:
    """Create a lead with stage seeding, custom field versioning, duplicate check, scoring, and assignment."""
    validated_custom = validate_custom_field_payload(
        project,
        custom_fields_payload or {},
        enforce_required=enforce_required_custom,
        public_only=public_only_custom,
    )

    stage = validated_data.get("stage")
    if not stage:
        stage = (
            PipelineStage.objects.filter(project=project, is_active=True, is_default=True).first()
            or PipelineStage.objects.filter(project=project, is_active=True).order_by("order").first()
        )

    dup = find_potential_duplicate(
        project,
        email=validated_data.get("email", ""),
        phone=validated_data.get("phone", ""),
    )

    explicit_owner = validated_data.pop("owner", None)

    lead = Lead(
        organization=project.organization,
        project=project,
        stage=stage,
        stage_entered_at=timezone.now(),
        custom_data=validated_custom,
        is_potential_duplicate=bool(dup),
        duplicate_of=dup,
        created_by=actor,
        **validated_data,
    )
    lead.qualification_score = calculate_lead_score(lead)
    lead.save()

    if validated_custom:
        save_lead_custom_fields(lead, validated_custom)

    if stage:
        LeadStageHistory.objects.create(
            organization=project.organization,
            project=project,
            lead=lead,
            from_stage=None,
            to_stage=stage,
            changed_by=actor,
            note="Initial stage on lead creation",
        )

    if explicit_owner is not None:
        assign_lead(
            lead=lead,
            new_owner=explicit_owner,
            assigned_by=actor,
            assignment_type="manual",
            reason="Assigned on creation",
            request=request,
        )
    elif auto_assign:
        auto_assign_lead(lead=lead, actor=actor, request=request)

    record_audit_log(
        actor=actor,
        organization=project.organization,
        project=project,
        action="lead.created",
        entity_type="Lead",
        entity_id=str(lead.id),
        request=request,
        metadata={
            "full_name": lead.full_name,
            "is_potential_duplicate": lead.is_potential_duplicate,
        },
    )
    from apps.automation.services import dispatch_automation_trigger
    dispatch_automation_trigger(
        project=project,
        trigger_event="lead_created",
        lead=lead,
        idempotency_suffix=str(lead.id),
        payload={"full_name": lead.full_name},
    )
    return lead


def parse_csv_preview(raw_text: str, max_rows: int = 10) -> tuple[list[str], list[dict], int]:
    """Parse uploaded CSV string and return headers, sample rows, and total row count."""
    reader = csv.DictReader(io.StringIO(raw_text))
    headers = list(reader.fieldnames or [])
    rows = []
    total = 0
    for row in reader:
        total += 1
        if len(rows) < max_rows:
            rows.append(row)
    return headers, rows, total


def process_csv_import_job(job: CSVImportJob, *, actor=None, skip_duplicates: bool = False) -> CSVImportJob:
    """Validate and import rows from a CSVImportJob, recording errors for download."""
    job.status = "processing"
    job.save(update_fields=["status", "updated_at"])

    mapping = job.column_mapping or {}
    reader = csv.DictReader(io.StringIO(job.raw_csv_text))
    csv_source, _ = LeadSource.objects.get_or_create(
        project=job.project,
        code="csv_import",
        defaults={"organization": job.organization, "name": "CSV Import", "channel": "csv_import"},
    )

    created = 0
    duplicates = 0
    failed = 0
    failed_rows = []

    standard_fields = {"full_name", "email", "phone", "company", "job_title", "priority", "notes"}

    for row_num, raw_row in enumerate(reader, start=2):
        mapped_std = {}
        mapped_custom = {}

        for csv_col, target_field in mapping.items():
            if not target_field:
                continue
            val = (raw_row.get(csv_col) or "").strip()
            if target_field in standard_fields:
                mapped_std[target_field] = val
            elif target_field.startswith("custom:"):
                mapped_custom[target_field.split("custom:", 1)[1]] = val

        full_name = mapped_std.get("full_name", "").strip()
        email = mapped_std.get("email", "").strip()
        phone = mapped_std.get("phone", "").strip()

        if not full_name:
            failed += 1
            failed_rows.append({"row_number": row_num, "error": "full_name is required", "data": raw_row})
            continue

        if not email and not phone:
            failed += 1
            failed_rows.append({"row_number": row_num, "error": "Either email or phone is required", "data": raw_row})
            continue

        dup = find_potential_duplicate(job.project, email=email, phone=phone)
        if dup:
            duplicates += 1
            if skip_duplicates:
                continue

        priority = mapped_std.get("priority", "medium").lower()
        if priority not in ("low", "medium", "high", "urgent"):
            priority = "medium"

        try:
            create_lead_record(
                project=job.project,
                validated_data={
                    "full_name": full_name,
                    "email": email,
                    "phone": phone,
                    "company": mapped_std.get("company", ""),
                    "job_title": mapped_std.get("job_title", ""),
                    "priority": priority,
                    "notes": mapped_std.get("notes", ""),
                    "lead_source": csv_source,
                },
                custom_fields_payload=mapped_custom,
                actor=actor,
                enforce_required_custom=False,
                auto_assign=True,
            )
            created += 1
        except Exception as exc:
            failed += 1
            failed_rows.append({"row_number": row_num, "error": str(exc), "data": raw_row})

    job.created_count = created
    job.duplicate_count = duplicates
    job.failed_count = failed
    job.failed_rows = failed_rows
    job.status = "completed"
    job.save()
    return job
