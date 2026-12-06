import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.lead_sources.services import seed_default_lead_sources
from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.organizations.models import Organization
from apps.pipeline.services import seed_default_pipeline_stages
from apps.projects.models import Project
from apps.roles_permissions.constants import (
    ROLE_CLIENT_VIEWER,
    ROLE_MARKETING_MANAGER,
    ROLE_ORGANIZATION_ADMIN,
    ROLE_PROJECT_ADMIN,
    ROLE_SALES_EXECUTIVE,
    ROLE_SALES_MANAGER,
)
from apps.roles_permissions.models import Role
from apps.roles_permissions.services import seed_roles_and_permissions

User = get_user_model()


@pytest.fixture
def seeded_roles(db):
    seed_roles_and_permissions()
    return {r.code: r for r in Role.objects.all()}


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def platform_admin(db, seeded_roles):
    return User.objects.create_superuser(
        email="superadmin@bizentrix.com",
        password="StrongPassword@123",
        full_name="Super Admin",
    )


@pytest.fixture
def org_a(db, platform_admin):
    return Organization.objects.create(
        name="Bizentrix Technologies",
        code="BIZ",
        industry="Tech",
        created_by=platform_admin,
    )


@pytest.fixture
def org_b(db, platform_admin):
    return Organization.objects.create(
        name="Cafe Power Point",
        code="CPP",
        industry="Franchise",
        created_by=platform_admin,
    )


@pytest.fixture
def project_a1(db, org_a, platform_admin):
    p = Project.objects.create(
        organization=org_a,
        name="Hospital Management System",
        code="HMS",
        assignment_mode=Project.ASSIGNMENT_ROUND_ROBIN,
        created_by=platform_admin,
    )
    seed_default_pipeline_stages(p)
    seed_default_lead_sources(p)
    return p


@pytest.fixture
def project_a2(db, org_a, platform_admin):
    p = Project.objects.create(
        organization=org_a,
        name="EV Charging Solutions",
        code="EVC",
        created_by=platform_admin,
    )
    seed_default_pipeline_stages(p)
    seed_default_lead_sources(p)
    return p


@pytest.fixture
def project_b1(db, org_b, platform_admin):
    p = Project.objects.create(
        organization=org_b,
        name="Franchise Enquiries",
        code="FRENQ",
        created_by=platform_admin,
    )
    seed_default_pipeline_stages(p)
    seed_default_lead_sources(p)
    return p


@pytest.fixture
def org_a_admin(db, org_a, seeded_roles):
    user = User.objects.create_user(email="orgadmin@biz.com", password="Password@123", full_name="Org A Admin")
    OrganizationMembership.objects.create(user=user, organization=org_a, role=seeded_roles[ROLE_ORGANIZATION_ADMIN])
    return user


@pytest.fixture
def org_a_manager(db, org_a, project_a1, seeded_roles):
    user = User.objects.create_user(email="manager@biz.com", password="Password@123", full_name="Org A Manager")
    OrganizationMembership.objects.create(user=user, organization=org_a, role=seeded_roles[ROLE_SALES_MANAGER])
    ProjectMembership.objects.create(user=user, project=project_a1, role=seeded_roles[ROLE_SALES_MANAGER])
    return user


@pytest.fixture
def org_a_exec1(db, org_a, project_a1, seeded_roles):
    user = User.objects.create_user(email="exec1@biz.com", password="Password@123", full_name="Exec One")
    OrganizationMembership.objects.create(user=user, organization=org_a, role=seeded_roles[ROLE_SALES_EXECUTIVE])
    ProjectMembership.objects.create(user=user, project=project_a1, role=seeded_roles[ROLE_SALES_EXECUTIVE])
    return user


@pytest.fixture
def org_a_exec2(db, org_a, project_a1, seeded_roles):
    user = User.objects.create_user(email="exec2@biz.com", password="Password@123", full_name="Exec Two")
    OrganizationMembership.objects.create(user=user, organization=org_a, role=seeded_roles[ROLE_SALES_EXECUTIVE])
    ProjectMembership.objects.create(user=user, project=project_a1, role=seeded_roles[ROLE_SALES_EXECUTIVE])
    return user


@pytest.fixture
def org_a_viewer(db, org_a, project_a1, seeded_roles):
    user = User.objects.create_user(email="viewer@biz.com", password="Password@123", full_name="Client Viewer")
    OrganizationMembership.objects.create(user=user, organization=org_a, role=seeded_roles[ROLE_CLIENT_VIEWER])
    ProjectMembership.objects.create(user=user, project=project_a1, role=seeded_roles[ROLE_CLIENT_VIEWER])
    return user


@pytest.fixture
def org_b_admin(db, org_b, project_b1, seeded_roles):
    user = User.objects.create_user(email="admin@cpp.com", password="Password@123", full_name="Org B Admin")
    OrganizationMembership.objects.create(user=user, organization=org_b, role=seeded_roles[ROLE_ORGANIZATION_ADMIN])
    ProjectMembership.objects.create(user=user, project=project_b1, role=seeded_roles[ROLE_PROJECT_ADMIN])
    return user
