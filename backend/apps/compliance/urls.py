from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    CallConsentViewSet,
    CommunicationPreferenceViewSet,
    DataRetentionPolicyViewSet,
    SuppressionListViewSet,
)

router = DefaultRouter()
router.register("preferences", CommunicationPreferenceViewSet, basename="comm-preference")
router.register("suppression", SuppressionListViewSet, basename="suppression-list")
router.register("consents", CallConsentViewSet, basename="call-consent")
router.register("retention-policies", DataRetentionPolicyViewSet, basename="retention-policy")

urlpatterns = [
    path("", include(router.urls)),
]
