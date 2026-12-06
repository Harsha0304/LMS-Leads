# Bug & Defect Log — Bizentrix AI SalesOS

| ID | Module | Description | Fix Applied | Retest Status |
|---|---|---|---|---|
| BUG-001 | `accounts`, `organizations`, `projects` models | Field names `timezone` and `settings` shadowed `django.utils.timezone` and `django.conf.settings` | Imported as `tz_now` and `django_settings` | Fixed & Verified (`pytest`) |
| BUG-002 | `apps/leads/views.py` | `export_csv` passed `project_id=` instead of `project=` to `record_audit_log()` causing `TypeError` | Updated to pass `organization=` and `project=` model instances | Fixed & Verified (`pytest`) |
| BUG-003 | `apps/documents/models.py` | `FileField(max_length=100)` too short for nested UUID path causing `SuspiciousFileOperation` | Increased `max_length=500` with migration | Fixed & Verified (`pytest`) |
| BUG-004 | `apps/projects/serializers.py` | Creating a project without `slug` failed DRF `UniqueTogetherValidator` (`400`) | Auto-populated `slug` via `slugify(name)` + explicit uniqueness checks | Fixed & Verified (`pytest`) |
| BUG-005 | `frontend/src/api/client.ts` | TS compilation failed on `import.meta.env` without Vite client types | Added `frontend/src/vite-env.d.ts` | Fixed & Verified (`tsc` PASS) |
| BUG-006 | `frontend/src/test/App.test.tsx` | `userEvent.type` exceeded default 5s timeout under DrvFS I/O | Configured `testTimeout: 20000` + `delay: null` | Fixed & Verified (`vitest` PASS) |
| BUG-007 | `apps/ai_engine/knowledge.py` & `providers.py` | Bandit flagged `B314` (`xml.etree.ElementTree` in DOCX extraction) and `B113` (`int(...)` inside `timeout=`) | Migrated DOCX XML parser to `defusedxml.ElementTree` + local `req_timeout` | Fixed & Verified (`bandit` 0 findings) |
| BUG-008 | `apps/ai_engine/providers.py` | `check_budget_and_rate_limit` threw `TypeError: >= Decimal and str` when `daily_budget_usd` held string values before reload | Coerced Decimal inputs cleanly via `Decimal(str(...))` | Fixed & Verified (`pytest` 26/26 PASS) |
| BUG-009 | `apps/automation`, `apps/voice_calling` | DRF pagination emitted `UnorderedObjectListWarning` on un-ordered QuerySets | Added explicit `.order_by("priority", "name")` / `.order_by("-created_at")` | Fixed & Verified |
| BUG-010 | `frontend/src/pages/*` & `vite.config.ts` | AntD v5 deprecation warnings (`bodyStyle`), `LeadDetailPage` `Descriptions` responsive `span={2}` mismatch, unsplit 2MB JS bundle, and DrvFS HMR miss | Migrated 14 `bodyStyle` usages to `styles.body`, fixed `span={{ xs: 1, sm: 2 }}`, added `React.lazy` chunks (`38.15 kB` entry), enabled `usePolling: true` | Fixed & Verified (`vite build` + `vitest` 4/4 PASS) |
| BUG-011 | `apps/projects/playbooks.py` | Industry playbook provisioning referenced `system_prompt` instead of `AIAgent.system_instructions` causing `FieldError` | Updated to `system_instructions` | Fixed & Verified (`pytest` 26/26 PASS) |
