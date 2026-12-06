# Bug & Defect Log

| ID | Module | Description | Fix Applied | Retest Status |
|---|---|---|---|---|
| BUG-001 | `accounts/organizations/projects` models | Field names `timezone` (`User`) and `settings` (`Organization`, `Project`) shadowed imported `django.utils.timezone` and `django.conf.settings` during class definition | Imported as `tz_now` and `django_settings` | Fixed & Verified (`makemigrations` + `pytest`) |
| BUG-002 | `apps/leads/views.py` | `export_csv` passed `project_id=` instead of `project=` to `record_audit_log()` causing `TypeError` | Updated to pass `organization=` and `project=` model instances | Fixed & Verified (`pytest` 18/18 PASS) |
| BUG-003 | `apps/documents/models.py` | Default `FileField(max_length=100)` was too short for nested UUID path `documents/{org}/{proj}/{lead}/{file}` causing `SuspiciousFileOperation` | Increased `max_length=500` and generated migration `0003_alter_document_file` | Fixed & Verified (`pytest` PASS) |
| BUG-004 | `apps/projects/serializers.py` | Creating a project without providing `slug` failed DRF `UniqueTogetherValidator` (`400 Bad Request`) | Auto-populated `slug` from `slugify(name)` and implemented explicit `(organization, code)` and `(organization, slug)` checks in `validate()` | Fixed & Verified (`pytest` PASS) |
| BUG-005 | `frontend/src/api/client.ts` | TypeScript compilation failed on `import.meta.env` without Vite client type reference | Added `frontend/src/vite-env.d.ts` (`/// <reference types="vite/client" />`) | Fixed & Verified (`tsc && vite build` PASS) |
| BUG-006 | `frontend/src/test/App.test.tsx` | `userEvent.type` on Ant Design inputs exceeded Vitest default 5000ms timeout under DrvFS I/O | Configured `testTimeout: 20000` in `vite.config.ts` and `userEvent.setup({ delay: null })` | Fixed & Verified (`vitest run` 3/3 PASS) |
