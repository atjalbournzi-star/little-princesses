# scripts/run_migrations.py
# Explicit Versioned Migration Runner with SHA-256 Ledger (Matches CI Gate 7 Contract)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import glob
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from db_client import get_db_cursor

load_dotenv()

LEDGER_DDL = """
CREATE TABLE IF NOT EXISTS public.schema_migrations_ledger (
    version VARCHAR(16) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
"""


def _discover_forward_migrations() -> list[Path]:
    mig_dir = Path(__file__).resolve().parents[1] / "migrations"
    return sorted(
        Path(p) for p in glob.glob(str(mig_dir / "[0-9][0-9][0-9]_*.sql"))
        if not p.endswith("_rollback.sql")
    )


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_ledger_safe() -> dict[str, str]:
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        cur.execute("SELECT to_regclass('public.schema_migrations_ledger') AS tbl;")
        if not cur.fetchone()["tbl"]:
            return {}
        cur.execute("SELECT version, sha256 FROM public.schema_migrations_ledger ORDER BY version;")
        return {r["version"]: r["sha256"] for r in cur.fetchall()}


def _record_ledger_entry(cur, version: str, filename: str, digest: str):
    cur.execute(
        "INSERT INTO public.schema_migrations_ledger (version, filename, sha256) "
        "VALUES (%s, %s, %s) "
        "ON CONFLICT (version) DO UPDATE SET filename = EXCLUDED.filename, "
        "sha256 = EXCLUDED.sha256, applied_at = CURRENT_TIMESTAMP;",
        (version, filename, digest),
    )


def _ensure_ledger_table():
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute(LEDGER_DDL)


def run_all_migrations(dry_run: bool = False, status_only: bool = False, baseline_up_to: str = ""):
    sql_files = _discover_forward_migrations()
    recorded = _read_ledger_safe()
    print(f"Found {len(sql_files)} numbered migrations | ledger recorded={len(recorded)}")

    if not dry_run and not status_only:
        _ensure_ledger_table()
        recorded = _read_ledger_safe()

    baseline_num = int(baseline_up_to) if baseline_up_to else 0
    applied, skipped, baselined = 0, 0, 0

    for path in sql_files:
        ver, name, digest = path.name[:3], path.name, _file_sha256(path)
        if ver in recorded:
            if recorded[ver] != digest:
                raise RuntimeError(f"Checksum mismatch for already-applied migration {name}")
            print(f"  [SKIP] {name} (ledger sha256 verified)")
            skipped += 1
            continue

        if status_only or dry_run:
            tag = "BASELINE-PENDING" if baseline_num and int(ver) <= baseline_num else "PENDING"
            print(f"  [{tag}] {name} (sha256={digest[:12]})")
            continue

        if baseline_num and int(ver) <= baseline_num:
            with get_db_cursor(commit=True, system_bypass=True) as cur:
                _record_ledger_entry(cur, ver, name, digest)
            print(f"  [BASELINED] {name} (recorded without re-execution)")
            baselined += 1
            continue

        sql_text = path.read_text(encoding="utf-8")
        with get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute(sql_text)
            _record_ledger_entry(cur, ver, name, digest)
        print(f"  [APPLIED] {name}")
        applied += 1

    print(f"Summary: applied={applied}, baselined={baselined}, skipped={skipped}, total={len(sql_files)}")


def main():
    parser = argparse.ArgumentParser(description="Versioned PostgreSQL Migration Runner (SHA-256 Ledger)")
    parser.add_argument("--dry-run", action="store_true", help="Read-only preview of pending migrations")
    parser.add_argument("--status", action="store_true", help="Read-only ledger status report")
    parser.add_argument("--baseline-up-to", default="", help="Record versions <= NNN in ledger without executing SQL")
    args = parser.parse_args()
    run_all_migrations(dry_run=args.dry_run, status_only=args.status, baseline_up_to=args.baseline_up_to.strip())


if __name__ == "__main__":
    main()
