# Backend Test Report — Bizentrix AI SalesOS

- **Test Runner**: `pytest 8.3.4` (`pytest-django 4.9.0`, `pytest-cov 6.0.0`, `Faker 33.1.0`)
- **Framework**: Django 5.2.17 / Django REST Framework 3.18.2
- **Database Engine (Test)**: SQLite in-memory (`config.settings.test`)
- **Latest Run**: **26 Executed | 26 Passed | 0 Failed** (Execution time: `29.84s`)
- **Static Checks**: `ruff check apps tests` (`All checks passed!`) | `bandit -r apps -ll -q` (`0` medium/high findings)

## Test Results Summary

| Suite / Test Case | Scope Verified | Result |
|---|---|---|
| `test_whatsapp_account_webhook_handshake_signature_and_opt_out` | Meta Cloud API `hub.verify_token`, `X-Hub-Signature-256` HMAC check, inbound/outbound messages, 24h window, `STOP` opt-out suppression | PASS |
| `test_knowledge_base_isolation_and_grounded_ai_and_budget_pause` | Cross-org/project RAG isolation, grounded OpenAI adapter completion (mocked HTTP), daily USD budget auto-pause, explainable scoring | PASS |
| `test_voice_calling_compliance_trai_hours_handover_and_automation_idempotency` | Voice AI disclosure, TRAI 09:00–21:00 compliance, consent/DND enforcement, human handover callback, automation idempotency | PASS |
| `test_mfa_totp_setup_two_step_login_backup_code_and_disable` | RFC 6238 TOTP `setup`, `confirm`, 8 hashed backup codes, two-step `/auth/login/` -> `/auth/mfa/verify/`, single-use backup code invalidation, `disable` | PASS |
| `test_ai_prompt_injection_guardrails_and_tool_field_boundaries` | Prompt injection detector (`ignore previous instructions`, `reveal system prompt`, `execute tool`), auto-escalation, AI field boundary enforcement | PASS |
| `test_billing_credits_white_label_payment_adapters_and_playbooks` | Trial/Plan lifecycle, AI credit pool, unconfigured Stripe/Razorpay `awaiting_credentials`, white-label branding, admin diagnostics RBAC, industry playbooks | PASS |
| `test_intelligence_sla_leakage_forecast_assumptions_and_recovery` | First-response SLA breach queue, pipeline leakage detection, lost-lead recovery eligibility, weighted revenue forecast with explicit assumptions/limitations, campaign ROI | PASS |
| `test_visual_workflow_condition_ssrf_approval_and_data_retention` | Conditional branch evaluation, SSRF IP/localhost blocking on HTTP webhooks, `awaiting_approval` pause & manager `/approve/`, Ctrl+K search, Saved Views, `/health/deep/`, dry-run + live PII anonymization | PASS |
| `test_jwt_login_refresh_and_logout_revocation` | JWT login, profile loading, refresh rotation, logout token blacklisting | PASS |
| `test_cross_organization_isolation_rejected` | Org B rejected (`403`/`404`) across Org A leads, CSV export, reports | PASS |
| `test_cross_project_isolation_for_executive` | Sales Executive strictly restricted to assigned leads within permitted project | PASS |
| `test_client_viewer_cannot_mutate_leads` | Client Viewer blocked (`403`) from mutating leads | PASS |
| `test_custom_field_versioning_and_validation` | Dynamic custom field schema validation & historical version snapshots (`v1`/`v2`) | PASS |
| `test_duplicate_detection_and_csv_import_export` | Phone/email duplicate flagging, formula-escaped CSV export, CSV import & failed-row export | PASS |
| `test_public_lead_capture_with_utm_honeypot_and_consent` | Honeypot spam trap (`400`), consent enforcement, UTM attribution, auto-assign, follow-up | PASS |
| `test_webhook_signature_and_idempotency` | Generic integration HMAC verification (`401`) and idempotency deduplication | PASS |
| `test_reports_dashboard_and_tenant_isolation` | Dashboard KPIs & cross-org denial (`403`) | PASS |
| `test_organization_and_project_crud_and_settings` | Org/Project creation, stage seeding, settings patch | PASS |
| `test_all_analytical_report_endpoints_and_notifications` | Analytical report endpoints & notification unread/read-all | PASS |
| `test_sql_injection_in_search_is_safely_parameterized` | Parameterized SQLi resilience (`200`, `count=0`) | PASS |
| `test_bulk_assign_rejects_cross_org_lead_ids` | Cross-org bulk assignment blocked (`403`) | PASS |
| `test_document_upload_extension_check_and_cross_org_download_blocked` | Dangerous file extension rejection (`400`) & cross-org download block (`404`) | PASS |
| `test_openapi_schema_endpoint_generates_valid_spec` | OpenAPI schema generation (`200`) | PASS |
| `test_seed_demo_data_command_runs_cleanly` | `manage.py seed_demo_data` clean execution | PASS |
| `test_round_robin_skips_inactive_and_unavailable_users` | Active/available user rotation in round-robin assignment | PASS |
| `test_pipeline_stage_transitions_and_activities_and_followups` | Stage transition rules, activity logging, overdue/reminder checks | PASS |

## Note on Mocked vs Live External Providers
All external HTTP integrations (OpenAI API, Meta WhatsApp Cloud Graph API, Telephony providers, Stripe/Razorpay gateways) run in **mocked / `awaiting_credentials` mode** in automated tests; live production API keys are required to execute live external calls.
