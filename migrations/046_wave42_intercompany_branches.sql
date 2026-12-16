-- migrations/046_wave42_intercompany_branches.sql
-- Wave 42 (IC1): Multi-Branch Ledger, Intercompany Transfers & Consolidation Foundation (2x Idempotent)

SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.branches (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01'),
    code VARCHAR(50) NOT NULL,
    name VARCHAR(150) NOT NULL,
    name_en VARCHAR(150),
    country_code VARCHAR(8) NOT NULL DEFAULT 'YE',
    city VARCHAR(100),
    default_currency VARCHAR(3) NOT NULL DEFAULT 'YER',
    is_main BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_w42_branches_tenant_code UNIQUE (tenant_id, code),
    CONSTRAINT chk_w42_branches_currency_len CHECK (char_length(default_currency) = 3),
    CONSTRAINT fk_w42_branches_tenant FOREIGN KEY (tenant_id) REFERENCES public.tenants(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_branches_created_by FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_fk_w42_branches_created_by ON public.branches (created_by);
CREATE UNIQUE INDEX IF NOT EXISTS uq_w42_branches_one_main_per_tenant ON public.branches (tenant_id) WHERE is_main = TRUE;

ALTER TABLE public.journal_entries ADD COLUMN IF NOT EXISTS branch_id VARCHAR(64);
ALTER TABLE public.journal_entry_lines ADD COLUMN IF NOT EXISTS branch_id VARCHAR(64);
ALTER TABLE public.warehouses ADD COLUMN IF NOT EXISTS branch_id VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_fk_w42_je_branch_id ON public.journal_entries (branch_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_jel_branch_id ON public.journal_entry_lines (branch_id);
CREATE INDEX IF NOT EXISTS idx_w42_jel_tenant_branch_acct ON public.journal_entry_lines (tenant_id, branch_id, account_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_warehouses_branch_id ON public.warehouses (branch_id);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_w42_je_branch_id') THEN
        ALTER TABLE public.journal_entries
            ADD CONSTRAINT fk_w42_je_branch_id FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE RESTRICT NOT VALID;
        ALTER TABLE public.journal_entries VALIDATE CONSTRAINT fk_w42_je_branch_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_w42_jel_branch_id') THEN
        ALTER TABLE public.journal_entry_lines
            ADD CONSTRAINT fk_w42_jel_branch_id FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE RESTRICT NOT VALID;
        ALTER TABLE public.journal_entry_lines VALIDATE CONSTRAINT fk_w42_jel_branch_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_w42_warehouses_branch_id') THEN
        ALTER TABLE public.warehouses
            ADD CONSTRAINT fk_w42_warehouses_branch_id FOREIGN KEY (branch_id) REFERENCES public.branches(id) ON DELETE RESTRICT NOT VALID;
        ALTER TABLE public.warehouses VALIDATE CONSTRAINT fk_w42_warehouses_branch_id;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.intercompany_transfers (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01'),
    transfer_no VARCHAR(50) NOT NULL,
    transfer_type VARCHAR(20) NOT NULL DEFAULT 'CASH',
    transfer_date DATE NOT NULL DEFAULT CURRENT_DATE,
    from_branch_id VARCHAR(64) NOT NULL,
    to_branch_id VARCHAR(64) NOT NULL,
    from_account_id VARCHAR(64) NOT NULL,
    to_account_id VARCHAR(64) NOT NULL,
    due_from_account_id VARCHAR(64) NOT NULL,
    due_to_account_id VARCHAR(64) NOT NULL,
    amount NUMERIC(18,4) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'YER',
    exchange_rate NUMERIC(12,6) NOT NULL DEFAULT 1.000000,
    base_amount NUMERIC(18,4) NOT NULL,
    from_jv_id VARCHAR(64),
    to_jv_id VARCHAR(64),
    reversal_from_jv_id VARCHAR(64),
    reversal_to_jv_id VARCHAR(64),
    status VARCHAR(20) NOT NULL DEFAULT 'Posted',
    eliminated_flag BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT,
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_w42_ict_tenant_no UNIQUE (tenant_id, transfer_no),
    CONSTRAINT chk_w42_ict_diff_branches CHECK (from_branch_id <> to_branch_id),
    CONSTRAINT chk_w42_ict_amounts_pos CHECK (amount > 0 AND base_amount > 0 AND exchange_rate > 0),
    CONSTRAINT chk_w42_ict_type CHECK (transfer_type IN ('CASH', 'INVENTORY', 'EXPENSE_RECHARGE')),
    CONSTRAINT chk_w42_ict_status CHECK (status IN ('Posted', 'Reversed')),
    CONSTRAINT fk_w42_ict_tenant FOREIGN KEY (tenant_id) REFERENCES public.tenants(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_from_branch FOREIGN KEY (from_branch_id) REFERENCES public.branches(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_to_branch FOREIGN KEY (to_branch_id) REFERENCES public.branches(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_from_acct FOREIGN KEY (from_account_id) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_to_acct FOREIGN KEY (to_account_id) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_due_from_acct FOREIGN KEY (due_from_account_id) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_due_to_acct FOREIGN KEY (due_to_account_id) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_from_jv FOREIGN KEY (from_jv_id) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_to_jv FOREIGN KEY (to_jv_id) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_rev_from_jv FOREIGN KEY (reversal_from_jv_id) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_rev_to_jv FOREIGN KEY (reversal_to_jv_id) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    CONSTRAINT fk_w42_ict_created_by FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_from_branch ON public.intercompany_transfers (from_branch_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_to_branch ON public.intercompany_transfers (to_branch_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_from_acct ON public.intercompany_transfers (from_account_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_to_acct ON public.intercompany_transfers (to_account_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_due_from_acct ON public.intercompany_transfers (due_from_account_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_due_to_acct ON public.intercompany_transfers (due_to_account_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_from_jv ON public.intercompany_transfers (from_jv_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_to_jv ON public.intercompany_transfers (to_jv_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_rev_from_jv ON public.intercompany_transfers (reversal_from_jv_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_rev_to_jv ON public.intercompany_transfers (reversal_to_jv_id);
CREATE INDEX IF NOT EXISTS idx_fk_w42_ict_created_by ON public.intercompany_transfers (created_by);

CREATE OR REPLACE FUNCTION public.fn_guard_intercompany_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'INTERCOMPANY_IMMUTABLE: physical deletion of intercompany transfers is prohibited'
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF OLD.status = 'Reversed' THEN
            RAISE EXCEPTION 'INTERCOMPANY_IMMUTABLE: reversed intercompany transfer cannot be modified'
                USING ERRCODE = 'restrict_violation';
        END IF;
        IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
           OR NEW.transfer_no IS DISTINCT FROM OLD.transfer_no
           OR NEW.from_branch_id IS DISTINCT FROM OLD.from_branch_id
           OR NEW.to_branch_id IS DISTINCT FROM OLD.to_branch_id
           OR NEW.amount IS DISTINCT FROM OLD.amount OR NEW.base_amount IS DISTINCT FROM OLD.base_amount
           OR NEW.from_jv_id IS DISTINCT FROM OLD.from_jv_id OR NEW.to_jv_id IS DISTINCT FROM OLD.to_jv_id THEN
            RAISE EXCEPTION 'INTERCOMPANY_IMMUTABLE: financial fields of posted intercompany transfer are immutable'
                USING ERRCODE = 'restrict_violation';
        END IF;
        NEW.updated_at := CURRENT_TIMESTAMP;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_intercompany_immutability ON public.intercompany_transfers;
CREATE TRIGGER trg_guard_intercompany_immutability
    BEFORE UPDATE OR DELETE ON public.intercompany_transfers
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_intercompany_immutability();

DO $$
DECLARE
    v_t RECORD;
    v_br_id TEXT;
    v_curr TEXT;
    v_p1 TEXT;
    v_p2 TEXT;
    v_id_110 TEXT;
    v_id_207 TEXT;
    v_tbl TEXT;
    v_role TEXT;
BEGIN
    FOR v_t IN SELECT id, COALESCE(NULLIF(currency, ''), 'YER') AS curr FROM public.tenants LOOP
        v_br_id := CASE WHEN v_t.id = 'TENANT-01' THEN 'BR-MAIN' ELSE 'BR-MAIN-' || v_t.id END;
        INSERT INTO public.branches (id, tenant_id, code, name, name_en, country_code, city, default_currency, is_main, is_active)
        VALUES (v_br_id, v_t.id, 'BR-MAIN', 'الفرع الرئيسي', 'Main Branch', 'YE', 'صنعاء', v_t.curr, TRUE, TRUE)
        ON CONFLICT (tenant_id, code) DO NOTHING;

        SELECT code INTO v_curr FROM public.currencies WHERE tenant_id = v_t.id AND code = v_t.curr LIMIT 1;
        IF v_curr IS NULL THEN
            SELECT code INTO v_curr FROM public.currencies WHERE tenant_id = v_t.id ORDER BY code ASC LIMIT 1;
        END IF;
        IF v_curr IS NOT NULL THEN
            SELECT id INTO v_p1 FROM public.chart_of_accounts WHERE tenant_id = v_t.id AND account_code = '1' LIMIT 1;
            SELECT id INTO v_p2 FROM public.chart_of_accounts WHERE tenant_id = v_t.id AND account_code = '2' LIMIT 1;
            v_id_110 := CASE WHEN v_t.id = 'TENANT-01' THEN 'ACC-110' ELSE 'ACC-110-' || v_t.id END;
            v_id_207 := CASE WHEN v_t.id = 'TENANT-01' THEN 'ACC-207' ELSE 'ACC-207-' || v_t.id END;

            INSERT INTO public.chart_of_accounts (
                id, tenant_id, account_code, account_name, account_name_en, account_type, account_category,
                parent_account_id, parent_account_code, level, is_group, is_postable, is_active, normal_balance, currency
            ) VALUES (
                v_id_110, v_t.id, '110', 'جاري الفروع - مدين (مستحق من الفروع)', 'Due From Branches',
                'أصول', 'Intercompany_Receivable', v_p1, CASE WHEN v_p1 IS NOT NULL THEN '1' ELSE NULL END,
                2, FALSE, TRUE, TRUE, 'Debit', v_curr
            ) ON CONFLICT (tenant_id, account_code) DO NOTHING;

            INSERT INTO public.chart_of_accounts (
                id, tenant_id, account_code, account_name, account_name_en, account_type, account_category,
                parent_account_id, parent_account_code, level, is_group, is_postable, is_active, normal_balance, currency
            ) VALUES (
                v_id_207, v_t.id, '207', 'جاري الفروع - دائن (مستحق للفروع)', 'Due To Branches',
                'خصوم', 'Intercompany_Payable', v_p2, CASE WHEN v_p2 IS NOT NULL THEN '2' ELSE NULL END,
                2, FALSE, TRUE, TRUE, 'Credit', v_curr
            ) ON CONFLICT (tenant_id, account_code) DO NOTHING;
        END IF;
    END LOOP;

    REVOKE ALL ON FUNCTION public.fn_guard_intercompany_immutability() FROM PUBLIC;
    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_guard_intercompany_immutability() FROM %I', v_role);
        END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT EXECUTE ON FUNCTION public.fn_guard_intercompany_immutability() TO lp_app_tenant;
    END IF;

    FOREACH v_tbl IN ARRAY ARRAY['branches', 'intercompany_transfers'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', v_tbl);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', v_tbl);
        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM PUBLIC', v_tbl);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I', v_tbl, v_role);
            END IF;
        END LOOP;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO lp_app_tenant', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL TO lp_app_tenant ' ||
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) ' ||
                'WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO lp_readonly_reporting', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT TO lp_readonly_reporting ' ||
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;
    END LOOP;
END
$$;
