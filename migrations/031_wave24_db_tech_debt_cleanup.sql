-- migrations/031_wave24_db_tech_debt_cleanup.sql
-- Wave 24: Migration Ledger Bootstrap, Missing FK Indexes (Pillar 3) & Unused Legacy View Cleanup
-- 100% Idempotent & Compatible with PostgreSQL 15 (CI Gate 7) and PostgreSQL 17.6 (Supabase)
-- Preserves: public.stock_movements (active trigger/purchases), public.accounts, and 4 reporting views.

-- 1. Ensure versioned schema_migrations_ledger matches Gate 7 contract
CREATE TABLE IF NOT EXISTS public.schema_migrations_ledger (
    version VARCHAR(16) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 2. Add the 2 real missing leading B-Tree FK indexes found in Pillar 3 audit
CREATE INDEX IF NOT EXISTS idx_fk_w24_jel_cost_center
    ON public.journal_entry_lines (cost_center_id);

DO $$
BEGIN
    IF to_regclass('marketing.ai_comment_nlp') IS NOT NULL THEN
        EXECUTE 'CREATE INDEX IF NOT EXISTS idx_fk_w24_ai_comment_nlp_cid ON marketing.ai_comment_nlp (comment_id)';
    END IF;
END $$;

-- 3. Drop the 5 unused pre-baseline legacy compatibility views and orphaned trigger on public.items
DO $$
BEGIN
    IF to_regclass('public.items') IS NOT NULL THEN
        EXECUTE 'DROP TRIGGER IF EXISTS trg_items_update_trigger ON public.items';
    END IF;
END $$;

DROP VIEW IF EXISTS
    public.journal_lines,
    public.vouchers,
    public.financial_vouchers,
    public.items,
    public.inventory_items;

DROP FUNCTION IF EXISTS public.trg_items_update();
