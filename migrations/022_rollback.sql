-- migrations/022_rollback.sql
-- Rollback for Wave 10C: Per-Tenant Webhook HMAC Configs
BEGIN;

DROP FUNCTION IF EXISTS marketing.fn_resolve_webhook_config(VARCHAR);
DROP TABLE IF EXISTS marketing.tenant_webhook_configs;

COMMIT;