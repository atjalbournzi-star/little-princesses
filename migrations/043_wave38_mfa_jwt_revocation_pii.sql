-- migrations/043_wave38_mfa_jwt_revocation_pii.sql
-- Wave 38 (SEC6 / SOC 2): TOTP MFA Columns, DB-Backed Replay Guard, Token Version & Revoked JWT Ledger
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'mfa_enabled'
    ) THEN
        ALTER TABLE public.users ADD COLUMN mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'mfa_secret_enc'
    ) THEN
        ALTER TABLE public.users ADD COLUMN mfa_secret_enc TEXT;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'mfa_backup_codes_hash'
    ) THEN
        ALTER TABLE public.users ADD COLUMN mfa_backup_codes_hash JSONB;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'mfa_last_used_step'
    ) THEN
        ALTER TABLE public.users ADD COLUMN mfa_last_used_step BIGINT;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'token_version'
    ) THEN
        ALTER TABLE public.users ADD COLUMN token_version INT NOT NULL DEFAULT 1;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'chk_w38_users_token_version_pos'
          AND conrelid = 'public.users'::regclass
    ) THEN
        ALTER TABLE public.users
            ADD CONSTRAINT chk_w38_users_token_version_pos CHECK (token_version >= 1);
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.revoked_tokens (
    jti VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    user_id VARCHAR(64) REFERENCES public.users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason VARCHAR(64) NOT NULL DEFAULT 'LOGOUT'
);

CREATE INDEX IF NOT EXISTS idx_w38_revoked_tokens_tenant_exp
    ON public.revoked_tokens (tenant_id, expires_at);

CREATE INDEX IF NOT EXISTS idx_fk_w38_revoked_tokens_user_id
    ON public.revoked_tokens (user_id);

CREATE INDEX IF NOT EXISTS idx_w38_revoked_tokens_expires_at
    ON public.revoked_tokens (expires_at);

ALTER TABLE public.revoked_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.revoked_tokens FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL PRIVILEGES ON TABLE public.revoked_tokens FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated', 'lp_readonly_reporting'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.revoked_tokens FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.revoked_tokens TO lp_app_tenant;
        DROP POLICY IF EXISTS lp_tenant_isolation ON public.revoked_tokens;
        CREATE POLICY lp_tenant_isolation ON public.revoked_tokens
            FOR ALL TO lp_app_tenant
            USING (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true))
            WITH CHECK (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true));
    END IF;
END
$$;
