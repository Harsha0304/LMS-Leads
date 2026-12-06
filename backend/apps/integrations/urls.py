from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import InboundWebhookView, IntegrationConnectionViewSet, WebhookEventViewSet

router = DefaultRouter()
router.register("connections", IntegrationConnectionViewSet, basename="integration-connection")
router.register("events", WebhookEventViewSet, basename="webhook-event")

urlpatterns = [
    path("webhooks/<uuid:connection_id>/", InboundWebhookView.as_view(), name="inbound-webhook"),
    path("", include(router.urls)),
]
