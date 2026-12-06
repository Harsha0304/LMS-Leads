from datetime import timedelta
from django.core.cache import cache
from django.db.models import Count, Q
from django.utils import timezone

from apps.activities.models import Activity
from apps.ai_engine.models import AILeadAnalysis
from apps.campaigns.models import Campaign
from apps.compliance.services import can_send_whatsapp
from apps.followups.models import FollowUpTask
from apps.leads.models import Lead
from apps.pipeline.models import PipelineStage
from apps.voice_calling.models import CallSummary


def _get_sla_config(projects) -> tuple[int, int, float]:
    """Read SLA minutes, stale days, and fallback deal value from first scoped project settings."""
    if not projects:
        return 60, 7, 2500.0
    p = projects[0]
    cfg = p.settings or {}
    return (
        int(cfg.get("first_response_sla_minutes") or 60),
        int(cfg.get("stale_lead_days") or 7),
        float(cfg.get("default_deal_value_usd") or 2500.0),
    )


def build_sales_intelligence(*, user, projects, organization_id=None, project_id=None, bypass_cache: bool = False) -> dict:
    """Compute explainable SalesOS intelligence (SLA, leakage, forecast, ROI, objections, call quality)."""
    project_ids = [str(p.id) for p in projects]
    cache_key = f"salesos:intel:{user.id}:{organization_id or 'all'}:{project_id or 'all'}:{len(project_ids)}"
    if not bypass_cache:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    now = timezone.now()
    sla_minutes, stale_days, default_deal_value = _get_sla_config(projects)

    active_leads = list(
        Lead.objects.select_related("stage", "owner", "project", "campaign", "ai_analysis")
        .filter(project__in=projects, is_archived=False)
        .exclude(status__in=["won", "lost"])[:400]
    )
    all_leads_qs = Lead.objects.filter(project__in=projects, is_archived=False)

    # Preload first outbound activity & message timestamps in bulk to avoid N+1 queries
    lead_ids = [lead_item.id for lead_item in active_leads]
    act_first = {}
    for row in (
        Activity.objects.filter(lead_id__in=lead_ids, activity_type__in=["call", "email", "meeting", "whatsapp"])
        .values("lead_id")
        .annotate(cnt=Count("id"))
    ):
        act_first[row["lead_id"]] = row["cnt"]

    overdue_fu_leads = set(
        FollowUpTask.objects.filter(
            lead_id__in=lead_ids,
            status__in=["pending", "overdue"],
            due_at__lt=now,
        ).values_list("lead_id", flat=True)
    )
    pending_fu_leads = set(
        FollowUpTask.objects.filter(
            lead_id__in=lead_ids,
            status="pending",
        ).values_list("lead_id", flat=True)
    )

    # 1. SLA & Lead Leakage Detection
    sla_on_track = 0
    sla_at_risk = 0
    sla_breached = 0
    sla_breach_items = []
    leaked_items = []

    stale_cutoff = now - timedelta(days=stale_days)
    for lead in active_leads:
        has_response = bool(lead.first_response_at or act_first.get(lead.id, 0) > 0)
        elapsed_min = max(0, int((now - lead.created_at).total_seconds() // 60))
        if not has_response:
            if elapsed_min > sla_minutes:
                sla_breached += 1
                sla_breach_items.append(
                    {
                        "lead_id": str(lead.id),
                        "full_name": lead.full_name,
                        "company": lead.company,
                        "project_name": lead.project.name,
                        "elapsed_minutes": elapsed_min,
                        "sla_target_minutes": sla_minutes,
                        "owner_name": lead.owner.full_name if lead.owner else "Unassigned",
                    }
                )
            elif elapsed_min >= int(sla_minutes * 0.75):
                sla_at_risk += 1
            else:
                sla_on_track += 1
        else:
            sla_on_track += 1

        leak_reasons = []
        if lead.owner_id is None and elapsed_min > sla_minutes:
            leak_reasons.append(f"Unassigned beyond {sla_minutes}m SLA")
        last_touch = lead.last_activity_at or lead.updated_at or lead.created_at
        if last_touch < stale_cutoff:
            leak_reasons.append(f"No engagement for > {stale_days} days")
        if lead.qualification_score >= 60 and lead.id in overdue_fu_leads:
            leak_reasons.append("Hot/Warm lead has overdue follow-up")
        elif lead.qualification_score >= 60 and lead.id not in pending_fu_leads:
            leak_reasons.append("High-score lead missing next follow-up")

        if leak_reasons:
            leaked_items.append(
                {
                    "lead_id": str(lead.id),
                    "full_name": lead.full_name,
                    "company": lead.company,
                    "qualification_score": lead.qualification_score,
                    "owner_name": lead.owner.full_name if lead.owner else "Unassigned",
                    "leak_reasons": leak_reasons,
                }
            )

    # 2. Lost-Lead Recovery Candidates
    lost_cutoff = now - timedelta(days=90)
    lost_qs = (
        Lead.objects.select_related("project", "owner")
        .filter(project__in=projects, is_archived=False, status="lost", updated_at__gte=lost_cutoff)
        .order_by("-qualification_score", "-updated_at")[:20]
    )
    recovery_candidates = []
    for lead in lost_qs:
        if lead.qualification_score >= 25 or "budget" in (lead.lost_reason or "").lower() or "later" in (lead.lost_reason or "").lower():
            wa_ok, wa_reason = can_send_whatsapp(project=lead.project, lead=lead)
            recovery_candidates.append(
                {
                    "lead_id": str(lead.id),
                    "full_name": lead.full_name,
                    "company": lead.company,
                    "project_name": lead.project.name,
                    "qualification_score": lead.qualification_score,
                    "lost_reason": lead.lost_reason or "No reason captured",
                    "whatsapp_eligible": wa_ok,
                    "compliance_note": wa_reason,
                    "suggested_angle": (
                        "Check in with updated ROI / phased onboarding offer"
                        if "budget" in (lead.lost_reason or "").lower()
                        else "Send value recap & schedule 15-minute reassessment"
                    ),
                }
            )

    # 3. Revenue Forecast with explicit assumptions & limitations
    stages = {
        s.id: s
        for s in PipelineStage.objects.filter(project__in=projects, is_active=True)
    }
    commit_usd = 0.0
    best_case_usd = 0.0
    pipeline_usd = 0.0
    weighted_usd = 0.0
    stage_breakdown = {}
    fallback_count = 0

    for lead in active_leads:
        val = float(lead.deal_value) if lead.deal_value is not None else default_deal_value
        if lead.deal_value is None:
            fallback_count += 1
        stage = stages.get(lead.stage_id)
        prob = (stage.win_probability if stage else 20) / 100.0
        score_mult = 1.1 if lead.qualification_score >= 75 else (0.95 if lead.qualification_score >= 40 else 0.75)
        expected = round(val * min(1.0, prob * score_mult), 2)
        weighted_usd += expected

        if prob >= 0.70 or lead.qualification_score >= 75:
            commit_usd += expected
        elif prob >= 0.40:
            best_case_usd += expected
        else:
            pipeline_usd += expected

        sname = stage.name if stage else "Unstaged"
        bucket = stage_breakdown.setdefault(sname, {"stage": sname, "lead_count": 0, "weighted_usd": 0.0, "win_probability_pct": int(prob * 100)})
        bucket["lead_count"] += 1
        bucket["weighted_usd"] = round(bucket["weighted_usd"] + expected, 2)

    won_deals_revenue = 0.0
    for won_lead in all_leads_qs.filter(status="won"):
        won_deals_revenue += float(won_lead.deal_value) if won_lead.deal_value is not None else default_deal_value

    forecast_block = {
        "weighted_forecast_usd": round(weighted_usd, 2),
        "commit_usd": round(commit_usd, 2),
        "best_case_usd": round(best_case_usd, 2),
        "early_pipeline_usd": round(pipeline_usd, 2),
        "closed_won_usd": round(won_deals_revenue, 2),
        "open_deal_count": len(active_leads),
        "stage_breakdown": list(stage_breakdown.values()),
        "assumptions": [
            "Uses configured PipelineStage.win_probability (with 20% default if unstaged) multiplied by lead score tier (0.75x / 0.95x / 1.10x).",
            f"{fallback_count} of {len(active_leads)} open leads lack explicit deal_value and use project default (${default_deal_value:,.0f}).",
        ],
        "limitations": [
            "Statistical forecast accuracy drops when open pipeline sample size is below 30 deals.",
            "Does not account for seasonal procurement freezes or multi-currency FX swings.",
        ],
    }

    # 4. Campaign ROI Analysis
    campaigns = list(
        Campaign.objects.filter(project__in=projects)
        .annotate(
            total_leads=Count("leads", filter=Q(leads__is_archived=False), distinct=True),
            won_leads=Count("leads", filter=Q(leads__is_archived=False, leads__status="won"), distinct=True),
        )
        .order_by("-total_leads")[:20]
    )
    campaign_rows = []
    for c in campaigns:
        spend = float(getattr(c, "budget", None) or 0)
        est_rev = c.won_leads * default_deal_value
        cpl = round(spend / c.total_leads, 2) if (spend and c.total_leads) else None
        cpw = round(spend / c.won_leads, 2) if (spend and c.won_leads) else None
        roi_pct = round(((est_rev - spend) / spend) * 100, 1) if spend > 0 else None
        campaign_rows.append(
            {
                "campaign_id": str(c.id),
                "name": c.name,
                "channel": getattr(c, "channel", ""),
                "budget_usd": spend,
                "total_leads": c.total_leads,
                "won_leads": c.won_leads,
                "cpl_usd": cpl,
                "cost_per_won_usd": cpw,
                "estimated_revenue_usd": round(est_rev, 2),
                "roi_pct": roi_pct,
            }
        )

    # 5. AI Next-Best-Actions, Objection Analysis, Sentiment & Call Quality
    analyses = list(AILeadAnalysis.objects.select_related("lead").filter(project__in=projects).order_by("-analyzed_at")[:50])
    next_best_actions = [
        {
            "lead_id": str(a.lead_id),
            "lead_name": a.lead.full_name,
            "intent": a.intent,
            "next_best_action": a.next_best_action,
            "confidence": a.confidence,
            "recommended_reply": a.recommended_reply,
        }
        for a in analyses[:12]
    ]

    objection_counts: dict[str, int] = {}
    for a in analyses:
        if a.concerns:
            key = a.concerns.strip()[:80]
            objection_counts[key] = objection_counts.get(key, 0) + 1

    summaries = list(CallSummary.objects.select_related("call_record", "call_record__lead").filter(call_record__project__in=projects).order_by("-created_at")[:50])
    sentiment_counts = {"positive": 0, "neutral": 0, "negative": 0, "frustrated": 0}
    call_quality_rows = []

    for s in summaries:
        sent = s.sentiment if s.sentiment in sentiment_counts else "neutral"
        sentiment_counts[sent] += 1
        for obj in (s.objections or []):
            label = str(obj).strip()[:80]
            if label:
                objection_counts[label] = objection_counts.get(label, 0) + 1

        cr = s.call_record
        disclosure_ok = bool(cr.disclosure_delivered)
        duration_ok = cr.duration_seconds >= 30
        summary_ok = bool(s.summary_text and len(s.summary_text) >= 20)
        next_step_ok = bool(s.next_action or cr.handover_triggered)
        q_score = (35 if disclosure_ok else 0) + (25 if summary_ok else 10) + (20 if next_step_ok else 0) + (20 if duration_ok else 5)
        call_quality_rows.append(
            {
                "call_id": str(cr.id),
                "lead_name": cr.lead.full_name if cr.lead else cr.phone_number,
                "outcome": cr.outcome,
                "sentiment": sent,
                "call_quality_score": min(100, q_score),
                "criteria": {
                    "ai_disclosure_delivered": disclosure_ok,
                    "discovery_captured": summary_ok,
                    "next_action_defined": next_step_ok,
                    "sufficient_duration": duration_ok,
                },
            }
        )

    avg_call_quality = (
        round(sum(r["call_quality_score"] for r in call_quality_rows) / len(call_quality_rows), 1)
        if call_quality_rows
        else None
    )

    sorted_objections = [
        {"objection": k, "occurrences": v}
        for k, v in sorted(objection_counts.items(), key=lambda x: -x[1])[:8]
    ]

    result = {
        "generated_at": now.isoformat(),
        "sla_config": {
            "first_response_sla_minutes": sla_minutes,
            "stale_lead_days": stale_days,
            "default_deal_value_usd": default_deal_value,
        },
        "sla_monitoring": {
            "on_track": sla_on_track,
            "at_risk": sla_at_risk,
            "breached": sla_breached,
            "compliance_pct": round((sla_on_track / len(active_leads)) * 100, 1) if active_leads else 100.0,
            "breach_queue": sla_breach_items[:20],
        },
        "lead_leakage": {
            "total_leaking": len(leaked_items),
            "items": leaked_items[:25],
        },
        "lost_lead_recovery": recovery_candidates,
        "revenue_forecast": forecast_block,
        "campaign_roi": {
            "campaigns": campaign_rows,
            "assumptions": [
                f"Uses Campaign.budget as spend proxy and ${default_deal_value:,.0f} fallback when closed deal_value is empty.",
                "Last-touch / direct Campaign FK attribution only.",
            ],
            "limitations": [
                "Multi-touch assisted conversions and offline ad-spend adjustments are not yet modeled.",
            ],
        },
        "objections": sorted_objections,
        "sentiment_distribution": sentiment_counts,
        "next_best_actions": next_best_actions,
        "call_quality": {
            "average_score": avg_call_quality,
            "evaluated_calls": len(call_quality_rows),
            "recent_calls": call_quality_rows[:15],
            "limitations": [
                "Automated QA scores structural compliance (AI disclosure, summary depth, next action); human QA is recommended for nuance/tone.",
            ],
        },
    }
    cache.set(cache_key, result, timeout=60)
    return result
