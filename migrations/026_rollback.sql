-- migrations/026_rollback.sql
-- Rollback for Wave 19B: Cloud-to-Local Safe Inbox
BEGIN;

DROP TABLE IF EXISTS public.sync_cloud_inbox;

COMMIT;