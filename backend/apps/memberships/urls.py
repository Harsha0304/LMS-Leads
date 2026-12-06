from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import OrganizationMembershipViewSet, ProjectMembershipViewSet

router = DefaultRouter()
router.register("organization", OrganizationMembershipViewSet, basename="org-membership")
router.register("project", ProjectMembershipViewSet, basename="project-membership")

urlpatterns = [
    path("", include(router.urls)),
]
