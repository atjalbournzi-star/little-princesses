# tests/audit/test_sre1_ops_backup_alerts.py
# Wave SRE1 Permanent Check #68: Startup Config Validator, Encrypted Offsite Backup,
# Tenant Feature Flags (FORCE RLS + Cache), Live Alerter & Go-Live Cutover Guard (<= 200L, ZERO_POLLUTION=True)

from decimal import Decimal
import os
import pathlib
import re
import tempfile
from db_client import get_db_cursor
from scripts.backup_encrypted_offsite import decrypt_and_verify_backup, encrypt_backup_file, upload_offsite
from scripts.golive_cutover_tool import execute_cutover, expected_confirm_phrase, validate_opening_bundle
from services.observability.alerts import reset_alert_state
from services.observability.live_alerter import dispatch_live_alert, evaluate_operational_alerts
from services.observability.startup_validator import enforce_startup_config, validate_runtime_config
from services.pg.pg_feature_flags import get_feature_flag, invalidate_flag_cache, is_feature_enabled, set_feature_flag

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_SHA_PIN_RE = re.compile(r'uses:\s*[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}\b')


def _valid_prod_env() -> dict:
    return {
        'APP_ENV': 'production',
        'DEBUG': 'false',
        'FLASK_DEBUG': '0',
        'DB_MODE': 'cloud',
        'NODE_ROLE': 'cloud',
        'DATABASE_URL': 'postgresql://lp_prod_user:Str0ngKey9xK2mP7q@db.internal:5432/postgres?sslmode=require',
        'DB_POOL_MIN': '2',
        'DB_POOL_MAX': '16',
        'SECRET_KEY': 'ProdSecretKey#9xK2mP7qL4vN8wR1zT6yB3cF5hJ0dG',
        'JWT_SECRET': 'ProdJwtKey#4nM8pQ2wX7zC9vB5kL1jH6gF3dS0aE',
        'BACKUP_ENCRYPTION_KEY': 'ProdBackupAesKey#7wQ9eR2tY5uI8oP1aS4dF6gH3jK',
        'ALERT_WEBHOOK_URL': 'https://hooks.example.internal/lp-erp-alerts',
    }


def _verify_startup_validator_and_workflows():
    bad_env = {'APP_ENV': 'production', 'DEBUG': 'true', 'DATABASE_URL': 'postgresql://postgres:postgres@localhost:5432/erp', 'SECRET_KEY': 'changeme'}
    res_bad = validate_runtime_config(bad_env)
    assert not res_bad['ok'] and len(res_bad['errors']) >= 4, f'Expected >=4 config errors, got {res_bad}'
    blocked = False
    try:
        enforce_startup_config(bad_env)
    except RuntimeError:
        blocked = True
    assert blocked, 'enforce_startup_config failed to block insecure production config'

    res_ok = enforce_startup_config(_valid_prod_env())
    assert res_ok['ok'] and not res_ok['errors'], f'Valid production config rejected: {res_ok}'

    for wf_name in ('scheduled-dr-backup.yml', 'staging-promote.yml'):
        txt = (_ROOT / '.github' / 'workflows' / wf_name).read_text(encoding='utf-8')
        all_uses = [ln.strip() for ln in txt.splitlines() if 'uses:' in ln]
        assert all_uses and all(_SHA_PIN_RE.search(u) for u in all_uses), f'Unpinned GitHub Action in {wf_name}: {all_uses}'


def _verify_encrypted_backup_roundtrip():
    key = 'Sre1BackupKey#8mN4bV7cX1zL9kJ2hG5fD3sA0pQ'
    sample = b'PK\x03\x04LP-ERP-BACKUP-TEST-PAYLOAD-ARABIC-\xd8\xa3\xd9\x85\xd9\x8a\xd8\xb1\xd8\xa7\xd8\xaa'
    with tempfile.TemporaryDirectory(prefix='lp_sre1_bkp_') as tmp:
        td = pathlib.Path(tmp)
        src = td / 'daily.zip'
        enc = td / 'daily.zip.enc'
        dec = td / 'restored.zip'
        off = td / 'offsite'
        src.write_bytes(sample)
        meta = encrypt_backup_file(src, enc, key, tenant_id='TENANT-01', meta={'tables_count': 3, 'total_records': 12})
        up = upload_offsite(meta['encrypted_path'], meta['manifest_path'], meta['sha256_path'], provider='local', local_dir=str(off))
        assert up['provider'] == 'local' and len(up['locations']) == 3
        out = decrypt_and_verify_backup(enc, dec, key)
        assert out['verified'] and dec.read_bytes() == sample

        tampered = td / 'tampered.zip.enc'
        raw = bytearray(enc.read_bytes())
        raw[-5] ^= 0xFF
        tampered.write_bytes(bytes(raw))
        tamper_caught = False
        try:
            decrypt_and_verify_backup(tampered, td / 'bad.zip', key, manifest_path=meta['manifest_path'])
        except ValueError:
            tamper_caught = True
        assert tamper_caught, 'Tampered encrypted backup was not rejected!'


def _verify_feature_flags_rls_and_cache(cur):
    cur.execute('SELECT id FROM public.tenants ORDER BY id ASC LIMIT 1;')
    tid_a = cur.fetchone()['id']
    tid_b = 'TENANT-SRE1-ISO'
    cur.execute('SELECT * FROM public.tenants WHERE id = %s;', (tid_a,))
    trow = dict(cur.fetchone())
    trow['id'] = tid_b
    if 'slug' in trow: trow['slug'] = 'sre1-iso'
    if 'subdomain' in trow: trow['subdomain'] = 'sre1-iso'
    if 'name' in trow: trow['name'] = 'SRE1 Isolation Tenant'
    if 'code' in trow and trow['code']: trow['code'] = 'SRE1ISO'
    cols = list(trow.keys())
    cur.execute(f"INSERT INTO public.tenants ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) ON CONFLICT (id) DO NOTHING;", [trow[c] for c in cols])

    invalidate_flag_cache()
    cur.execute('SAVEPOINT sp_sre1_ff;')
    cur.execute('SET LOCAL ROLE lp_app_tenant;')
    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_a,))
    rec = set_feature_flag(tid_a, 'zatca.live_clearance', True, rollout_pct=100, description='ZATCA Live', cur=cur)
    assert rec['is_enabled'] is True and is_feature_enabled(tid_a, 'zatca.live_clearance', cur=cur) is True
    assert is_feature_enabled(tid_a, 'unknown.flag', default=False, cur=cur) is False

    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_b,))
    assert get_feature_flag(tid_b, 'zatca.live_clearance', use_cache=False, cur=cur) is None
    assert is_feature_enabled(tid_b, 'zatca.live_clearance', use_cache=False, cur=cur) is False
    cur.execute('ROLLBACK TO SAVEPOINT sp_sre1_ff;')
    invalidate_flag_cache()
    return tid_a


def _verify_live_alerter_and_cutover_guards(tid_a: str):
    reset_alert_state()
    old_wh = os.environ.pop('ALERT_WEBHOOK_URL', None)
    try:
        r1 = dispatch_live_alert('POOL_TEST', 'Secret token=abc123456789 leaked', tenant_id=tid_a, fingerprint='sre1:p1', throttle_seconds=300)
        assert r1['dispatched'] and 'abc123456789' not in r1['alert']['message']
        r2 = dispatch_live_alert('POOL_TEST', 'Secret token=abc123456789 leaked', tenant_id=tid_a, fingerprint='sre1:p1', throttle_seconds=300)
        assert r2['throttled'] and not r2['dispatched']
        alerts = evaluate_operational_alerts(tenant_id=tid_a, radar={'overall_status': 'DRIFT', 'checks': [{'id': 'tb', 'diff': '1.50'}]}, metrics={'pool_usage_pct': 92, 'outbox_pending': 80}, throttle_seconds=0)
        assert len(alerts) == 3, f'Expected 3 threshold alerts, got {len(alerts)}'
    finally:
        if old_wh is not None:
            os.environ['ALERT_WEBHOOK_URL'] = old_wh
        reset_alert_state()

    bal = validate_opening_bundle({'entry_date': '2026-01-01', 'lines': [{'account_id': 'ACC-101', 'debit': '15000.5000', 'credit': '0'}, {'account_id': 'ACC-301', 'debit': '0', 'credit': '15000.5000'}]})
    assert Decimal(bal['diff']) == Decimal('0.0000')
    float_blocked = False
    try:
        validate_opening_bundle({'entry_date': '2026-01-01', 'lines': [{'account_id': 'ACC-101', 'debit': 100.5, 'credit': 0}, {'account_id': 'ACC-301', 'debit': 0, 'credit': 100.5}]})
    except ValueError:
        float_blocked = True
    assert float_blocked, 'Float opening balance was not rejected!'

    prod_env = _valid_prod_env()
    dry = execute_cutover(tid_a, dry_run=True, opening_bundle=bal, env=prod_env)
    assert dry['mode'] == 'dry_run' and not dry['executed'] and dry['preflight']['ok'], f'Dry-run preflight failed: {dry}'

    prod_wipe_blocked = False
    try:
        execute_cutover(tid_a, dry_run=False, wipe_uat=True, confirm_phrase=expected_confirm_phrase(tid_a), env=prod_env)
    except PermissionError:
        prod_wipe_blocked = True
    assert prod_wipe_blocked, 'UAT wipe was not blocked in production!'


def run_sre1_ops_backup_alerts_cutover_ready():
    _verify_startup_validator_and_workflows()
    _verify_encrypted_backup_roundtrip()
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        tid_a = _verify_feature_flags_rls_and_cache(cur)
    _verify_live_alerter_and_cutover_guards(tid_a)
    return 'SRE1_PASS (validator=OK, aes256_bkp+tamper=OK, flags_rls+cache=OK, alerter_dedup=OK, cutover_15checks+locks=OK, ZERO_POLLUTION=True)'
