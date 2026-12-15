-- migrations/031_rollback.sql
-- Symmetric rollback for Wave 24 (PG15 Gate 7 & PG17.6 compatible)
-- Notes:
--   1. public.schema_migrations_ledger is intentionally preserved because Gate 7 deletes
--      version '031' from it immediately after executing this rollback script.
--   2. The 5 dropped legacy views (journal_lines, vouchers, financial_vouchers, items,
--      inventory_items) were orphaned pre-baseline objects not created by schema_postgresql.sql
--      or migrations 001..030; omitting recreation avoids blocking earlier rollbacks in Gate 7.

DROP INDEX IF EXISTS public.idx_fk_w24_jel_cost_center;
DROP INDEX IF EXISTS marketing.idx_fk_w24_ai_comment_nlp_cid;
