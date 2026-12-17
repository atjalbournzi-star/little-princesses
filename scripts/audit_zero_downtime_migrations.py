#!/usr/bin/env python3
"""Wave 44 (DR2): Zero-Downtime Expand-Contract Migration Policy Audit (<= 200 lines)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

MIN_ENFORCED_VERSION = 36
REPO_ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = REPO_ROOT / "migrations"
ONLINE_IDX_DIR = MIGRATIONS_DIR / "online_indexes"

# Frozen historical ceiling for immutable already-applied migrations (<= 044); 045+ MUST be 0.
FROZEN_LEGACY_CEILINGS: dict[str, int] = {"036": 1, "039": 2, "041": 2, "043": 1, "044": 4}
RUNTIME_CODE_DIRS = ("services", "routes", "domains", "erp_core")

RE_VER = re.compile(r"^(\d{3})_.*\.sql$")
RE_CONCURRENTLY = re.compile(r"\bCONCURRENTLY\b", re.IGNORECASE)
RE_LOCK_TIMEOUT = re.compile(r"SET\s+(?:LOCAL\s+)?lock_timeout\s*=", re.IGNORECASE)
RE_EXPLICIT_LOCK = re.compile(r"\bLOCK\s+TABLE\b", re.IGNORECASE)
RE_DROP_TABLE = re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE)
RE_ALLOW_LOCK = re.compile(r"--\s*ALLOW_LOCK_REASON:\s*\S+", re.IGNORECASE)
RE_CREATE_IDX = re.compile(r"CREATE\s+(?:UNIQUE\s+)?INDEX\b([^;\n]*)", re.IGNORECASE)
RE_ALTER_STMT = re.compile(
    r"\bALTER\s+TABLE\s+(?:ONLY\s+)?(?:IF\s+EXISTS\s+)?([a-z0-9_.\"]+)\s+([^;]+);",
    re.IGNORECASE,
)
RE_CLAUSE_SPLIT = re.compile(r",\s*(?=(?:ADD|ALTER|DROP)\b)", re.IGNORECASE)
RE_ADD_COL = re.compile(
    r"^ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?!(?:CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|CHECK)\b)([a-z_][a-z0-9_]*)\s+(.+)$",
    re.IGNORECASE | re.DOTALL,
)
RE_ALTER_TYPE = re.compile(r"^ALTER\s+(?:COLUMN\s+)?([a-z_][a-z0-9_]*)\s+(?:SET\s+DATA\s+)?TYPE\b", re.IGNORECASE)
RE_ADD_CON = re.compile(r"^ADD\s+CONSTRAINT\s+(\S+)\s+(?:CHECK|FOREIGN\s+KEY)\b", re.IGNORECASE)
RE_DROP_COL = re.compile(r"^DROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?([a-z_][a-z0-9_]*)\b", re.IGNORECASE)
RE_VOLATILE_DEF = re.compile(
    r"\bDEFAULT\b[\s\S]{0,80}?\b(?:random|clock_timestamp|timeofday|gen_random_uuid|uuid_generate_v4)\s*\(",
    re.IGNORECASE,
)

_PY_CORPUS_CACHE: list[tuple[str, str]] | None = None


def strip_sql_comments(sql: str) -> str:
    no_block = re.sub(r"/\*[\s\S]*?\*/", " ", sql)
    return re.sub(r"--[^\n]*", " ", no_block)


def _load_runtime_py_corpus(root: Path = REPO_ROOT) -> list[tuple[str, str]]:
    global _PY_CORPUS_CACHE
    if root == REPO_ROOT and _PY_CORPUS_CACHE is not None:
        return _PY_CORPUS_CACHE
    corpus: list[tuple[str, str]] = []
    app_py = root / "app.py"
    if app_py.exists():
        corpus.append(("app.py", app_py.read_text(encoding="utf-8", errors="ignore")))
    for rel_dir in RUNTIME_CODE_DIRS:
        base = root / rel_dir
        if not base.exists():
            continue
        for pyf in base.rglob("*.py"):
            if "__pycache__" in pyf.parts or "tests" in pyf.parts:
                continue
            corpus.append((str(pyf.relative_to(root)), pyf.read_text(encoding="utf-8", errors="ignore")))
    if root == REPO_ROOT:
        _PY_CORPUS_CACHE = corpus
    return corpus


def find_python_column_refs(col_name: str, root: Path = REPO_ROOT) -> list[str]:
    pat = re.compile(rf"\b{re.escape(col_name)}\b")
    hits = [rel for rel, txt in _load_runtime_py_corpus(root) if pat.search(txt)]
    return hits[:5]


def audit_sql_text(text: str, check_code_refs: bool = True, raw_bytes: bytes | None = None) -> list[str]:
    errs: list[str] = []
    if raw_bytes is not None and b"\r\n" in raw_bytes:
        errs.append("CRLF line endings detected (must be LF for SHA-256 parity)")

    has_override = bool(RE_ALLOW_LOCK.search(text))
    code = strip_sql_comments(text)

    if RE_CONCURRENTLY.search(code):
        errs.append("CONCURRENTLY forbidden in migrations/*.sql; place live indexes in migrations/online_indexes/.")
    if not RE_LOCK_TIMEOUT.search(code):
        errs.append("Missing `SET LOCAL lock_timeout = '...'` guard.")

    if not has_override:
        if RE_EXPLICIT_LOCK.search(code):
            errs.append("Explicit `LOCK TABLE` without ALLOW_LOCK_REASON.")
        if RE_DROP_TABLE.search(code):
            errs.append("Destructive `DROP TABLE` without ALLOW_LOCK_REASON.")

    for m_stmt in RE_ALTER_STMT.finditer(code):
        body = m_stmt.group(2).strip()
        for raw_clause in RE_CLAUSE_SPLIT.split(body):
            clause = raw_clause.strip()
            m_drop = RE_DROP_COL.match(clause)
            if m_drop:
                col = m_drop.group(1)
                if check_code_refs:
                    refs = find_python_column_refs(col)
                    if refs:
                        errs.append(f"DROP COLUMN `{col}` still referenced in runtime Python code ({', '.join(refs[:2])}).")
                if not has_override:
                    errs.append(f"Destructive `DROP COLUMN {col}` without ALLOW_LOCK_REASON.")
                continue
            if has_override:
                continue
            m_add = RE_ADD_COL.match(clause)
            if m_add:
                col, col_def = m_add.group(1), m_add.group(2)
                if re.search(r"\bNOT\s+NULL\b", col_def, re.IGNORECASE):
                    if not re.search(r"\bDEFAULT\b", col_def, re.IGNORECASE):
                        errs.append(f"ADD COLUMN `{col}` NOT NULL without DEFAULT (full-table lock; use Expand-Contract).")
                    elif RE_VOLATILE_DEF.search(col_def):
                        errs.append(f"ADD COLUMN `{col}` NOT NULL with volatile DEFAULT (triggers full-table rewrite).")
                continue
            if RE_ALTER_TYPE.match(clause):
                errs.append("Blocking `ALTER COLUMN ... TYPE` without ALLOW_LOCK_REASON (use Expand-Contract).")
                continue
            if RE_ADD_CON.match(clause) and "NOT VALID" not in clause.upper():
                errs.append("ADD CONSTRAINT (CHECK/FK) without `NOT VALID` (full-table lock; split ADD + VALIDATE).")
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
            errs.append(f"Online index must use CONCURRENTLY IF NOT EXISTS: {m.group(0)[:70]}")
    return errs


def audit_all_migrations() -> tuple[list[str], int, int]:
    failures: list[str] = []
    checked, grandfathered = 0, 0
    for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if "rollback" in f.name.lower():
            m_rb = RE_VER.match(f.name)
            if m_rb and int(m_rb.group(1)) >= 37 and b"\r\n" in f.read_bytes():
                failures.append(f"{f.relative_to(REPO_ROOT)}: CRLF line endings detected in rollback script")
            continue
        m = RE_VER.match(f.name)
        if not m or int(m.group(1)) < MIN_ENFORCED_VERSION:
            continue
        checked += 1
        ver = m.group(1)
        raw = f.read_bytes()
        errs = audit_sql_text(raw.decode("utf-8"), check_code_refs=True, raw_bytes=raw)
        ceil = FROZEN_LEGACY_CEILINGS.get(ver, 0)
        if errs and len(errs) <= ceil:
            grandfathered += len(errs)
            continue
        for e in errs:
            failures.append(f"{f.relative_to(REPO_ROOT)}: {e}")

    if ONLINE_IDX_DIR.exists():
        for f in sorted(ONLINE_IDX_DIR.glob("*.sql")):
            for e in audit_online_index(f):
                failures.append(f"{f.relative_to(REPO_ROOT)}: {e}")
    return failures, checked, grandfathered


def main() -> int:
    failures, checked, grandfathered = audit_all_migrations()
    if failures:
        print("ZERO-DOWNTIME MIGRATION AUDIT FAILED:")
        for item in failures:
            print(f"  - {item}")
        return 1
    print(
        f"OK: Zero-Downtime Migration Audit passed "
        f"(checked={checked} from >={MIN_ENFORCED_VERSION:03d}, frozen_legacy={grandfathered}, new_violations=0)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
