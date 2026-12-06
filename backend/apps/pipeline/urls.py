from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import LeadStageHistoryViewSet, PipelineStageViewSet

router = DefaultRouter()
router.register("stages", PipelineStageViewSet, basename="pipeline-stage")
router.register("history", LeadStageHistoryViewSet, basename="stage-history")

urlpatterns = [
    path("", include(router.urls)),
]
