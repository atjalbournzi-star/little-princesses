# scripts/backup_erp_daily.py
# Off-Project Automated Daily Database Snapshot & Retention System
# Covers all base tables across (public, studio, marketing) in a consistent read-only snapshot.
# Standard: Strictly <= 220 lines per file

import os
import sys
import io
import json
import zipfile
import hashlib
import datetime
import uuid
from decimal import Decimal
from psycopg2 import sql

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from db_client import get_db_cursor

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


def discover_base_tables(cur, schemas=TARGET_SCHEMAS):
    """Discovers every real BASE TABLE across all ERP schemas dynamically (excludes views)."""
    cur.execute(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_schema = ANY(%s)
          AND table_type = 'BASE TABLE'
        ORDER BY table_schema, table_name;
        """,
        (list(schemas),),
    )
    return [(r['table_schema'], r['table_name']) for r in (cur.fetchall() or [])]


def prune_old_backups(backup_dir, max_keep=30):
    """Retains latest max_keep backups and prunes older archives with companion checksums."""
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
        except Exception as e:
            print(f"Prune notice: {e}")
    return pruned


def run_erp_backup(backup_dir=None, max_keep=30):
    """
    Exports all live PostgreSQL base tables (public, studio, marketing) inside a single
    REPEATABLE READ READ ONLY snapshot with per-table SAVEPOINT protection, exact Decimal
    strings, manifest.json, SHA-256 checksum, and 30-day retention.
    """
    target_dir = (backup_dir or '').strip() or (os.environ.get('BACKUP_DIR') or '').strip() or BACKUP_DIR
    os.makedirs(target_dir, exist_ok=True)
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"LP_ERP_Backup_{ts_str}"
    zip_path = os.path.join(target_dir, f"{base_name}.zip")

    table_data = {}
    table_counts = {}
    failed_tables = []
    total_records = 0

    with get_db_cursor(commit=False) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;")
        all_tables = discover_base_tables(cur)
        for schema_name, tbl_name in all_tables:
            fq_key = f"{schema_name}.{tbl_name}"
            cur.execute("SAVEPOINT sp_backup_tbl;")
            try:
                stmt = sql.SQL("SELECT * FROM {}.{};").format(
                    sql.Identifier(schema_name), sql.Identifier(tbl_name)
                )
                cur.execute(stmt)
                rows = cur.fetchall() or []
                serialized = [
                    {k: serialize_cell(v) for k, v in dict(r).items()}
                    for r in rows
                ]
                cur.execute("RELEASE SAVEPOINT sp_backup_tbl;")
                table_data[fq_key] = serialized
                table_counts[fq_key] = len(serialized)
                total_records += len(serialized)
            except Exception as tbl_err:
                cur.execute("ROLLBACK TO SAVEPOINT sp_backup_tbl;")
                cur.execute("RELEASE SAVEPOINT sp_backup_tbl;")
                failed_tables.append({"table": fq_key, "error": str(tbl_err)})

    if failed_tables:
        raise RuntimeError(f"Backup aborted: {len(failed_tables)} table(s) failed: {failed_tables[:5]}")

    manifest = {
        "backup_name": base_name,
        "format_version": "2.0",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "database_engine": "PostgreSQL (Supabase Cloud)",
        "consistent_snapshot": True,
        "zero_float_decimal": True,
        "schemas_covered": list(TARGET_SCHEMAS),
        "tables_count": len(table_counts),
        "total_records": total_records,
        "failed_tables": failed_tables,
        "table_rows": table_counts,
    }

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, mode='w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for fq_key, rows in table_data.items():
            zf.writestr(f"tables/{fq_key}.json", json.dumps(rows, indent=2, ensure_ascii=False))

    zip_bytes = zip_buffer.getvalue()
    sha256_hash = hashlib.sha256(zip_bytes).hexdigest()

    with open(zip_path, "wb") as f:
        f.write(zip_bytes)
    with open(f"{zip_path}.sha256", "w", encoding="utf-8") as f:
        f.write(f"{sha256_hash}  {os.path.basename(zip_path)}\n")

    pruned = prune_old_backups(target_dir, max_keep)
    return {
        "success": True,
        "backup_name": base_name,
        "zip_path": zip_path,
        "sha256": sha256_hash,
        "size_bytes": len(zip_bytes),
        "size_kb": round(len(zip_bytes) / 1024, 2),
        "total_records": total_records,
        "tables_count": len(table_counts),
        "schemas_covered": list(TARGET_SCHEMAS),
        "consistent_snapshot": True,
        "failed_tables": failed_tables,
        "table_counts": table_counts,
        "pruned_old_backups": pruned,
        "message": f"تم إنشاء النسخة الاحتياطية الكاملة بنجاح  ({base_name}.zip - {len(table_counts)} جدول)",
    }


if __name__ == '__main__':
    print(" بدء النسخ الاحتياطي الشامل لقاعدة بيانات Little Princesses ERP...")
    res = run_erp_backup()
    print(f" تم الحفظ بنجاح: {res['zip_path']}")
    print(f" بصمة SHA-256: {res['sha256']}")
    print(f" إجمالي السجلات: {res['total_records']} عبر {res['tables_count']} جدول ({', '.join(res['schemas_covered'])})")
    if res['pruned_old_backups'] > 0:
        print(f" تم حذف {res['pruned_old_backups']} نسخة قديمة وفق سياسة الاحتفاظ")
