import io
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from apps.accounts.tokens import PasswordResetToken
from apps.leads.services import create_lead_record


@pytest.mark.django_db
class TestSecurityAndEdgeCases:
    def test_sql_injection_in_search_is_safely_parameterized(self, api_client, org_a_admin, project_a1):
        create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Legit Lead", "phone": "+919800001234"},
            actor=org_a_admin,
            auto_assign=False,
        )
        api_client.force_authenticate(user=org_a_admin)
        resp = api_client.get(
            "/api/v1/leads/",
            {"project": str(project_a1.id), "search": "' OR '1'='1; DROP TABLE leads_lead;--"},
        )
        assert resp.status_code == 200
        assert resp.data["count"] == 0

    def test_bulk_assign_rejects_cross_org_lead_ids(
        self, api_client, org_a_admin, org_b_admin, project_a1, project_b1
    ):
        lead_a = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Org A Lead", "phone": "+919800001235"},
            actor=org_a_admin,
            auto_assign=False,
        )
        api_client.force_authenticate(user=org_b_admin)
        resp = api_client.post(
            "/api/v1/leads/bulk-assign/",
            {"lead_ids": [str(lead_a.id)], "owner_id": str(org_b_admin.id)},
            format="json",
        )
        assert resp.status_code == 403

    def test_document_upload_extension_check_and_cross_org_download_blocked(
        self, api_client, org_a_admin, org_b_admin, project_a1, settings, tmp_path
    ):
        settings.MEDIA_ROOT = tmp_path
        lead_a = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Doc Lead", "phone": "+919800001236"},
            actor=org_a_admin,
            auto_assign=False,
        )
        api_client.force_authenticate(user=org_a_admin)

        # Reject unsafe .exe / .sh extension
        bad_file = SimpleUploadedFile("payload.sh", b"#!/bin/sh\nrm -rf /", content_type="text/plain")
        bad_resp = api_client.post(
            "/api/v1/documents/",
            {"lead": str(lead_a.id), "file": bad_file},
            format="multipart",
        )
        assert bad_resp.status_code == 400

        # Allow .pdf upload
        good_file = SimpleUploadedFile("proposal.pdf", b"%PDF-1.4\n1 0 obj\n%%EOF", content_type="application/pdf")
        ok_resp = api_client.post(
            "/api/v1/documents/",
            {"lead": str(lead_a.id), "file": good_file},
            format="multipart",
        )
        assert ok_resp.status_code == 201
        doc_id = ok_resp.data["id"]

        # Org B admin cannot download Org A document
        api_client.force_authenticate(user=org_b_admin)
        dl_resp = api_client.get(f"/api/v1/documents/{doc_id}/download/")
        assert dl_resp.status_code == 404

    def test_openapi_schema_endpoint_generates_valid_spec(self, api_client, org_a_admin):
        api_client.force_authenticate(user=org_a_admin)
        resp = api_client.get("/api/schema/")
        assert resp.status_code == 200
        assert b"Bizentrix Multi-Project Lead Management System API" in resp.content

    def test_seed_demo_data_command_runs_cleanly(self):
        out = io.StringIO()
        call_command("seed_demo_data", stdout=out)
        assert "Seeded Bizentrix LMS demo data successfully" in out.getvalue()
