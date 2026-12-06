<p align="left">
  <img src="./assets/bizentrix-logo.jpg" alt="Bizentrix Technologies Logo" width="280" />
</p>

# Bizentrix Multi-Project Lead Management System (LMS)
## Official End-User & Administrator Manual

**Published by:** Bizentrix Technologies Private Limited  
**Website:** https://bizentrix.com | **Support Email:** info@bizentrix.com  
**Phone:** +91 63851 62296 / +91 95007 82296  
**Headquarters:** 2/293 Ragavendra Colony, Basthi, Hosur, Krishnagiri, Tamil Nadu 635109, India  
**Document Version:** 1.0 | **Platform Release:** Bizentrix LMS v1.0

---

## Table of Contents

1. [About Bizentrix Technologies & Platform Overview](#1-about-bizentrix-technologies--platform-overview)
2. [Roles & Access Permissions (RBAC)](#2-roles--access-permissions-rbac)
3. [Getting Started: Signing In & Account Security](#3-getting-started-signing-in--account-security)
4. [Workspace Selection: Organizations & Projects](#4-workspace-selection-organizations--projects)
5. [Executive CRM Dashboard](#5-executive-crm-dashboard)
6. [Lead Management (Create, Filter, Bulk Actions, CSV Import/Export)](#6-lead-management)
7. [Lead Detail Workspace (Overview, Activities, Follow-ups, Documents, History)](#7-lead-detail-workspace)
8. [Visual Kanban Pipeline](#8-visual-kanban-pipeline)
9. [Follow-up Queue & Reminders](#9-follow-up-queue--reminders)
10. [Campaign Management & Attribution](#10-campaign-management--attribution)
11. [Reports & Analytics](#11-reports--analytics)
12. [Project Configuration, Custom Fields & Public Lead Capture Forms](#12-project-configuration-custom-fields--public-lead-capture-forms)
13. [User & Role Management](#13-user--role-management)
14. [Integration Monitor & Webhooks](#14-integration-monitor--webhooks)
15. [Settings, Lead Scoring & Audit Logs](#15-settings-lead-scoring--audit-logs)
16. [Support & Troubleshooting](#16-support--troubleshooting)

---

## 1. About Bizentrix Technologies & Platform Overview

**Bizentrix Technologies Private Limited** ([bizentrix.com](https://bizentrix.com)) is an enterprise software engineering and business automation company delivering Enterprise Web Applications, Process Automation & RPA, Cloud & DevOps, Microsoft Managed Services (Microsoft 365), and Real-time IoT / Data & OCR solutions.

The **Bizentrix Multi-Project Lead Management System (LMS)** is a multi-tenant, multi-project CRM platform built so organizations—from IT & software divisions to franchise networks and healthcare clients—can manage leads, sales pipelines, marketing campaigns, follow-ups, and executive analytics from one unified application.

> **Strict Multi-Tenant Data Isolation:** Every organization and project in Bizentrix LMS is strictly isolated on the backend. Users can only view, create, edit, or export records within the organizations and projects explicitly granted to them.

---

## 2. Roles & Access Permissions (RBAC)

| Role | Scope | Primary Capabilities |
|---|---|---|
| **Platform Super Admin** | Platform | Manage all organizations, global configuration, and audited support functions |
| **Organization Admin** | Organization | Manage own organization, create projects, manage org users, and view org-wide reports |
| **Project Admin** | Project | Configure permitted projects, members, custom fields, pipeline stages, and integrations |
| **Sales Manager** | Project | View all project/team leads, assign/reassign leads, monitor pipeline & team reports |
| **Sales Executive** | Project | View and update **only assigned leads**, log activities, move stages, manage follow-ups |
| **Marketing Manager** | Project | Manage campaigns, lead sources, UTM attribution, CSV imports, and marketing reports |
| **Client Viewer** | Project | Read-only access to permitted projects, leads, and dashboards |

---

## 3. Getting Started: Signing In & Account Security

### 3.1 Signing In
1. Open the Bizentrix LMS URL in your browser (e.g., `http://localhost:5173` in development or your company portal URL in production).
2. Enter your **Work Email** and **Password**.
3. Click **Sign In**.
4. If you forgot your password, click **Forgot password?** to request a one-time password reset token.

![Bizentrix LMS Login Screen](./assets/01-login.png)

### 3.2 Top Navigation Bar & Profile Controls
- **Organization Selector (`Org`)**: Switch between organizations you belong to.
- **Project Selector (`Project`)**: Switch between projects inside the active organization.
- **Theme Toggle (Moon / Sun icon)**: Switch between Light Theme (default) and Dark Theme.
- **Notification Bell**: Displays unread assignment, follow-up reminder, and overdue alerts.
- **User Menu**: Open **Profile & Password** (`/profile`) or click **Logout**.

---

## 4. Workspace Selection: Organizations & Projects

Navigate to **Workspaces** in the left sidebar to view **Recently Accessed Projects**, **Permitted Organizations**, and **Projects** under the active organization.

![Workspace Selection Screen](./assets/02-workspaces.png)

---

## 5. Executive CRM Dashboard

The **Dashboard** displays 10 real-time KPI cards, project & date filters, **Pipeline Funnel**, **Lead Source Distribution**, **Project-wise Lead Distribution**, **Sales Executive Performance**, **Recent Activities**, and **Upcoming & Overdue Follow-ups**.

![Executive CRM Dashboard](./assets/03-dashboard.png)

---

## 6. Lead Management

Click **Leads** in the left sidebar to search, filter (by Status, Priority, Stage, Unassigned Only), create leads (with automatic duplicate detection), run **Bulk Assign / Bulk Status**, **Export CSV**, and run the 3-step **Import CSV** wizard (Upload, Map Columns, Summary + Failed Rows CSV download).

![Leads Directory Table](./assets/04-leads-table.png)

---

## 7. Lead Detail Workspace

Click any lead's name to open its 5-tab workspace: **Overview**, **Activities**, **Follow-ups**, **Documents**, and **History** (Stage & Assignment history).

![Lead Detail Overview Tab](./assets/05-lead-detail.png)

---

## 8. Visual Kanban Pipeline

Drag and drop lead cards across your project's pipeline stages (`New`, `Contacted`, `Interested`, `Qualified`, `Meeting Scheduled`, `Proposal Sent`, `Negotiation`, `Won`, `Lost`). Moving to **Lost** prompts for a loss reason; all stage transitions are validated and logged on the backend.

![Kanban Pipeline Board](./assets/06-kanban-pipeline.png)

---

## 9. Follow-up Queue & Reminders

Filter tasks by **My Follow-ups**, **Due Today**, **Overdue**, **Upcoming**, and **Completed**. Complete tasks with outcomes, reschedule due dates, or cancel tasks; Celery Beat automatically triggers scheduled reminders and overdue alerts.

![Follow-up Queue Screen](./assets/07-followups.png)

---

## 10. Campaign Management & Attribution

Create marketing campaigns with Channel, Budget, Spend, Start/End Dates, and UTM tags (`utm_source`, `utm_medium`, `utm_campaign`). Leads arriving with matching UTM tags are automatically attributed to the campaign.

![Campaign Management Screen](./assets/08-campaigns.png)

---

## 11. Reports & Analytics

Analyze **Lead Sources**, **Campaign Performance**, **Executive Performance**, and **Pipeline & Lead Ageing** across project and date range filters, with one-click **Export CSV**.

![Reports & Analytics Screen](./assets/09-reports.png)

---

## 12. Project Configuration, Custom Fields & Public Lead Capture Forms

Configure projects without code changes: **General & Assignment** (`Manual`, concurrency-safe `Round Robin`, or `Auto Default Owner`), versioned **Custom Fields**, **Pipeline Stages**, **Members**, and **Public Lead Capture**.

![Projects & Configuration Screen](./assets/10-projects-config.png)

### Hosted Public Lead Capture Form
External visitors submit inquiries at `/forms/{public_key}` with dynamic custom fields, consent capture, UTM tracking, honeypot bot protection, duplicate flagging, and automatic assignment.

![Hosted Public Lead Capture Form](./assets/14-public-form.png)

---

## 13. User & Role Management

Onboard users, assign roles, toggle active status, and reset passwords under **Users & Roles** (and manage tenant organizations under **Organizations**).

![User & Role Management Screen](./assets/11-users-roles.png)

---

## 14. Integration Monitor & Webhooks

Manage provider adapters (`Website Forms`, `Meta Lead Ads`, `Google Campaign Tracking`, `WhatsApp Business Platform`, `Email Provider`, `External REST API`), inspect **Webhook Events**, and **Replay** failed events. Connectors without credentials display `Awaiting Configuration`.

![Integration Monitor Screen](./assets/12-integrations.png)

---

## 15. Settings, Lead Scoring & Audit Logs

Configure **Lead Scoring Rules** (`0–100` score calculation) and inspect the immutable **Audit Logs** security trail.

![Settings & Audit Logs Screen](./assets/13-settings-audit.png)

---

## 16. AI SalesOS Modules (Sales Intelligence, WhatsApp Cloud, AI Engine, Voice, Workflows & Billing)

### 16.1 Sales Intelligence & Explainable Revenue Forecasting (`/intelligence`)
Monitor First-Response SLA compliance, Pipeline Leakage alerts, Lost-Lead Recovery eligibility, Weighted Revenue Forecasts (complete with explicit model assumptions and limitations), Campaign ROI, Objections, Sentiment, and AI Call Quality scores.

![Sales Intelligence & Forecasting](./assets/15-sales-intelligence.png)

### 16.2 WhatsApp Business Cloud Centralized Inbox (`/whatsapp`)
Manage official Meta Cloud API conversations across a unified 3-panel workspace (Conversation Queue, Live Chat with AI OFF/ASSIST/AUTO & Human Takeover, and CRM Lead Context) with 24-hour window compliance and `STOP` opt-out enforcement.

![WhatsApp Cloud Inbox](./assets/16-whatsapp-inbox.png)

### 16.3 AI Sales Engine & RAG Knowledge Base (`/ai`)
Monitor daily/monthly estimated OpenAI token spend with automated budget pause, manage project-isolated RAG Knowledge Base documents (PDF/DOCX/TXT), inspect explainable AI lead scores, and test agents in the AI Playground.

![AI Sales Engine](./assets/17-ai-sales-engine.png)

### 16.4 AI Voice Calling & Campaigns (`/voice`)
Configure Exotel/Twilio/Knowlarity/SIP telephony trunks, run multi-language AI qualification campaigns (En/Hi/Kn with mandatory honest AI identity disclosure and TRAI 09:00–21:00 compliance), and handle human handover callbacks.

![AI Voice Calling](./assets/18-voice-calling.png)

### 16.5 Visual Workflow Automation Engine (`/automation`)
Build conditional (`if/else`), delayed, human-approval-gated, and SSRF-safe HTTP webhook automation flows from reusable templates with full step-by-step execution traces.

![Visual Workflow Engine](./assets/19-visual-workflows.png)

### 16.6 Commercial Subscriptions, AI Credits & White-Label (`/billing`)
Manage SaaS plan tiers (*Starter*, *Growth SalesOS*, *Enterprise*), AI credit pools, per-project monthly limits, white-label logos/colors, payment adapter readiness (`awaiting_credentials` until keys are configured), and Platform Admin diagnostics.

![Billing & White-Label](./assets/21-billing-whitelabel.png)

---

## 17. Two-Factor Authentication (MFA), Global Search (`Ctrl+K`) & Retention Governance

- **Global Command Search**: Press `Ctrl+K` / `Cmd+K` from any screen to search leads, projects, campaigns, and WhatsApp chats instantly.
- **TOTP MFA**: Enable 6-digit RFC 6238 authenticator MFA + 8 one-time recovery backup codes under **Profile & Security (`/profile`)**.
- **Data Retention**: Preview (dry-run) and enforce GDPR/DPDP lost-lead PII anonymization and transcript retention policies under **Settings (`/settings`) -> Data Retention & Erasure**.

---

## 18. Support & Troubleshooting

- **Company:** Bizentrix Technologies Private Limited
- **Website:** [https://bizentrix.com](https://bizentrix.com)
- **Email:** info@bizentrix.com
- **Phone:** +91 63851 62296 | +91 95007 82296
- **Address:** 2/293 Ragavendra Colony, Basthi, Hosur, Krishnagiri, Tamil Nadu 635109, India
