from .models import LeadScoringRule


def calculate_lead_score(lead) -> int:
    """Compute qualification score (0-100) using baseline signals and project rules."""
    score = 0
    if lead.email:
        score += 15
    if lead.phone:
        score += 20
    if lead.company:
        score += 10
    if lead.campaign_id:
        score += 10
    if lead.priority == "high":
        score += 15
    elif lead.priority == "urgent":
        score += 25
    elif lead.priority == "medium":
        score += 5

    rules = LeadScoringRule.objects.filter(project=lead.project, is_active=True)
    for rule in rules:
        val = getattr(lead, rule.field_name, None)
        if val is None and isinstance(lead.custom_data, dict):
            val = lead.custom_data.get(rule.field_name)
        val_str = str(val or "").strip().lower()
        expected = (rule.expected_value or "").strip().lower()

        matched = False
        if rule.operator == "exists":
            matched = bool(val_str)
        elif rule.operator == "equals":
            matched = val_str == expected
        elif rule.operator == "contains":
            matched = bool(expected and expected in val_str)

        if matched:
            score += rule.points

    return max(0, min(100, score))
