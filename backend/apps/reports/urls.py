from django.urls import path
from .views import (
    AgeingReportView,
    CampaignReportView,
    DashboardReportView,
    ExecutiveReportView,
    ExportReportCSVView,
    FollowupReportView,
    FunnelReportView,
    SourceReportView,
)

urlpatterns = [
    path("dashboard/", DashboardReportView.as_view(), name="report-dashboard"),
    path("funnel/", FunnelReportView.as_view(), name="report-funnel"),
    path("sources/", SourceReportView.as_view(), name="report-sources"),
    path("campaigns/", CampaignReportView.as_view(), name="report-campaigns"),
    path("executives/", ExecutiveReportView.as_view(), name="report-executives"),
    path("ageing/", AgeingReportView.as_view(), name="report-ageing"),
    path("followups/", FollowupReportView.as_view(), name="report-followups"),
    path("export/", ExportReportCSVView.as_view(), name="report-export"),
]
