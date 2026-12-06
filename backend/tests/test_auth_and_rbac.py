import pytest
from apps.leads.services import create_lead_record


@pytest.mark.django_db
class TestAuthAndTenantIsolation:
    def test_jwt_login_refresh_and_logout_revocation(self, api_client, org_a_admin):
        resp = api_client.post(
            "/api/v1/auth/login/",
            {"email": org_a_admin.email, "password": "Password@123"},
            format="json",
        )
        assert resp.status_code == 200
        assert "access" in resp.data
        assert "refresh" in resp.data

        access = resp.data["access"]
        refresh = resp.data["refresh"]

        # Profile works with valid access token
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        prof = api_client.get("/api/v1/auth/profile/")
        assert prof.status_code == 200
        assert prof.data["user"]["email"] == org_a_admin.email

        # Refresh token rotation
        ref_resp = api_client.post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json")
        assert ref_resp.status_code == 200
        new_refresh = ref_resp.data["refresh"]

        # Logout blacklists refresh token
        logout_resp = api_client.post("/api/v1/auth/logout/", {"refresh": new_refresh}, format="json")
        assert logout_resp.status_code == 200

        # Reusing blacklisted refresh token fails
        reuse_resp = api_client.post("/api/v1/auth/refresh/", {"refresh": new_refresh}, format="json")
        assert reuse_resp.status_code == 401

    def test_cross_organization_isolation_rejected(
        self, api_client, org_a_admin, org_b_admin, org_a, org_b, project_a1, project_b1
    ):
        lead_a = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Org A Secret Lead", "phone": "+919800000001"},
            actor=org_a_admin,
            auto_assign=False,
        )

        # Authenticate as Org B Admin
        api_client.force_authenticate(user=org_b_admin)

        # Cannot see Org A in list
        orgs_resp = api_client.get("/api/v1/organizations/")
        assert orgs_resp.status_code == 200
        org_ids = [o["id"] for o in orgs_resp.data["results"]]
        assert str(org_b.id) in org_ids
        assert str(org_a.id) not in org_ids

        # Cannot retrieve Org A project or lead by ID (IDOR protection)
        assert api_client.get(f"/api/v1/projects/{project_a1.id}/").status_code == 404
        assert api_client.get(f"/api/v1/leads/{lead_a.id}/").status_code == 404
        assert api_client.patch(f"/api/v1/leads/{lead_a.id}/", {"full_name": "Hacked"}, format="json").status_code == 404
        assert api_client.post(f"/api/v1/leads/{lead_a.id}/archive/").status_code == 404

        # Cannot create lead in Org A project
        create_resp = api_client.post(
            "/api/v1/leads/",
            {"project": str(project_a1.id), "full_name": "Injected Lead", "phone": "+919800000002"},
            format="json",
        )
        assert create_resp.status_code == 403

        # Cannot export Org A leads
        export_resp = api_client.get(f"/api/v1/leads/export-csv/?project={project_a1.id}")
        assert export_resp.status_code == 403

    def test_cross_project_isolation_for_executive(
        self, api_client, org_a_exec1, org_a_exec2, org_a_admin, project_a1, project_a2
    ):
        # Lead in project A1 owned by exec2, lead in project A2 (exec1 not member of A2), lead in A1 owned by exec1
        lead_own = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Exec1 Own Lead", "phone": "+919811111111", "owner": org_a_exec1},
            actor=org_a_admin,
        )
        lead_peer = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Exec2 Lead", "phone": "+919822222222", "owner": org_a_exec2},
            actor=org_a_admin,
        )
        lead_other_proj = create_lead_record(
            project=project_a2,
            validated_data={"full_name": "Project A2 Lead", "phone": "+919833333333"},
            actor=org_a_admin,
            auto_assign=False,
        )

        api_client.force_authenticate(user=org_a_exec1)
        list_resp = api_client.get("/api/v1/leads/")
        assert list_resp.status_code == 200
        ids = [r["id"] for r in list_resp.data["results"]]
        assert str(lead_own.id) in ids
        assert str(lead_peer.id) not in ids
        assert str(lead_other_proj.id) not in ids

        assert api_client.get(f"/api/v1/leads/{lead_peer.id}/").status_code == 404
        assert api_client.get(f"/api/v1/leads/{lead_other_proj.id}/").status_code == 404

    def test_client_viewer_cannot_mutate_leads(self, api_client, org_a_viewer, project_a1):
        api_client.force_authenticate(user=org_a_viewer)
        resp = api_client.post(
            "/api/v1/leads/",
            {"project": str(project_a1.id), "full_name": "Blocked", "phone": "+919900001122"},
            format="json",
        )
        assert resp.status_code == 403
