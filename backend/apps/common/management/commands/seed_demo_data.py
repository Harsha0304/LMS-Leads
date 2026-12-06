from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.activities.models import Activity
from apps.campaigns.models import Campaign
from apps.custom_fields.models import CustomFieldDefinition
from apps.custom_fields.services import create_definition_version
from apps.followups.models import FollowUpTask
from apps.integrations.models import IntegrationConnection
from apps.lead_sources.models import LeadSource
from apps.lead_sources.services import seed_default_lead_sources
from apps.leads.services import create_lead_record
from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.organizations.models import Organization
from apps.pipeline.models import PipelineStage
from apps.pipeline.services import move_lead_to_stage, seed_default_pipeline_stages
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


class Command(BaseCommand):
    help = "Seed realistic multi-organization demo data for Bizentrix LMS development/demo."

    def handle(self, *args, **options):
        seed_roles_and_permissions()

        admin_user, _ = User.objects.get_or_create(
            email="admin@bizentrix.com",
            defaults={
                "full_name": "Bizentrix Super Admin",
                "job_title": "Platform Administrator",
                "is_staff": True,
                "is_superuser": True,
                "is_platform_admin": True,
            },
        )
        admin_user.set_password("Bizentrix@2026!")
        admin_user.save()

        orgs_spec = [
            {
                "name": "Bizentrix Technologies",
                "code": "BIZ",
                "industry": "Information Technology",
                "domain": "bizentrix.com",
                "projects": [
                    ("Hospital Management System", "HMS"),
                    ("Software Development", "SWD"),
                    ("EV Charging Solutions", "EVC"),
                    ("IT Infrastructure Services", "ITI"),
                    ("ERP Solutions", "ERP"),
                ],
            },
            {
                "name": "Cafe Power Point",
                "code": "CPP",
                "industry": "Food & Beverage Franchise",
                "domain": "cafepowerpoint.com",
                "projects": [
                    ("Franchise Enquiries", "FRENQ"),
                    ("Franchise Marketing Campaigns", "FRMK"),
                    ("Franchise Sales", "FRSLS"),
                ],
            },
            {
                "name": "Apex MedTech",
                "code": "APEX",
                "industry": "Healthcare",
                "domain": "apexmedtech.io",
                "projects": [
                    ("Diagnostic Lab Suite", "DLS"),
                    ("Telemedicine Network", "TMN"),
                ],
            },
        ]

        roles = {r.code: r for r in Role.objects.all()}

        # Create demo team users for Bizentrix
        biz_manager, _ = User.objects.get_or_create(
            email="manager@bizentrix.com",
            defaults={"full_name": "Arjun Mehta", "job_title": "Sales Manager"},
        )
        biz_manager.set_password("DemoUser@2026!")
        biz_manager.save()

        biz_exec1, _ = User.objects.get_or_create(
            email="sales1@bizentrix.com",
            defaults={"full_name": "Priya Nair", "job_title": "Senior Sales Executive"},
        )
        biz_exec1.set_password("DemoUser@2026!")
        biz_exec1.save()

        biz_exec2, _ = User.objects.get_or_create(
            email="sales2@bizentrix.com",
            defaults={"full_name": "Rohan Sharma", "job_title": "Sales Executive"},
        )
        biz_exec2.set_password("DemoUser@2026!")
        biz_exec2.save()

        biz_marketing, _ = User.objects.get_or_create(
            email="marketing@bizentrix.com",
            defaults={"full_name": "Sneha Kapoor", "job_title": "Marketing Manager"},
        )
        biz_marketing.set_password("DemoUser@2026!")
        biz_marketing.save()

        cpp_admin, _ = User.objects.get_or_create(
            email="admin@cafepowerpoint.com",
            defaults={"full_name": "Vikram Rao", "job_title": "Franchise Director"},
        )
        cpp_admin.set_password("DemoUser@2026!")
        cpp_admin.save()

        cpp_viewer, _ = User.objects.get_or_create(
            email="viewer@cafepowerpoint.com",
            defaults={"full_name": "Ananya Joshi", "job_title": "Stakeholder Viewer"},
        )
        cpp_viewer.set_password("DemoUser@2026!")
        cpp_viewer.save()

        created_projects = {}
        for spec in orgs_spec:
            org, _ = Organization.objects.get_or_create(
                code=spec["code"],
                defaults={
                    "name": spec["name"],
                    "industry": spec["industry"],
                    "domain": spec["domain"],
                    "created_by": admin_user,
                },
            )
            OrganizationMembership.objects.get_or_create(
                user=admin_user, organization=org, defaults={"role": roles[ROLE_ORGANIZATION_ADMIN]}
            )
            for p_name, p_code in spec["projects"]:
                proj, _ = Project.objects.get_or_create(
                    organization=org,
                    code=p_code,
                    defaults={
                        "name": p_name,
                        "assignment_mode": Project.ASSIGNMENT_ROUND_ROBIN,
                        "created_by": admin_user,
                    },
                )
                seed_default_pipeline_stages(proj)
                seed_default_lead_sources(proj)
                created_projects[p_code] = proj

        # Assign Bizentrix users
        biz_org = Organization.objects.get(code="BIZ")
        for u, r_code in [
            (biz_manager, ROLE_SALES_MANAGER),
            (biz_exec1, ROLE_SALES_EXECUTIVE),
            (biz_exec2, ROLE_SALES_EXECUTIVE),
            (biz_marketing, ROLE_MARKETING_MANAGER),
        ]:
            OrganizationMembership.objects.get_or_create(
                user=u, organization=biz_org, defaults={"role": roles[r_code]}
            )
            for p_code in ("HMS", "SWD", "EVC", "ITI", "ERP"):
                ProjectMembership.objects.get_or_create(
                    user=u, project=created_projects[p_code], defaults={"role": roles[r_code]}
                )

        # Assign Cafe Power Point users
        cpp_org = Organization.objects.get(code="CPP")
        OrganizationMembership.objects.get_or_create(
            user=cpp_admin, organization=cpp_org, defaults={"role": roles[ROLE_ORGANIZATION_ADMIN]}
        )
        OrganizationMembership.objects.get_or_create(
            user=cpp_viewer, organization=cpp_org, defaults={"role": roles[ROLE_CLIENT_VIEWER]}
        )
        for p_code in ("FRENQ", "FRMK", "FRSLS"):
            ProjectMembership.objects.get_or_create(
                user=cpp_admin, project=created_projects[p_code], defaults={"role": roles[ROLE_PROJECT_ADMIN]}
            )
            ProjectMembership.objects.get_or_create(
                user=cpp_viewer, project=created_projects[p_code], defaults={"role": roles[ROLE_CLIENT_VIEWER]}
            )

        # Custom fields & sample data for HMS
        hms = created_projects["HMS"]
        if not CustomFieldDefinition.objects.filter(project=hms).exists():
            cf1 = CustomFieldDefinition.objects.create(
                organization=biz_org,
                project=hms,
                field_key="bed_capacity",
                label="Hospital Bed Capacity",
                field_type="number",
                is_required=False,
                display_order=1,
            )
            create_definition_version(cf1)
            cf2 = CustomFieldDefinition.objects.create(
                organization=biz_org,
                project=hms,
                field_key="deployment_model",
                label="Deployment Preference",
                field_type="single_select",
                options=["Cloud SaaS", "On-Premise", "Hybrid"],
                is_required=False,
                display_order=2,
            )
            create_definition_version(cf2)

        web_src = LeadSource.objects.filter(project=hms, code="website").first()
        meta_src = LeadSource.objects.filter(project=hms, code="meta_ads").first()
        camp, _ = Campaign.objects.get_or_create(
            project=hms,
            code="HMS-Q4-META",
            defaults={
                "organization": biz_org,
                "name": "HMS Hospital Directors Q4",
                "lead_source": meta_src,
                "channel": "paid_social",
                "budget": 120000,
                "spend": 48500,
                "utm_source": "meta",
                "utm_medium": "cpc",
                "utm_campaign": "hms_q4_directors",
            },
        )

        # Integration placeholder connections (awaiting configuration)
        IntegrationConnection.objects.get_or_create(
            project=hms,
            provider="website_forms",
            defaults={
                "organization": biz_org,
                "name": "Bizentrix HMS Website Capture",
                "status": "connected",
            },
        )
        IntegrationConnection.objects.get_or_create(
            project=hms,
            provider="meta_lead_ads",
            defaults={
                "organization": biz_org,
                "name": "Meta Lead Ads Connector",
                "status": "awaiting_configuration",
            },
        )

        if not hms.leads.exists():
            stages = {s.code: s for s in PipelineStage.objects.filter(project=hms)}
            sample_leads = [
                ("Dr. Rajesh Kulkarni", "+919820112233", "rajesh@citycarehospital.in", "CityCare Hospital", "high", web_src, biz_exec1, "qualified"),
                ("Meera Krishnan", "+919845667788", "meera@sunrisemed.org", "Sunrise Medical Centre", "urgent", meta_src, biz_exec2, "proposal_sent"),
                ("Suresh Iyer", "+919900112244", "suresh@lifelineclinics.com", "Lifeline Clinics", "medium", web_src, biz_exec1, "won"),
                ("Kavita Deshmukh", "+919765443322", "kavita@medipulse.in", "MediPulse Diagnostics", "low", meta_src, None, "new"),
            ]
            for name, phone, email, comp, prio, src, owner, stg_code in sample_leads:
                lead = create_lead_record(
                    project=hms,
                    validated_data={
                        "full_name": name,
                        "phone": phone,
                        "email": email,
                        "company": comp,
                        "priority": prio,
                        "lead_source": src,
                        "campaign": camp if src == meta_src else None,
                        "owner": owner,
                    },
                    custom_fields_payload={"bed_capacity": 150, "deployment_model": "Cloud SaaS"},
                    actor=admin_user,
                    auto_assign=False,
                )
                if stg_code in stages and stg_code != "new":
                    move_lead_to_stage(lead=lead, to_stage=stages[stg_code], user=admin_user, note="Demo seed")
                Activity.objects.create(
                    organization=biz_org,
                    project=hms,
                    lead=lead,
                    actor=owner or biz_manager,
                    activity_type="call",
                    subject="Discovery qualification call",
                    description="Discussed multi-branch HMS modules and implementation timeline.",
                    outcome="Interested in live demo",
                    duration_minutes=18,
                )
                FollowUpTask.objects.create(
                    organization=biz_org,
                    project=hms,
                    lead=lead,
                    assigned_to=owner or biz_exec1,
                    created_by=biz_manager,
                    title=f"Send proposal deck to {name}",
                    due_at=timezone.now() + timedelta(hours=6),
                    reminder_at=timezone.now() + timedelta(hours=5),
                    status="pending",
                )

        self.stdout.write(self.style.SUCCESS("Seeded Bizentrix LMS demo data successfully."))
