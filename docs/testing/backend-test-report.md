# Backend Test Report

- **Test Runner**: `pytest 8.3.4` (`pytest-django 4.9.0`, `pytest-cov 6.0.0`)
- **Framework**: Django 5.2.17 / Django REST Framework 3.18.2
- **Database Engine (Test)**: SQLite in-memory (`config.settings.test`)
- **Total Executed**: 18 | **Passed**: 18 | **Failed**: 0 | **Statement Coverage**: 83% (3488 statements, 590 missed)

| Test Name | Expected Result | Actual Result | Status |
|---|---|---|---|
| `test_jwt_login_refresh_and_logout_revocation` | JWT login returns tokens, profile loads, refresh rotates token, logout blacklists refresh token | All assertions passed (`200`, `200`, `200`, `200`, `401` on reuse) | PASS |
| `test_cross_organization_isolation_rejected` | Org B admin cannot list Org A, read/patch/archive Org A leads, create leads in Org A, or export Org A CSV | All cross-org requests rejected (`404` / `403`) | PASS |
| `test_cross_project_isolation_for_executive` | Sales Executive only sees own leads in permitted project, excluded from peer & unpermitted projects | Only own lead returned (`404` on peer/other project) | PASS |
| `test_client_viewer_cannot_mutate_leads` | Client Viewer blocked from creating leads | Rejected with `403` | PASS |
| `test_custom_field_versioning_and_validation` | Required & single-select options validated; editing field creates v2 while existing lead keeps v1 snapshot | Validation returned `400`; existing lead retained `version_number == 1` | PASS |
| `test_duplicate_detection_and_csv_import_export` | Matching phone/email flags duplicate without merging; CSV export escapes `=`; CSV import creates valid rows & exports failed rows | Duplicate flagged; `'=HYPERLINK` escaped; 1 created, 1 failed exported | PASS |
| `test_public_lead_capture_with_utm_honeypot_and_consent` | Honeypot & missing consent rejected; valid submit creates lead, links campaign, auto-assigns, creates follow-up | Honeypot `400`, no-consent `400`, valid `201` with campaign & follow-up | PASS |
| `test_webhook_signature_and_idempotency` | Invalid HMAC rejected (`401`); valid HMAC processed (`202`); duplicate idempotency key ignored (`200`) | All assertions passed (`401`, `202`, `200`, 1 event persisted) | PASS |
| `test_reports_dashboard_and_tenant_isolation` | Authorized org admin loads dashboard (`200`); Org B admin blocked (`403`) | `200` for Org A, `403` for Org B | PASS |
| `test_organization_and_project_crud_and_settings` | Non-platform admin blocked from org creation (`403`); platform admin creates org & project with 9 auto-seeded stages & updates settings | `403`, `201`, `201`, 9 stages verified, `200` on settings patch | PASS |
| `test_all_analytical_report_endpoints_and_notifications` | Scoring rule, campaign, all 7 report endpoints, and notification unread/read-all work | All endpoints returned `200` / `201`; unread count cleared to `0` | PASS |
| `test_sql_injection_in_search_is_safely_parameterized` | SQLi payload in `search` safely parameterized and returns 0 rows | `200` with `count == 0`, table intact | PASS |
| `test_bulk_assign_rejects_cross_org_lead_ids` | Bulk assign with Org A lead ID by Org B admin rejected | Rejected with `403` | PASS |
| `test_document_upload_extension_check_and_cross_org_download_blocked` | `.sh` rejected (`400`); `.pdf` uploaded (`201`); cross-org download blocked (`404`) | Passed after increasing `Document.file.max_length` to 500 | PASS |
| `test_openapi_schema_endpoint_generates_valid_spec` | `/api/schema/` generates OpenAPI spec | `200` with API title present | PASS |
| `test_seed_demo_data_command_runs_cleanly` | `manage.py seed_demo_data` completes cleanly | Completed without error | PASS |
| `test_round_robin_skips_inactive_and_unavailable_users` | Round-robin rotates among available active users and skips unavailable/inactive users | Rotated strictly between active eligible execs | PASS |
| `test_pipeline_stage_transitions_and_activities_and_followups` | Disallowed transition rejected (`400`); allowed transition logged; activity & Celery overdue/reminder tasks run | Passed all workflow assertions | PASS |
