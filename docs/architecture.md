# System Architecture

## 1. Modular Monolithic Design

Bizentrix LMS follows a **modular monolithic architecture** separating presentation, API gateway, domain services, asynchronous workers, and persistent storage:

```mermaid
flowchart LR
  User["Browser / Embedded Public Form"] --> Nginx["Nginx Reverse Proxy"]
  Nginx --> Frontend["React + TypeScript SPA"]
  Nginx --> Backend["Django + DRF API (Gunicorn)"]
  Backend --> Postgres["PostgreSQL 16"]
  Backend --> Redis["Redis 7"]
  Redis --> Worker["Celery Worker"]
  Redis --> Beat["Celery Beat Scheduler"]
  Worker --> Postgres
  Beat --> Redis
```

## 2. Backend Domain Separation (`backend/apps/`)

| App | Responsibility |
|---|---|
| `common` | UUID & timestamped base models, archivable mixin, Fernet secret encryption, CSV injection sanitizer, uniform exception handler, health check |
| `accounts` | Custom email-based `User` model, JWT login/refresh/logout blacklist, password reset tokens, profile & org-scoped user management |
| `organizations` | Multi-tenant `Organization` entity and org-level settings |
| `roles_permissions` | 7 RBAC `Role` definitions, granular `Permission` codes, and centralized tenant isolation permission helpers |
| `memberships` | `OrganizationMembership` and `ProjectMembership` with assignment availability & recent access timestamps |
| `projects` | Configurable `Project` workspaces, public form keys, assignment mode, auto-seeding of pipeline stages & lead sources |
| `custom_fields` | `CustomFieldDefinition`, `CustomFieldDefinitionVersion`, and `LeadFieldValue` with strict type validation |
| `lead_sources` | Configurable per-project acquisition channels |
| `pipeline` | `PipelineStage`, transition rules, `LeadStageHistory`, and atomic stage move service |
| `campaigns` | `Campaign`, `CampaignMetric`, budget/spend tracking, UTM mapping |
| `leads` | `Lead`, duplicate detection, search/filter/sort, CSV import/export, and public intake endpoint |
| `assignment` | `AssignmentHistory` and concurrency-safe round-robin (`select_for_update`) assignment engine |
| `scoring` | `LeadScoringRule` and deterministic 0–100 qualification scoring engine |
| `activities` | Chronological call, meeting, email, note, and task records |
| `followups` | `FollowUpTask`, view scopes (`my`, `due_today`, `overdue`, `upcoming`, `completed`), and Celery reminder/overdue tasks |
| `documents` | Extension-validated, tenant-isolated file upload & authorized streaming download |
| `integrations` | Provider adapter registry, encrypted credentials, HMAC webhook verification, idempotency, and event replay |
| `notifications` | In-app notifications respecting per-user notification preferences |
| `reports` | Real-time aggregated SQL queries for dashboard, funnel, sources, campaigns, executives, ageing, and CSV export |
| `audit_logs` | Immutable `AuditLog` tracking auth, RBAC, lead mutations, stage changes, exports, and integrations |

## 3. Frontend Architecture (`frontend/src/`)

- **State & Data Fetching**: `AuthContext` manages JWT session lifecycle, active Organization/Project context, theme mode, and RBAC permission helpers (`hasPermission`). `TanStack Query` handles caching, invalidation, and loading/error states across all API endpoints.
- **API Client (`src/api/client.ts`)**: Attaches Bearer access tokens, automatically rotates expired access tokens via `/auth/refresh/`, and emits `auth:session-expired` if refresh fails.
- **UI Layer**: Ant Design 5 components combined with Tailwind CSS utilities and Recharts visualizations.
