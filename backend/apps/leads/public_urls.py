from django.urls import path
from .public_views import PublicLeadCaptureView, PublicLeadFormConfigView

urlpatterns = [
    path("forms/<str:public_key>/", PublicLeadFormConfigView.as_view(), name="public-form-config"),
    path("forms/<str:public_key>/submit/", PublicLeadCaptureView.as_view(), name="public-form-submit"),
]
