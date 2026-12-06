# Bizentrix AI SalesOS — Manual Configuration, External Linking & Roles Reference

<div align="center">
  <img src="assets/bizentrix-logo.jpg" alt="Bizentrix Technologies Logo" width="240" />
</div>

---

## 1. Complete Product Details (Brief Overview)

**Bizentrix AI SalesOS** is a multi-tenant, modular monolithic **Lead Management & AI Revenue Automation Platform** built for organizations operating multiple businesses, product lines, or client accounts from one isolated platform.

- **Architecture**: React 18 + TypeScript + Ant Design + Tailwind SPA (`frontend/`) backed by Django 5.2 + Django REST Framework (`backend/` across 22 modular apps), PostgreSQL 16, Redis 7, Celery Worker/Beat, and Nginx.
- **Hierarchy & Isolation**: `Platform -> Organization -> Project -> Lead / Workflow / AI Agent / Knowledge Base / Report`. Every record is isolated on the backend by Organization and Project memberships.
- **Core Capabilities Included**:
  - **Core CRM**: Lead capture, phone/email deduplication, versioned custom fields, CSV import/export (formula-injection protected), Kanban pipeline, round-robin/default assignment, follow-up reminders, documents, audit logs.
  - **WhatsApp Cloud Inbox (`/whatsapp`)**: Official Meta Graph API `v22.0` 3-panel inbox, templates, 24h customer-service window guard, `STOP` opt-out suppression, `AI OFF / AI ASSIST / AI AUTO`, and instant Human Takeover.
  - **AI Sales Engine (`/ai`)**: Server-side OpenAI adapter with daily/monthly USD spend caps, project-isolated RAG Knowledge Base (PDF/DOCX/TXT), explainable 0–100 lead scoring, prompt-injection protection, and field permission boundaries.
  - **AI Voice Calling (`/voice`)**: Exotel/Twilio/Knowlarity/SIP adapters, multi-language AI identity disclosure (En/Hi/Kn), TRAI 09:00–21:00 & DND checks, human handover callbacks, campaign kill switch.
  - **Sales Intelligence (`/intelligence`)**: First-response SLA tracking, pipeline leakage detection, lost-lead recovery, weighted revenue forecasting (with explicit assumptions & limitations), campaign ROI, objections/sentiment, and AI call quality audit.
  - **Visual Workflow Automation (`/automation`)**: Triggered flows with `if/else` conditions, time delays, human approval gates, SSRF-safe HTTP webhooks, and idempotency keys.
  - **Commercial SaaS & Security (`/billing`, `/profile`, `/settings`)**: Starter/Growth/Enterprise tiers, 14-day trials, AI credit pool/quotas, Stripe/Razorpay adapters, live white-label theming, TOTP MFA + backup codes, and GDPR/DPDP PII retention policies.

---

## 2. System Roles, Responsibilities & Action Counts

Bizentrix enforces **48 granular backend permissions** (`apps/roles_permissions/constants.py`) across **7 built-in system roles**:

| # | Role Name (`role_code`) | Scope | Actions Allowed | What This Role Does |
|---:|---|---|---:|---|
| 1 | **Platform Super Admin** (`platform_super_admin`) | Platform | **48 / 48** *(+ Superuser diagnostics & credit grants)* | Manages all Organizations, cross-tenant platform diagnostics (`/billing/diagnostics/`), system metrics (`/api/v1/metrics/`), and complimentary AI credit grants. |
| 2 | **Organization Admin** (`organization_admin`) | Organization | **48 / 48** | Full control within their own Organization(s): creates/configures Projects, Users, Roles, Subscription Plans, White-Label branding, Data Retention Policies, Integrations, AI, WhatsApp, Voice, Workflows, and Reports. |
| 3 | **Project Admin** (`project_admin`) | Project | **43 / 48** | Full control within assigned Project(s): configures Pipeline stages, Custom Fields, Industry Playbooks, Project members, AI Agents/KB, WhatsApp numbers/templates, Voice campaigns, Workflows (including approvals), and Compliance. *(Cannot create Organizations or modify Org billing plans).* |
| 4 | **Sales Manager** (`sales_manager`) | Project | **31 / 48** | Oversees sales execution: views all/team leads, assigns/reassigns leads, imports/exports CSV, moves pipeline stages, approves workflow approval gates (`automation.approve`), sends WhatsApp replies, initiates/manages Voice calls & campaigns, views/exports Reports & Intelligence, manages Compliance. |
| 5 | **Sales Executive** (`sales_executive`) | Project | **19 / 48** | Frontline selling strictly on **assigned leads** (`lead.view_assigned`): creates/updates own leads, moves stages, logs activities, manages own follow-ups, replies in WhatsApp Inbox, uses AI Assist/Analyze, places AI Voice calls, views Intelligence & Campaigns. |
| 6 | **Marketing Manager** (`marketing_manager`) | Project | **19 / 48** | Owns acquisition & attribution: manages Campaigns & Lead Sources, views all leads (`lead.view_all`), imports/exports CSV, monitors Integrations, configures WhatsApp accounts/templates (`whatsapp.manage`), views Reports, Intelligence & Automation rules. |
| 7 | **Client Viewer** (`client_viewer`) | Project | **10 / 48** | Strictly **Read-Only**: views project leads, activities, campaigns, reports, WhatsApp conversations, AI analyses, voice history, and Sales Intelligence (`*.view` only; blocked from all mutations with `403`). |

> **Full Permission Breakdown (`48` total across `14` modules)**:
> `org.*` (2), `project.*` (3), `user.*` (2), `lead.*` (9), `pipeline.*` (2), `custom_field.*` (1), `activity.*` (2), `followup.*` (2), `campaign.*` (2), `integration.*` (2), `report.*` (2), `audit.view` (1), `whatsapp.*` (3), `ai.*` (3), `voice.*` (3), `automation.*` (3), `compliance.*` (2), `intelligence.*` (2), `billing.*` (2).

---

## 3. External Accounts You Need to Create & Link Manually

Everything in the platform works in **mocked / `awaiting_credentials` mode** out of the box. To go live with real customers, create and link these external accounts:

### A. OpenAI API (Required for Live AI Summaries, Chat & Qualification)
1. **Create Account**: Register at [platform.openai.com](https://platform.openai.com), enable billing, and generate a server-side API Key (`sk-...`).
2. **Link in Bizentrix UI**: Go to **AI Sales Engine (`/ai`) -> AI Providers -> Add/Edit Provider**:
   - Enter Provider (`openai`), API Key (`encrypted` at rest on save), Default Model (`gpt-4o-mini` or `gpt-4o`), Daily USD Budget Cap, Monthly USD Budget Cap, and Auto-Pause toggle.
3. **Test**: Open **AI Playground** in `/ai` and send a test enquiry.

### B. Meta WhatsApp Business Platform Cloud API (Required for Live WhatsApp)
1. **Create Meta Assets**:
   - Create a **Meta Business Portfolio** at [business.facebook.com](https://business.facebook.com).
   - Create a **Meta Developer App** (Business type) at [developers.facebook.com](https://developers.facebook.com) and add the **WhatsApp** product.
   - Generate a **Permanent System User Access Token** (`whatsapp_business_messaging`, `whatsapp_business_management`), note your **WABA ID**, **Phone Number ID**, and **App Secret**.
   - Create & submit WhatsApp message templates (e.g., `hms_enquiry_welcome`) for Meta approval (`APPROVED`).
2. **Link in Bizentrix UI (`/whatsapp/settings`)**:
   - **Accounts tab**: Add WABA ID, Access Token, App Secret, Graph API Version (`v22.0`), and a custom Webhook Verify Token.
   - **Phone Numbers tab**: Register your Meta `Phone Number ID` and map it to a Bizentrix **Project**.
   - **Templates tab**: Mirror your Meta-approved template name, language, category, and parameter placeholders (`{{1}}`, etc.).
3. **Link Meta Webhook Callback**:
   - In Meta App Dashboard -> WhatsApp -> Configuration -> Webhook:
     - **Callback URL**: `https://YOUR_DOMAIN/api/v1/whatsapp/webhook/`
     - **Verify Token**: Exact verify token saved in step 2.
     - **Subscribe Fields**: `messages`.

### C. Telephony Trunk Provider (Required for Live AI Voice Calls)
1. **Create Account** *(India recommended: Exotel UL-VNO; Global: Twilio; alternative: Knowlarity / Generic SIP)*.
   - Purchase a compliant virtual DID/caller ID (e.g. `140` / `1600` series in India for transactional/promotional TRAI compliance) and complete KYC + DLT/NDNC scrubbing setup.
2. **Link in Bizentrix UI (`/voice` -> Telephony Providers)**:
   - Enter Provider (`exotel` / `twilio` / `knowlarity` / `sip`), Account SID, API Key, API Secret, Caller ID, and map to your Project.
3. **Configure Provider Status Webhook**:
   - Point provider call-status/transcript webhook to: `https://YOUR_DOMAIN/api/v1/voice/webhook/<provider_uuid>/`.

### D. Payment Gateways (Required Only If Billing Customers Online)
1. **Create Account**: [dashboard.stripe.com](https://dashboard.stripe.com) or [dashboard.razorpay.com](https://dashboard.razorpay.com).
2. **Set Server `.env` Variables** *(never put secret keys in frontend)*:
   - Stripe: `STRIPE_SECRET_KEY=sk_live_...`
   - Razorpay: `RAZORPAY_KEY_ID=rzp_live_...` and `RAZORPAY_KEY_SECRET=...`

### E. Inbound Ad / Website Lead Integrations
1. **Public Capture Forms (No auth required)**: Copy the project link `/forms/<public_key>` from **Projects (`/projects`)** and embed/link it on your website or landing pages.
2. **External Webhooks (Meta Lead Ads / Google Ads / Zapier)**:
   - Create a connection under **Integrations (`/integrations`)**, copy its Webhook Secret & UUID, and send signed JSON payloads (`HMAC-SHA256`) to:
     `https://YOUR_DOMAIN/api/v1/integrations/webhooks/<connection_uuid>/`

### F. Production Infrastructure & Environment Variables (`backend/.env`)
Configure before running `docker compose -f docker-compose.prod.yml up -d`:
1. **Domain & HTTPS**: Point your domain DNS `A` record to your server IP and configure Nginx + Let's Encrypt TLS (SSL is mandatory for Meta, OpenAI, Telephony, and MFA cookies).
2. **Security Secrets**:
   - `DJANGO_SETTINGS_MODULE=config.settings.prod`
   - `SECRET_KEY=<50+ char cryptographically random string>`
   - `FIELD_ENCRYPTION_KEY=<output of python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())">`
   - `ALLOWED_HOSTS=crm.yourdomain.com`
   - `CORS_ALLOWED_ORIGINS=https://crm.yourdomain.com`
3. **Database & Cache**:
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST=postgres`, `POSTGRES_PORT=5432`
   - `REDIS_URL=redis://redis:6379/0`, `USE_REDIS_CACHE=true`, `CELERY_BROKER_URL=redis://redis:6379/0`
4. **Optional SMTP Email** *(for live password reset emails)* & **AWS S3 Storage**:
   - Set `USE_S3_STORAGE=true`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME`, plus AWS credentials if storing media/KB files in S3 instead of local disk.

---

## 4. In-App Manual Configuration Order (Day-1 Admin Setup)

Once logged in as `Platform Super Admin` or `Organization Admin`:
1. **Organizations (`/organizations`)**: Create client/business Organizations (set currency, timezone, duplicate policy).
2. **Users & Roles (`/users`)**: Invite team members and assign their Organization + Project roles.
3. **Projects (`/projects`)**: Create projects -> click **Install Industry Playbook** (*B2B SaaS*, *Healthcare*, *Franchise*, or *EV CleanTech*) to auto-provision stages, SLA targets, AI persona & workflow template -> customize **Custom Fields**, **Lead Sources**, and **Round-Robin** assignment.
4. **Knowledge Base (`/ai`)**: Upload real company PDFs/DOCX/FAQs per project so AI replies stay 100% grounded in your approved pricing/product facts.
5. **Visual Workflows (`/automation`)**: Activate/customize triggers, `if/else` conditions, manager approval gates, and notifications.
6. **Governance (`/billing`, `/settings`, `/profile`)**:
   - Configure White-Label brand name/logo/color & project usage caps (`/billing`).
   - Set Organization Data Retention days (`/settings -> Data Retention & Erasure`).
   - Enable Two-Factor Authentication (`/profile -> Enable TOTP MFA`) for all admin/manager accounts.
