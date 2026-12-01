-- migrations/004_rollback.sql
-- Safe Rollback for 004_isolate_studio_and_marketing_schemas.sql

BEGIN;

DO $$
DECLARE
    tbl TEXT;
    marketing_tables TEXT[] := ARRAY[
        'marketing_platforms',
        'capability_matrix',
        'raw_platform_events',
        'campaigns',
        'content',
        'content_metrics',
        'comments',
        'conversations',
        'messages',
        'customer_platform_mappings',
        'ai_scoring_weights',
        'ai_comment_nlp',
        'ai_conversation_intent',
        'ai_daily_briefs',
        'ai_recommendations',
        'attribution_records'
    ];
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'studio' AND table_name = 'garment_measurements_studio'
    ) THEN
        ALTER TABLE studio.garment_measurements_studio SET SCHEMA public;
    END IF;

    FOREACH tbl IN ARRAY marketing_tables LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'marketing' AND table_name = tbl
        ) THEN
            EXECUTE format('ALTER TABLE marketing.%I SET SCHEMA public;', tbl);
        END IF;
    END LOOP;
END $$;

COMMIT;
