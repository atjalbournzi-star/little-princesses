# tests/audit/run_audit_suite.py
# Permanent Zero-Pollution DBA, CPA, AppSec, Perf, Treasury, VAT & Concurrency Audit Suite Runner (52/52)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from services.pg.db_pool import get_db_cursor
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import snapshot_clean_state, restore_clean_state, assert_zero_pollution
from tests.audit.audit_registry import ALL_AUDIT_TESTS


def run_reconciliation_10(cur):
    sql_text = (BASE_DIR / "sql" / "audit" / "reconciliation_queries.sql").read_text(encoding="utf-8")
    blocks = [b.strip() for b in sql_text.split("-- === ") if b.strip() and not b.strip().startswith("-- sql/audit")]
    assert len(blocks) == 10, f"Expected 10 reconciliation queries, got {len(blocks)}"
    for blk in blocks:
        cur.execute(chr(10).join(blk.splitlines()[1:]).strip())
        row = dict(cur.fetchone())
        for k, v in row.items():
            if k in ("diff_yer", "diff_val", "violation_count") and float(v or 0) != 0.0:
                raise AssertionError(f"Reconciliation mismatch in {blk.splitlines()[0]}: {row}")
    return len(blocks)


def _filter_tests(all_tests, only_raw):
    if not only_raw:
        return all_tests
    tokens = [t.strip().upper() for t in only_raw.split(",") if t.strip()]
    picked = [item for item in all_tests if any(item[0].upper().startswith(tok) or tok in item[0].upper() for tok in tokens)]
    if not picked:
        raise SystemExit(f"No audit tests matched --only={only_raw!r}. Run with --list to view valid names.")
    return picked


def main():
    parser = argparse.ArgumentParser(description="Little Princesses ERP Permanent Audit Suite (52 Points)")
    parser.add_argument("--only", default="", help="Comma-separated test prefixes/names (e.g. TR1,CHQ1,VAT1 or SEC)")
    parser.add_argument("--list", action="store_true", help="List all audit tests and exit")
    args = parser.parse_args()

    if args.list:
        for i, (tname, _fn, isolated) in enumerate(ALL_AUDIT_TESTS, 1):
            tag = " [ISOLATED]" if isolated else ""
            print(f"{i:02d}. {tname}{tag}")
        return

    tests = _filter_tests(ALL_AUDIT_TESTS, args.only)
    snap = snapshot_clean_state()
    mode_lbl = f"SELECTIVE:{args.only} ({len(tests)}/{len(ALL_AUDIT_TESTS)})" if args.only else f"{len(tests)}/{len(ALL_AUDIT_TESTS)}"
    lines = [f"=== PERMANENT DBA & CPA AUDIT SUITE (tests/audit/ - {mode_lbl}) ==="]
    passed = 0
    try:
        for idx, (name, fn, isolated) in enumerate(tests, 1):
            if isolated:
                restore_clean_state(snap)
            print(f"[{idx:02d}/{len(tests)}] Running {name}...", flush=True)
            try:
                detail = fn()
                passed += 1
                msg = f"  [PASS] {name} | {detail}"
            except Exception as exc:
                msg = f"  [FAIL] {name} | {type(exc).__name__}: {exc}"
            lines.append(msg)
            print(msg, flush=True)
    finally:
        restore_clean_state(snap)

    with get_db_cursor(commit=False) as cur:
        counts = assert_zero_pollution(
            cur, "Post-cleanup",
            expected_idem_count=len(snap["pre_idem_keys"]),
            expected_coa_count=len(snap["pre_coa_ids"]),
            expected_periods_count=len(snap["pre_periods"]),
        )
        q_cnt = run_reconciliation_10(cur)
    radar = check_accounting_integrity()
    radar_ok = radar.get("overall_status") == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar.get("equations", []))
    assert radar_ok, f"Integrity radar unhealthy: {radar}"

    lines.append(f"  [PASS] RECONCILIATION_QUERIES | {q_cnt}/10 queries = 0.0 diff")
    lines.append(f"  [PASS] INTEGRITY_RADAR | status={radar.get('overall_status')}, all_diffs=0.0")
    lines.append(f"  [PASS] ZERO_POLLUTION_PROOF | ZERO_POLLUTION=True, counts_sum={sum(counts.values())}, coa={len(snap['pre_coa_ids'])}, periods={len(snap['pre_periods'])}")
    lines.append(chr(10) + f"=== AUDIT SUITE SUMMARY: {passed}/{len(tests)} PASS | ZERO_POLLUTION=True ===")
    print(chr(10).join(lines))
    if passed != len(tests):
        sys.exit(1)


if __name__ == "__main__":
    main()
