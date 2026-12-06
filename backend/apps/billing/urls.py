from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    BillingOverviewView,
    PlatformAdminDiagnosticsView,
    ProjectUsageQuotaViewSet,
    SubscriptionActionView,
    SubscriptionPlanViewSet,
)

router = DefaultRouter()
router.register("plans", SubscriptionPlanViewSet, basename="billing-plan")
router.register("quotas", ProjectUsageQuotaViewSet, basename="billing-quota")

urlpatterns = [
    path("overview/", BillingOverviewView.as_view(), name="billing-overview"),
    path("diagnostics/", PlatformAdminDiagnosticsView.as_view(), name="billing-diagnostics"),
    path("actions/<str:action_name>/", SubscriptionActionView.as_view(), name="billing-action"),
    path("", include(router.urls)),
]
