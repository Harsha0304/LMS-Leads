from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AutomationExecutionViewSet, AutomationRuleViewSet

router = DefaultRouter()
router.register("rules", AutomationRuleViewSet, basename="automation-rule")
router.register("executions", AutomationExecutionViewSet, basename="automation-execution")

urlpatterns = [
    path("", include(router.urls)),
]
