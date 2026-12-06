from decimal import Decimal
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import record_audit_log
from apps.leads.models import Lead
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    get_accessible_projects,
    require_org_permission,
    require_project_permission,
)
from .knowledge import extract_text_from_file, index_knowledge_document, retrieve_relevant_knowledge
from .models import (
    AIAgent,
    AIAgentKnowledge,
    AILeadAnalysis,
    AILeadScoreHistory,
    AIProviderConfiguration,
    AIScoringRuleConfig,
    AIUsageLog,
)
from .providers import AIBudgetExceededError, AICredentialsMissingError, AIProviderRequestError
from .serializers import (
    AIAgentKnowledgeSerializer,
    AIAgentSerializer,
    AILeadAnalysisSerializer,
    AILeadScoreHistorySerializer,
    AIProviderConfigurationSerializer,
    AIScoringRuleConfigSerializer,
    AIUsageLogSerializer,
)
from .services import analyze_and_score_lead, calculate_ai_lead_score, run_agent_playground, seed_default_ai_scoring_rules


class AIProviderConfigurationViewSet(viewsets.ModelViewSet):
    serializer_class = AIProviderConfigurationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "project", "provider", "status", "is_active"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return AIProviderConfiguration.objects.filter(organization__in=orgs)

    def perform_create(self, serializer):
        project = serializer.validated_data.get("project")
        org = project.organization if project else serializer.validated_data.get("organization")
        if project:
            require_project_permission(self.request.user, project, "ai.manage")
        elif org:
            require_org_permission(self.request.user, org, "ai.manage")
        else:
            orgs = list(get_accessible_organizations(self.request.user))
            if not orgs:
                raise PermissionDenied("No accessible organization.")
            org = orgs[0]
            require_org_permission(self.request.user, org, "ai.manage")
        cfg = serializer.save(organization=org)
        record_audit_log(
            actor=self.request.user,
            organization=org,
            project=project,
            action="ai.provider_configured",
            entity_type="AIProviderConfiguration",
            entity_id=str(cfg.id),
            request=self.request,
            metadata={"provider": cfg.provider, "status": cfg.status},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        if instance.project:
            require_project_permission(self.request.user, instance.project, "ai.manage")
        else:
            require_org_permission(self.request.user, instance.organization, "ai.manage")
        serializer.save()


class AIAgentViewSet(viewsets.ModelViewSet):
    serializer_class = AIAgentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "agent_type", "operating_mode", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return AIAgent.objects.select_related("project", "provider_config").filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "ai.manage")
        agent = serializer.save(organization=project.organization)
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="ai.agent_created",
            entity_type="AIAgent",
            entity_id=str(agent.id),
            request=self.request,
            metadata={"name": agent.name, "agent_type": agent.agent_type},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "ai.manage")
        serializer.save()

    @action(detail=True, methods=["post"])
    def playground(self, request, pk=None):
        agent = self.get_object()
        require_project_permission(request.user, agent.project, "ai.use")
        prompt_text = str(request.data.get("message", "")).strip()
        if not prompt_text:
            raise ValidationError({"message": "Message is required for playground testing."})
        try:
            result = run_agent_playground(
                agent=agent,
                message=prompt_text,
                history=request.data.get("history", []),
            )
            return Response(result)
        except AICredentialsMissingError as exc:
            return Response({"detail": str(exc), "status": "awaiting_credentials"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except AIBudgetExceededError as exc:
            return Response({"detail": str(exc), "status": "budget_blocked"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except AIProviderRequestError as exc:
            return Response({"detail": str(exc), "status": "provider_error"}, status=status.HTTP_502_BAD_GATEWAY)


class AIAgentKnowledgeViewSet(viewsets.ModelViewSet):
    serializer_class = AIAgentKnowledgeSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["project", "agent", "doc_type", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return AIAgentKnowledge.objects.filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "ai.manage")
        uploaded = serializer.validated_data.get("file")
        raw_text = serializer.validated_data.get("raw_text", "")
        if uploaded and not raw_text:
            raw_text = extract_text_from_file(uploaded)
        doc = serializer.save(
            organization=project.organization,
            raw_text=raw_text,
            uploaded_by=self.request.user,
        )
        index_knowledge_document(doc)

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "ai.manage")
        doc = serializer.save(version_number=instance.version_number + 1)
        index_knowledge_document(doc)

    @action(detail=True, methods=["post"])
    def reindex(self, request, pk=None):
        doc = self.get_object()
        require_project_permission(request.user, doc.project, "ai.manage")
        index_knowledge_document(doc)
        return Response(AIAgentKnowledgeSerializer(doc).data)

    @action(detail=False, methods=["get"])
    def search(self, request):
        project_id = request.query_params.get("project_id")
        query = request.query_params.get("q", "")
        project = get_accessible_projects(request.user).filter(id=project_id).first()
        if not project:
            raise PermissionDenied("Project not found or inaccessible.")
        require_project_permission(request.user, project, "ai.view")
        chunks = retrieve_relevant_knowledge(organization=project.organization, project=project, query=query)
        return Response({"results": chunks})


class AIScoringRuleConfigViewSet(viewsets.ModelViewSet):
    serializer_class = AIScoringRuleConfigSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "is_active"]
    pagination_class = None

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        project_id = self.request.query_params.get("project")
        if project_id:
            proj = projects.filter(id=project_id).first()
            if proj and not AIScoringRuleConfig.objects.filter(project=proj).exists():
                seed_default_ai_scoring_rules(proj)
        return AIScoringRuleConfig.objects.filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "ai.manage")
        serializer.save(organization=project.organization)

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "ai.manage")
        serializer.save(rule_version=instance.rule_version + 1)


class AIUsageLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AIUsageLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "status", "operation", "agent"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return AIUsageLog.objects.select_related("agent").filter(project__in=projects)


class LeadAIAnalysisView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lead_id: str):
        lead = Lead.objects.select_related("project", "organization").filter(id=lead_id).first()
        if not lead or not get_accessible_projects(request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead not found or inaccessible.")
        require_project_permission(request.user, lead.project, "ai.view")
        analysis = AILeadAnalysis.objects.filter(lead=lead).first()
        history = AILeadScoreHistory.objects.filter(lead=lead)[:10]
        return Response(
            {
                "analysis": AILeadAnalysisSerializer(analysis).data if analysis else None,
                "score_history": AILeadScoreHistorySerializer(history, many=True).data,
            }
        )

    def post(self, request, lead_id: str):
        lead = Lead.objects.select_related("project", "organization").filter(id=lead_id).first()
        if not lead or not get_accessible_projects(request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead not found or inaccessible.")
        require_project_permission(request.user, lead.project, "ai.use")
        mode = request.data.get("mode", "full")
        if mode == "rule_score_only":
            snap = calculate_ai_lead_score(lead=lead, signals=request.data.get("signals", {}))
            return Response({"score_snapshot": AILeadScoreHistorySerializer(snap).data})
        try:
            analysis, snap = analyze_and_score_lead(lead=lead, extra_context=request.data.get("context", ""))
            return Response(
                {
                    "analysis": AILeadAnalysisSerializer(analysis).data,
                    "score_snapshot": AILeadScoreHistorySerializer(snap).data,
                }
            )
        except AICredentialsMissingError as exc:
            # Also allow rule-based scoring fallback when AI key is not yet configured
            snap = calculate_ai_lead_score(lead=lead, signals=request.data.get("signals", {}))
            return Response(
                {
                    "detail": str(exc),
                    "status": "awaiting_credentials",
                    "score_snapshot": AILeadScoreHistorySerializer(snap).data,
                },
                status=status.HTTP_200_OK,
            )
        except AIBudgetExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except AIProviderRequestError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class AICostDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        project_id = request.query_params.get("project_id")
        projects = get_accessible_projects(request.user)
        if project_id:
            projects = projects.filter(id=project_id)
        project_list = list(projects)
        now = timezone.now()

        usage_qs = AIUsageLog.objects.filter(project__in=project_list)
        daily = usage_qs.filter(created_at__date=now.date(), status="success").aggregate(
            cost=Sum("estimated_cost_usd"), tokens=Sum("total_tokens"), calls=Count("id")
        )
        monthly = usage_qs.filter(created_at__year=now.year, created_at__month=now.month, status="success").aggregate(
            cost=Sum("estimated_cost_usd"), tokens=Sum("total_tokens"), calls=Count("id")
        )
        qualified_count = Lead.objects.filter(
            project__in=project_list, is_archived=False, status__in=["qualified", "won"]
        ).count()
        month_cost = monthly["cost"] or Decimal("0")
        cost_per_qualified = round(float(month_cost) / qualified_count, 4) if qualified_count else 0.0

        by_project = list(
            usage_qs.filter(status="success")
            .values("project__name")
            .annotate(
                cost=Sum("estimated_cost_usd"),
                tokens=Sum("total_tokens"),
                requests=Count("id"),
            )
            .order_by("-cost")
        )

        return Response(
            {
                "cost_note": "Estimated costs calculated from configured provider token rates unless billed invoices are imported.",
                "daily_cost_usd": float(daily["cost"] or 0),
                "daily_tokens": daily["tokens"] or 0,
                "daily_requests": daily["calls"] or 0,
                "monthly_cost_usd": float(month_cost),
                "monthly_tokens": monthly["tokens"] or 0,
                "monthly_requests": monthly["calls"] or 0,
                "qualified_leads_count": qualified_count,
                "cost_per_qualified_lead_usd": cost_per_qualified,
                "error_count": usage_qs.filter(status__in=["error", "rate_limited", "budget_blocked"]).count(),
                "by_project": by_project,
                "total_agents": AIAgent.objects.filter(project__in=project_list).count(),
                "indexed_knowledge_docs": AIAgentKnowledge.objects.filter(project__in=project_list, is_indexed=True).count(),
                "hot_leads": AILeadScoreHistory.objects.filter(project__in=project_list, classification="hot").values("lead_id").distinct().count(),
                "warm_leads": AILeadScoreHistory.objects.filter(project__in=project_list, classification="warm").values("lead_id").distinct().count(),
                "cold_leads": AILeadScoreHistory.objects.filter(project__in=project_list, classification="cold").values("lead_id").distinct().count(),
            }
        )
