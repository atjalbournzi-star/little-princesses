-- migrations/004_isolate_studio_and_marketing_schemas.sql
-- Phase 3: Isolate measurement-studio (schema: studio) and marketing-growth (schema: marketing)
-- Idempotent & non-breaking migration with explicit rollback (004_rollback.sql).

BEGIN;

CREATE SCHEMA IF NOT EXISTS studio;
CREATE SCHEMA IF NOT EXISTS marketing;

-- 1. Studio Isolation: drop hard FK to public.customers and move garment_measurements_studio -> studio
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'garment_measurements_studio'
    ) THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'studio' AND table_name = 'garment_measurements_studio'
        ) THEN
            ALTER TABLE public.garment_measurements_studio
                DROP CONSTRAINT IF EXISTS garment_measurements_studio_customer_id_fkey;
            ALTER TABLE public.garment_measurements_studio SET SCHEMA studio;
        ELSE
            DELETE FROM public.garment_measurements_studio p
            WHERE EXISTS (SELECT 1 FROM studio.garment_measurements_studio s WHERE s.id = p.id);
            DROP TABLE public.garment_measurements_studio;
        END IF;
    END IF;
END $$;

ALTER TABLE studio.garment_measurements_studio
    ADD COLUMN IF NOT EXISTS image_data TEXT;
ALTER TABLE studio.garment_measurements_studio
    ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE studio.garment_measurements_studio
    ADD COLUMN IF NOT EXISTS image_storage_path TEXT;

-- 2. Marketing Isolation: drop cross-schema FKs to public.products & public.customers
--    and move all 16 marketing tables -> marketing schema (preserving intra-marketing FKs)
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
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'campaigns') THEN
        ALTER TABLE public.campaigns DROP CONSTRAINT IF EXISTS campaigns_product_id_fkey;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'content') THEN
        ALTER TABLE public.content DROP CONSTRAINT IF EXISTS content_product_id_fkey;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'comments') THEN
        ALTER TABLE public.comments DROP CONSTRAINT IF EXISTS comments_customer_id_fkey;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'conversations') THEN
        ALTER TABLE public.conversations DROP CONSTRAINT IF EXISTS conversations_customer_id_fkey;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'customer_platform_mappings') THEN
        ALTER TABLE public.customer_platform_mappings DROP CONSTRAINT IF EXISTS customer_platform_mappings_customer_id_fkey;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'ai_conversation_intent') THEN
        ALTER TABLE public.ai_conversation_intent DROP CONSTRAINT IF EXISTS ai_conversation_intent_customer_id_fkey;
    END IF;

    FOREACH tbl IN ARRAY marketing_tables LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = tbl
        ) AND NOT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'marketing' AND table_name = tbl
        ) THEN
            EXECUTE format('ALTER TABLE public.%I SET SCHEMA marketing;', tbl);
        END IF;
    END LOOP;
END $$;

-- 3. Add reference snapshot columns so marketing-growth never LEFT JOINs public.products/customers
ALTER TABLE marketing.campaigns
    ADD COLUMN IF NOT EXISTS product_name_snapshot VARCHAR(255);
ALTER TABLE marketing.content
    ADD COLUMN IF NOT EXISTS product_name_snapshot VARCHAR(255);
ALTER TABLE marketing.comments
    ADD COLUMN IF NOT EXISTS customer_name_snapshot VARCHAR(255);
ALTER TABLE marketing.conversations
    ADD COLUMN IF NOT EXISTS customer_name_snapshot VARCHAR(255);
ALTER TABLE marketing.conversations
    ADD COLUMN IF NOT EXISTS customer_phone_snapshot VARCHAR(50);

-- 4. Ensure idempotency_key unique index exists on marketing.raw_platform_events
CREATE UNIQUE INDEX IF NOT EXISTS idx_marketing_raw_events_idempotency
    ON marketing.raw_platform_events (idempotency_key)
    WHERE idempotency_key IS NOT NULL;

COMMIT;
