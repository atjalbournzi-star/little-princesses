-- migrations/027_wave20a_company_tax_profile.sql
-- Wave 20A: Company Tax Profile & ZATCA Phase 1 Readiness Columns

ALTER TABLE public.company_profile
    ADD COLUMN IF NOT EXISTS tax_number VARCHAR(30) DEFAULT '',
    ADD COLUMN IF NOT EXISTS commercial_register VARCHAR(50) DEFAULT '',
    ADD COLUMN IF NOT EXISTS vat_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS default_vat_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.1500;

ALTER TABLE public.company_profile
    DROP CONSTRAINT IF EXISTS chk_company_profile_vat_rate_valid;

ALTER TABLE public.company_profile
    ADD CONSTRAINT chk_company_profile_vat_rate_valid
    CHECK (default_vat_rate >= 0.0000 AND default_vat_rate <= 1.0000);
