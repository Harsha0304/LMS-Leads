import pytest
from apps.notifications.services import create_notification


@pytest.mark.django_db
class TestOrganizationsProjectsReportsAndNotifications:
    def test_organization_and_project_crud_and_settings(self, api_client, platform_admin, org_a_admin, org_a):
        # Non-platform admin cannot create a new organization
        api_client.force_authenticate(user=org_a_admin)
        denied = api_client.post(
            "/api/v1/organizations/",
            {"name": "Unauthorized Org", "code": "UNAUTH"},
            format="json",
        )
        assert denied.status_code == 403

        # Platform admin creates Organization C
        api_client.force_authenticate(user=platform_admin)
        org_resp = api_client.post(
            "/api/v1/organizations/",
            {"name": "SolarGrid India", "code": "SOLAR", "industry": "Energy"},
            format="json",
        )
        assert org_resp.status_code == 201
        org_c_id = org_resp.data["id"]

        # Create project inside Org C -> auto-provisions 9 stages & 8 sources
        proj_resp = api_client.post(
            "/api/v1/projects/",
            {"organization": org_c_id, "name": "Commercial Rooftop", "code": "CRTF"},
            format="json",
        )
        assert proj_resp.status_code == 201
        proj_id = proj_resp.data["id"]

        stages = api_client.get(f"/api/v1/pipeline/stages/?project={proj_id}")
        assert stages.status_code == 200
        assert len(stages.data) == 9

        # Update project settings
        patch_resp = api_client.patch(
            f"/api/v1/projects/{proj_id}/settings/",
            {"assignment_mode": "round_robin"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.data["assignment_mode"] == "round_robin"

    def test_all_analytical_report_endpoints_and_notifications(
        self, api_client, org_a_admin, org_a_exec1, project_a1
    ):
        api_client.force_authenticate(user=org_a_admin)

        # Create scoring rule and campaign
        rule_resp = api_client.post(
            "/api/v1/scoring/",
            {
                "project": str(project_a1.id),
                "name": "Company Present",
                "field_name": "company",
                "operator": "exists",
                "points": 20,
            },
            format="json",
        )
        assert rule_resp.status_code == 201

        camp_resp = api_client.post(
            "/api/v1/campaigns/",
            {
                "project": str(project_a1.id),
                "name": "LinkedIn Hospital CIOs",
                "code": "LI-CIO",
                "channel": "paid_social",
                "budget": "50000.00",
                "spend": "12000.00",
            },
            format="json",
        )
        assert camp_resp.status_code == 201

        lead_resp = api_client.post(
            "/api/v1/leads/",
            {
                "project": str(project_a1.id),
                "full_name": "Dr. Rao",
                "phone": "+919822334455",
                "email": "rao@med.in",
                "company": "MedHealth",
                "campaign": camp_resp.data["id"],
                "owner": str(org_a_exec1.id),
            },
            format="json",
        )
        assert lead_resp.status_code == 201
        assert lead_resp.data["qualification_score"] >= 50

        # Verify all report endpoints return 200
        for path in [
            "/api/v1/reports/funnel/",
            "/api/v1/reports/sources/",
            "/api/v1/reports/campaigns/",
            "/api/v1/reports/executives/",
            "/api/v1/reports/ageing/",
            "/api/v1/reports/followups/",
            "/api/v1/reports/export/",
        ]:
            r = api_client.get(f"{path}?project_id={project_a1.id}")
            assert r.status_code == 200, f"Failed on {path}: {r.status_code}"

        # Notification unread count + mark read
        create_notification(
            user=org_a_exec1,
            organization=project_a1.organization,
            project=project_a1,
            notification_type="system",
            title="Welcome",
            message="System check",
        )
        api_client.force_authenticate(user=org_a_exec1)
        unread = api_client.get("/api/v1/notifications/unread-count/")
        assert unread.status_code == 200
        assert unread.data["unread_count"] >= 1
        mark_all = api_client.post("/api/v1/notifications/read-all/")
        assert mark_all.status_code == 200
        assert api_client.get("/api/v1/notifications/unread-count/").data["unread_count"] == 0
