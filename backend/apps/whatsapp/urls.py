from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    MetaWhatsAppWebhookView,
    WhatsAppAccountViewSet,
    WhatsAppConversationViewSet,
    WhatsAppPhoneNumberViewSet,
    WhatsAppTemplateViewSet,
    WhatsAppWebhookEventViewSet,
)

router = DefaultRouter()
router.register("accounts", WhatsAppAccountViewSet, basename="wa-account")
router.register("phone-numbers", WhatsAppPhoneNumberViewSet, basename="wa-phone")
router.register("templates", WhatsAppTemplateViewSet, basename="wa-template")
router.register("conversations", WhatsAppConversationViewSet, basename="wa-conversation")
router.register("webhook-events", WhatsAppWebhookEventViewSet, basename="wa-webhook-event")

urlpatterns = [
    path("webhook/", MetaWhatsAppWebhookView.as_view(), name="wa-cloud-webhook"),
    path("", include(router.urls)),
]
