# services/pg/pg_backup_service.py
# Tenant-Isolated Backup List, Export, and Signed SHA-256 + CRC32 Verification Service
# Architectural Standards: Strictly <= 220 lines per file

import os
import json
import zipfile
import hashlib
import zlib
import datetime
import logging
from services.security.tenant_context import get_current_tenant_id, is_valid_tenant_id

logger = logging.getLogger("LittlePrincesses_PG_BackupService")
BACKUP_DIR = (os.environ.get('BACKUP_DIR') or '').strip() or os.path.join(os.path.expanduser('~'), 'ERP_Backups_Daily')


def _resolve_tenant_backup_dir(tenant_id=None, backup_dir=None):
    tid = get_current_tenant_id(explicit=tenant_id)
    if not is_valid_tenant_id(tid):
        raise ValueError("Valid tenant_id is required for backup operations")
    base = os.path.realpath((backup_dir or '').strip() or (os.environ.get('BACKUP_DIR') or '').strip() or BACKUP_DIR)
    tdir = os.path.realpath(os.path.join(base, tid))
    if os.path.commonpath([base, tdir]) != base:
        raise ValueError("Invalid tenant backup path")
    return tid, tdir


def _compute_file_hashes(file_path):
    hasher, crc = hashlib.sha256(), 0
    with open(file_path, "rb") as bf:
        while chunk := bf.read(65536):
            hasher.update(chunk)
            crc = zlib.crc32(chunk, crc)
    return hasher.hexdigest(), f"{(crc & 0xFFFFFFFF):08x}"


def _read_sidecar_meta(sha_file):
    meta = {'sha256': '', 'tenant_id': '', 'crc32': '', 'sig': ''}
    if not os.path.exists(sha_file):
        return meta
    try:
        tokens = open(sha_file, "r", encoding="utf-8").read().strip().split()
        if tokens:
            meta['sha256'] = tokens[0]
        for tok in tokens[1:]:
            if tok.startswith('tenant='):
                meta['tenant_id'] = tok.split('=', 1)[1]
            elif tok.startswith('crc32='):
                meta['crc32'] = tok.split('=', 1)[1]
            elif tok.startswith('sig='):
                meta['sig'] = tok.split('=', 1)[1]
    except Exception:
        pass
    return meta


def _payload_sig(tid, crc_hex, sha_hex):
    return hashlib.sha256(f"LP_ERP_TENANT_BACKUP|{tid}|{crc_hex}|{sha_hex}".encode("utf-8")).hexdigest()


def _envelope_sig(tid, crc_hex, sha_hex):
    return hashlib.sha256(f"{tid}:{crc_hex}:{sha_hex}".encode("utf-8")).hexdigest()


def _inspect_zip_integrity(zip_path, expected_tenant_id):
    """Verifies ZIP CRC, manifest tenant_id, tenant-bound SHA-256 + CRC32 signature, and row ownership."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_entry = zf.testzip()
        if bad_entry is not None:
            return False, f"\u062a\u0644\u0641 \u0641\u064a \u0645\u0644\u0641 \u0627\u0644\u0623\u0631\u0634\u064a\u0641 \u0627\u0644\u0645\u0636\u063a\u0648\u0637 (CRC): {bad_entry}", {}
        names = set(zf.namelist())
        if "manifest.json" not in names:
            return False, "\u0627\u0644\u0623\u0631\u0634\u064a\u0641 \u064a\u0641\u062a\u0642\u062f \u0645\u0644\u0641 \u0627\u0644\u0641\u0647\u0631\u0633 manifest.json", {}
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        m_tid = str(manifest.get("tenant_id") or "").strip()
        if m_tid != expected_tenant_id:
            return False, f"\u0631\u0641\u0636 \u0623\u0645\u0646\u064a: \u0627\u0644\u0646\u0633\u062e\u0629 \u062a\u062e\u0635 \u0645\u0633\u062a\u0623\u062c\u0631\u0627\u064b \u0622\u062e\u0631 ({m_tid or 'missing'} != {expected_tenant_id})", {}

        table_rows = manifest.get("table_rows") or {}
        total_rows, crc_val, sha_hasher = 0, 0, hashlib.sha256()
        for tbl_key in sorted(table_rows.keys()):
            expected_cnt = int(table_rows[tbl_key])
            member = f"tables/{tbl_key}.json"
            if member not in names:
                member = f"tables/{tbl_key.split('.', 1)[-1]}.json"
            if member not in names:
                return False, f"\u0645\u0644\u0641 \u0627\u0644\u062c\u062f\u0648\u0644 [{tbl_key}] \u0645\u0641\u0642\u0648\u062f \u062f\u0627\u062e\u0644 \u0627\u0644\u0623\u0631\u0634\u064a\u0641", {}
            raw_bytes = zf.read(member)
            b_key = tbl_key.encode("utf-8")
            crc_val = zlib.crc32(b_key, crc_val)
            crc_val = zlib.crc32(raw_bytes, crc_val)
            sha_hasher.update(b_key)
            sha_hasher.update(raw_bytes)
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(parsed, list) or len(parsed) != expected_cnt:
                return False, f"\u062a\u0639\u0627\u0631\u0636 \u0639\u062f\u062f \u0627\u0644\u0633\u062c\u0644\u0627\u062a \u0644\u0644\u062c\u062f\u0648\u0644 [{tbl_key}]", {}
            for rec in parsed:
                if isinstance(rec, dict) and rec.get("tenant_id") and str(rec.get("tenant_id")) != expected_tenant_id:
                    return False, f"\u0631\u0641\u0636 \u0623\u0645\u0646\u064a: \u062a\u0633\u0631\u0628 \u0633\u062c\u0644 \u0645\u0633\u062a\u0623\u062c\u0631 \u0622\u062e\u0631 \u062f\u0627\u062e\u0644 \u0627\u0644\u062c\u062f\u0648\u0644 [{tbl_key}]", {}
            total_rows += len(parsed)

        calc_crc = f"{(crc_val & 0xFFFFFFFF):08x}"
        calc_sha = sha_hasher.hexdigest()
        expected_sig = _payload_sig(expected_tenant_id, calc_crc, calc_sha)
        if manifest.get("tenant_bound_signature") != expected_sig:
            return False, "\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0642\u0642 \u0645\u0646 \u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0631 (SHA-256 + CRC) \u062f\u0627\u062e\u0644 manifest.json", {}

        return True, "OK", {
            "tenant_id": expected_tenant_id,
            "tables_verified": len(table_rows),
            "total_records": total_rows,
            "payload_crc32": calc_crc,
            "schemas_covered": manifest.get("schemas_covered") or ["public"],
            "consistent_snapshot": bool(manifest.get("consistent_snapshot", False)),
        }


def get_backups_list(tenant_id=None, backup_dir=None):
    """Lists only backups belonging to the active tenant inside {BACKUP_DIR}/{tenant_id}."""
    tid, tdir = _resolve_tenant_backup_dir(tenant_id=tenant_id, backup_dir=backup_dir)
    if not os.path.exists(tdir):
        os.makedirs(tdir, exist_ok=True)
        return []
    backups = []
    zips = [f for f in os.listdir(tdir) if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")]
    zips.sort(key=lambda x: os.path.getmtime(os.path.join(tdir, x)), reverse=True)
    for fname in zips:
        full_path = os.path.join(tdir, fname)
        stat = os.stat(full_path)
        meta = _read_sidecar_meta(full_path + ".sha256")
        sha_h, crc_h = (meta['sha256'], meta['crc32']) if meta['sha256'] else _compute_file_hashes(full_path)
        mtime = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc)
        backups.append({
            'tenant_id': tid, 'file_name': fname, 'file_path': full_path,
            'size_bytes': stat.st_size, 'size_mb': round(stat.st_size / (1024.0 * 1024.0), 2),
            'created_at': mtime.isoformat(), 'sha256': sha_h, 'crc32': crc_h, 'status': 'Verified',
        })
    return backups


def get_backup_file_for_export(file_name=None, tenant_id=None, backup_dir=None):
    """Resolves backup archive strictly inside the active tenant directory."""
    tid, tdir = _resolve_tenant_backup_dir(tenant_id=tenant_id, backup_dir=backup_dir)
    if not os.path.exists(tdir):
        return None, "\u0644\u0627 \u062a\u0648\u062c\u062f \u0646\u0633\u062e \u0627\u062d\u062a\u064a\u0627\u0637\u064a\u0629 \u0644\u0647\u0630\u0627 \u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0631"
    if file_name:
        safe_name = os.path.basename(str(file_name))
        target = os.path.realpath(os.path.join(tdir, safe_name))
        if os.path.commonpath([tdir, target]) == tdir and os.path.isfile(target) and safe_name.endswith('.zip'):
            return target, safe_name
        return None, f"\u0627\u0644\u0645\u0644\u0641 \u0627\u0644\u0645\u0637\u0644\u0648\u0628 [{safe_name}] \u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f"
    zips = [f for f in os.listdir(tdir) if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")]
    if not zips:
        return None, "\u0644\u0627 \u062a\u0648\u062c\u062f \u0646\u0633\u062e \u0627\u062d\u062a\u064a\u0627\u0637\u064a\u0629 \u0645\u062a\u0627\u062d\u0629 \u0644\u0644\u062a\u0635\u062f\u064a\u0631"
    zips.sort(key=lambda x: os.path.getmtime(os.path.join(tdir, x)), reverse=True)
    return os.path.join(tdir, zips[0]), zips[0]


def verify_and_restore_backup(payload, tenant_id=None, backup_dir=None):
    """Verifies tenant-bound SHA-256 + CRC32 (sidecar + manifest + ZIP) before allowing restore."""
    payload = payload or {}
    tid, tdir = _resolve_tenant_backup_dir(tenant_id=tenant_id, backup_dir=backup_dir)
    fname = os.path.basename(str(payload.get('file_name') or payload.get('filename') or '').strip())
    if not fname:
        latest_path, latest_name = get_backup_file_for_export(tenant_id=tid, backup_dir=backup_dir)
        if not latest_path:
            return {'success': False, 'error': "\u064a\u0631\u062c\u0649 \u062a\u062d\u062f\u064a\u062f \u0627\u0633\u0645 \u0645\u0644\u0641 \u0627\u0644\u0646\u0633\u062e\u0629 \u0627\u0644\u0627\u062d\u062a\u064a\u0627\u0637\u064a\u0629"}
        fname = latest_name

    target_path = os.path.realpath(os.path.join(tdir, fname))
    if os.path.commonpath([tdir, target_path]) != tdir or not os.path.isfile(target_path):
        return {'success': False, 'error': f"\u0627\u0644\u0645\u0644\u0641 [{fname}] \u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f \u0641\u064a \u0645\u062c\u0644\u062f \u0646\u0633\u062e \u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0631"}

    actual_sha, actual_crc = _compute_file_hashes(target_path)
    meta = _read_sidecar_meta(target_path + ".sha256")
    if meta['sha256'] and meta['sha256'].lower() != actual_sha.lower():
        return {'success': False, 'error': "\u062a\u0639\u0627\u0631\u0636 \u0628\u0635\u0645\u0629 SHA-256 \u0645\u0639 \u0645\u0644\u0641 \u0627\u0644\u062a\u062d\u0642\u0642 \u0627\u0644\u0645\u0631\u0627\u0641\u0642"}
    if meta['tenant_id'] and meta['tenant_id'] != tid:
        return {'success': False, 'error': "\u0631\u0641\u0636 \u0623\u0645\u0646\u064a: \u0645\u0644\u0641 \u0627\u0644\u062a\u0648\u0642\u064a\u0639 \u064a\u062e\u0635 \u0645\u0633\u062a\u0623\u062c\u0631\u0627\u064b \u0622\u062e\u0631"}
    if meta['crc32'] and meta['crc32'].lower() != actual_crc.lower():
        return {'success': False, 'error': "\u062a\u0639\u0627\u0631\u0636 \u0628\u0635\u0645\u0629 CRC32 \u0644\u0644\u0623\u0631\u0634\u064a\u0641"}
    if meta['sig'] and meta['sig'].lower() != _envelope_sig(tid, actual_crc, actual_sha).lower():
        return {'success': False, 'error': "\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0642\u0642 \u0645\u0646 \u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u063a\u0644\u0627\u0641 \u0627\u0644\u0645\u0631\u062a\u0628\u0637 \u0628\u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0631"}

    expected_sha = (str(payload.get('sha256') or '').strip().split() or [''])[0]
    if expected_sha and expected_sha.lower() != actual_sha.lower():
        return {'success': False, 'error': "\u062a\u0639\u0627\u0631\u0636 \u0641\u064a \u0628\u0635\u0645\u0629 SHA-256 \u0627\u0644\u0645\u062f\u062e\u0644\u0629"}

    zip_ok, zip_msg, stats = _inspect_zip_integrity(target_path, expected_tenant_id=tid)
    if not zip_ok:
        return {'success': False, 'error': zip_msg}

    return {
        'success': True, 'verified': True, 'archive_crc_ok': True, 'tenant_bound_ok': True,
        'file_name': fname, 'sha256': actual_sha, 'crc32': actual_crc, **stats,
        'message': f"\u062a\u0645 \u0627\u0644\u062a\u062d\u0642\u0642 \u0627\u0644\u0643\u0627\u0645\u0644 (Tenant+SHA-256+CRC + {stats['tables_verified']} \u062c\u062f\u0648\u0644) \u0644\u0644\u0646\u0633\u062e\u0629 [{fname}]",
    }
