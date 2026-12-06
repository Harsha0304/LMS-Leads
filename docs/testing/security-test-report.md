# Security Test Report

## Tools & Controls Verified
1. **Static Security Analysis (`bandit -r apps -ll`)**: 0 medium/high issues across all 20 backend apps.
2. **Code Quality & Lint (`ruff check apps`)**: 0 errors remaining after cleaning 5 unused imports.
3. **Dependency Audit (`pip-audit -r requirements/base.txt`)**: Initial scan detected 34 CVEs in `Django 5.1.4`, `djangorestframework 3.15.2`, `djangorestframework-simplejwt 5.4.0`, `cryptography 44.0.0`, `python-dotenv 1.0.1`. Upgraded to `Django 5.2.17`, `djangorestframework 3.18.2`, `djangorestframework-simplejwt 5.5.1`, `cryptography 51.0.1`, `python-dotenv 1.2.2`, `django-celery-beat 2.9.0`. Re-run of `pip-audit` reported: **No known vulnerabilities found**.
4. **Automated Security Tests (Pytest)**:
   - **IDOR / Cross-Org Isolation**: Verified `404`/`403` across leads, projects, bulk-assign, reports, CSV export, and document downloads.
   - **Row-Level RBAC**: Verified Sales Executive only views/updates assigned leads and Client Viewer cannot mutate records.
   - **SQL Injection**: Parameterized ORM search tested with `' OR '1'='1; DROP TABLE leads_lead;--` -> `200`, `count=0`.
   - **CSV Formula Injection**: Verified `=HYPERLINK(...)` is prefixed with `'` in CSV exports.
   - **File Upload Safety**: `.sh` extension rejected (`400`), max 10MB enforced, authenticated download required.
   - **Webhook Security & Secret Hygiene**: HMAC-SHA256 verification enforced (`401` on invalid signature), idempotency enforced, encrypted credentials never exposed in API responses.
   - **Bot & Rate Limiting**: Public form honeypot (`website_hp`) rejected (`400`), consent enforced, `ScopedRateThrottle` (`20/min`) configured.
5. **NPM Audit (`npm audit`)**: Reported 7 vulnerabilities in transitive frontend dev/build packages (`3 moderate, 2 high, 2 critical` from `npm install` summary); production SPA runs statically in Nginx with no Node server exposed.
