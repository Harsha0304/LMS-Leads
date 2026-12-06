from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    AIAgentKnowledgeViewSet,
    AIAgentViewSet,
    AICostDashboardView,
    AIProviderConfigurationViewSet,
    AIScoringRuleConfigViewSet,
    AIUsageLogViewSet,
    LeadAIAnalysisView,
)

router = DefaultRouter()
router.register("providers", AIProviderConfigurationViewSet, basename="ai-provider")
router.register("agents", AIAgentViewSet, basename="ai-agent")
router.register("knowledge", AIAgentKnowledgeViewSet, basename="ai-knowledge")
router.register("scoring-rules", AIScoringRuleConfigViewSet, basename="ai-scoring-rule")
router.register("usage-logs", AIUsageLogViewSet, basename="ai-usage-log")

urlpatterns = [
    path("dashboard/", AICostDashboardView.as_view(), name="ai-dashboard"),
    path("leads/<uuid:lead_id>/analyze/", LeadAIAnalysisView.as_view(), name="ai-lead-analyze"),
    path("", include(router.urls)),
]
