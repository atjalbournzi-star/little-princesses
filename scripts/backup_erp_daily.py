# scripts/backup_erp_daily.py
# Tenant-Isolated Automated Database + Media Snapshot & Signed SHA-256 + CRC32 System
# Covers all base tables across (public, studio, marketing) + storage/{tenant_id}/ media files.
# Standard: Strictly <= 220 lines per file

import os
import sys
import io
import json
import zipfile
import hashlib
import zlib
import datetime
import uuid
from decimal import Decimal
from psycopg2 import sql

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from db_client import get_db_cursor
from services.pg.pg_backup_media import (
    collect_tenant_media,
    compute_envelope_sig,
    compute_payload_sig,
    fold_media_into_hashes,
)
from services.security.tenant_context import apply_tenant_rls, get_current_tenant_id, is_valid_tenant_id

BACKUP_DIR = (os.environ.get('BACKUP_DIR') or '').strip() or os.path.join(os.path.expanduser('~'), 'ERP_Backups_Daily')
TARGET_SCHEMAS = ('public', 'studio', 'marketing')


def serialize_cell(val):
    """Lossless JSON serializer preserving exact Decimal strings (zero-float contract)."""
    if isinstance(val, (Decimal, uuid.UUID)):
        return str(val)
    if isinstance(val, (datetime.date, datetime.datetime)):
        return val.isoformat()
    if isinstance(val, (bytes, bytearray, memoryview)):
        return bytes(val).hex()
    return val


def compute_tenant_payload_signature(tenant_id: str, payload_crc32: str, payload_sha256: str) -> str:
    return compute_payload_sig(tenant_id, payload_crc32, payload_sha256)


def compute_tenant_envelope_signature(tenant_id: str, zip_crc32: str, zip_sha256: str) -> str:
    return compute_envelope_sig(tenant_id, zip_crc32, zip_sha256)


def discover_base_tables(cur, schemas=TARGET_SCHEMAS):
    cur.execute(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_schema = ANY(%s) AND table_type = 'BASE TABLE'
        ORDER BY table_schema, table_name;
        """,
        (list(schemas),),
    )
    return [(r['table_schema'], r['table_name']) for r in (cur.fetchall() or [])]


def prune_old_backups(backup_dir, max_keep=30):
    if not os.path.exists(backup_dir):
        return 0
    zips = [
        os.path.join(backup_dir, f) for f in os.listdir(backup_dir)
        if f.startswith("LP_ERP_Backup_") and f.endswith(".zip")
    ]
    zips.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    pruned = 0
    for old_file in zips[max_keep:]:
        try:
            os.remove(old_file)
            sha_file = old_file + ".sha256"
            if os.path.exists(sha_file):
                os.remove(sha_file)
            pruned += 1
        except Exception:
            pass
    return pruned


def run_erp_backup(backup_dir=None, max_keep=30, tenant_id=None, media_root=None):
    """Exports tenant-scoped base tables + storage/{tenant_id}/ media in a consistent signed snapshot."""
    tid = get_current_tenant_id(explicit=tenant_id)
    if not is_valid_tenant_id(tid):
        raise ValueError("Valid tenant_id is required to create an isolated backup")

    base_dir = (backup_dir or '').strip() or (os.environ.get('BACKUP_DIR') or '').strip() or BACKUP_DIR
    base_real = os.path.realpath(base_dir)
    target_dir = os.path.realpath(os.path.join(base_real, tid))
    if os.path.commonpath([base_real, target_dir]) != base_real:
        raise ValueError("Invalid tenant backup directory")
    os.makedirs(target_dir, exist_ok=True)

    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"LP_ERP_Backup_{tid}_{ts_str}"
    zip_path = os.path.join(target_dir, f"{base_name}.zip")

    table_bytes, table_counts, failed_tables = {}, {}, []
    total_records = 0

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;")
        apply_tenant_rls(cur, tenant_id=tid, system_bypass=False)
        for schema_name, tbl_name in discover_base_tables(cur):
            fq_key = f"{schema_name}.{tbl_name}"
            cur.execute("SAVEPOINT sp_backup_tbl;")
            try:
                cur.execute(sql.SQL("SELECT * FROM {}.{};").format(sql.Identifier(schema_name), sql.Identifier(tbl_name)))
                rows = cur.fetchall() or []
                serialized = [{k: serialize_cell(v) for k, v in dict(r).items()} for r in rows]
                cur.execute("RELEASE SAVEPOINT sp_backup_tbl;")
                encoded = json.dumps(serialized, indent=2, ensure_ascii=False).encode('utf-8')
                table_bytes[fq_key] = encoded
                table_counts[fq_key] = len(serialized)
                total_records += len(serialized)
            except Exception as tbl_err:
                cur.execute("ROLLBACK TO SAVEPOINT sp_backup_tbl;")
                cur.execute("RELEASE SAVEPOINT sp_backup_tbl;")
                failed_tables.append({"table": fq_key, "error": str(tbl_err)})

    if failed_tables:
        try:
            from services.observability import emit_critical_alert
            emit_critical_alert("BACKUP_JOB_FAILED", f"Backup aborted for {tid}: {len(failed_tables)} table(s) failed", tenant_id=tid, details={"failed_tables": failed_tables[:5]})
        except Exception:
            pass
        raise RuntimeError(f"Backup aborted: {len(failed_tables)} table(s) failed: {failed_tables[:5]}")

    media_bytes, media_entries = collect_tenant_media(tid, media_root=media_root)

    crc_val, sha_hasher = 0, hashlib.sha256()
    for fq_key in sorted(table_bytes.keys()):
        b_key = fq_key.encode('utf-8')
        b_val = table_bytes[fq_key]
        crc_val = zlib.crc32(b_key, crc_val)
        crc_val = zlib.crc32(b_val, crc_val)
        sha_hasher.update(b_key)
        sha_hasher.update(b_val)
    crc_val = fold_media_into_hashes(media_bytes, crc_val, sha_hasher)

    payload_crc32 = f"{(crc_val & 0xFFFFFFFF):08x}"
    payload_sha256 = sha_hasher.hexdigest()
    tenant_sig = compute_payload_sig(tid, payload_crc32, payload_sha256)

    manifest = {
        "backup_name": base_name,
        "format_version": "3.1",
        "tenant_id": tid,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "database_engine": "PostgreSQL (Supabase Cloud)",
        "consistent_snapshot": True,
        "zero_float_decimal": True,
        "schemas_covered": list(TARGET_SCHEMAS),
        "tables_count": len(table_counts),
        "total_records": total_records,
        "media_count": len(media_entries),
        "media_files": media_entries,
        "payload_crc32": payload_crc32,
        "payload_sha256": payload_sha256,
        "tenant_bound_signature": tenant_sig,
        "failed_tables": failed_tables,
        "table_rows": table_counts,
    }

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for fq_key in sorted(table_bytes.keys()):
            zf.writestr(f"tables/{fq_key}.json", table_bytes[fq_key])
        for rel_path in sorted(media_bytes.keys()):
            zf.writestr(f"media/{rel_path}", media_bytes[rel_path])

    zip_bytes = zip_buffer.getvalue()
    sha256_hash = hashlib.sha256(zip_bytes).hexdigest()
    zip_crc32 = f"{(zlib.crc32(zip_bytes) & 0xFFFFFFFF):08x}"
    envelope_sig = compute_envelope_sig(tid, zip_crc32, sha256_hash)

    with open(zip_path, "wb") as f:
        f.write(zip_bytes)
    with open(f"{zip_path}.sha256", "w", encoding="utf-8") as f:
        f.write(f"{sha256_hash}  {os.path.basename(zip_path)}  tenant={tid}  crc32={zip_crc32}  sig={envelope_sig}\n")

    pruned = prune_old_backups(target_dir, max_keep)
    return {
        "success": True,
        "tenant_id": tid,
        "backup_name": base_name,
        "zip_path": zip_path,
        "sha256": sha256_hash,
        "crc32": zip_crc32,
        "tenant_envelope_sha256": envelope_sig,
        "tenant_bound_signature": tenant_sig,
        "size_bytes": len(zip_bytes),
        "size_kb": round(len(zip_bytes) / 1024, 2),
        "total_records": total_records,
        "tables_count": len(table_counts),
        "media_count": len(media_entries),
        "schemas_covered": list(TARGET_SCHEMAS),
        "consistent_snapshot": True,
        "failed_tables": failed_tables,
        "pruned_old_backups": pruned,
        "message": f"تم إنشاء النسخة الاحتياطية المعزولة بنجاح ({base_name}.zip - {len(table_counts)} جدول + {len(media_entries)} مرفق)",
    }


if __name__ == '__main__':
    res = run_erp_backup()
    print(f"OK {res['tenant_id']} -> {res['zip_path']} sha256={res['sha256']} crc32={res['crc32']} media={res['media_count']}")
