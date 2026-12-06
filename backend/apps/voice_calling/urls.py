from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CallRecordViewSet, CallingCampaignViewSet, TelephonyProviderViewSet, TelephonyWebhookView

router = DefaultRouter()
router.register("providers", TelephonyProviderViewSet, basename="telephony-provider")
router.register("campaigns", CallingCampaignViewSet, basename="calling-campaign")
router.register("calls", CallRecordViewSet, basename="call-record")

urlpatterns = [
    path("webhook/<uuid:provider_id>/", TelephonyWebhookView.as_view(), name="telephony-webhook"),
    path("", include(router.urls)),
]
