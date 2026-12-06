# Bizentrix AI SalesOS — Complete Team Product & Engineering Onboarding Guide

<div align="center">
  <img src="assets/bizentrix-logo.jpg" alt="Bizentrix Technologies Logo" width="280" />
</div>

**Product**: Bizentrix AI SalesOS (Multi-Organization, Multi-Project Lead Management & Revenue Automation Platform)  
**Vendor**: Bizentrix Technologies Private Limited (`Bizentrix.com`)  
**Stack**: React 18 + TypeScript + Ant Design + Tailwind CSS | Django 5.2 + DRF | PostgreSQL + Redis + Celery | Docker + Nginx

---

## 1. Executive Summary: What This Product Is

Bizentrix AI SalesOS is a modular monolithic, multi-tenant **B2B CRM + AI Sales Automation Platform** built for businesses operating multiple brands, subsidiaries, client engagements, or product lines under a single control plane with **strict tenant & project isolation**.

Instead of deploying separate CRM instances per product or client:
- **Organizations** (e.g., *Bizentrix Technologies*, *Cafe Power Point*, *Apex MedTech*) hold completely isolated users, billing subscriptions, white-label branding, data retention policies, suppression registries, and credentials.
- **Projects** (e.g., *Hospital Management System*, *EV Charging Solutions*, *Franchise Enquiries*) isolate pipeline stages, custom fields, AI agents, RAG knowledge documents, WhatsApp numbers, voice campaigns, and visual automation workflows — without touching source code.

---

## 2. Core Platform Modules

### A. Multi-Tenant Core CRM & Lead Lifecycle
- **Workspaces & RBAC (`apps.organizations`, `apps.projects`, `apps.memberships`, `apps.roles_permissions`)**:
  - 7 pre-configured system roles (`platform_super_admin`, `organization_admin`, `project_admin`, `sales_manager`, `sales_executive`, `marketing_manager`, `client_viewer`) with granular permission checks enforced server-side.
  - **One-Click Industry Playbooks (`apps/projects/playbooks.py`)**: Install ready-to-use sales processes for **B2B SaaS**, **Healthcare / Hospital Systems**, **Franchise & Retail**, or **EV Charging & CleanTech** — automatically provisioning pipeline stages with win probabilities, SLA targets, AI scoring rules, AI qualification personas, and starter workflows.
- **Lead Intake, Deduplication & Pipeline (`apps.leads`, `apps.pipeline`, `apps.custom_fields`, `apps.lead_sources`, `apps.campaigns`)**:
  - Phone (`E.164` / `phonenumbers`) + email normalization and duplicate detection (flags duplicates cleanly without silently merging data).
  - Versioned dynamic custom fields (`v1`, `v2`, ...) preserving historical lead field snapshots.
  - CSV Import Wizard (column mapping + failed-row CSV export) & Formula-Injection-Safe CSV Export.
  - Public Lead Capture forms (`/forms/:publicKey`) with honeypot spam defense, UTM attribution, explicit consent timestamps, round-robin assignment, and auto-follow-up creation.
- **Enterprise Productivity UX**:
  - **Global Command Search (`Ctrl+K` / `Cmd+K`)** across Leads, Projects, Campaigns, and WhatsApp chats.
  - **Saved Views** per user and project (`High Priority & Qualified`, `Unassigned Queue`, custom presets).
  - **Interactive Kanban Board**, Follow-up Task calendar/reminders, Activity Timeline, Document Vault, and In-App Notification bell.

### B. Official Meta WhatsApp Business Cloud API (`apps.whatsapp`)
- Supports multiple WhatsApp Business Accounts (WABAs) and phone numbers mapped per organization and project using Graph API `v22.0`.
- **Encrypted Credentials**: Access tokens & App Secrets are Fernet-encrypted at rest (`apps.common.encryption`) and never exposed to frontend responses.
- **Webhook Verification**: Supports Meta GET `hub.verify_token` challenge and POST `X-Hub-Signature-256` HMAC validation.
- **3-Panel Centralized Inbox (`/whatsapp`)**: Conversation thread list, chat window (text, templates, media), and CRM Lead Context panel with 3 AI modes:
  - `AI OFF` — Human agents only.
  - `AI ASSIST` — Grounded AI suggests replies for human review.
  - `AI AUTO` — Automatic policy-compliant responses with instant **Human Takeover** kill switch.
- **Policy Enforcement**: 24-hour customer service window tracking, approved template enforcement outside window, automatic `STOP` opt-out detection & suppression list synchronization.

### C. Centralized AI Engine, RAG Knowledge Base & Guardrails (`apps.ai_engine`)
- **Provider Architecture**: OpenAI Chat Completions REST adapter (`apps/ai_engine/providers.py`) with timeouts, retries, RPM rate limits, daily/monthly USD spend caps, auto-pause (`budget_paused`), token/cost ledger, and provider abstraction for future Anthropic/Azure adapters.
- **Project-Isolated RAG (`apps/ai_engine/knowledge.py`)**: Upload PDF (`pypdf`), DOCX (`defusedxml`), or TXT/Markdown documents; chunk & version per project/agent so Knowledge Base data never leaks across tenants.
- **Explainable Lead Scoring & AI Analysis (`/ai` & Lead Detail `AI Analysis` tab)**: Generates Customer Requirement, Product Interest, Budget, Timeline, Location, Intent, Next Best Action, and 0–100 Hot/Warm/Cold score alongside explicit **Confidence, Assumptions & Limitations**.
- **AI Security Guardrails (`apps/ai_engine/guardrails.py`)**: Prompt-injection detection (`ignore previous instructions`, `reveal system prompt`, tool hijacks, delimiter spoofing) with automatic escalation to human review, plus explicit **Tool & Field Permission Boundaries** blocking AI from overwriting protected contact/ownership fields (`email`, `phone`, `owner`, `organization`).

### D. AI Voice Calling & Call Campaign Manager (`apps.voice_calling`, `apps.compliance`)
- **Provider-Independent Telephony Adapters (`apps/voice_calling/adapters.py`)**: Interfaces for **Exotel** (recommended for India UL-VNO), **Twilio**, **Knowlarity**, and **Generic SIP** (all marked `awaiting_credentials` until live trunk secrets are added).
- **Mandatory Honest AI Disclosure**: Multi-language greeting disclosures (English, Hindi, Kannada) identifying the caller as an AI assistant.
- **TRAI & Consent Compliance**: Enforces opt-in consent, Suppression/DND checks, and 09:00–21:00 calling hours; automatic human handover & callback follow-up creation when requested.
- **Campaign Controls**: Draft, Start, Pause, and emergency Kill Switch (`Stop`).

### E. Advanced Sales Intelligence & Forecasting (`/intelligence`, `apps.intelligence`)
- **First-Response SLA Monitoring & Lead Leakage**: Flags unresponded leads exceeding project SLA (`first_response_sla_minutes`), unassigned leads, stale deals (`stale_lead_days`), and high-score leads missing next follow-ups.
- **Lost-Lead Recovery Engine**: Identifies recoverable lost deals (last 90 days) verified against WhatsApp suppression/opt-in rules.
- **Weighted Revenue Forecast**: Computes `Commit`, `Best Case`, and `Early Pipeline` using configurable `PipelineStage.win_probability` and `deal_value` — **always displaying underlying assumptions and statistical limitations**.
- **Campaign ROI, Objections, Sentiment & AI Call Quality Audit**: Cost-per-lead, Cost-per-won, recurring sales objections, sentiment mix, and 4-criteria Call QA audit.

### F. Visual Workflow Automation Engine (`/automation`, `apps.automation`)
- Interactive **Visual Flow Canvas Builder** + **Reusable Workflow Templates**.
- Supports **Conditional Branches (`if/else`)**, **Time Delays (`delay_minutes`)**, **Human Approval Gates (`awaiting_approval` queue)**, **SSRF-Safe HTTP Webhooks** (blocks localhost/private/link-local/metadata IPs), AI Scoring, WhatsApp Templates, Round-Robin Assignment, and Follow-up Creation.
- Database unique `(rule, idempotency_key)` prevents duplicate execution; per-project monthly quota enforced.

### G. Commercial SaaS Platform, MFA & Data Governance (`apps.billing`, `apps.accounts`, `apps.compliance`)
- **Commercial Plans (`/billing`)**: *Starter* (\$49/mo), *Growth SalesOS* (\$149/mo), *Enterprise AI SalesOS* (\$499/mo), 14-day trials, atomic AI Credit Wallet & Ledger, per-project monthly caps, **Stripe / Razorpay adapters** (`awaiting_credentials` until configured — zero fake live charges), dynamic **White-Label Branding** (custom logo, name, primary color), and **Platform Admin Tenant Diagnostics**.
- **TOTP MFA (`/profile`)**: RFC 6238 6-digit authenticator verification + 8 one-time hashed backup codes enforced during login.
- **Data Retention & Erasure (`/settings`)**: Configurable lost-lead PII anonymization and call transcript purge with Dry-Run Preview & AuditLog trace.
- **Observability**: Correlation `X-Request-ID`, `X-Response-Time-Ms` header, `/api/v1/health/`, `/api/v1/health/deep/`, and admin `/api/v1/metrics/`.

---

## 3. Team Quick-Start: Running & Accessing Locally

### Prerequisites
- Python `3.12+` (`/tmp/bizentrix-venv` pre-provisioned in this environment)
- Node.js `v20+` (`/tmp/nodejs/bin` pre-provisioned in this environment)
- Optional for Production: PostgreSQL `16`, Redis `7`, Docker Compose (`docker-compose.yml` / `docker-compose.prod.yml`)

### Local Development Startup (SQLite Dev Mode)
```bash
# 1. Start Django Backend API (port 8000)
cd /mnt/c/Users/Harsha/Desktop/LMS-Leads/backend
USE_SQLITE_DEV=true DJANGO_SETTINGS_MODULE=config.settings.dev \
  /tmp/bizentrix-venv/bin/python manage.py runserver 0.0.0.0:8000

# 2. Start Vite React Frontend (port 5173)
cd /mnt/c/Users/Harsha/Desktop/LMS-Leads/frontend
PATH=/tmp/nodejs/bin:$PATH /tmp/nodejs/bin/npm run dev -- --host 0.0.0.0 --port 5173
```

### Demo Accounts (Seeded by `manage.py seed_demo_data`)

| Role | Email | Password | Scope |
|---|---|---|---|
| Platform Super Admin | `admin@bizentrix.com` | `Bizentrix@2026!` | All Orgs (`BIZ`, `CPP`, `APEX`) & Platform Diagnostics |
| Bizentrix Sales Manager | `manager@bizentrix.com` | `DemoUser@2026!` | Bizentrix Technologies (`HMS`, `SWD`, `EVC`, `ITI`, `ERP`) |
| Bizentrix Senior Sales Exec | `sales1@bizentrix.com` | `DemoUser@2026!` | Bizentrix Technologies (Assigned Leads) |
| Bizentrix Sales Exec | `sales2@bizentrix.com` | `DemoUser@2026!` | Bizentrix Technologies (Assigned Leads) |
| Bizentrix Marketing Manager | `marketing@bizentrix.com` | `DemoUser@2026!` | Bizentrix Technologies Campaigns & Attribution |
| Cafe Power Point Org Admin | `admin@cafepowerpoint.com` | `DemoUser@2026!` | Cafe Power Point (`FRENQ`, `FRMK`, `FRSLS`) |
| Cafe Power Point Viewer | `viewer@cafepowerpoint.com` | `DemoUser@2026!` | Cafe Power Point (Read-Only) |

---

## 4. Production Credential Activation Checklist

All third-party integrations ship safely in **`awaiting_credentials`** state without fabricated traffic:
1. **OpenAI API**: Configure org/project API Key in **AI Sales Engine (`/ai`) -> Provider Configurations**. Set daily & monthly USD caps (`daily_budget_usd`, `monthly_budget_usd`).
2. **Meta WhatsApp Business Cloud API**: Add WABA ID, Phone Number ID, Permanent System User Access Token, App Secret, and webhook callback (`/api/v1/whatsapp/webhook/`) in **WhatsApp Settings (`/whatsapp/settings`)**.
3. **Telephony (Exotel / Twilio / Knowlarity)**: Enter trunk credentials & caller ID in **AI Voice Calling (`/voice`) -> Telephony Providers**. Configure TRAI DND scrubbing & 09:00–21:00 IST rules.
4. **Payment Gateways (Stripe / Razorpay)**: Set `STRIPE_SECRET_KEY` or `RAZORPAY_KEY_ID` + `RAZORPAY_KEY_SECRET` in backend `.env`.
5. **Security Keys**: Set non-default `SECRET_KEY` and `FIELD_ENCRYPTION_KEY` (32-byte Fernet key) in `.env` before deploying PostgreSQL/Docker production containers.
