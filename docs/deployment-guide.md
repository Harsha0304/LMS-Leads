# Deployment Guide

## Docker Compose Architecture

The repository includes a 7-service Docker deployment:
1. `postgres` (PostgreSQL 16 with persistent `postgres_data` volume & health check)
2. `redis` (Redis 7 with persistent `redis_data` volume & health check)
3. `backend` (Gunicorn WSGI server, auto-runs migrations & `collectstatic`, health probe at `/api/v1/health/`)
4. `celery_worker` (Asynchronous task worker)
5. `celery_beat` (Periodic scheduler for follow-up reminders, overdue detection, and webhook retries)
6. `frontend` (Multi-stage Vite build served by Nginx)
7. `nginx` (Unified reverse proxy exposing port 80)

## Staging / Production Deployment

1. Configure `.env` with strong production secrets (`SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`).
2. Start services using the production override:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
   ```
3. Verify service health:
   ```bash
   docker compose ps
   curl -fsS http://localhost/api/v1/health/
   ```
4. Create the initial Platform Super Admin:
   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```

## Database Backup & Restore

- **Backup**: `./scripts/backup.sh ./backups`
- **Restore**: `./scripts/restore.sh ./backups/bizentrix_lms_YYYYMMDD_HHMMSS.sql.gz`
