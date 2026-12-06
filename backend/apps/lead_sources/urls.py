from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import LeadSourceViewSet

router = DefaultRouter()
router.register("", LeadSourceViewSet, basename="lead-source")

urlpatterns = [
    path("", include(router.urls)),
]
