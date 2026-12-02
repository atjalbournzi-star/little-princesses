-- migrations/005_seed_marketing_defaults.sql
-- Seed default marketing platforms, capability matrix, AI scoring weights,
-- attribution idempotency/facts tables (marketing schema), and public.orders.campaign_id
-- Strictly idempotent (ON CONFLICT DO NOTHING / IF NOT EXISTS) & zero cross-schema FKs.

BEGIN;

-- 1. Seed default marketing platforms (editable initial state)
INSERT INTO marketing.marketing_platforms (platform_id, platform_name, platform_type, status, permissions, webhook_status)
VALUES
    ('inst_01', 'Instagram', 'social', 'disconnected', '["posts","reels","stories","comments","messages","insights","ads"]'::jsonb, 'inactive'),
    ('fb_01', 'Facebook', 'social', 'disconnected', '["posts","stories","comments","messages","insights","ads"]'::jsonb, 'inactive'),
    ('wa_01', 'WhatsApp Business', 'messaging', 'disconnected', '["messages","webhooks"]'::jsonb, 'inactive'),
    ('tt_01', 'TikTok', 'social', 'disconnected', '["videos","reels","comments","insights","ads"]'::jsonb, 'inactive')
ON CONFLICT DO NOTHING;

-- 2. Seed capability matrix for core platforms
INSERT INTO marketing.capability_matrix (platform, posts, reels, stories, comments, messages, insights, ads, audience, webhooks, notes)
VALUES
    ('Instagram', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'دعم الحملات والمنشورات والريلز والتعليقات والرسائل والتحليلات'),
    ('Facebook', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'دعم الحملات والمنشورات والصفحات والتعليقات والرسائل'),
    ('WhatsApp Business', 0, 0, 0, 0, 1, 0, 0, 0, 1, 'دعم الرسائل الفورية واستقبال إشعارات Webhooks'),
    ('TikTok', 0, 1, 0, 1, 0, 1, 1, 0, 1, 'دعم الحملات الإعلانية والريلز والتعليقات والتحليلات')
ON CONFLICT (platform) DO NOTHING;

-- 3. Seed default AI scoring weights (engagement quality + intent thresholds)
INSERT INTO marketing.ai_scoring_weights (weight_name, value, category)
VALUES
    ('like', 1.0000, 'engagement_quality'),
    ('comment', 3.0000, 'engagement_quality'),
    ('save', 4.0000, 'engagement_quality'),
    ('share', 5.0000, 'engagement_quality'),
    ('profile_visit', 2.0000, 'engagement_quality'),
    ('message', 4.0000, 'engagement_quality'),
    ('lead', 8.0000, 'engagement_quality'),
    ('order', 15.0000, 'engagement_quality'),
    ('hot_lead_min', 90.0000, 'intent_thresholds'),
    ('high_intent_min', 70.0000, 'intent_thresholds'),
    ('med_intent_min', 40.0000, 'intent_thresholds'),
    ('low_intent_min', 20.0000, 'intent_thresholds')
ON CONFLICT (weight_name) DO NOTHING;

-- 4. Reference-only campaign_id on public.orders (zero cross-schema FK)
ALTER TABLE public.orders
    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_orders_campaign_id
    ON public.orders (campaign_id)
    WHERE campaign_id IS NOT NULL;

-- 5. Attribution uniqueness & isolated idempotency/facts inside marketing schema
CREATE UNIQUE INDEX IF NOT EXISTS idx_marketing_attribution_camp_model
    ON marketing.attribution_records (campaign_id, model_type);

CREATE TABLE IF NOT EXISTS marketing.attribution_order_facts (
    order_id VARCHAR(64) PRIMARY KEY,
    order_no VARCHAR(64) DEFAULT '',
    campaign_id VARCHAR(64) NOT NULL REFERENCES marketing.campaigns(campaign_id) ON DELETE CASCADE,
    customer_id VARCHAR(64),
    attributed_revenue NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    currency VARCHAR(16) NOT NULL DEFAULT 'YER',
    event_status VARCHAR(32) NOT NULL DEFAULT 'order_created',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_marketing_attr_facts_camp
    ON marketing.attribution_order_facts (campaign_id);

CREATE TABLE IF NOT EXISTS marketing.attribution_sync_log (
    idempotency_key VARCHAR(128) PRIMARY KEY,
    request_hash VARCHAR(64) NOT NULL,
    status_code INT NOT NULL DEFAULT 200,
    response_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMIT;
