from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AssignmentHistoryViewSet

router = DefaultRouter()
router.register("history", AssignmentHistoryViewSet, basename="assignment-history")

urlpatterns = [
    path("", include(router.urls)),
]
