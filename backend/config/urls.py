from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from apps.common.views import HealthCheckView

api_v1_patterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("auth/", include("apps.accounts.urls")),
    path("organizations/", include("apps.organizations.urls")),
    path("roles/", include("apps.roles_permissions.urls")),
    path("memberships/", include("apps.memberships.urls")),
    path("projects/", include("apps.projects.urls")),
    path("custom-fields/", include("apps.custom_fields.urls")),
    path("lead-sources/", include("apps.lead_sources.urls")),
    path("pipeline/", include("apps.pipeline.urls")),
    path("leads/", include("apps.leads.urls")),
    path("assignments/", include("apps.assignment.urls")),
    path("scoring/", include("apps.scoring.urls")),
    path("activities/", include("apps.activities.urls")),
    path("followups/", include("apps.followups.urls")),
    path("campaigns/", include("apps.campaigns.urls")),
    path("documents/", include("apps.documents.urls")),
    path("integrations/", include("apps.integrations.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("reports/", include("apps.reports.urls")),
    path("audit-logs/", include("apps.audit_logs.urls")),
    path("public/", include("apps.leads.public_urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
