-- migrations/006_dba_fk_integrity_hardening.sql
-- DBA & CPA Audit Step 3: Enforce missing FKs and replace CASCADE with RESTRICT
-- Idempotent, safe for empty or clean production databases (No Runtime DDL)

DO $$
BEGIN
    -- 1. Enforce FK: inventory_transactions.warehouse_id -> warehouses.id (RESTRICT)
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'inventory_transactions_warehouse_id_fkey'
          AND conrelid = 'public.inventory_transactions'::regclass
    ) THEN
        ALTER TABLE public.inventory_transactions
            ADD CONSTRAINT inventory_transactions_warehouse_id_fkey
            FOREIGN KEY (warehouse_id)
            REFERENCES public.warehouses(id)
            ON DELETE RESTRICT;
    END IF;

    -- 2. Enforce FK: employee_advances.employee_id -> employees.id (RESTRICT)
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'employee_advances_employee_id_fkey'
          AND conrelid = 'public.employee_advances'::regclass
    ) THEN
        ALTER TABLE public.employee_advances
            ADD CONSTRAINT employee_advances_employee_id_fkey
            FOREIGN KEY (employee_id)
            REFERENCES public.employees(id)
            ON DELETE RESTRICT;
    END IF;

    -- 3. Harden FK: warehouse_stock.warehouse_id -> warehouses.id (CASCADE -> RESTRICT)
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'warehouse_stock_warehouse_id_fkey'
          AND conrelid = 'public.warehouse_stock'::regclass
          AND confdeltype <> 'r'
    ) THEN
        ALTER TABLE public.warehouse_stock
            DROP CONSTRAINT warehouse_stock_warehouse_id_fkey;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'warehouse_stock_warehouse_id_fkey'
          AND conrelid = 'public.warehouse_stock'::regclass
    ) THEN
        ALTER TABLE public.warehouse_stock
            ADD CONSTRAINT warehouse_stock_warehouse_id_fkey
            FOREIGN KEY (warehouse_id)
            REFERENCES public.warehouses(id)
            ON DELETE RESTRICT;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_inventory_transactions_warehouse_id
    ON public.inventory_transactions (warehouse_id);

CREATE INDEX IF NOT EXISTS idx_employee_advances_employee_id
    ON public.employee_advances (employee_id);
