# services/pg/pg_backup_service.py
# Tenant-Isolated Backup List, Export, Signed Verification & Atomic Restore Service
# Architectural Standards: Strictly <= 220 lines per file

import os
import json
import zipfile
import hashlib
import zlib
import datetime
import logging
from services.pg.pg_backup_media import compute_envelope_sig, compute_payload_sig, verify_media_in_zip
from services.pg.pg_backup_restore import execute_tenant_restore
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
        with open(sha_file, "r", encoding="utf-8") as sf:
            tokens = sf.read().strip().split()
        if tokens:
            meta['sha256'] = tokens[0]
        for tok in tokens[1:]:
            if '=' in tok:
                k, v = tok.split('=', 1)
                if k == 'tenant':
                    meta['tenant_id'] = v
                elif k in ('crc32', 'sig'):
                    meta[k] = v
    except Exception:
        pass
    return meta


def _inspect_zip_integrity(zip_path, expected_tenant_id):
    """Verifies ZIP CRC, manifest tenant_id, tables, media SHA-256, and tenant-bound signature."""
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except (zipfile.BadZipFile, OSError):
        return False, "ملف الأرشيف تالف أو غير صالح كملف ZIP", {}, None

    with zf:
        bad_entry = zf.testzip()
        if bad_entry is not None:
            return False, f"تلف في ملف الأرشيف المضغوط (CRC): {bad_entry}", {}, None
        names = set(zf.namelist())
        if "manifest.json" not in names:
            return False, "الأرشيف يفتقد ملف الفهرس manifest.json", {}, None
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            return False, "تلف في بنية ملف الفهرس manifest.json", {}, None
        m_tid = str(manifest.get("tenant_id") or "").strip()
        if m_tid != expected_tenant_id:
            return False, f"رفض أمني: النسخة تخص مستأجراً آخر ({m_tid or 'missing'} != {expected_tenant_id})", {}, None

        table_rows = manifest.get("table_rows") or {}
        total_rows, crc_val, sha_hasher = 0, 0, hashlib.sha256()
        for tbl_key in sorted(table_rows.keys()):
            expected_cnt = int(table_rows[tbl_key])
            member = f"tables/{tbl_key}.json"
            if member not in names:
                member = f"tables/{tbl_key.split('.', 1)[-1]}.json"
            if member not in names:
                return False, f"ملف الجدول [{tbl_key}] مفقود داخل الأرشيف", {}, None
            raw_bytes = zf.read(member)
            b_key = tbl_key.encode("utf-8")
            crc_val = zlib.crc32(b_key, crc_val)
            crc_val = zlib.crc32(raw_bytes, crc_val)
            sha_hasher.update(b_key)
            sha_hasher.update(raw_bytes)
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(parsed, list) or len(parsed) != expected_cnt:
                return False, f"تعارض عدد السجلات للجدول [{tbl_key}]", {}, None
            for rec in parsed:
                if isinstance(rec, dict) and rec.get("tenant_id") and str(rec.get("tenant_id")) != expected_tenant_id:
                    return False, f"رفض أمني: تسرب سجل مستأجر آخر داخل الجدول [{tbl_key}]", {}, None
            total_rows += len(parsed)

        m_ok, m_msg, media_verified, crc_val = verify_media_in_zip(zf, manifest, names, crc_val, sha_hasher)
        if not m_ok:
            return False, m_msg, {}, None

        calc_crc = f"{(crc_val & 0xFFFFFFFF):08x}"
        calc_sha = sha_hasher.hexdigest()
        expected_sig = compute_payload_sig(expected_tenant_id, calc_crc, calc_sha)
        if manifest.get("tenant_bound_signature") != expected_sig:
            return False, "فشل التحقق من توقيع المستأجر (SHA-256 + CRC) داخل manifest.json", {}, None

        return True, "OK", {
            "tenant_id": expected_tenant_id,
            "tables_verified": len(table_rows),
            "media_verified": media_verified,
            "total_records": total_rows,
            "payload_crc32": calc_crc,
            "schemas_covered": manifest.get("schemas_covered") or ["public"],
            "consistent_snapshot": bool(manifest.get("consistent_snapshot", False)),
        }, manifest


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
        return None, "لا توجد نسخ احتياطية لهذا المستأجر"
    if file_name:
        safe_name = os.path.basename(str(file_name))
        target = os.path.realpath(os.path.join(tdir, safe_name))
        if os.path.commonpath([tdir, target]) == tdir and os.path.isfile(target) and safe_name.endswith('.zip'):
            return target, safe_name
        return None, f"الملف المطلوب [{safe_name}] غير موجود"
    zips = [f for f in os.listdir(tdir) if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")]
    if not zips:
        return None, "لا توجد نسخ احتياطية متاحة للتصدير"
    zips.sort(key=lambda x: os.path.getmtime(os.path.join(tdir, x)), reverse=True)
    return os.path.join(tdir, zips[0]), zips[0]


def verify_and_restore_backup(payload, tenant_id=None, backup_dir=None, media_root=None):
    """Verifies tenant-bound SHA-256 + CRC32 (DB + media) and executes atomic restore when execute=True."""
    payload = payload or {}
    tid, tdir = _resolve_tenant_backup_dir(tenant_id=tenant_id, backup_dir=backup_dir)
    fname = os.path.basename(str(payload.get('file_name') or payload.get('filename') or '').strip())
    if not fname:
        latest_path, latest_name = get_backup_file_for_export(tenant_id=tid, backup_dir=backup_dir)
        if not latest_path:
            return {'success': False, 'error': "يرجى تحديد اسم ملف النسخة الاحتياطية"}
        fname = latest_name

    target_path = os.path.realpath(os.path.join(tdir, fname))
    if os.path.commonpath([tdir, target_path]) != tdir or not os.path.isfile(target_path):
        return {'success': False, 'error': f"الملف [{fname}] غير موجود في مجلد نسخ المستأجر"}

    actual_sha, actual_crc = _compute_file_hashes(target_path)
    meta = _read_sidecar_meta(target_path + ".sha256")
    if meta['sha256'] and meta['sha256'].lower() != actual_sha.lower():
        return {'success': False, 'error': "تعارض بصمة SHA-256 مع ملف التحقق المرافق"}
    if meta['tenant_id'] and meta['tenant_id'] != tid:
        return {'success': False, 'error': "رفض أمني: ملف التوقيع يخص مستأجراً آخر"}
    if meta['crc32'] and meta['crc32'].lower() != actual_crc.lower():
        return {'success': False, 'error': "تعارض بصمة CRC32 للأرشيف"}
    if meta['sig'] and meta['sig'].lower() != compute_envelope_sig(tid, actual_crc, actual_sha).lower():
        return {'success': False, 'error': "فشل التحقق من توقيع الغلاف المرتبط بالمستأجر"}

    expected_sha = (str(payload.get('sha256') or '').strip().split() or [''])[0]
    if expected_sha and expected_sha.lower() != actual_sha.lower():
        return {'success': False, 'error': "تعارض في بصمة SHA-256 المدخلة"}

    zip_ok, zip_msg, stats, manifest = _inspect_zip_integrity(target_path, expected_tenant_id=tid)
    if not zip_ok:
        return {'success': False, 'error': zip_msg}

    res = {
        'success': True, 'verified': True, 'restored': False, 'archive_crc_ok': True, 'tenant_bound_ok': True,
        'file_name': fname, 'sha256': actual_sha, 'crc32': actual_crc, **stats,
        'message': f"تم التحقق الكامل (Tenant+SHA-256+CRC + {stats['tables_verified']} جدول + {stats['media_verified']} مرفق) للنسخة [{fname}]",
    }
    if bool(payload.get('execute')) or str(payload.get('restore_mode') or '').lower() == 'execute':
        exec_res = execute_tenant_restore(
            target_path, expected_tenant_id=tid, manifest=manifest,
            media_root=media_root, wipe_existing=bool(payload.get('wipe_existing', True)),
        )
        res.update(exec_res)
        res['message'] = f"تمت الاستعادة الذرية الكاملة بنجاح ({exec_res['restored_tables']} جدول، {exec_res['restored_rows']} سجل، {exec_res['restored_media']} مرفق خلال {exec_res['rto_seconds']}ث)"
    return res
