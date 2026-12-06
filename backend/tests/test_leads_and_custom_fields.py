import pytest
from apps.custom_fields.models import CustomFieldDefinition
from apps.custom_fields.services import create_definition_version


@pytest.mark.django_db
class TestLeadsCustomFieldsAndCSV:
    def test_custom_field_versioning_and_validation(self, api_client, org_a_admin, project_a1):
        api_client.force_authenticate(user=org_a_admin)

        # Create required single-select custom field
        cf_resp = api_client.post(
            "/api/v1/custom-fields/",
            {
                "project": str(project_a1.id),
                "field_key": "hospital_type",
                "label": "Hospital Type",
                "field_type": "single_select",
                "options": ["Multi-Specialty", "Clinic"],
                "is_required": True,
            },
            format="json",
        )
        assert cf_resp.status_code == 201
        cf_id = cf_resp.data["id"]

        # Missing required custom field fails validation
        bad_lead = api_client.post(
            "/api/v1/leads/",
            {"project": str(project_a1.id), "full_name": "Missing CF", "phone": "+919811223344"},
            format="json",
        )
        assert bad_lead.status_code == 400

        # Invalid option fails
        bad_opt = api_client.post(
            "/api/v1/leads/",
            {
                "project": str(project_a1.id),
                "full_name": "Invalid CF",
                "phone": "+919811223344",
                "custom_fields": {"hospital_type": "InvalidValue"},
            },
            format="json",
        )
        assert bad_opt.status_code == 400

        # Valid custom field succeeds and binds to v1
        ok_lead = api_client.post(
            "/api/v1/leads/",
            {
                "project": str(project_a1.id),
                "full_name": "Dr. Anita",
                "phone": "+919811223344",
                "email": "anita@clinic.in",
                "custom_fields": {"hospital_type": "Clinic"},
            },
            format="json",
        )
        assert ok_lead.status_code == 201
        assert ok_lead.data["field_values"][0]["version_number"] == 1
        assert ok_lead.data["field_values"][0]["label"] == "Hospital Type"

        # Admin updates label & options -> v2 created, existing lead retains v1 label!
        upd = api_client.patch(
            f"/api/v1/custom-fields/{cf_id}/",
            {"label": "Facility Category", "options": ["Multi-Specialty", "Clinic", "Diagnostic"]},
            format="json",
        )
        assert upd.status_code == 200
        assert upd.data["current_version_number"] == 2

        lead_detail = api_client.get(f"/api/v1/leads/{ok_lead.data['id']}/")
        assert lead_detail.status_code == 200
        assert lead_detail.data["field_values"][0]["version_number"] == 1
        assert lead_detail.data["field_values"][0]["label"] == "Hospital Type"

    def test_duplicate_detection_and_csv_import_export(self, api_client, org_a_admin, project_a1):
        api_client.force_authenticate(user=org_a_admin)

        # Create initial lead
        r1 = api_client.post(
            "/api/v1/leads/",
            {
                "project": str(project_a1.id),
                "full_name": "=HYPERLINK(\"http://evil.com\",\"Karan\")",
                "phone": "9876543210",
                "email": "karan@example.com",
            },
            format="json",
        )
        assert r1.status_code == 201

        # Create duplicate phone/email -> flagged as potential duplicate, never merged
        r2 = api_client.post(
            "/api/v1/leads/",
            {
                "project": str(project_a1.id),
                "full_name": "Karan Second",
                "phone": "+91 98765 43210",
                "email": "KARAN@example.com",
            },
            format="json",
        )
        assert r2.status_code == 201
        assert r2.data["is_potential_duplicate"] is True
        assert str(r2.data["duplicate_of"]) == str(r1.data["id"])

        # CSV export sanitizes formula injection
        exp = api_client.get(f"/api/v1/leads/export-csv/?project={project_a1.id}")
        assert exp.status_code == 200
        csv_body = exp.content.decode("utf-8")
        assert "'=HYPERLINK" in csv_body

        # CSV Import preview + confirm
        csv_payload = "Name,Phone,Email,Company\nValid Lead,+919988776655,valid@hospital.com,CareMed\nBad Row,,,NoContact\n"
        prev = api_client.post(
            "/api/v1/leads/import-preview/",
            {"project_id": str(project_a1.id), "csv_text": csv_payload},
            format="json",
        )
        assert prev.status_code == 201
        assert prev.data["total_rows"] == 2
        job_id = prev.data["job_id"]

        conf = api_client.post(
            "/api/v1/leads/import-confirm/",
            {
                "job_id": job_id,
                "column_mapping": {
                    "Name": "full_name",
                    "Phone": "phone",
                    "Email": "email",
                    "Company": "company",
                },
            },
            format="json",
        )
        assert conf.status_code == 200
        assert conf.data["created_count"] == 1
        assert conf.data["failed_count"] == 1

        failed_dl = api_client.get(f"/api/v1/leads/import-failed-csv/?job_id={job_id}")
        assert failed_dl.status_code == 200
        assert "Either email or phone is required" in failed_dl.content.decode("utf-8")
