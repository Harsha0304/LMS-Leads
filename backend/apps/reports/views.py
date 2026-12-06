import csv
import io
from django.db.models import Avg, Count, F, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.activities.models import Activity
from apps.activities.serializers import ActivitySerializer
from apps.audit_logs.services import record_audit_log
from apps.campaigns.models import Campaign
from apps.common.utils import sanitize_csv_cell
from apps.followups.models import FollowUpTask
from apps.followups.serializers import FollowUpTaskSerializer
from apps.leads.models import Lead
from apps.pipeline.models import PipelineStage
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_projects,
    is_platform_admin,
    require_project_permission,
)


def _scoped_leads_and_projects(request):
    user = request.user
    org_id = request.query_params.get("organization_id")
    project_id = request.query_params.get("project_id")
    date_from = request.query_params.get("date_from")
    date_to = request.query_params.get("date_to")

    projects = get_accessible_projects(user, organization_id=org_id)
    if project_id:
        projects = projects.filter(id=project_id)
        if not projects.exists():
            raise PermissionDenied("Project not found or outside your permitted organizations.")

    project_list = list(projects)
    if not project_list:
        return [], Lead.objects.none(), FollowUpTask.objects.none(), Activity.objects.none()

    for p in project_list:
        require_project_permission(user, p, "report.view")

    lead_qs = Lead.objects.filter(project__in=project_list, is_archived=False)
    followup_qs = FollowUpTask.objects.filter(project__in=project_list)
    activity_qs = Activity.objects.filter(project__in=project_list)

    if not is_platform_admin(user):
        full_ids = [p.id for p in project_list if can_view_all_project_leads(user, p)]
        own_ids = [p.id for p in project_list if p.id not in full_ids]
        if own_ids:
            q_lead = Q(project_id__in=full_ids) | Q(project_id__in=own_ids, owner=user)
            q_fu = Q(project_id__in=full_ids) | (Q(project_id__in=own_ids) & (Q(assigned_to=user) | Q(lead__owner=user)))
            q_act = Q(project_id__in=full_ids) | (Q(project_id__in=own_ids) & (Q(actor=user) | Q(lead__owner=user)))
            lead_qs = lead_qs.filter(q_lead)
            followup_qs = followup_qs.filter(q_fu)
            activity_qs = activity_qs.filter(q_act)

    if date_from:
        lead_qs = lead_qs.filter(created_at__date__gte=date_from)
    if date_to:
        lead_qs = lead_qs.filter(created_at__date__lte=date_to)

    return project_list, lead_qs, followup_qs, activity_qs


class DashboardReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects, lead_qs, followup_qs, activity_qs = _scoped_leads_and_projects(request)
        now = timezone.now()
        today = now.date()

        total_leads = lead_qs.count()
        new_leads = lead_qs.filter(status="new").count()
        assigned_leads = lead_qs.filter(owner__isnull=False).count()
        unassigned_leads = lead_qs.filter(owner__isnull=True).count()
        qualified_leads = lead_qs.filter(status="qualified").count()
        converted_leads = lead_qs.filter(status="won").count()
        lost_leads = lead_qs.filter(status="lost").count()
        conversion_pct = round((converted_leads / total_leads) * 100, 2) if total_leads else 0.0

        todays_followups = followup_qs.filter(
            due_at__date=today, status__in=["pending", "overdue"]
        ).count()
        overdue_followups = followup_qs.filter(
            Q(status="overdue") | Q(status="pending", due_at__lt=now)
        ).count()

        source_dist = list(
            lead_qs.values(source_name=F("lead_source__name"))
            .annotate(count=Count("id"), won=Count("id", filter=Q(status="won")))
            .order_by("-count")
        )
        for item in source_dist:
            item["source_name"] = item["source_name"] or "Unspecified"

        project_dist = list(
            lead_qs.values("project_id", project_name=F("project__name"))
            .annotate(
                total=Count("id"),
                won=Count("id", filter=Q(status="won")),
                lost=Count("id", filter=Q(status="lost")),
            )
            .order_by("-total")
        )

        exec_perf = list(
            lead_qs.filter(owner__isnull=False)
            .values("owner_id", owner_name=F("owner__full_name"))
            .annotate(
                total_leads=Count("id"),
                won_leads=Count("id", filter=Q(status="won")),
                qualified_leads=Count("id", filter=Q(status="qualified")),
                lost_leads=Count("id", filter=Q(status="lost")),
            )
            .order_by("-won_leads", "-total_leads")
        )
        for row in exec_perf:
            row["conversion_rate"] = round((row["won_leads"] / row["total_leads"]) * 100, 2) if row["total_leads"] else 0.0

        # Pipeline funnel aggregated by stage name + order
        funnel = list(
            lead_qs.filter(stage__isnull=False)
            .values(stage_name=F("stage__name"), stage_order=F("stage__order"), stage_color=F("stage__color"))
            .annotate(count=Count("id"))
            .order_by("stage_order", "stage_name")
        )

        recent_activities = ActivitySerializer(
            activity_qs.select_related("actor", "lead").order_by("-occurred_at")[:10], many=True
        ).data
        upcoming_followups = FollowUpTaskSerializer(
            followup_qs.select_related("lead", "assigned_to", "project")
            .filter(status__in=["pending", "overdue"])
            .order_by("due_at")[:10],
            many=True,
        ).data

        return Response(
            {
                "kpis": {
                    "total_leads": total_leads,
                    "new_leads": new_leads,
                    "assigned_leads": assigned_leads,
                    "unassigned_leads": unassigned_leads,
                    "qualified_leads": qualified_leads,
                    "converted_leads": converted_leads,
                    "lost_leads": lost_leads,
                    "todays_followups": todays_followups,
                    "overdue_followups": overdue_followups,
                    "conversion_percentage": conversion_pct,
                },
                "lead_source_distribution": source_dist,
                "project_distribution": project_dist,
                "executive_performance": exec_perf,
                "pipeline_funnel": funnel,
                "recent_activities": recent_activities,
                "upcoming_followups": upcoming_followups,
            }
        )


class FunnelReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects, lead_qs, _, _ = _scoped_leads_and_projects(request)
        stages = PipelineStage.objects.filter(project__in=projects, is_active=True).order_by("order")
        counts_by_name = {}
        for row in lead_qs.filter(stage__isnull=False).values("stage__name", "stage__color", "stage__order").annotate(count=Count("id")):
            counts_by_name[row["stage__name"]] = row

        data = []
        seen = set()
        for s in stages:
            if s.name in seen:
                continue
            seen.add(s.name)
            row = counts_by_name.get(s.name, {})
            data.append(
                {
                    "stage_name": s.name,
                    "color": s.color,
                    "order": s.order,
                    "count": row.get("count", 0),
                }
            )
        return Response({"funnel": data})


class SourceReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _, lead_qs, _, _ = _scoped_leads_and_projects(request)
        rows = list(
            lead_qs.values(source_name=F("lead_source__name"), channel=F("lead_source__channel"))
            .annotate(
                total=Count("id"),
                qualified=Count("id", filter=Q(status="qualified")),
                won=Count("id", filter=Q(status="won")),
                lost=Count("id", filter=Q(status="lost")),
            )
            .order_by("-total")
        )
        for r in rows:
            r["source_name"] = r["source_name"] or "Direct / Unspecified"
            r["conversion_rate"] = round((r["won"] / r["total"]) * 100, 2) if r["total"] else 0.0
        return Response({"sources": rows})


class CampaignReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects, lead_qs, _, _ = _scoped_leads_and_projects(request)
        campaigns = (
            Campaign.objects.filter(project__in=projects)
            .select_related("project", "lead_source")
            .annotate(
                total_leads=Count("leads", filter=Q(leads__is_archived=False), distinct=True),
                won_leads=Count("leads", filter=Q(leads__is_archived=False, leads__status="won"), distinct=True),
            )
        )
        rows = []
        for c in campaigns:
            conv = round((c.won_leads / c.total_leads) * 100, 2) if c.total_leads else 0.0
            cpl = round(float(c.spend) / c.total_leads, 2) if c.total_leads and c.spend else 0.0
            rows.append(
                {
                    "id": str(c.id),
                    "name": c.name,
                    "code": c.code,
                    "project_name": c.project.name,
                    "channel": c.channel,
                    "status": c.status,
                    "budget": float(c.budget),
                    "spend": float(c.spend),
                    "total_leads": c.total_leads,
                    "won_leads": c.won_leads,
                    "conversion_rate": conv,
                    "cost_per_lead": cpl,
                }
            )
        return Response({"campaigns": rows})


class ExecutiveReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _, lead_qs, followup_qs, _ = _scoped_leads_and_projects(request)
        rows = list(
            lead_qs.filter(owner__isnull=False)
            .values("owner_id", owner_name=F("owner__full_name"), owner_email=F("owner__email"))
            .annotate(
                total_leads=Count("id"),
                new_leads=Count("id", filter=Q(status="new")),
                qualified_leads=Count("id", filter=Q(status="qualified")),
                won_leads=Count("id", filter=Q(status="won")),
                lost_leads=Count("id", filter=Q(status="lost")),
                avg_score=Avg("qualification_score"),
            )
            .order_by("-won_leads", "-total_leads")
        )
        now = timezone.now()
        for r in rows:
            r["conversion_rate"] = round((r["won_leads"] / r["total_leads"]) * 100, 2) if r["total_leads"] else 0.0
            r["avg_score"] = round(r["avg_score"] or 0, 1)
            r["overdue_followups"] = followup_qs.filter(
                assigned_to_id=r["owner_id"],
            ).filter(Q(status="overdue") | Q(status="pending", due_at__lt=now)).count()
            r["completed_followups"] = followup_qs.filter(
                assigned_to_id=r["owner_id"], status="completed"
            ).count()
        return Response({"executives": rows})


class AgeingReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _, lead_qs, _, _ = _scoped_leads_and_projects(request)
        now = timezone.now()
        buckets = {"0_3_days": 0, "4_7_days": 0, "8_14_days": 0, "15_30_days": 0, "30_plus_days": 0}
        open_leads = lead_qs.exclude(status__in=["won", "lost"]).only("id", "stage_entered_at", "created_at")
        for lead in open_leads:
            ref = lead.stage_entered_at or lead.created_at
            days = (now - ref).days
            if days <= 3:
                buckets["0_3_days"] += 1
            elif days <= 7:
                buckets["4_7_days"] += 1
            elif days <= 14:
                buckets["8_14_days"] += 1
            elif days <= 30:
                buckets["15_30_days"] += 1
            else:
                buckets["30_plus_days"] += 1
        return Response({"ageing_buckets": buckets})


class FollowupReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _, _, followup_qs, _ = _scoped_leads_and_projects(request)
        now = timezone.now()
        return Response(
            {
                "total": followup_qs.count(),
                "pending": followup_qs.filter(status="pending", due_at__gte=now).count(),
                "overdue": followup_qs.filter(Q(status="overdue") | Q(status="pending", due_at__lt=now)).count(),
                "completed": followup_qs.filter(status="completed").count(),
                "cancelled": followup_qs.filter(status="cancelled").count(),
            }
        )


class ExportReportCSVView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects, lead_qs, _, _ = _scoped_leads_and_projects(request)
        for p in projects:
            require_project_permission(request.user, p, "report.export")

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["Project", "Total Leads", "New", "Qualified", "Won", "Lost", "Conversion %"])
        rows = (
            lead_qs.values(project_name=F("project__name"))
            .annotate(
                total=Count("id"),
                new=Count("id", filter=Q(status="new")),
                qualified=Count("id", filter=Q(status="qualified")),
                won=Count("id", filter=Q(status="won")),
                lost=Count("id", filter=Q(status="lost")),
            )
            .order_by("project_name")
        )
        for r in rows:
            conv = round((r["won"] / r["total"]) * 100, 2) if r["total"] else 0.0
            writer.writerow(
                [
                    sanitize_csv_cell(r["project_name"]),
                    r["total"],
                    r["new"],
                    r["qualified"],
                    r["won"],
                    r["lost"],
                    conv,
                ]
            )
        record_audit_log(
            actor=request.user,
            action="report.exported_csv",
            entity_type="Report",
            request=request,
        )
        resp = HttpResponse(buffer.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="bizentrix_analytics_report.csv"'
        return resp
