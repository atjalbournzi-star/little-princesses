# tests/migration_gate/verify_reconciliation.py
# Post-Upgrade & Post-Rollback Reconciliation, 4 Hard Shields, RLS Isolation & Live Flask API Checks
# Architectural Standards: Strictly <= 220 lines per file

import json
from decimal import Decimal
import psycopg2
from psycopg2 import sql
from tests.migration_gate.seed_legacy_data import capture_legacy_snapshot


def assert_reconciliation(cur, baseline: dict, stage: str):
    """Verifies zero dropped rows, exact 0.0000 trial balance, Arabic SHA-256, sequences & zero orphan FKs."""
    now = capture_legacy_snapshot(cur)

    for tbl, before_cnt in baseline["counts"].items():
        after_cnt = now["counts"].get(tbl, -1)
        assert after_cnt >= before_cnt, f"[{stage}] Silent row drop on {tbl}: before={before_cnt}, after={after_cnt}"

    assert now["debit_base"] == baseline["debit_base"], (
        f"[{stage}] Debit drift: before={baseline['debit_base']} after={now['debit_base']}"
    )
    assert now["credit_base"] == baseline["credit_base"], (
        f"[{stage}] Credit drift: before={baseline['credit_base']} after={now['credit_base']}"
    )
    diff = (now["debit_base"] - now["credit_base"]).quantize(Decimal("0.0001"))
    assert diff == Decimal("0.0000"), f"[{stage}] Trial balance imbalance: {diff}"

    assert now["arabic_sha256"] == baseline["arabic_sha256"], (
        f"[{stage}] Arabic UTF-8 / special chars corruption detected!"
    )
    assert now["seq_ord"] == baseline["seq_ord"], (
        f"[{stage}] number_sequences drift: before={baseline['seq_ord']} after={now['seq_ord']}"
    )

    orphan_checks = [
        ("order_items -> orders", "SELECT COUNT(*) FROM public.order_items oi LEFT JOIN public.orders o ON o.id = oi.order_id WHERE o.id IS NULL"),
        ("journal_entry_lines -> journal_entries", "SELECT COUNT(*) FROM public.journal_entry_lines l LEFT JOIN public.journal_entries j ON j.id = l.entry_id WHERE j.id IS NULL"),
        ("warehouse_stock -> warehouses", "SELECT COUNT(*) FROM public.warehouse_stock ws LEFT JOIN public.warehouses w ON w.id = ws.warehouse_id WHERE w.id IS NULL"),
        ("purchase_items -> purchases", "SELECT COUNT(*) FROM public.purchase_items pi LEFT JOIN public.purchases p ON p.id = pi.purchase_id WHERE p.id IS NULL"),
    ]
    for label, q in orphan_checks:
        cur.execute(q)
        cnt = int(cur.fetchone()[0])
        assert cnt == 0, f"[{stage}] Orphan FK detected ({label}): {cnt}"

    print(f"  [PASS] Reconciliation ({stage}): 0 drops, balance diff=0.0000, Arabic SHA256 OK, 0 orphans", flush=True)


def verify_four_hard_shields(conn):
    """Proves all 4 database-level armor shields enforce ACID/IFRS invariants on ephemeral PG15."""
    with conn.cursor() as cur:
        # Shield 1: Reject unbalanced posted journal entry (100 vs 50)
        cur.execute("SAVEPOINT sp_s1")
        try:
            cur.execute(
                "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, amount, total_amount, base_amount, currency, status) "
                "VALUES ('JE-BAD-1', 'JV-BAD-1', CURRENT_DATE, 'Unbalanced test', 100, 100, 100, 'YER', 'Posted')"
            )
            cur.execute(
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('JEL-B1', 'JE-BAD-1', 'ACC-101', 100, 0, 100, 0), ('JEL-B2', 'JE-BAD-1', 'ACC-401', 0, 50, 0, 50)"
            )
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            raise AssertionError("Shield 1 FAILED: Unbalanced journal entry was accepted!")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_s1")
            cur.execute("SET CONSTRAINTS ALL DEFERRED")

        # Shield 2: Reject physical DELETE on posted journal entry
        cur.execute("SAVEPOINT sp_s2")
        try:
            cur.execute("DELETE FROM public.journal_entries WHERE id = 'JE-LEG-01'")
            raise AssertionError("Shield 2 FAILED: Physical DELETE of Posted JE succeeded!")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_s2")

        # Shield 3: Reject duplicate active piece-rate for same order/worker/stage
        cur.execute("SAVEPOINT sp_s3")
        try:
            cur.execute(
                "INSERT INTO public.piece_rate_logs (id, worker_id, worker_name, production_order_id, stage_id, piece_rate_amount, pieces_count, payment_status) "
                "VALUES ('PRL-DUP-1', 'EMP-LEG-01', 'فاطمة الخياطة', 'PO-LEG-01', 'sewing', 4500, 1, 'Pending')"
            )
            raise AssertionError("Shield 3 FAILED: Duplicate piece-rate log accepted!")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_s3")

        # Shield 4: Reject negative warehouse stock & deletion of customer with orders
        cur.execute("SAVEPOINT sp_s4a")
        try:
            cur.execute("UPDATE public.warehouse_stock SET quantity = -1 WHERE id = 'WS-LEG-01'")
            raise AssertionError("Shield 4 FAILED: Negative warehouse stock accepted!")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_s4a")

        cur.execute("SAVEPOINT sp_s4b")
        try:
            cur.execute("DELETE FROM public.customers WHERE id = 'CUST-LEG-01'")
            raise AssertionError("Shield 4 FAILED: Deleting customer with orders succeeded!")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_s4b")

    conn.commit()
    print("  [PASS] All 4 Hard Armor Shields verified on upgraded PG15.", flush=True)


def verify_live_api_and_multitenant_rls():
    """Provisions 2 isolated tenants on PG15, runs live Flask API read/write, and proves zero RLS leakage."""
    from app import create_app
    from services.pg.pg_tenant_provisioning import provision_tenant_atomic
    from tests.audit.test_disaster_recovery_helpers import wipe_dr_tenant

    flask_app = create_app()
    client = flask_app.test_client()

    tenants = [
        ("TENANT-MIG-A", "mig-atelier-a", "mig_admin_a", "MigPassA#2026", "أتيليه ترقية أ"),
        ("TENANT-MIG-B", "mig-atelier-b", "mig_admin_b", "MigPassB#2026", "أتيليه ترقية ب"),
    ]
    tokens = {}
    try:
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200, f"Health check failed: {r_health.status_code}"

        for tid, slug, uname, pwd, tname in tenants:
            provision_tenant_atomic({
                "tenant_id": tid, "name": tname, "subdomain": slug,
                "currency": "YER", "admin_username": uname,
                "admin_password": pwd, "admin_full_name": f"مدير {tid}",
            }, actor_id="WAVE16-GATE")
            r_login = client.post("/api/auth/login", json={"username": uname, "password": pwd, "subdomain": slug})
            assert r_login.status_code == 200, f"Login failed for {tid}: {r_login.get_data(as_text=True)}"
            tokens[tid] = r_login.get_json()["token"]

        hdr_a = {"Authorization": f"Bearer {tokens['TENANT-MIG-A']}", "Content-Type": "application/json"}
        hdr_b = {"Authorization": f"Bearer {tokens['TENANT-MIG-B']}", "Content-Type": "application/json"}

        secret_name = "عميلة سرية مستأجر أ  Wave16"
        r_post = client.post("/api/customers", headers={**hdr_a, "Idempotency-Key": "wave16-rls-cust-a"}, json={
            "name": secret_name, "phone": "779991616", "address": "صنعاء",
        })
        assert r_post.status_code in (200, 201), f"Create customer failed: {r_post.status_code} {r_post.get_data(as_text=True)}"

        r_get_a = client.get("/api/customers", headers=hdr_a)
        r_get_b = client.get("/api/customers", headers=hdr_b)
        assert r_get_a.status_code == 200 and r_get_b.status_code == 200

        txt_a = json.dumps(r_get_a.get_json(), ensure_ascii=False)
        txt_b = json.dumps(r_get_b.get_json(), ensure_ascii=False)
        assert secret_name in txt_a, "TENANT-MIG-A could not read its own customer!"
        assert secret_name not in txt_b, "CRITICAL RLS LEAK: TENANT-MIG-B saw TENANT-MIG-A customer!"
        print("  [PASS] Live Flask API + 2-Tenant RLS Isolation verified on ephemeral PG15.", flush=True)
    finally:
        for tid, *_ in tenants:
            wipe_dr_tenant(tid)