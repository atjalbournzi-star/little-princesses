-- migrations/027_rollback.sql
-- Rollback Wave 20A: Remove Company Tax Profile & ZATCA Phase 1 Columns

ALTER TABLE public.company_profile
    DROP CONSTRAINT IF EXISTS chk_company_profile_vat_rate_valid;

ALTER TABLE public.company_profile
    DROP COLUMN IF EXISTS default_vat_rate,
    DROP COLUMN IF EXISTS vat_enabled,
    DROP COLUMN IF EXISTS commercial_register,
    DROP COLUMN IF EXISTS tax_number;
