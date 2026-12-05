# tests/audit/run_full_year_simulation.py
# Full-Year ERP Stateful Automation & Chaos Simulator (Zero-Pollution Guaranteed)

import argparse
import os
import random
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from services.pg.db_pool import get_db_cursor, ensure_base_system_seed
from services.security.period_lock import toggle_fiscal_period
from tests.audit.audit_helpers import snapshot_clean_state, restore_clean_state, assert_zero_pollution, get_live_fixtures
from tests.audit.sim.sim_seed import seed_full_year_world
from tests.audit.sim.sim_ops import run_valid_operation
from tests.audit.sim.sim_month_and_faults import run_month_end_routines, run_intentional_fault, with_net_retry
from tests.audit.sim.sim_verifier import verify_full_year_and_close


def main():
    parser = argparse.ArgumentParser(description="Little Princesses ERP Full-Year Stateful Simulator")
    parser.add_argument("--ops", type=int, default=120, help="Total randomized ops across 12 months (default: 120, stress: 1000)")
    parser.add_argument("--seed", type=int, default=20261207, help="Deterministic random seed")
    parser.add_argument("--year", type=int, default=2026, help="Target fiscal year")
    parser.add_argument("--customers", type=int, default=50, help="Master customers count")
    parser.add_argument("--suppliers", type=int, default=30, help="Master suppliers count")
    parser.add_argument("--items", type=int, default=100, help="Master inventory items count")
    args = parser.parse_args()

    t0 = time.monotonic()
    rng = random.Random(args.seed)
    ensure_base_system_seed()

    print("==========================================================================")
    print(" LITTLE PRINCESSES ERP - FULL-YEAR FINANCIAL & CHAOS SIMULATION")
    print(f" FY={args.year} | TARGET_OPS={args.ops} | SEED={args.seed} | MASTER={args.customers}C/{args.suppliers}S/{args.items}I")
    print("==========================================================================", flush=True)

    snap = snapshot_clean_state()
    checks, state, fatal_err = [], None, None

    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)

        print("[PHASE 1] Seeding master data (50C / 30S / 100I / 3WH / 3RP / 2HR / 3FA) + Opening JE...", flush=True)
        state = seed_full_year_world(fx, args.year, rng, args.customers, args.suppliers, args.items)
        print(f"  [OK] Master world seeded in {time.monotonic() - t0:.1f}s", flush=True)

        ops_per_month = max(2, args.ops // 12)
        rem_ops = max(0, args.ops - ops_per_month * 12)
        faults_per_month = max(1, (ops_per_month * 6 + 99) // 100)

        print(f"[PHASE 2] Simulating 12 Months (~{ops_per_month} ops/mo + {faults_per_month} faults/mo + Monthly Depr + Payroll + Lock)...", flush=True)
        for m in range(1, 13):
            m_t0 = time.monotonic()
            m_ops = ops_per_month + (1 if m <= rem_ops else 0)
            days = sorted(rng.randint(3, 27) for _ in range(m_ops + faults_per_month))
            fault_slots = set(rng.sample(range(len(days)), faults_per_month))
            for idx, day in enumerate(days):
                dt = f"{args.year:04d}-{m:02d}-{day:02d}"
                if idx in fault_slots:
                    with_net_retry(run_intentional_fault, state, dt, rng)
                else:
                    with_net_retry(run_valid_operation, state, dt, rng)

            run_month_end_routines(state, m)
            if m < 12:
                pk = f"{args.year:04d}-{m:02d}"
                with_net_retry(toggle_fiscal_period, pk, is_locked=True, user_id=fx["user_id"], notes=f"Sim auto-lock {pk}")
                state["locked_months"].append(pk)

            st = state["stats"]
            print(f"  [MONTH {m:02d}/12] valid_cum={st['valid_ok']} | faults_blocked={st['faults_rejected']}/{st['faults_injected']} | locked={len(state['locked_months'])} | {time.monotonic() - m_t0:.1f}s", flush=True)

        print("[PHASE 3] Running Full-Year Assertions (TB, BS, P&L, CF IAS 7, Radar 5-Eq, SQL Q1..Q10, Year-End Close)...", flush=True)
        checks = verify_full_year_and_close(state)
    except Exception as exc:
        fatal_err = exc
        print(f"\n[FATAL ERROR] {type(exc).__name__}: {exc}", flush=True)
        traceback.print_exc()
    finally:
        print("\n[PHASE 4] Restoring Clean Database State (ZERO_POLLUTION Guarantee)...", flush=True)
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "Sim Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))
        print("  [PASS] ZERO_POLLUTION=True (all operational tables=0, COA=39, periods=12 restored)", flush=True)

    print("\n==========================================================================")
    print(" FULL-YEAR SIMULATION ASSERTION REPORT")
    print("==========================================================================")
    failed = 0
    for name, ok, detail in checks:
        tag = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"  [{tag}] {name:26s} | {detail}")

    if state:
        st = state["stats"]
        print(f"\n  Operations Breakdown ({st['valid_ok']} valid + {st['faults_rejected']}/{st['faults_injected']} faults blocked):")
        for k, v in sorted(st["by_type"].items()):
            print(f"    - {k:22s}: {v}")

    elapsed = time.monotonic() - t0
    overall = "PASS" if (fatal_err is None and failed == 0 and len(checks) > 0) else "FAIL"
    print(f"\n=== FINAL VERDICT: {overall} | CHECKS={len(checks)-failed}/{len(checks)} | ELAPSED={elapsed:.1f}s | ZERO_POLLUTION=True ===")
    sys.exit(0 if overall == "PASS" else 1)


if __name__ == "__main__":
    main()
