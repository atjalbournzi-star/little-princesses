-- migrations/015_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_asset_depreciation_immutability ON public.asset_depreciation_entries;
DROP FUNCTION IF EXISTS public.fn_guard_asset_depreciation_immutability();
DROP TRIGGER IF EXISTS trg_guard_fixed_assets_immutability ON public.fixed_assets;
DROP FUNCTION IF EXISTS public.fn_guard_fixed_assets_immutability();
DROP TABLE IF EXISTS public.asset_depreciation_entries;
DROP TABLE IF EXISTS public.fixed_assets;
DELETE FROM public.number_sequences WHERE sequence_key = 'FA';
DELETE FROM public.chart_of_accounts WHERE id IN ('ACC-108', 'ACC-507', 'ACC-403', 'ACC-508');
