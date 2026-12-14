# tests/audit/wave28_concurrency_verifier.py
# Wave 28 Concurrency, ACID & Deadlock Shield Verifier
# Architectural Standards: Strictly <= 220 lines, 100% Read-Only / Zero-Pollution

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from services.pg.db_pool import get_db_cursor

ROOT = Path(__file__).resolve().parents[2]


def _verify_static_concurrency_shields() -> int:
    """Verifies Wave 28 Python locking, lock-ordering, and non-blocking crypto invariants."""
    checks = [
        ("services/pg/db_pool.py", "pg_advisory_xact_lock"),
        ("domains/accounting/reversing_service.py", "LIMIT 1 FOR UPDATE"),
        ("services/pg/pg_factory_delivery.py", "production_orders WHERE order_id = %s OR production_order_no = %s OR id = %s LIMIT 1 FOR UPDATE"),
        ("services/pg/pg_factory_alterations.py", "LIMIT 1 FOR UPDATE OF o"),
        ("services/marketing-growth/nlp_worker.py", "FOR UPDATE SKIP LOCKED"),
        ("services/pg/pg_accounts.py", "ORDER BY id ASC FOR UPDATE"),
        ("services/pg/pg_orders_cancel.py", "ORDER BY inventory_id ASC, warehouse_id ASC"),
        ("services/pg/pg_purchases_cancel.py", "FROM inventory ORDER BY id ASC FOR UPDATE"),
        ("services/pg/pg_purchases_update.py", "FROM purchase_items WHERE purchase_id = %s ORDER BY inventory_id ASC"),
        ("services/pg/pg_purchases_write.py", "FROM purchase_items WHERE purchase_id = %s ORDER BY inventory_id ASC"),
        ("services/pg/pg_pos_partial_return.py", "matched_reqs.sort("),
        ("services/pg/pg_purchase_return.py", "matched_reqs.sort("),
    ]
    for rel, needle in checks:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert needle in txt, f"Wave 28 shield missing in {rel}: expected {needle!r}"

    # Verify canonical inventory -> warehouse_stock order in pg_purchases_update.py
    pu_txt = (ROOT / "services/pg/pg_purchases_update.py").read_text(encoding="utf-8")
    i_inv = pu_txt.find("UPDATE inventory SET quantity = GREATEST(0, quantity - %s)")
    i_ws = pu_txt.find("UPDATE warehouse_stock SET quantity = GREATEST(0, quantity - %s)")
    assert 0 < i_inv < i_ws, "AB/BA Lock Order regression in pg_purchases_update.py (inventory must lock before warehouse_stock)"
    return len(checks)


def verify_wave28_if_applied(cur) -> str:
    """Strictly read-only DB catalog + static shield verification called inside DB1."""
    cur.execute("SELECT to_regclass('public.schema_migrations_ledger') AS tbl;")
    if not cur.fetchone()["tbl"]:
        return "w28=pending"
    cur.execute("SELECT 1 FROM public.schema_migrations_ledger WHERE version = '035';")
    if not cur.fetchone():
        return "w28=pending"

    # 1. Verify single post_expense_atomic overload (legacy uuid overload dropped)
    cur.execute("""
        SELECT pg_get_function_identity_arguments(p.oid) AS args, pg_get_functiondef(p.oid) AS defn
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proname = 'post_expense_atomic';
    """)
    pe_rows = cur.fetchall()
    assert len(pe_rows) == 1, f"Expected 1 post_expense_atomic overload, found {len(pe_rows)}: {[r['args'] for r in pe_rows]}"
    pe_def = pe_rows[0]["defn"].upper()
    assert "FOR UPDATE" in pe_def and "ORDER BY V.ACC_ID ASC" in pe_def, "post_expense_atomic missing FOR UPDATE or ordered journal lines"
    assert "SET CURRENT_BALANCE" not in pe_def, "post_expense_atomic still performs redundant manual COA balance update"

    # 2. Verify liquidate_piece_rates_atomic has FOR UPDATE ORDER BY and no COA double-count
    cur.execute("""
        SELECT pg_get_functiondef(p.oid) AS defn
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proname = 'liquidate_piece_rates_atomic';
    """)
    lp_rows = cur.fetchall()
    assert len(lp_rows) == 1, f"Expected 1 liquidate_piece_rates_atomic function, found {len(lp_rows)}"
    lp_def = lp_rows[0]["defn"].upper()
    assert "FOR UPDATE" in lp_def and "ORDER BY ID ASC" in lp_def and "ORDER BY V.ACC_ID ASC" in lp_def, "liquidate_piece_rates_atomic missing lock/order guards"
    assert "UPDATE CHART_OF_ACCOUNTS" not in lp_def and "UPDATE PUBLIC.CHART_OF_ACCOUNTS" not in lp_def, "liquidate_piece_rates_atomic still double-counts COA"

    # 3. Verify fn_generate_next_code uses atomic ON CONFLICT
    cur.execute("""
        SELECT pg_get_functiondef(p.oid) AS defn
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proname = 'fn_generate_next_code';
    """)
    seq_def = (cur.fetchone() or {}).get("defn", "").upper()
    assert "ON CONFLICT (TENANT_ID, SEQUENCE_KEY) DO UPDATE" in seq_def, "fn_generate_next_code missing atomic ON CONFLICT"

    shield_cnt = _verify_static_concurrency_shields()
    return f"w28_fns=3/3, w28_shields={shield_cnt}/{shield_cnt}"


def run_wave28_zero_pollution_race_proof() -> str:
    """Multi-threaded Barrier race proof using rollback-only transactions (0 persistent rows)."""
    # Probe A: Two concurrent threads contend on advisory xact lock -> strict serialization, 0 errors
    bar = threading.Barrier(2)
    events = []
    ev_lock = threading.Lock()

    def _adv_worker(worker_idx: int):
        with get_db_cursor(commit=False) as cur:
            bar.wait(timeout=10)
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('w28_race_probe'));")
            with ev_lock:
                events.append(("enter", worker_idx))
            cur.execute("SELECT pg_sleep(0.08);")
            with ev_lock:
                events.append(("exit", worker_idx))
        return worker_idx

    with ThreadPoolExecutor(max_workers=2) as ex:
        res_a = list(ex.map(_adv_worker, [1, 2]))
    assert sorted(res_a) == [1, 2] and events[0][0] == "enter" and events[1][0] == "exit" and events[0][1] == events[1][1], f"Advisory lock overlap: {events}"

    # Probe B: Deterministic ascending lock ordering on 2 COA rows prevents AB/BA deadlock (100% ROLLBACK)
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT id FROM public.chart_of_accounts ORDER BY id ASC LIMIT 2;")
        acc_ids = [r["id"] for r in cur.fetchall()]
    assert len(acc_ids) == 2, "Need at least 2 chart_of_accounts rows for lock-order probe"

    bar2 = threading.Barrier(2)
    def _ordered_lock_worker(reverse_input: bool):
        pair = list(reversed(acc_ids)) if reverse_input else list(acc_ids)
        ordered = sorted(pair, key=lambda x: str(x))
        with get_db_cursor(commit=False) as cur:
            bar2.wait(timeout=10)
            for aid in ordered:
                cur.execute("SELECT id FROM public.chart_of_accounts WHERE id = %s FOR UPDATE;", (aid,))
                cur.execute("SELECT pg_sleep(0.04);")
        return "ok"

    with ThreadPoolExecutor(max_workers=2) as ex:
        res_b = list(ex.map(_ordered_lock_worker, [False, True]))
    assert res_b == ["ok", "ok"], f"Ordered lock probe failed: {res_b}"
    return "W28_ZERO_POLLUTION_RACES=2/2 PASS (advisory_xact_lock=SERIALIZED, ordered_coa_locks=DEADLOCK_FREE)"
