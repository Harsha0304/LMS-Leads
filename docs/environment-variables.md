# Environment Variables

| Variable | Description | Default / Example |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Active Django settings module | `config.settings.dev` / `config.settings.prod` |
| `SECRET_KEY` | Django cryptographic signing key (required in prod) | Random 50+ char string |
| `DEBUG` | Enable debug mode (`False` in prod) | `False` |
| `ALLOWED_HOSTS` | Comma-separated permitted hostnames | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173` |
| `POSTGRES_DB` | PostgreSQL database name | `bizentrix_lms` |
| `POSTGRES_USER` | PostgreSQL username | `bizentrix` |
| `POSTGRES_PASSWORD` | PostgreSQL password | Strong secret |
| `POSTGRES_HOST` | PostgreSQL hostname | `postgres` (Docker) / `localhost` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `REDIS_URL` | Redis connection URL | `redis://redis:6379/0` |
| `CELERY_BROKER_URL` | Celery broker URL | `redis://redis:6379/0` |
| `CELERY_RESULT_BACKEND` | Celery result backend | `redis://redis:6379/1` |
| `FIELD_ENCRYPTION_KEY` | 32-byte URL-safe base64 Fernet key for integration secrets | Generated via `Fernet.generate_key()` |
| `VITE_API_BASE_URL` | Frontend API base path | `/api/v1` |
