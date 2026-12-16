-- migrations/043_rollback.sql
-- Rollback Wave 38 (SEC6 / SOC 2): Revoked Tokens Table & MFA/Token Version Columns on Users
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TABLE IF EXISTS public.revoked_tokens;

ALTER TABLE public.users DROP CONSTRAINT IF EXISTS chk_w38_users_token_version_pos;
ALTER TABLE public.users DROP COLUMN IF EXISTS token_version;
ALTER TABLE public.users DROP COLUMN IF EXISTS mfa_last_used_step;
ALTER TABLE public.users DROP COLUMN IF EXISTS mfa_backup_codes_hash;
ALTER TABLE public.users DROP COLUMN IF EXISTS mfa_secret_enc;
ALTER TABLE public.users DROP COLUMN IF EXISTS mfa_enabled;
