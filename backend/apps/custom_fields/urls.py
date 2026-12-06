from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CustomFieldDefinitionViewSet

router = DefaultRouter()
router.register("", CustomFieldDefinitionViewSet, basename="custom-field")

urlpatterns = [
    path("", include(router.urls)),
]
