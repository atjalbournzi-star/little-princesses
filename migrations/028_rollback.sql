-- migrations/028_rollback.sql
-- Rollback Wave 20B (Z-04): Remove tax_notes table, immutability guard trigger, and CN/TDN sequences
BEGIN;

DROP TRIGGER IF EXISTS trg_guard_tax_notes_immutability ON public.tax_notes;
DROP FUNCTION IF EXISTS public.fn_guard_tax_notes_immutability();
DROP TABLE IF EXISTS public.tax_notes;
DELETE FROM public.number_sequences WHERE sequence_key IN ('CN', 'TDN') AND current_number = 0;

COMMIT;
