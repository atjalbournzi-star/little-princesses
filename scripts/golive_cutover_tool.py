# scripts/golive_cutover_tool.py
# Safe Production Go-Live Cutover Toolkit (15 Pre-Flight Checks, Dual-Lock UAT Wipe & Decimal Opening Balances)
# Architectural Standards: Strictly <= 220 lines per file | Dry-Run Default | Zero-Float

import argparse
from decimal import Decimal, InvalidOperation
import json
import os
import pathlib
import sys

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEC_0 = Decimal('0.0000')
Q4 = Decimal('0.0001')


def _dec4(val) -> Decimal:
    if isinstance(val, float):
        raise ValueError('Float values are forbidden for financial opening balances; use string/Decimal.')
    try:
        return Decimal(str(val if val is not None else '0')).quantize(Q4)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f'Invalid decimal amount: {val!r}') from exc


def expected_confirm_phrase(tenant_id: str) -> str:
    return f'WIPE-UAT-AND-CUTOVER-{str(tenant_id).strip()}'


def run_preflight_15_checks(tenant_id: str, *, env: dict = None) -> dict:
    """Executes 15 strictly read-only production readiness & accounting integrity checks."""
    from db_client import get_db_cursor
    from services.observability.startup_validator import validate_runtime_config
    tid = str(tenant_id or '').strip()
    src_env = dict(os.environ) if env is None else dict(env)
    checks = []

    def rec(num: int, name: str, ok: bool, detail: str):
        checks.append({'id': num, 'name': name, 'ok': bool(ok), 'detail': detail})

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute('SET TRANSACTION READ ONLY;')
        cur.execute('SELECT version() AS v;')
        ver = (cur.fetchone() or {}).get('v', '')
        rec(1, 'pg_connectivity', 'PostgreSQL' in ver, ver.split(',')[0])

        cur.execute('SELECT COUNT(*) AS c FROM public.schema_migrations_ledger;')
        mig_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(2, 'migrations_ledger', mig_c >= 48, f'applied={mig_c}')

        cur.execute("SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0) AS d FROM public.journal_entry_lines l JOIN public.journal_entries j ON j.id = l.entry_id WHERE j.tenant_id = %s AND j.status IN ('Posted','Reversed');", (tid,))
        gl_d = _dec4((cur.fetchone() or {}).get('d'))
        rec(3, 'gl_double_entry_balance', gl_d == DEC_0, f'diff={gl_d}')

        cur.execute("SELECT COUNT(*) AS c FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind IN ('r','p') AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'tenant_id' AND NOT a.attisdropped) AND NOT (c.relrowsecurity AND c.relforcerowsecurity);")
        weak_rls = int((cur.fetchone() or {}).get('c') or 0)
        rec(4, 'force_rls_100pct', weak_rls == 0, f'missing_force_rls={weak_rls}')

        cur.execute("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') AS ok;")
        rec(5, 'least_privilege_role', bool((cur.fetchone() or {}).get('ok')), 'role=lp_app_tenant')

        cur.execute("SELECT COUNT(*) AS c FROM pg_inherits WHERE inhparent = to_regclass('public.data_retention_archive');")
        part_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(6, 'scale1_archive_partitions', part_c >= 5, f'partitions={part_c}')

        cur.execute("SELECT c.relrowsecurity AND c.relforcerowsecurity AS ok FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relname = 'feature_flags';")
        ff_row = cur.fetchone()
        rec(7, 'sre1_feature_flags_rls', bool(ff_row and ff_row['ok']), 'table=public.feature_flags')

        cur.execute("SELECT COUNT(*) AS c FROM pg_matviews WHERE schemaname = 'public' AND matviewname LIKE 'mv_scale1_%' AND ispopulated = TRUE;")
        mv_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(8, 'scale1_mvs_populated', mv_c == 3, f'populated={mv_c}/3')

        cur.execute("SELECT COUNT(*) AS c FROM pg_stat_activity WHERE state = 'idle in transaction' AND xact_start < now() - interval '5 minutes';")
        idle_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(9, 'no_stuck_idle_txns', idle_c == 0, f'stuck_idle_tx={idle_c}')

        cur.execute('SELECT COUNT(*) AS c FROM public.tenants WHERE id = %s;', (tid,))
        rec(10, 'target_tenant_exists', int((cur.fetchone() or {}).get('c') or 0) == 1, f'tenant={tid}')

        cur.execute('SELECT COUNT(*) AS c FROM public.chart_of_accounts WHERE tenant_id = %s AND is_postable = TRUE;', (tid,))
        coa_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(11, 'coa_seeded', coa_c > 0, f'postable_accounts={coa_c}')

        cur.execute('SELECT COUNT(*) AS c FROM public.fiscal_periods WHERE tenant_id = %s AND is_locked = FALSE;', (tid,))
        fp_c = int((cur.fetchone() or {}).get('c') or 0)
        rec(12, 'open_fiscal_periods', fp_c > 0, f'open_periods={fp_c}')

        cur.execute("SELECT COUNT(*) AS c FROM public.sync_outbox WHERE tenant_id = %s AND status IN ('FAILED','DEAD_LETTER');", (tid,))
        ob_fail = int((cur.fetchone() or {}).get('c') or 0)
        rec(13, 'sync_outbox_clean', ob_fail == 0, f'failed_outbox={ob_fail}')

    cfg = validate_runtime_config(src_env)
    rec(14, 'runtime_config_guard', cfg['ok'], f"env={cfg['environment']} errors={len(cfg['errors'])}")
    has_bkp_key = len(str(src_env.get('BACKUP_ENCRYPTION_KEY') or '').strip()) >= 16
    rec(15, 'backup_encryption_key_ready', has_bkp_key or cfg['environment'] in ('development', 'test'), f'key_set={has_bkp_key}')

    passed = sum(1 for c in checks if c['ok'])
    return {'ok': passed == len(checks), 'passed': passed, 'total': len(checks), 'checks': checks}


def validate_opening_bundle(bundle: dict) -> dict:
    """Validates opening balances JSON using strict Decimal arithmetic (debit == credit)."""
    lines = (bundle or {}).get('lines') or []
    if len(lines) < 2:
        raise ValueError('Opening balance bundle requires at least 2 balanced lines.')
    tot_dr, tot_cr, norm_lines = DEC_0, DEC_0, []
    for idx, ln in enumerate(lines, 1):
        acc_id = str(ln.get('account_id') or '').strip()
        if not acc_id:
            raise ValueError(f'Line {idx}: missing account_id')
        dr = _dec4(ln.get('debit', '0'))
        cr = _dec4(ln.get('credit', '0'))
        if dr < DEC_0 or cr < DEC_0 or (dr > DEC_0 and cr > DEC_0) or (dr == DEC_0 and cr == DEC_0):
            raise ValueError(f'Line {idx}: must have strictly positive debit OR credit')
        tot_dr += dr
        tot_cr += cr
        norm_lines.append({'account_id': acc_id, 'debit': dr, 'credit': cr, 'description': str(ln.get('description') or 'Opening Balance')})
    diff = (tot_dr - tot_cr).quantize(Q4)
    if diff != DEC_0:
        raise ValueError(f'Unbalanced opening bundle: debit={tot_dr} != credit={tot_cr} (diff={diff})')
    return {'entry_date': str(bundle.get('entry_date') or ''), 'description': str(bundle.get('description') or 'Go-Live Opening Balances'), 'total_debit': str(tot_dr), 'total_credit': str(tot_cr), 'diff': str(diff), 'lines': norm_lines}


def execute_cutover(
    tenant_id: str,
    *,
    dry_run: bool = True,
    wipe_uat: bool = False,
    confirm_phrase: str = '',
    backup_receipt_path: str = None,
    opening_bundle: dict = None,
    env: dict = None,
) -> dict:
    """Dry-run-first cutover orchestrator with hard production wipe block & dual safety lock."""
    from services.observability.startup_validator import resolve_runtime_env
    tid = str(tenant_id or '').strip()
    src_env = dict(os.environ) if env is None else dict(env)
    env_name = resolve_runtime_env(src_env)
    preflight = run_preflight_15_checks(tid, env=src_env)
    opening_plan = validate_opening_bundle(opening_bundle) if opening_bundle else None

    if wipe_uat and env_name == 'production':
        raise PermissionError('CUTOVER_SAFETY_LOCK: UAT wipe is strictly forbidden when APP_ENV=production.')

    if dry_run:
        return {'mode': 'dry_run', 'executed': False, 'environment': env_name, 'tenant_id': tid, 'preflight': preflight, 'opening_plan': opening_plan, 'wipe_uat_requested': bool(wipe_uat)}

    if wipe_uat:
        exp = expected_confirm_phrase(tid)
        if confirm_phrase != exp:
            raise PermissionError(f'CUTOVER_SAFETY_LOCK: Invalid confirm phrase (expected {exp!r}).')
        if not backup_receipt_path or not pathlib.Path(backup_receipt_path).is_file():
            raise PermissionError('CUTOVER_SAFETY_LOCK: Verified encrypted backup manifest file is required before UAT wipe.')

    if not preflight['ok']:
        raise RuntimeError(f"Pre-flight checks failed ({preflight['passed']}/{preflight['total']}); aborting cutover.")

    posted_entry = None
    if opening_plan:
        from services.pg.pg_journal import add_journal_entry
        posted_entry = add_journal_entry({
            'date': opening_plan['entry_date'],
            'ref_type': 'Opening',
            'description': opening_plan['description'],
            'lines': [{'account_id': l['account_id'], 'debit': l['debit'], 'credit': l['credit']} for l in opening_plan['lines']],
        })
    return {'mode': 'execute', 'executed': True, 'environment': env_name, 'tenant_id': tid, 'preflight': preflight, 'posted_entry': posted_entry}


def main() -> int:
    ap = argparse.ArgumentParser(description='Little Princesses ERP Go-Live Cutover Toolkit (Dry-Run Default)')
    ap.add_argument('--tenant-id', required=True)
    ap.add_argument('--execute', action='store_true', help='Disable default dry-run mode')
    ap.add_argument('--wipe-uat', action='store_true', help='Require dual safety lock; blocked in production')
    ap.add_argument('--confirm-phrase', default='')
    ap.add_argument('--backup-manifest', default=None)
    ap.add_argument('--opening-json', default=None)
    args = ap.parse_args()
    bundle = json.loads(pathlib.Path(args.opening_json).read_text(encoding='utf-8')) if args.opening_json else None
    res = execute_cutover(args.tenant_id, dry_run=(not args.execute), wipe_uat=args.wipe_uat, confirm_phrase=args.confirm_phrase, backup_receipt_path=args.backup_manifest, opening_bundle=bundle)
    print(json.dumps(res, indent=2, ensure_ascii=False, default=str))
    return 0 if res['preflight']['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
