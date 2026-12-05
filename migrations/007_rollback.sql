-- migrations/007_rollback.sql
-- Safe Rollback for Migration 007 (keeps precision upgrades non-destructive)

DROP INDEX IF EXISTS public.uq_journal_entries_active_doc_ref;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'purchases_warehouse_id_fkey'
          AND conrelid = 'public.purchases'::regclass
    ) THEN
        ALTER TABLE public.purchases DROP CONSTRAINT purchases_warehouse_id_fkey;
        ALTER TABLE public.purchases
            ADD CONSTRAINT purchases_warehouse_id_fkey
            FOREIGN KEY (warehouse_id) REFERENCES public.warehouses(id);
    END IF;
END $$;

CREATE OR REPLACE FUNCTION public.fn_guard_journal_entry_balance()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_entry_ids text[] := ARRAY[]::text[];
    v_eid text;
    v_status text;
    v_entry_no text;
    v_count int;
    v_deb numeric;
    v_crd numeric;
    v_deb_base numeric;
    v_crd_base numeric;
BEGIN
    IF TG_TABLE_NAME = 'journal_entry_lines' THEN
        IF TG_OP = 'INSERT' THEN v_entry_ids := ARRAY[NEW.entry_id];
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.entry_id IS DISTINCT FROM OLD.entry_id THEN v_entry_ids := ARRAY[NEW.entry_id, OLD.entry_id];
            ELSE v_entry_ids := ARRAY[NEW.entry_id]; END IF;
        ELSIF TG_OP = 'DELETE' THEN v_entry_ids := ARRAY[OLD.entry_id]; END IF;
    ELSIF TG_TABLE_NAME = 'journal_entries' THEN
        v_entry_ids := ARRAY[NEW.id];
    END IF;

    FOREACH v_eid IN ARRAY v_entry_ids LOOP
        IF v_eid IS NULL THEN CONTINUE; END IF;
        SELECT status, entry_no INTO v_status, v_entry_no FROM public.journal_entries WHERE id = v_eid;
        IF NOT FOUND THEN CONTINUE; END IF;
        IF v_status IS NULL OR v_status NOT IN ('Draft', 'Cancelled') THEN
            SELECT COUNT(*), COALESCE(SUM(debit),0), COALESCE(SUM(credit),0), COALESCE(SUM(debit_base),0), COALESCE(SUM(credit_base),0)
            INTO v_count, v_deb, v_crd, v_deb_base, v_crd_base
            FROM public.journal_entry_lines WHERE entry_id = v_eid;
            IF v_count < 2 THEN RAISE EXCEPTION 'Double-Entry Guard: < 2 lines' USING ERRCODE = 'check_violation'; END IF;
            IF ABS(v_deb - v_crd) > 0.001 THEN RAISE EXCEPTION 'Double-Entry Guard: unbalanced' USING ERRCODE = 'check_violation'; END IF;
            IF ABS(v_deb_base - v_crd_base) > 0.001 THEN RAISE EXCEPTION 'Double-Entry Guard: unbalanced base' USING ERRCODE = 'check_violation'; END IF;
        END IF;
    END LOOP;
    RETURN NULL;
END;
$function$;
