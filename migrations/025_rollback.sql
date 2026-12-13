-- migrations/025_rollback.sql
-- Rollback for Wave 19A: Deterministic Local-First Outbox & Node Sync State
BEGIN;

DROP TABLE IF EXISTS public.sync_outbox;
DROP TABLE IF EXISTS public.sync_applied_events;
DROP TABLE IF EXISTS public.sync_node_state;

COMMIT;
