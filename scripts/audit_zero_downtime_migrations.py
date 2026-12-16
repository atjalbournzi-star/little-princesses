#!/usr/bin/env python3
"""Zero-Downtime Migration Policy Audit (Expand-Contract + Gate 7 Aware)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

MIN_ENFORCED_VERSION = 37
REPO_ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = REPO_ROOT / "migrations"
ONLINE_IDX_DIR = MIGRATIONS_DIR / "online_indexes"

RE_VER = re.compile(r"^(\d{3})_.*\.sql$")
RE_CONCURRENTLY = re.compile(r"\bCONCURRENTLY\b", re.IGNORECASE)
RE_LOCK_TIMEOUT = re.compile(r"SET\s+(?:LOCAL\s+)?lock_timeout\s*=", re.IGNORECASE)
RE_ALTER_TYPE = re.compile(
    r"ALTER\s+TABLE\s+\S+[\s\S]{0,120}?ALTER\s+COLUMN\s+\S+[\s\S]{0,60}?\bTYPE\b",
    re.IGNORECASE,
)
RE_DROP_DESTRUCTIVE = re.compile(r"\bDROP\s+(?:TABLE|COLUMN)\b", re.IGNORECASE)
RE_EXPLICIT_LOCK = re.compile(r"\bLOCK\s+TABLE\b", re.IGNORECASE)
RE_ADD_CONSTRAINT = re.compile(
    r"ADD\s+CONSTRAINT\s+\S+\s+(?:CHECK|FOREIGN\s+KEY)\b[^;]*;",
    re.IGNORECASE,
)
RE_CREATE_IDX = re.compile(r"CREATE\s+(?:UNIQUE\s+)?INDEX\b([^;\n]*)", re.IGNORECASE)
RE_ALLOW_LOCK = re.compile(r"--\s*ALLOW_LOCK_REASON:\s*\S+", re.IGNORECASE)


def strip_sql_comments(sql: str) -> str:
    no_block = re.sub(r"/\*[\s\S]*?\*/", " ", sql)
    return re.sub(r"--[^\n]*", " ", no_block)


def audit_transactional_migration(path: Path) -> list[str]:
    errs: list[str] = []
    raw_bytes = path.read_bytes()
    if b"\r\n" in raw_bytes:
        errs.append("CRLF line endings detected (must be LF for SHA-256 parity)")

    text = raw_bytes.decode("utf-8")
    has_override = bool(RE_ALLOW_LOCK.search(text))
    code = strip_sql_comments(text)

    if RE_CONCURRENTLY.search(code):
        errs.append(
            "CONCURRENTLY forbidden in migrations/*.sql (breaks Gate 7 tx block); "
            "place live indexes in migrations/online_indexes/."
        )
    if not RE_LOCK_TIMEOUT.search(code):
        errs.append("Missing `SET LOCAL lock_timeout = '...'` guard.")

    if not has_override:
        if RE_ALTER_TYPE.search(code):
            errs.append("Blocking `ALTER COLUMN ... TYPE` without ALLOW_LOCK_REASON.")
        if RE_DROP_DESTRUCTIVE.search(code):
            errs.append("Destructive `DROP TABLE/COLUMN` without ALLOW_LOCK_REASON.")
        if RE_EXPLICIT_LOCK.search(code):
            errs.append("Explicit `LOCK TABLE` without ALLOW_LOCK_REASON.")
        for m in RE_ADD_CONSTRAINT.finditer(code):
            if "NOT VALID" not in m.group(0).upper():
                errs.append(
                    "ADD CONSTRAINT (CHECK/FK) without `NOT VALID` (full-table lock)."
                )
    return errs


def audit_online_index(path: Path) -> list[str]:
    errs: list[str] = []
    raw_bytes = path.read_bytes()
    if b"\r\n" in raw_bytes:
        errs.append("CRLF line endings detected (must be LF)")
    code = strip_sql_comments(raw_bytes.decode("utf-8"))
    for m in RE_CREATE_IDX.finditer(code):
        stmt = m.group(0).upper()
        if "CONCURRENTLY" not in stmt or "IF NOT EXISTS" not in stmt:
            errs.append(
                f"Online index must use CONCURRENTLY IF NOT EXISTS: {m.group(0)[:70]}"
            )
    return errs


def main() -> int:
    failures: list[str] = []
    for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if "rollback" in f.name.lower():
            continue
        m = RE_VER.match(f.name)
        if not m or int(m.group(1)) < MIN_ENFORCED_VERSION:
            continue
        for e in audit_transactional_migration(f):
            failures.append(f"{f.relative_to(REPO_ROOT)}: {e}")

    if ONLINE_IDX_DIR.exists():
        for f in sorted(ONLINE_IDX_DIR.glob("*.sql")):
            for e in audit_online_index(f):
                failures.append(f"{f.relative_to(REPO_ROOT)}: {e}")

    if failures:
        print("ZERO-DOWNTIME MIGRATION AUDIT FAILED:")
        for item in failures:
            print(f"  - {item}")
        return 1

    print(f"OK: Zero-Downtime Migration Audit passed (enforced >= {MIN_ENFORCED_VERSION:03d}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
