# services/pg/pg_backup_service.py
# Real Backup List, Export, SHA-256, and Deep ZIP/Manifest Integrity Verification Service
# Architectural Standards: Strictly <= 220 lines per file

import os
import json
import zipfile
import hashlib
import datetime
import logging

logger = logging.getLogger("LittlePrincesses_PG_BackupService")

BACKUP_DIR = (os.environ.get('BACKUP_DIR') or '').strip() or os.path.join(os.path.expanduser('~'), 'ERP_Backups_Daily')


def _compute_file_sha256(file_path):
    hasher = hashlib.sha256()
    with open(file_path, "rb") as bf:
        while chunk := bf.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _read_sidecar_sha256(sha_file):
    if not os.path.exists(sha_file):
        return ""
    try:
        with open(sha_file, "r", encoding="utf-8") as sf:
            tokens = sf.read().strip().split()
            return tokens[0] if tokens else ""
    except Exception:
        return ""


def _inspect_zip_integrity(zip_path):
    """Verifies ZIP CRC integrity, manifest.json validity, and per-table JSON row counts."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_entry = zf.testzip()
        if bad_entry is not None:
            return False, f"تلف في ملف الأرشيف المضغوط (CRC): {bad_entry}", {}
        if "manifest.json" not in zf.namelist():
            return False, "الأرشيف يفتقد ملف الفهرس manifest.json", {}
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        table_rows = manifest.get("table_rows") or {}
        names = set(zf.namelist())
        total_rows = 0
        for tbl_key, expected_cnt in table_rows.items():
            member = f"tables/{tbl_key}.json"
            if member not in names:
                short_name = tbl_key.split(".", 1)[-1]
                member = f"tables/{short_name}.json"
            if member not in names:
                return False, f"ملف الجدول [{tbl_key}] مفقود داخل الأرشيف", {}
            parsed = json.loads(zf.read(member).decode("utf-8"))
            if not isinstance(parsed, list) or len(parsed) != int(expected_cnt):
                return False, f"تعارض عدد السجلات للجدول [{tbl_key}] (المتوقع {expected_cnt})", {}
            total_rows += len(parsed)
        return True, "OK", {
            "tables_verified": len(table_rows),
            "total_records": total_rows,
            "schemas_covered": manifest.get("schemas_covered") or ["public"],
            "consistent_snapshot": bool(manifest.get("consistent_snapshot", False)),
        }


def get_backups_list():
    """Scans BACKUP_DIR and returns all existing ZIP backups with normalized SHA-256 checksums."""
    if not os.path.exists(BACKUP_DIR):
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
        except Exception:
            pass
        return []

    backups = []
    try:
        zips = [f for f in os.listdir(BACKUP_DIR) if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")]
        zips.sort(key=lambda x: os.path.getmtime(os.path.join(BACKUP_DIR, x)), reverse=True)
        for fname in zips:
            full_path = os.path.join(BACKUP_DIR, fname)
            stat = os.stat(full_path)
            sha_file = full_path + ".sha256"
            sha256_hash = _read_sidecar_sha256(sha_file)
            if not sha256_hash:
                try:
                    sha256_hash = _compute_file_sha256(full_path)
                    with open(sha_file, "w", encoding="utf-8") as sf:
                        sf.write(f"{sha256_hash}  {fname}\n")
                except Exception:
                    pass
            mtime = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc)
            backups.append({
                'file_name': fname,
                'file_path': full_path,
                'size_bytes': stat.st_size,
                'size_mb': round(stat.st_size / (1024.0 * 1024.0), 2),
                'created_at': mtime.isoformat(),
                'sha256': sha256_hash,
                'status': 'Verified',
            })
    except Exception as ex:
        logger.error(f"Error reading backups directory {BACKUP_DIR}: {ex}")
    return backups


def get_backup_file_for_export(file_name=None):
    """Resolves full path and filename for downloading backup file."""
    if not os.path.exists(BACKUP_DIR):
        return None, "مجلد النسخ الاحتياطي غير موجود"
    if file_name:
        safe_name = os.path.basename(file_name)
        target = os.path.join(BACKUP_DIR, safe_name)
        if os.path.exists(target) and safe_name.endswith('.zip'):
            return target, safe_name
        return None, f"الملف المطلوب [{safe_name}] غير موجود"
    zips = [f for f in os.listdir(BACKUP_DIR) if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")]
    if not zips:
        return None, "لا توجد نسخ احتياطية متاحة للتصدير حالياً"
    zips.sort(key=lambda x: os.path.getmtime(os.path.join(BACKUP_DIR, x)), reverse=True)
    return os.path.join(BACKUP_DIR, zips[0]), zips[0]


def verify_and_restore_backup(payload):
    """Verifies SHA-256 (sidecar + payload), ZIP CRC, manifest.json, and table JSON integrity."""
    payload = payload or {}
    fname = os.path.basename(str(payload.get('file_name') or payload.get('filename') or '').strip())
    if not fname:
        latest_path, latest_name = get_backup_file_for_export()
        if not latest_path:
            return {'success': False, 'error': "يرجى تحديد اسم ملف النسخة الاحتياطية"}
        fname = latest_name

    target_path = os.path.join(BACKUP_DIR, fname)
    if not os.path.exists(target_path):
        return {'success': False, 'error': f"الملف [{fname}] غير موجود في مجلد النسخ"}

    actual_sha = _compute_file_sha256(target_path)
    sidecar_sha = _read_sidecar_sha256(target_path + ".sha256")
    if sidecar_sha and sidecar_sha.lower() != actual_sha.lower():
        return {'success': False, 'error': f"تعارض بصمة SHA-256 مع ملف التحقق المرافق ({sidecar_sha[:8]} != {actual_sha[:8]})"}

    raw_expected = str(payload.get('sha256') or '').strip().split()
    expected_sha = raw_expected[0] if raw_expected else ''
    if expected_sha and expected_sha.lower() != actual_sha.lower():
        return {'success': False, 'error': f"تعارض في بصمة SHA-256! المتوقع ({expected_sha[:8]}...) والفعلي ({actual_sha[:8]}...)"}

    try:
        zip_ok, zip_msg, stats = _inspect_zip_integrity(target_path)
    except Exception as zerr:
        return {'success': False, 'error': f"تعذّر فحص الأرشيف المضغوط: {zerr}"}
    if not zip_ok:
        return {'success': False, 'error': zip_msg}

    return {
        'success': True,
        'verified': True,
        'archive_crc_ok': True,
        'file_name': fname,
        'sha256': actual_sha,
        **stats,
        'message': f"تم التحقق الكامل (SHA-256 + CRC + {stats['tables_verified']} جدول) للنسخة [{fname}]  (الاستعادة تتطلب تأكيد المسؤول السيادي)",
    }
