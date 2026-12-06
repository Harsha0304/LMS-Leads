from django.urls import path
from .views import IntelligenceOverviewView

urlpatterns = [
    path("overview/", IntelligenceOverviewView.as_view(), name="intelligence-overview"),
]
