-- migrations/032_rollback.sql
-- Symmetric rollback for Wave 25 (PG15 Gate 7 & PG17.6 compatible)

DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('marketing', 'comments',                  'fk_w25_mkt_comments_parent'),
            ('public',    'tailor_commissions',        'fk_w25_tailor_comm_prod_order'),
            ('public',    'payroll_items',             'fk_w25_payroll_items_payment'),
            ('public',    'measurements',              'fk_w25_measurements_product'),
            ('public',    'customer_material_custody', 'fk_w25_custody_prod_order'),
            ('public',    'customer_material_custody', 'fk_w25_custody_order_item'),
            ('public',    'production_orders',         'fk_w25_po_variant'),
            ('public',    'production_orders',         'fk_w25_po_customer'),
            ('public',    'order_stages',              'fk_w25_order_stages_order_item'),
            ('public',    'order_stages',              'fk_w25_order_stages_order'),
            ('public',    'orders',                    'fk_w25_orders_exchange_ref'),
            ('public',    'orders',                    'fk_w25_orders_variant'),
            ('public',    'order_items',               'fk_w25_order_items_variant'),
            ('public',    'inventory_transactions',    'fk_w25_inv_txns_variant')
        ) AS t(sch, tbl, cname)
    LOOP
        IF to_regclass(format('%I.%I', rec.sch, rec.tbl)) IS NOT NULL THEN
            EXECUTE format('ALTER TABLE %I.%I DROP CONSTRAINT IF EXISTS %I', rec.sch, rec.tbl, rec.cname);
        END IF;
    END LOOP;
END $$;

DO $rb$
BEGIN
    IF to_regclass('marketing.comments') IS NOT NULL THEN
        EXECUTE $sql$ALTER TABLE marketing.comments ALTER COLUMN parent_comment_id SET DEFAULT ''$sql$;
    END IF;
END $rb$;

DROP INDEX IF EXISTS marketing.idx_fk_w25_mkt_comments_parent_id;
DROP INDEX IF EXISTS public.idx_fk_w25_payroll_items_payment_id;
DROP INDEX IF EXISTS public.idx_fk_w25_measurements_product_id;
DROP INDEX IF EXISTS public.idx_fk_w25_custody_order_item;
DROP INDEX IF EXISTS public.idx_fk_w25_po_variant_id;
DROP INDEX IF EXISTS public.idx_fk_w25_po_customer_id;
DROP INDEX IF EXISTS public.idx_fk_w25_order_stages_order_item_id;
DROP INDEX IF EXISTS public.idx_fk_w25_order_stages_order_id;
DROP INDEX IF EXISTS public.idx_fk_w25_orders_exchange_ref;
DROP INDEX IF EXISTS public.idx_fk_w25_orders_variant_id;
