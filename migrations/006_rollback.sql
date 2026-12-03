-- migrations/006_rollback.sql
-- Rollback for 006_dba_fk_integrity_hardening.sql

DROP INDEX IF EXISTS public.idx_inventory_transactions_warehouse_id;
DROP INDEX IF EXISTS public.idx_employee_advances_employee_id;

ALTER TABLE public.inventory_transactions
    DROP CONSTRAINT IF EXISTS inventory_transactions_warehouse_id_fkey;

ALTER TABLE public.employee_advances
    DROP CONSTRAINT IF EXISTS employee_advances_employee_id_fkey;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'warehouse_stock_warehouse_id_fkey'
          AND conrelid = 'public.warehouse_stock'::regclass
          AND confdeltype = 'r'
    ) THEN
        ALTER TABLE public.warehouse_stock
            DROP CONSTRAINT warehouse_stock_warehouse_id_fkey;
        ALTER TABLE public.warehouse_stock
            ADD CONSTRAINT warehouse_stock_warehouse_id_fkey
            FOREIGN KEY (warehouse_id)
            REFERENCES public.warehouses(id)
            ON DELETE CASCADE;
    END IF;
END $$;
