import hashlib
import hmac
import json
import pytest

from apps.campaigns.models import Campaign
from apps.integrations.models import IntegrationConnection, WebhookEvent
from apps.leads.models import Lead


@pytest.mark.django_db
class TestMarketingIntegrationsAndReports:
    def test_public_lead_capture_with_utm_honeypot_and_consent(
        self, api_client, org_a_admin, org_a_exec1, project_a1
    ):
        # Create campaign matching utm_campaign
        Campaign.objects.create(
            organization=project_a1.organization,
            project=project_a1,
            name="Google Search HMS",
            code="G-HMS",
            utm_source="google",
            utm_medium="cpc",
            utm_campaign="hms_search_2026",
        )

        # Honeypot bot rejected
        bot_resp = api_client.post(
            f"/api/v1/public/forms/{project_a1.public_key}/submit/",
            {
                "full_name": "Bot User",
                "phone": "+919800009999",
                "consent_given": True,
                "website_hp": "http://spam.example",
            },
            format="json",
        )
        assert bot_resp.status_code == 400

        # Missing consent rejected
        no_consent = api_client.post(
            f"/api/v1/public/forms/{project_a1.public_key}/submit/",
            {"full_name": "No Consent", "phone": "+919800009999", "consent_given": False},
            format="json",
        )
        assert no_consent.status_code == 400

        # Valid submission succeeds, attributes campaign, auto-assigns, and creates follow-up
        ok_resp = api_client.post(
            f"/api/v1/public/forms/{project_a1.public_key}/submit/",
            {
                "full_name": "Dr. Vivek Nair",
                "phone": "+919811998877",
                "email": "vivek@medcity.in",
                "consent_given": True,
                "utm_source": "google",
                "utm_medium": "cpc",
                "utm_campaign": "hms_search_2026",
            },
            format="json",
        )
        assert ok_resp.status_code == 201
        lead = Lead.objects.get(id=ok_resp.data["lead_id"])
        assert lead.utm_campaign == "hms_search_2026"
        assert lead.campaign is not None
        assert lead.owner_id == org_a_exec1.id
        assert lead.followups.count() == 1

    def test_webhook_signature_and_idempotency(self, api_client, org_a_admin, project_a1):
        api_client.force_authenticate(user=org_a_admin)
        conn_resp = api_client.post(
            "/api/v1/integrations/connections/",
            {
                "project": str(project_a1.id),
                "provider": "rest_api",
                "name": "External Website Hook",
                "credentials": {"webhook_secret": "top-secret-hmac-key"},
            },
            format="json",
        )
        assert conn_resp.status_code == 201
        assert conn_resp.data["status"] == "connected"
        assert "encrypted_credentials" not in conn_resp.data
        conn_id = conn_resp.data["id"]

        payload = {"full_name": "Webhook Lead", "email": "hook@client.com", "idempotency_key": "evt_1001"}
        raw = json.dumps(payload).encode("utf-8")
        sig = hmac.new(b"top-secret-hmac-key", raw, hashlib.sha256).hexdigest()

        # Invalid signature rejected
        api_client.force_authenticate(user=None)
        bad_sig = api_client.post(
            f"/api/v1/integrations/webhooks/{conn_id}/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE="invalid",
        )
        assert bad_sig.status_code == 401

        # Valid signature accepted
        ok_hook = api_client.post(
            f"/api/v1/integrations/webhooks/{conn_id}/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=f"sha256={sig}",
        )
        assert ok_hook.status_code == 202
        assert ok_hook.data["status"] == "processed"

        # Duplicate idempotency key ignored
        dup_hook = api_client.post(
            f"/api/v1/integrations/webhooks/{conn_id}/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=f"sha256={sig}",
        )
        assert dup_hook.status_code == 200
        assert dup_hook.data["status"] == "duplicate_ignored"
        assert WebhookEvent.objects.filter(connection_id=conn_id).count() == 1

    def test_reports_dashboard_and_tenant_isolation(
        self, api_client, org_a_admin, org_b_admin, project_a1
    ):
        api_client.force_authenticate(user=org_a_admin)
        dash = api_client.get(f"/api/v1/reports/dashboard/?project_id={project_a1.id}")
        assert dash.status_code == 200
        assert "kpis" in dash.data
        assert "pipeline_funnel" in dash.data

        # Org B admin cannot query Org A project report
        api_client.force_authenticate(user=org_b_admin)
        forbidden = api_client.get(f"/api/v1/reports/dashboard/?project_id={project_a1.id}")
        assert forbidden.status_code == 403
