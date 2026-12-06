# Bizentrix – Multi-Project Lead Management System (LMS)

**Bizentrix Technologies Private Limited**

A production-oriented, multi-tenant, multi-project Lead Management & CRM platform built with **React + TypeScript + Ant Design + Tailwind CSS** on the frontend and **Django REST Framework + PostgreSQL + Redis + Celery** on the backend.

## Key Capabilities

- **Strict Multi-Tenant Isolation**: Organizations and projects are strictly isolated on the backend via membership and RBAC enforcement (`Platform Super Admin`, `Organization Admin`, `Project Admin`, `Sales Manager`, `Sales Executive`, `Marketing Manager`, `Client Viewer`).
- **Dynamic Multi-Project Configuration**: Create new organizations and projects without code changes — complete with project-scoped custom field definitions (versioned), configurable pipeline stages, assignment modes (`manual`, `round_robin`, `auto_default`), lead scoring rules, and public lead capture keys.
- **Full Lead Lifecycle**: Lead CRUD, real-time duplicate detection, custom field validation & versioning, CSV import (upload, preview, map, validate, confirm, download failed rows) & CSV export (formula-injection protected), drag-and-drop Kanban pipeline, activity timeline, follow-up queues with Celery Beat reminders & overdue escalation, and document attachments.
- **Marketing & Extensible Integrations**: Campaign budget/spend/UTM attribution, public lead capture API (`/api/v1/public/forms/{public_key}/submit/`) with rate limiting & bot honeypot, provider adapters (`Website Forms`, `Meta Lead Ads`, `Google Ads`, `WhatsApp`, `Email`, `External REST API`), encrypted secret storage, HMAC webhook verification, idempotency, and event replay.
- **Executive Analytics & Audit Trail**: Real-time database-aggregated KPIs, funnel, sources, campaign ROI, executive performance, lead ageing, and immutable security audit logs.

## Architecture Overview

- `backend/` — Modular monolithic Django 5 + DRF application (22 isolated domain apps under `backend/apps/`)
- `frontend/` — React 18 + TypeScript + Vite + Ant Design + Tailwind CSS + TanStack Query + Recharts SPA
- `nginx/` — Reverse proxy routing `/api/`, `/admin/`, `/static/`, and SPA routes
- `scripts/` — PostgreSQL backup (`backup.sh`) and restore (`restore.sh`) scripts
- `docs/` — Architecture, DB design & ER diagram, API docs, deployment, security, testing guides, and test reports

## Quick Start (Docker Compose)

1. Copy environment template:
   ```bash
   cp .env.example .env
   ```
2. Start all 7 services (`postgres`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`, `nginx`):
   ```bash
   docker compose up --build -d
   ```
3. Seed demo organizations, projects, roles, and sample leads (optional, dev/demo only):
   ```bash
   docker compose exec backend python manage.py seed_demo_data
   ```
4. Access the application:
   - **Frontend UI**: `http://localhost`
   - **API Base**: `http://localhost/api/v1/`
   - **Swagger OpenAPI Docs**: `http://localhost/api/docs/`

## Demo Accounts (Created Only by `seed_demo_data`)

- **Platform Super Admin**: `admin@bizentrix.com` / `Bizentrix@2026!`
- **Bizentrix Sales Manager**: `manager@bizentrix.com` / `DemoUser@2026!`
- **Bizentrix Sales Executive**: `sales1@bizentrix.com` / `DemoUser@2026!`
- **Cafe Power Point Admin**: `admin@cafepowerpoint.com` / `DemoUser@2026!`

## Documentation Index

- [Architecture Guide](docs/architecture.md)
- [Database Design & ER Diagram](docs/database-design.md)
- [API Documentation](docs/api-documentation.md)
- [Installation Guide](docs/installation-guide.md)
- [Deployment Guide](docs/deployment-guide.md)
- [Environment Variables](docs/environment-variables.md)
- [User Guide](docs/user-guide.md)
- [Admin Guide](docs/admin-guide.md)
- [Team Product & Engineering Guide](docs/team-product-guide.md)
- [Manual Configuration, External Linking & Roles Reference](docs/manual-configuration-and-roles-guide.md)
- [Product Quality Audit & Readiness Report](docs/product-quality-report.md)
- [Bizentrix AI SalesOS Executive Deck (PPTX)](docs/Bizentrix-AI-SalesOS-Product-Deck.pptx)
- [Security Guide](docs/security-guide.md)
- [Testing Guide](docs/testing-guide.md)
- [Troubleshooting](docs/troubleshooting.md)
