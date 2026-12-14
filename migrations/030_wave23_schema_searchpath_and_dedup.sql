-- migrations/030_wave23_schema_searchpath_and_dedup.sql
-- Wave 23: Pillar 1 Schema Security & Index Hygiene (PG15 CI & PG17 Supabase compatible)
-- 1) Pin search_path = public, pg_temp on all project functions/procedures across public, marketing, studio (CVE-2018-1058)
-- 2) Pin search_path = public, pg_temp on lp_app_tenant role
-- 3) Drop 3 exact duplicate B-Tree indexes superseded by Wave 22 leading FK indexes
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
          AND NOT EXISTS (
              SELECT 1 FROM unnest(COALESCE(p.proconfig, ARRAY[]::text[])) cfg
              WHERE cfg LIKE 'search_path=%'
          )
    LOOP
        EXECUTE format(
            'ALTER %s %I.%I(%s) SET search_path = public, pg_temp;',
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
        ALTER ROLE lp_app_tenant SET search_path = public, pg_temp;
    END IF;
END $$;

-- Drop exact duplicate B-Tree indexes superseded by idx_fk_w22_*
DROP INDEX IF EXISTS public.idx_cmt_order_id;
DROP INDEX IF EXISTS public.idx_cmt_customer_id;
DROP INDEX IF EXISTS public.idx_fitting_alterations_order_id;

COMMIT;