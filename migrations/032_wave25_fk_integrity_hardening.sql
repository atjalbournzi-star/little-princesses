-- migrations/032_wave25_fk_integrity_hardening.sql
-- Wave 25: Pillar 3 Referential Integrity Hardening (14 Validated FKs + 10 Leading B-Tree Indexes)
-- 100% Idempotent & Compatible with PostgreSQL 15 (CI Gate 7) and PostgreSQL 17.6 (Supabase)
-- Note: 4 FKs already have leading indexes (idx_inv_txns_variant_id, idx_order_items_variant_id,
--       idx_cmt_prod_order_id, idx_tailor_commissions_po_id)  zero duplicate indexes created.

-- 1. Leading B-Tree Indexes for newly constrained FK columns (10 indexes)
CREATE INDEX IF NOT EXISTS idx_fk_w25_orders_variant_id
    ON public.orders (variant_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_orders_exchange_ref
    ON public.orders (exchange_ref_order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_order_stages_order_id
    ON public.order_stages (order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_order_stages_order_item_id
    ON public.order_stages (order_item_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_po_customer_id
    ON public.production_orders (customer_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_po_variant_id
    ON public.production_orders (variant_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_custody_order_item
    ON public.customer_material_custody (order_item_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_measurements_product_id
    ON public.measurements (product_id);
CREATE INDEX IF NOT EXISTS idx_fk_w25_payroll_items_payment_id
    ON public.payroll_items (payment_id);

DO $$
BEGIN
    IF to_regclass('marketing.comments') IS NOT NULL THEN
        EXECUTE 'ALTER TABLE marketing.comments ALTER COLUMN parent_comment_id DROP DEFAULT';
        EXECUTE 'UPDATE marketing.comments SET parent_comment_id = NULL WHERE length(parent_comment_id) = 0';
        EXECUTE 'CREATE INDEX IF NOT EXISTS idx_fk_w25_mkt_comments_parent_id ON marketing.comments (parent_comment_id)';
    END IF;
END $$;

-- 2. Add & Validate 14 Foreign Keys (NOT VALID -> VALIDATE CONSTRAINT, idempotent)
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('public',    'inventory_transactions',    'fk_w25_inv_txns_variant',        'variant_id',            'public.product_variants(id)',     'ON DELETE SET NULL'),
            ('public',    'order_items',               'fk_w25_order_items_variant',     'variant_id',            'public.product_variants(id)',     'ON DELETE SET NULL'),
            ('public',    'orders',                    'fk_w25_orders_variant',          'variant_id',            'public.product_variants(id)',     'ON DELETE SET NULL'),
            ('public',    'orders',                    'fk_w25_orders_exchange_ref',     'exchange_ref_order_id', 'public.orders(id)',               'ON DELETE SET NULL'),
            ('public',    'order_stages',              'fk_w25_order_stages_order',      'order_id',              'public.orders(id)',               'ON DELETE CASCADE'),
            ('public',    'order_stages',              'fk_w25_order_stages_order_item', 'order_item_id',         'public.order_items(id)',          'ON DELETE CASCADE'),
            ('public',    'production_orders',         'fk_w25_po_customer',             'customer_id',           'public.customers(id)',            'ON DELETE SET NULL'),
            ('public',    'production_orders',         'fk_w25_po_variant',              'variant_id',            'public.product_variants(id)',     'ON DELETE SET NULL'),
            ('public',    'customer_material_custody', 'fk_w25_custody_order_item',      'order_item_id',         'public.order_items(id)',          'ON DELETE SET NULL'),
            ('public',    'customer_material_custody', 'fk_w25_custody_prod_order',      'production_order_id',   'public.production_orders(id)',    'ON DELETE SET NULL'),
            ('public',    'measurements',              'fk_w25_measurements_product',    'product_id',            'public.products(id)',             'ON DELETE SET NULL'),
            ('public',    'payroll_items',             'fk_w25_payroll_items_payment',   'payment_id',            'public.payments(id)',             'ON DELETE SET NULL'),
            ('public',    'tailor_commissions',        'fk_w25_tailor_comm_prod_order',  'production_order_id',   'public.production_orders(id)',    'ON DELETE SET NULL'),
            ('marketing', 'comments',                  'fk_w25_mkt_comments_parent',     'parent_comment_id',     'marketing.comments(comment_id)',  'ON DELETE SET NULL')
        ) AS t(sch, tbl, cname, col, ref_target, del_action)
    LOOP
        IF to_regclass(format('%I.%I', rec.sch, rec.tbl)) IS NOT NULL
           AND NOT EXISTS (
               SELECT 1 FROM pg_constraint c
               JOIN pg_class cl ON cl.oid = c.conrelid
               JOIN pg_namespace ns ON ns.oid = cl.relnamespace
               WHERE ns.nspname = rec.sch AND cl.relname = rec.tbl AND c.conname = rec.cname
           )
        THEN
            EXECUTE format(
                'ALTER TABLE %I.%I ADD CONSTRAINT %I FOREIGN KEY (%I) REFERENCES %s %s NOT VALID',
                rec.sch, rec.tbl, rec.cname, rec.col, rec.ref_target, rec.del_action
            );
            EXECUTE format(
                'ALTER TABLE %I.%I VALIDATE CONSTRAINT %I',
                rec.sch, rec.tbl, rec.cname
            );
        END IF;
    END LOOP;
END $$;
