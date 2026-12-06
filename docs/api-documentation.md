# API Documentation

Interactive OpenAPI / Swagger UI is served at:
- **Swagger UI**: `/api/docs/`
- **ReDoc**: `/api/redoc/`
- **OpenAPI JSON Schema**: `/api/schema/`

## Versioned Base Path: `/api/v1/`

### Authentication
- `POST /api/v1/auth/login/` — Obtain JWT `access` and `refresh` tokens
- `POST /api/v1/auth/refresh/` — Rotate refresh token and issue new access token
- `POST /api/v1/auth/logout/` — Blacklist refresh token and log audit event
- `GET/PATCH /api/v1/auth/profile/` — User profile, permitted organizations, permitted projects, and effective permissions
- `POST /api/v1/auth/change-password/` — Update authenticated user password
- `POST /api/v1/auth/password-reset/` & `POST /api/v1/auth/password-reset/confirm/` — Password reset flow
- `GET/POST/PATCH /api/v1/auth/users/` — Tenant-scoped user management
- `POST /api/v1/auth/users/{id}/reset-password/` — Admin password reset

### Organizations, Projects & Memberships
- `GET/POST/PATCH /api/v1/organizations/`
- `GET/POST/PATCH /api/v1/projects/`
- `PATCH /api/v1/projects/{id}/settings/`
- `POST /api/v1/projects/{id}/access/`
- `GET/POST/PATCH /api/v1/memberships/organization/`
- `GET/POST/PATCH /api/v1/memberships/project/`
- `GET /api/v1/roles/`

### Leads, Custom Fields, Pipeline & Workflows
- `GET/POST /api/v1/leads/` & `GET/PATCH/DELETE /api/v1/leads/{id}/`
- `POST /api/v1/leads/{id}/assign/`
- `POST /api/v1/leads/{id}/move-stage/`
- `POST /api/v1/leads/{id}/archive/`
- `POST /api/v1/leads/bulk-assign/` & `POST /api/v1/leads/bulk-status/`
- `GET /api/v1/leads/check-duplicate/?project_id=...&email=...&phone=...`
- `GET /api/v1/leads/export-csv/`
- `POST /api/v1/leads/import-preview/`, `POST /api/v1/leads/import-confirm/`, `GET /api/v1/leads/import-failed-csv/`
- `GET/POST/PATCH /api/v1/custom-fields/`
- `GET/POST/PATCH /api/v1/pipeline/stages/` & `GET /api/v1/pipeline/history/`
- `GET/POST /api/v1/activities/`
- `GET/POST/PATCH /api/v1/followups/` & `POST /api/v1/followups/{id}/complete|reschedule|cancel/`
- `GET/POST /api/v1/documents/` & `GET /api/v1/documents/{id}/download/`

### Marketing, Integrations & Public Intake
- `GET /api/v1/public/forms/{public_key}/`
- `POST /api/v1/public/forms/{public_key}/submit/`
- `GET/POST/PATCH /api/v1/campaigns/` & `/api/v1/campaigns/metrics/`
- `GET/POST/PATCH /api/v1/integrations/connections/`
- `GET /api/v1/integrations/events/` & `POST /api/v1/integrations/events/{id}/replay/`
- `POST /api/v1/integrations/webhooks/{connection_id}/`

### Analytics, Notifications & Audit
- `GET /api/v1/reports/dashboard|funnel|sources|campaigns|executives|ageing|followups|export/`
- `GET /api/v1/notifications/`, `POST /api/v1/notifications/{id}/read/`, `POST /api/v1/notifications/read-all/`
- `GET /api/v1/audit-logs/`
