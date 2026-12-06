# Security Test Report — Bizentrix AI SalesOS

## 1. Static Analysis & Code Hygiene
- **`bandit -r apps -ll -q`**: **0** medium or high severity findings across all 22 Django apps (resolved `B314` `xml.etree.ElementTree` -> `defusedxml.ElementTree` in DOCX RAG extraction and `B113` explicit HTTP timeout in AI provider client).
- **`ruff check apps tests`**: **0** lint errors across all backend apps and test modules.
- **Dependency Audit (`pip-audit`)**: Baseline scan upgraded packages to `Django 5.2.17`, `djangorestframework 3.18.2`, `cryptography >= 48.0.1`, `defusedxml 0.7.1`, `requests >= 2.32.3`. *(Offline sandbox prevented live PyPI re-query during final run; run `pip-audit` in CI with network access).*

## 2. Application & AI Security Controls Verified (`pytest`)
1. **Multi-Factor Authentication (`apps.accounts.mfa`)**:
   - RFC 6238 TOTP setup/confirmation with Fernet-encrypted secret storage (`mfa_secret_encrypted`) and 8 PBKDF2-hashed one-time backup codes.
   - Two-step login returns a short-lived signed `mfa_token` challenge (`max_age=300s`) without releasing JWT tokens until OTP/backup verification passes; used backup codes are immediately invalidated.
2. **AI Prompt Injection Protection & Tool Boundaries (`apps.ai_engine.guardrails`)**:
   - Untrusted customer text is scanned for instruction-override, system-prompt exfiltration, tool hijack, and XML delimiter spoofing, wrapped in `<customer_input>` isolation tags, and automatically escalates high-risk prompts to human review (`guardrail_flagged=True`, `escalate_to_human=True`).
   - Tool permission allowlists (`allowed_actions`) and protected CRM field blocks (`blocked_fields`: `email`, `phone`, `owner`, `organization`, `project`, `status`) prevent unauthorized autonomous CRM mutations.
3. **SSRF Protection (`apps.automation.services.is_safe_webhook_url`)**:
   - Automation HTTP webhook actions resolve target hostnames via DNS (`socket.getaddrinfo`) and block loopback, private RFC1918, link-local (`169.254.169.254`), multicast, reserved, and `.local` addresses.
4. **Tenant Isolation & Least-Privilege RBAC**:
   - Verified cross-org & cross-project rejection (`403`/`404`) across Leads, Bulk Assign, Document Downloads, Knowledge Base RAG retrieval, Intelligence analytics, and Platform Diagnostics.
5. **Credential Hygiene & Webhook Verification**:
   - OpenAI keys, Meta tokens/app secrets, and telephony secrets are encrypted at rest via `apps.common.encryption.encrypt_secret` and never returned in API serializers.
   - Meta WhatsApp Cloud webhooks verify `X-Hub-Signature-256` HMAC signatures; lead integration webhooks validate HMAC-SHA256 + idempotency keys.
6. **Privacy & Data Retention (`apps.compliance`)**:
   - Organization `DataRetentionPolicy` supports Dry-Run preview and audited PII anonymization (`Redacted Lead`) + expired transcript deletion.
7. **Injection & Upload Safeguards**:
   - Parameterized ORM queries defend against SQLi; CSV exports sanitize spreadsheet formulas (`=`, `+`, `-`, `@`); dangerous uploads (`.sh`) blocked (`400`).
