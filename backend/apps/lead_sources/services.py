from .models import LeadSource

DEFAULT_SOURCES = [
    ("Website Form", "website", "website"),
    ("Meta Lead Ads", "meta_ads", "meta_ads"),
    ("Google Ads", "google_ads", "google_ads"),
    ("WhatsApp Business", "whatsapp", "whatsapp"),
    ("Referral", "referral", "referral"),
    ("CSV Import", "csv_import", "csv_import"),
    ("Manual / Direct", "direct", "direct"),
    ("External API", "api", "api"),
]


def seed_default_lead_sources(project) -> list[LeadSource]:
    created = []
    for name, code, channel in DEFAULT_SOURCES:
        obj, _ = LeadSource.objects.get_or_create(
            project=project,
            code=code,
            defaults={
                "organization": project.organization,
                "name": name,
                "channel": channel,
                "is_active": True,
            },
        )
        created.append(obj)
    return created
