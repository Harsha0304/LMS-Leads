from django.db import transaction
from django.utils.text import slugify
from apps.ai_engine.models import AIAgent, AIScoringRuleConfig
from apps.automation.models import AutomationRule
from apps.pipeline.models import PipelineStage


INDUSTRY_PLAYBOOKS = {
    "saas_b2b": {
        "code": "saas_b2b",
        "name": "B2B SaaS & Enterprise Software",
        "description": "High-velocity demo qualification with MEDDIC/BANT AI discovery, 30-min SLA, and manager approval on high-value deals.",
        "first_response_sla_minutes": 30,
        "stale_lead_days": 5,
        "default_deal_value_usd": 4500,
        "stages": [
            ("New Inquiry", "#2563eb", 1, 10, False, False),
            ("Discovery Qualified", "#7c3aed", 2, 30, False, False),
            ("Product Demo", "#0891b2", 3, 55, False, False),
            ("Security & Proposal", "#d97706", 4, 75, False, False),
            ("Closed Won", "#16a34a", 5, 100, True, False),
            ("Closed Lost", "#dc2626", 6, 0, False, True),
        ],
        "agent": {
            "name": "B2B SaaS Discovery Advisor",
            "agent_type": "lead_qualification",
            "system_prompt": (
                "You are an enterprise B2B SaaS Solutions Advisor. Qualify seat count, current stack, "
                "security/deployment requirements, timeline, and budget range without hallucinating pricing."
            ),
            "qualification_questions": [
                "How many users/seats or sites do you plan to onboard?",
                "Which tools are you migrating from or integrating with?",
                "What target go-live date are you planning for?",
            ],
        },
        "automation": {
            "name": "SaaS Fast-Track Qualification & Demo Alert",
            "trigger_event": "lead_created",
            "actions": [
                {"id": "n1", "type": "ai_score_and_summary", "label": "AI Qualify & Summarize"},
                {"id": "n2", "type": "condition", "label": "High Score >= 60?", "field": "qualification_score", "operator": ">=", "value": 60},
                {"id": "n3", "type": "create_followup", "label": "Schedule Demo Call (2h)", "hours": 2},
                {"id": "n4", "type": "notify_owner", "label": "Alert Assigned AE"},
            ],
        },
    },
    "healthcare_medtech": {
        "code": "healthcare_medtech",
        "name": "Healthcare & Hospital Systems",
        "description": "Multi-stakeholder hospital & clinic procurement playbook with compliance safeguards and clinical demo stage.",
        "first_response_sla_minutes": 45,
        "stale_lead_days": 7,
        "default_deal_value_usd": 9000,
        "stages": [
            ("Hospital Inquiry", "#2563eb", 1, 10, False, False),
            ("Clinical Need Scoped", "#7c3aed", 2, 30, False, False),
            ("Medical & IT Demo", "#0891b2", 3, 55, False, False),
            ("Procurement & Tender", "#d97706", 4, 80, False, False),
            ("Contract Signed", "#16a34a", 5, 100, True, False),
            ("Closed Lost", "#dc2626", 6, 0, False, True),
        ],
        "agent": {
            "name": "Healthcare Solutions Specialist",
            "agent_type": "lead_qualification",
            "system_prompt": (
                "You assist hospitals and diagnostic centers evaluating HMS/EMR platforms. Ask about bed count, "
                "branches, HL7/ABDM readiness, and procurement committee timeline. Never provide medical advice."
            ),
            "qualification_questions": [
                "How many beds or diagnostic branches does your facility operate?",
                "Are NABH / ABDM compliance modules required in phase 1?",
                "Who oversees clinical and IT sign-off?",
            ],
        },
        "automation": {
            "name": "Hospital Inquiry Qualification & Follow-up",
            "trigger_event": "lead_created",
            "actions": [
                {"id": "n1", "type": "ai_score_and_summary", "label": "AI Clinical Fit Score"},
                {"id": "n2", "type": "send_whatsapp_template", "label": "Send Approved Intro"},
                {"id": "n3", "type": "create_followup", "label": "Schedule Hospital Walkthrough", "hours": 4},
            ],
        },
    },
    "franchise_retail": {
        "code": "franchise_retail",
        "name": "Franchise & Multi-Outlet Retail",
        "description": "High-volume investor screening for territory availability, investment liquidity, and discovery day scheduling.",
        "first_response_sla_minutes": 15,
        "stale_lead_days": 4,
        "default_deal_value_usd": 12000,
        "stages": [
            ("Franchise Lead", "#2563eb", 1, 10, False, False),
            ("Capital Verified", "#7c3aed", 2, 35, False, False),
            ("Territory Review", "#0891b2", 3, 60, False, False),
            ("Discovery Day & LOI", "#d97706", 4, 85, False, False),
            ("Franchise Awarded", "#16a34a", 5, 100, True, False),
            ("Disqualified / Lost", "#dc2626", 6, 0, False, True),
        ],
        "agent": {
            "name": "Franchise Expansion Concierge",
            "agent_type": "lead_qualification",
            "system_prompt": (
                "You qualify prospective franchise partners. Verify city/territory, retail space availability, "
                "investment budget bracket, and expected launch quarter."
            ),
            "qualification_questions": [
                "Which city and micromarket are you evaluating?",
                "Do you have an owned or leased commercial site (sq ft)?",
                "What investment capital range have you earmarked?",
            ],
        },
        "automation": {
            "name": "Franchise 15-Min Instant Engagement",
            "trigger_event": "lead_created",
            "actions": [
                {"id": "n1", "type": "ai_score_and_summary", "label": "AI Investor Fit Check"},
                {"id": "n2", "type": "send_whatsapp_template", "label": "Send Franchise Brochure"},
                {"id": "n3", "type": "human_approval", "label": "Manager Approval for Territory Hold"},
            ],
        },
    },
    "ev_cleantech": {
        "code": "ev_cleantech",
        "name": "EV Charging & CleanTech Infrastructure",
        "description": "Site-assessment driven B2B & commercial fleet electrification pipeline.",
        "first_response_sla_minutes": 60,
        "stale_lead_days": 7,
        "default_deal_value_usd": 8000,
        "stages": [
            ("Site Enquiry", "#2563eb", 1, 10, False, False),
            ("Load & Grid Survey", "#7c3aed", 2, 35, False, False),
            ("CAPEX / OPEX Proposal", "#0891b2", 3, 60, False, False),
            ("Utility Approval", "#d97706", 4, 80, False, False),
            ("Deployment Won", "#16a34a", 5, 100, True, False),
            ("Closed Lost", "#dc2626", 6, 0, False, True),
        ],
        "agent": {
            "name": "EV Infrastructure Specialist",
            "agent_type": "lead_qualification",
            "system_prompt": (
                "You qualify commercial EV charging inquiries (AC/DC fast chargers, fleet depots, RWAs). "
                "Ask about parking capacity, sanctioned electrical load, and CAPEX vs revenue-share model."
            ),
            "qualification_questions": [
                "What is the site type (Fleet Depot, Commercial Complex, Highway, RWA)?",
                "How many charging bays and kW capacity are you planning?",
                "Do you prefer CAPEX purchase or CPO partnership?",
            ],
        },
        "automation": {
            "name": "EV Site Survey Workflow",
            "trigger_event": "lead_created",
            "actions": [
                {"id": "n1", "type": "ai_score_and_summary", "label": "AI Site Assessment"},
                {"id": "n2", "type": "create_followup", "label": "Schedule Grid Survey", "hours": 6},
            ],
        },
    },
}


def list_playbooks_summary() -> list[dict]:
    return [
        {
            "code": pb["code"],
            "name": pb["name"],
            "description": pb["description"],
            "first_response_sla_minutes": pb["first_response_sla_minutes"],
            "stale_lead_days": pb["stale_lead_days"],
            "default_deal_value_usd": pb["default_deal_value_usd"],
            "stage_count": len(pb["stages"]),
        }
        for pb in INDUSTRY_PLAYBOOKS.values()
    ]


@transaction.atomic
def apply_industry_playbook(*, project, playbook_code: str, actor=None) -> dict:
    pb = INDUSTRY_PLAYBOOKS.get(playbook_code)
    if not pb:
        raise ValueError(f"Unknown industry playbook '{playbook_code}'.")

    # Configure project settings cleanly without removing existing unrelated keys
    settings_data = dict(project.settings or {})
    settings_data["industry_playbook"] = playbook_code
    settings_data["first_response_sla_minutes"] = pb["first_response_sla_minutes"]
    settings_data["stale_lead_days"] = pb["stale_lead_days"]
    settings_data["default_deal_value_usd"] = pb["default_deal_value_usd"]
    project.settings = settings_data
    project.save(update_fields=["settings", "updated_at"])

    # Upsert stages cleanly without deleting existing stages referenced by leads
    stages_created = 0
    for idx, (name, color, order, win_prob, is_won, is_lost) in enumerate(pb["stages"]):
        stage_code = slugify(name).replace("-", "_")[:55]
        stage, created = PipelineStage.objects.get_or_create(
            project=project,
            code=stage_code,
            defaults={
                "organization": project.organization,
                "name": name,
                "color": color,
                "order": order,
                "win_probability": win_prob,
                "is_default": idx == 0 and not PipelineStage.objects.filter(project=project, is_default=True).exists(),
                "is_won": is_won,
                "is_lost": is_lost,
            },
        )
        if created:
            stages_created += 1

    # Provision industry AI Agent if not already present
    agent_spec = pb["agent"]
    agent, agent_created = AIAgent.objects.get_or_create(
        project=project,
        name=agent_spec["name"],
        defaults={
            "organization": project.organization,
            "agent_type": agent_spec["agent_type"],
            "system_instructions": agent_spec["system_prompt"],
            "qualification_questions": agent_spec["qualification_questions"],
            "is_active": True,
        },
    )

    # Seed baseline AI scoring rules if none exist yet
    if not AIScoringRuleConfig.objects.filter(project=project).exists():
        from apps.ai_engine.services import seed_default_ai_scoring_rules

        seed_default_ai_scoring_rules(project)

    # Provision starter visual automation rule
    auto_spec = pb["automation"]
    rule, rule_created = AutomationRule.objects.get_or_create(
        project=project,
        name=auto_spec["name"],
        defaults={
            "organization": project.organization,
            "trigger_event": auto_spec["trigger_event"],
            "actions": auto_spec["actions"],
            "is_active": True,
            "priority": 10,
            "created_by": actor,
        },
    )

    return {
        "playbook": playbook_code,
        "project_id": str(project.id),
        "stages_created": stages_created,
        "agent_created": agent_created,
        "agent_id": str(agent.id),
        "automation_rule_created": rule_created,
        "automation_rule_id": str(rule.id),
        "first_response_sla_minutes": pb["first_response_sla_minutes"],
    }
