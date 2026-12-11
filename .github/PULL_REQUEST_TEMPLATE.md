## Summary
<!-- Describe what changed and which Wave/issue it belongs to -->

## Change Scope
- [ ] Backend (`app.py`, `routes/`, `services/`, `erp_core/`)
- [ ] Frontend (`apps/web-erp/`)
- [ ] Database schema / migrations (`migrations/`, `sql/`, `schema_postgresql.sql`)
- [ ] CI / Security / Observability (`.github/`, `scripts/`, `services/observability/`)

## Mandatory Engineering Checklist
- [ ] Every modified/added Python file obeys `<= 220` lines and zero circular imports
- [ ] Monetary values preserve Zero-Float / `Decimal` exactness
- [ ] Multi-tenant RLS (`tenant_id`), RBAC (`@require_roles`), and static allowlisting preserved
- [ ] No real secrets, tokens, or PII added in code, logs, or fixtures
- [ ] Any new migration includes idempotent `UP` + tested `ROLLBACK` pair and `schema_postgresql.sql` sync
- [ ] New failure paths emit structured redacted logs (`trace_id` / `tenant_id` / `user_id`) and alerts where critical

## Rollback Plan
<!-- Specify exact revert/rollback step if a regression appears after merge -->
