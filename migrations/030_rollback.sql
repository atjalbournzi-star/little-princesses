-- migrations/030_rollback.sql
-- Reversible Rollback for Wave 23 Schema Security & Index Deduplication
BEGIN;

DO $$
DECLARE
    fn RECORD;
BEGIN
    FOR fn IN
        SELECT n.nspname, p.proname, p.prokind,
               pg_get_function_identity_arguments(p.oid) AS args
        FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND p.prokind IN ('f', 'p')
          AND NOT EXISTS (
              SELECT 1 FROM pg_depend d
              WHERE d.objid = p.oid AND d.deptype = 'e'
          )
          AND COALESCE(p.proconfig, ARRAY[]::text[]) @> ARRAY['search_path=public, pg_temp']
    LOOP
        EXECUTE format(
            'ALTER %s %I.%I(%s) RESET search_path;',
            CASE WHEN fn.prokind = 'p' THEN 'PROCEDURE' ELSE 'FUNCTION' END,
            fn.nspname,
            fn.proname,
            fn.args
        );
    END LOOP;
END $$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        ALTER ROLE lp_app_tenant RESET search_path;
    END IF;
END $$;

DO $$
BEGIN
    IF to_regclass('public.customer_material_custody') IS NOT NULL THEN
        CREATE INDEX IF NOT EXISTS idx_cmt_order_id ON public.customer_material_custody (order_id);
        CREATE INDEX IF NOT EXISTS idx_cmt_customer_id ON public.customer_material_custody (customer_id);
    END IF;
    IF to_regclass('public.fitting_alterations') IS NOT NULL THEN
        CREATE INDEX IF NOT EXISTS idx_fitting_alterations_order_id ON public.fitting_alterations (order_id);
    END IF;
END $$;

COMMIT;