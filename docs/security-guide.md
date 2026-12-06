# Security Architecture & Controls

- **Multi-Tenant Isolation**: Every API endpoint resolves the authenticated user's `OrganizationMembership` and `ProjectMembership` on the backend. Cross-organization or cross-project IDs supplied in URLs, query parameters, request bodies, bulk actions, CSV exports, or file downloads are strictly rejected (`403`/`404`).
- **Row-Level Access Control**: `Sales Executive` users only access leads assigned to them (`owner=user`). `Client Viewer` users are blocked from all mutating endpoints.
- **Authentication**: Short-lived JWT access tokens (30 min) with rotating refresh tokens (7 days) and server-side refresh token blacklisting on logout.
- **Secret Encryption**: Integration credentials are encrypted at rest with Fernet (`FIELD_ENCRYPTION_KEY`) and are never returned in API responses.
- **Injection & Upload Protections**:
  - ORM parameterized queries prevent SQL injection.
  - CSV exports sanitize leading `=`, `+`, `-`, `@`, `\t`, `\r` characters to prevent CSV formula injection.
  - Document uploads validate extension allowlist (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`, `.xlsx`, `.txt`, `.csv`) and 10 MB size limits, and are served through authenticated download endpoints.
- **Public Lead Capture**: Enforces per-IP rate limiting (`20/minute`), honeypot bot filtering, consent verification, and normalized duplicate flagging without silent merging.
- **Audit Logging**: Login, logout, password changes, user creation, lead CRUD/assign/archive/export, pipeline moves, and integration changes are persisted in `AuditLog`.
