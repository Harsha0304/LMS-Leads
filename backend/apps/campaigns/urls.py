from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CampaignMetricViewSet, CampaignViewSet

router = DefaultRouter()
router.register("metrics", CampaignMetricViewSet, basename="campaign-metric")
router.register("", CampaignViewSet, basename="campaign")

urlpatterns = [
    path("", include(router.urls)),
]
