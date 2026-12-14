-- migrations/035_wave28_concurrency_acid_shield.sql
-- Wave 28: Enterprise Concurrency, ACID & Deadlock Shield (2x Idempotent, PG15 + PG17.6)

-- 1. Atomic sequence creation on first key use (eliminates concurrent UniqueViolation)
CREATE OR REPLACE FUNCTION public.fn_generate_next_code(p_key character varying)
 RETURNS character varying
 LANGUAGE plpgsql
 SET search_path = public, pg_temp
AS $function$
DECLARE
    v_prefix VARCHAR(20);
    v_cur BIGINT;
    v_pad INT;
BEGIN
    UPDATE public.number_sequences
    SET current_number = current_number + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE sequence_key = p_key
    RETURNING prefix, current_number, padding INTO v_prefix, v_cur, v_pad;

    IF NOT FOUND THEN
        INSERT INTO public.number_sequences (sequence_key, prefix, current_number, padding)
        VALUES (p_key, p_key || '-', 1, 6)
        ON CONFLICT (tenant_id, sequence_key) DO UPDATE
        SET current_number = public.number_sequences.current_number + 1,
            updated_at = CURRENT_TIMESTAMP
        RETURNING prefix, current_number, padding INTO v_prefix, v_cur, v_pad;
    END IF;

    RETURN v_prefix || LPAD(v_cur::TEXT, v_pad, '0');
END;
$function$;

-- 2. Drop legacy duplicate overload of post_expense_atomic (had double-counting & hardcoded ACC-505)
DROP FUNCTION IF EXISTS public.post_expense_atomic(character varying, uuid);

-- 3. Hardened post_expense_atomic: FOR UPDATE lock, ordered journal lines, PG15-safe column guards
CREATE OR REPLACE FUNCTION public.post_expense_atomic(p_expense_id character varying, p_user_id character varying DEFAULT NULL::character varying)
 RETURNS json
 LANGUAGE plpgsql
 SET search_path = public, pg_temp
AS $function$
DECLARE
    v_exp RECORD;
    v_exp_j JSONB;
    v_from_tx BOOLEAN := FALSE;
    v_pay_id VARCHAR;
    v_pay_no VARCHAR;
    v_jv_id VARCHAR;
    v_jv_no VARCHAR;
    v_net NUMERIC := 0.0;
    v_base_net NUMERIC := 0.0;
    v_rate NUMERIC := 1.0;
    v_exp_acc VARCHAR := 'ACC-503';
    v_source_acc VARCHAR := 'ACC-101-1';
    v_cat VARCHAR;
    v_cc VARCHAR;
    v_benef VARCHAR;
    v_curr VARCHAR;
    v_pm VARCHAR;
    v_ref VARCHAR;
    v_dt DATE;
    v_has_col BOOLEAN;
BEGIN
    SELECT * INTO v_exp FROM public.expenses WHERE id = p_expense_id OR expense_no = p_expense_id ORDER BY id ASC LIMIT 1 FOR UPDATE;
    IF NOT FOUND THEN
        SELECT * INTO v_exp FROM public.expense_transactions WHERE id = p_expense_id OR expense_no = p_expense_id ORDER BY id ASC LIMIT 1 FOR UPDATE;
        v_from_tx := FOUND;
    END IF;

    IF NOT FOUND THEN
        RETURN json_build_object('success', false, 'message', 'المصروف غير موجود');
    END IF;

    IF LOWER(COALESCE(v_exp.status, '')) IN ('posted', 'paid') THEN
        RETURN json_build_object('success', false, 'message', 'المصروف مرحل ومعتمد بالفعل');
    END IF;

    v_exp_j := to_jsonb(v_exp);
    v_net := COALESCE((v_exp_j->>'net_amount')::NUMERIC, (v_exp_j->>'amount')::NUMERIC, 0.0);
    v_rate := COALESCE((v_exp_j->>'exchange_rate')::NUMERIC, 1.0);
    v_base_net := COALESCE((v_exp_j->>'base_amount')::NUMERIC, v_net * v_rate);
    v_cat := COALESCE(v_exp_j->>'category', '');
    v_cc := COALESCE(v_exp_j->>'cost_center', '');
    v_benef := COALESCE(NULLIF(v_exp_j->>'beneficiary', ''), NULLIF(v_exp_j->>'recipient', ''), v_cat);
    v_curr := COALESCE(NULLIF(v_exp_j->>'currency', ''), 'YER');
    v_pm := COALESCE(NULLIF(v_exp_j->>'payment_method', ''), 'نقد (كاش)');
    v_ref := COALESCE(NULLIF(v_exp_j->>'reference_no', ''), v_exp.id);
    v_dt := COALESCE((v_exp_j->>'date')::DATE, CURRENT_DATE);

    IF COALESCE(v_exp_j->>'account_id', '') <> '' AND (v_exp_j->>'account_id') NOT LIKE '%101%' AND (v_exp_j->>'account_id') NOT LIKE '%صندوق%' THEN
        v_exp_acc := v_exp_j->>'account_id';
    ELSIF v_cat LIKE '%كهرباء%' OR v_cat LIKE '%503%' THEN
        v_exp_acc := 'ACC-503';
    ELSIF v_cat LIKE '%إيجار%' OR v_cat LIKE '%ايجار%' OR v_cat LIKE '%502%' THEN
        v_exp_acc := 'ACC-502';
    ELSIF v_cat LIKE '%رواتب%' OR v_cat LIKE '%501%' THEN
        v_exp_acc := 'ACC-501';
    ELSE
        v_exp_acc := 'ACC-505';
    END IF;

    IF COALESCE(v_exp_j->>'source_account_id', '') <> '' THEN
        v_source_acc := v_exp_j->>'source_account_id';
    ELSIF v_curr = 'SAR' THEN
        v_source_acc := 'ACC-101-2';
    ELSIF v_curr = 'USD' THEN
        v_source_acc := 'ACC-101-3';
    ELSE
        v_source_acc := 'ACC-101-1';
    END IF;

    v_pay_id := 'PAY-' || v_exp.id;
    v_pay_no := 'PV-' || COALESCE(NULLIF(v_exp_j->>'expense_no', ''), v_exp.id);
    v_jv_id := 'JV-' || v_exp.id;
    v_jv_no := 'JV-' || COALESCE(NULLIF(v_exp_j->>'expense_no', ''), v_exp.id);

    UPDATE public.payments
    SET account_id = v_source_acc, target_account_id = v_exp_acc, status = 'Confirmed', amount = v_net, base_amount = v_base_net
    WHERE id = v_pay_id;
    IF NOT FOUND THEN
        INSERT INTO public.payments (
            id, payment_no, payment_type, amount, currency, exchange_rate,
            base_amount, payment_method, reference_no, account_id, date, status,
            notes, party_name, target_account_id, created_at
        ) VALUES (
            v_pay_id, v_pay_no, 'Payment', v_net, v_curr, v_rate,
            v_base_net, v_pm, v_ref, v_source_acc, v_dt, 'Confirmed',
            'سند صرف مصروف تشغيلي معتمد: ' || v_cat || '  ' || v_cc,
            v_benef, v_exp_acc, CURRENT_TIMESTAMP
        );
    END IF;

    UPDATE public.journal_entries
    SET debit_account_id = v_exp_acc, credit_account_id = v_source_acc, status = 'Posted', amount = v_net, total_amount = v_net, base_amount = v_base_net
    WHERE id = v_jv_id OR entry_no = v_jv_no;
    IF NOT FOUND THEN
        INSERT INTO public.journal_entries (
            id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_at
        ) VALUES (
            v_jv_id, v_jv_no, v_dt,
            'قيد مصروف تشغيلي معتمد: ' || v_cat || ' (' || v_cc || ')',
            v_exp_acc, v_source_acc, v_net, v_net, v_base_net, 'Expense', v_exp.id, v_curr, v_rate, 'Posted',
            'ترحيل واعتماد مصروف تشغيلي', CURRENT_TIMESTAMP
        );
    END IF;

    DELETE FROM public.journal_entry_lines WHERE entry_id = v_jv_id;
    INSERT INTO public.journal_entry_lines (id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base)
    SELECT 'JVL-' || SUBSTRING(MD5(RANDOM()::TEXT || v.acc_id) FROM 1 FOR 8), v_jv_id, v.acc_id, v.ldesc, v.dr, v.cr, v.dr_b, v.cr_b
    FROM (VALUES
        (v_exp_acc, 'مدين: استحقاق مصروف (' || v_cat || ')', v_net, 0.0::NUMERIC, v_base_net, 0.0::NUMERIC),
        (v_source_acc, 'دائن: سداد المصروف من الخزينة (' || v_source_acc || ')', 0.0::NUMERIC, v_net, 0.0::NUMERIC, v_base_net)
    ) AS v(acc_id, ldesc, dr, cr, dr_b, cr_b)
    ORDER BY v.acc_id ASC;

    UPDATE public.expenses SET status = 'posted', account_id = v_exp_acc WHERE id = v_exp.id;
    SELECT EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = 'public.expenses'::regclass AND attname = 'source_account_id' AND NOT attisdropped) INTO v_has_col;
    IF v_has_col THEN
        EXECUTE 'UPDATE public.expenses SET source_account_id = $1, approved_at = CURRENT_TIMESTAMP WHERE id = $2' USING v_source_acc, v_exp.id;
    END IF;

    UPDATE public.expense_transactions SET status = 'posted', approved_at = CURRENT_TIMESTAMP, account_id = v_exp_acc, source_account_id = v_source_acc WHERE id = v_exp.id;
    SELECT EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = 'public.expense_transactions'::regclass AND attname = 'approved_by' AND NOT attisdropped) INTO v_has_col;
    IF v_has_col THEN
        EXECUTE 'UPDATE public.expense_transactions SET approved_by = $1 WHERE id = $2' USING p_user_id, v_exp.id;
    END IF;

    RETURN json_build_object(
        'success', true,
        'message', 'تم اعتماد المصروف وترحيله إلى دفتر الأستاذ وسندات الصرف بنجاح',
        'expense_id', v_exp.id, 'voucher_no', v_pay_no, 'entry_no', v_jv_no,
        'debit_account', v_exp_acc, 'credit_account', v_source_acc, 'net_amount', v_net
    );
END;
$function$;

-- 4. Hardened liquidate_piece_rates_atomic: FOR UPDATE ORDER BY, ordered journal lines, no double-count
CREATE OR REPLACE FUNCTION public.liquidate_piece_rates_atomic(p_worker_id character varying, p_item_ids character varying[], p_account_id character varying DEFAULT 'ACC-101'::character varying)
 RETURNS json
 LANGUAGE plpgsql
 SET search_path = public, pg_temp
AS $function$
DECLARE
    v_locked_ids VARCHAR[];
    v_total_amount NUMERIC := 0.0;
    v_eligible_count INTEGER := 0;
    v_pay_id VARCHAR;
    v_pay_no VARCHAR;
    v_jv_id VARCHAR;
    v_jv_no VARCHAR;
    v_worker_name VARCHAR;
BEGIN
    -- Lock eligible rows in deterministic ID order before aggregating (prevents double-payout & deadlocks)
    SELECT ARRAY_AGG(id ORDER BY id ASC), COALESCE(SUM(piece_rate_amount), 0.0), COUNT(*), MAX(worker_name)
    INTO v_locked_ids, v_total_amount, v_eligible_count, v_worker_name
    FROM (
        SELECT id, piece_rate_amount, worker_name
        FROM public.piece_rate_logs
        WHERE id = ANY(p_item_ids)
          AND qa_status = 'approved'
          AND payment_status = 'pending'
        ORDER BY id ASC
        FOR UPDATE
    ) locked_rows;

    IF v_eligible_count = 0 OR v_total_amount <= 0 OR v_locked_ids IS NULL THEN
        RETURN json_build_object('success', false, 'message', 'لا توجد قطع مطابقة للجودة ومعلقة للصرف');
    END IF;

    v_pay_id := 'PAY-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 8);
    v_pay_no := 'PAY-TAILOR-' || EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::INT || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 4);
    v_jv_id := 'JV-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 8);
    v_jv_no := 'JV-TAILOR-' || EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::INT || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 4);

    INSERT INTO public.payments (
        id, payment_no, payment_type, date, amount, currency,
        exchange_rate, base_amount, party_name, payment_method, account_id, notes, status, created_at
    ) VALUES (
        v_pay_id, v_pay_no, 'Payment', CURRENT_DATE, v_total_amount, 'YER',
        1.0, v_total_amount, v_worker_name, 'Cash', p_account_id,
        'صرف مستحقات قطع معتمدة (عدد: ' || v_eligible_count || ') للخياط: ' || COALESCE(v_worker_name, ''),
        'Confirmed', CURRENT_TIMESTAMP
    );

    INSERT INTO public.journal_entries (
        id, entry_no, entry_date, description, debit_account_id, credit_account_id,
        amount, total_amount, base_amount, currency, exchange_rate, ref_type, ref_id,
        status, notes, created_at
    ) VALUES (
        v_jv_id, v_jv_no, CURRENT_DATE, 'قيد صرف مستحقات قطع معتمدة للخياط ' || COALESCE(v_worker_name, ''),
        'ACC-501', p_account_id, v_total_amount, v_total_amount, v_total_amount, 'YER', 1.0,
        'Commission', v_pay_id, 'Posted', 'تصفية أجور قطع', CURRENT_TIMESTAMP
    );

    -- Insert balanced journal lines sorted ascending by account_id (trg_journal_line_balance updates COA once)
    INSERT INTO public.journal_entry_lines (id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base)
    SELECT 'JVL-' || SUBSTRING(MD5(RANDOM()::TEXT || v.acc_id) FROM 1 FOR 8), v_jv_id, v.acc_id, v.ldesc, v.dr, v.cr, v.dr_b, v.cr_b
    FROM (VALUES
        ('ACC-501'::VARCHAR, 'أجور خياطة وتفصيل معتمدة: ' || COALESCE(v_worker_name, ''), v_total_amount, 0.0::NUMERIC, v_total_amount, 0.0::NUMERIC),
        (p_account_id::VARCHAR, 'صرف نقدي لأجور القطع: ' || COALESCE(v_worker_name, ''), 0.0::NUMERIC, v_total_amount, 0.0::NUMERIC, v_total_amount)
    ) AS v(acc_id, ldesc, dr, cr, dr_b, cr_b)
    ORDER BY v.acc_id ASC;

    UPDATE public.piece_rate_logs
    SET payment_status = 'paid', voucher_no = v_pay_no, paid_at = CURRENT_TIMESTAMP
    WHERE id = ANY(v_locked_ids);

    UPDATE public.tailor_commissions
    SET status = 'Paid', paid_at = CURRENT_TIMESTAMP, payout_voucher_no = v_pay_no
    WHERE id = ANY(v_locked_ids) AND status = 'Approved' AND paid_at IS NULL;

    RETURN json_build_object(
        'success', true,
        'message', 'تم اعتماد وصرف أجور القطع بنجاح',
        'disbursed_count', v_eligible_count, 'total_amount', v_total_amount,
        'voucher_no', v_pay_no, 'entry_no', v_jv_no
    );
END;
$function$;
