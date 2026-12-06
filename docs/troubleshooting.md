# Troubleshooting

- **Database Connection Error (`OperationalError`)**: Verify PostgreSQL is running and `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` match `.env`. Check `/api/v1/health/`.
- **401 Unauthorized / Session Expired**: Refresh tokens expire after 7 days or on logout/rotation. Re-authenticate at `/login`.
- **403 Permission Denied on Project Actions**: Confirm the user has an active `OrganizationMembership` and `ProjectMembership` with a role granting the required permission code.
- **Public Form Returns 403/400**: Verify `lead_capture_settings.enabled` is `true`, `consent_given` is `true` when required, and the honeypot field `website_hp` is empty.
- **Celery Reminders Not Firing**: Ensure both `celery_worker` and `celery_beat` containers are running and connected to Redis.
