-- migrations/035_rollback.sql
-- Symmetrical rollback for Wave 28 (keeps pinned search_path = public, pg_temp for DB1 compliance)

CREATE OR REPLACE FUNCTION public.fn_generate_next_code(p_key character varying)
 RETURNS character varying
 LANGUAGE plpgsql
 SET search_path = public, pg_temp
AS $function$
DECLARE
    v_prefix VARCHAR(20);
    v_cur BIGINT;
    v_pad INT;
    v_result VARCHAR(64);
BEGIN
    UPDATE public.number_sequences
    SET current_number = current_number + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE sequence_key = p_key
    RETURNING prefix, current_number, padding INTO v_prefix, v_cur, v_pad;
    IF NOT FOUND THEN
        v_prefix := p_key || '-';
        v_cur := 1;
        v_pad := 6;
        INSERT INTO public.number_sequences (sequence_key, prefix, current_number, padding)
        VALUES (p_key, v_prefix, v_cur, v_pad);
    END IF;
    v_result := v_prefix || LPAD(v_cur::TEXT, v_pad, '0');
    RETURN v_result;
END;
$function$;

DROP FUNCTION IF EXISTS public.post_expense_atomic(character varying, character varying);
DROP FUNCTION IF EXISTS public.liquidate_piece_rates_atomic(character varying, character varying[], character varying);
DELETE FROM public.schema_migrations_ledger WHERE version = '035';
