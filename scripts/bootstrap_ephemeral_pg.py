# scripts/bootstrap_ephemeral_pg.py
# Ephemeral Local PG15 Bootstrapper for Isolated CI Gates 5 & 6 (Zero Cloud Touch)
# Reuses Wave 16 migration/isolation helpers (DRY / SSOT). Strictly <= 220 lines.

import os
import secrets
import sys
from pathlib import Path
import psycopg2

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tests.migration_gate.run_migration_rollback_gate import (
    BOOTSTRAP_SQL,
    SCHEMA_SQL,
    _apply_upgrade_pipeline,
    _assert_strict_local_isolation,
    _discover_migrations,
    _exec_sql_file,
)


def _apply_schema_and_migrations(dsn: str) -> int:
    ups, _ = _discover_migrations()
    conn = psycopg2.connect(dsn, connect_timeout=15)
    try:
        print("[1/4] Applying schema_postgresql.sql + pg15_bootstrap.sql...", flush=True)
        _exec_sql_file(conn, SCHEMA_SQL)
        _exec_sql_file(conn, BOOTSTRAP_SQL)
        print(f"[2/4] Applying {len(ups)} migrations + Hard Armor via Wave 16 pipeline...", flush=True)
        return _apply_upgrade_pipeline(conn, ups, run_armor=True, use_ledger=True)
    finally:
        conn.close()


def _seed_tenant01_baseline():
    from services.pg.db_pool import ensure_base_system_seed, get_db_cursor
    from services.pg.pg_quality_actions import ensure_quality_seed_data
    from services.pg.pg_sequences import scope_sequence_prefix
    from services.pg.pg_tenant_defaults import DEFAULT_TENANT_SEQUENCES, DEFAULT_TENANT_WAREHOUSES
    from services.security.tenant_context import tenant_scope

    tid = os.environ.get("DEFAULT_TENANT_ID", "TENANT-01").strip() or "TENANT-01"
    print(f"[3/4] Seeding clean baseline for {tid} (customers kept at 0 for ZERO_POLLUTION)...", flush=True)
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute(
            "INSERT INTO public.tenants (id, name, subdomain, plan, status, currency, is_active) "
            "VALUES (%s, 'Little Princesses', 'little-princesses', 'Enterprise', 'active', 'YER', TRUE) "
            "ON CONFLICT (id) DO NOTHING;",
            (tid,),
        )
    with tenant_scope(tid):
        with get_db_cursor(commit=True) as cur:
            for wh_code, wh_name, wh_loc in DEFAULT_TENANT_WAREHOUSES:
                cur.execute(
                    "INSERT INTO public.warehouses (tenant_id, id, code, name, location, is_active) "
                    "VALUES (%s, %s, %s, %s, %s, TRUE) ON CONFLICT (tenant_id, code) DO NOTHING;",
                    (tid, wh_code, wh_code, wh_name, wh_loc),
                )
            for cc_id, cc_code, cc_name, cc_en in (
                ("CC-01", "CC-01", "مشغل التفصيل والخياطة", "Atelier & Tailoring Workshop"),
                ("CC-02", "CC-02", "المعرض ونقطة البيع", "Showroom & POS"),
                ("CC-03", "CC-03", "الإدارة العامة والتسويق", "General Admin & Marketing"),
            ):
                cur.execute(
                    "INSERT INTO public.cost_centers (tenant_id, id, code, name, name_en, is_active) "
                    "VALUES (%s, %s, %s, %s, %s, TRUE) ON CONFLICT (tenant_id, code) DO NOTHING;",
                    (tid, cc_id, cc_code, cc_name, cc_en),
                )
            for ent, skey, pfx, pad in DEFAULT_TENANT_SEQUENCES:
                cur.execute(
                    "INSERT INTO public.number_sequences "
                    "(tenant_id, id, entity, sequence_key, prefix, current_number, padding, description) "
                    "VALUES (%s, %s, %s, %s, %s, 0, %s, %s) "
                    "ON CONFLICT (tenant_id, sequence_key) DO UPDATE SET id = COALESCE(public.number_sequences.id, EXCLUDED.id);",
                    (tid, f"SEQ-{skey}", ent, skey, scope_sequence_prefix(pfx, tid), pad, f"Sequence {skey}"),
                )
            cur.execute("UPDATE public.number_sequences SET id = 'SEQ-' || sequence_key WHERE id IS NULL;")
        ensure_base_system_seed()
        from werkzeug.security import generate_password_hash
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO public.users (tenant_id, id, username, password_hash, full_name, role, is_active) "
                "VALUES (%s, 'USR-000004', 'cashier', %s, 'موظف إدخال بيانات', 'data_entry', TRUE) "
                "ON CONFLICT (tenant_id, username) DO NOTHING;",
                (tid, generate_password_hash(secrets.token_hex(16), method="pbkdf2:sha256", salt_length=16)),
            )
        from services.pg.pg_warehouse_accounts import sync_all_warehouses_accounts
        with get_db_cursor(commit=True) as cur:
            sync_all_warehouses_accounts(cur, user_id='USR-000001')
        ensure_quality_seed_data()

        print("[4/4] Verifying clean baseline counts...", flush=True)
        with get_db_cursor(commit=False) as cur:
            for tbl in ("tenants", "chart_of_accounts", "fiscal_periods", "warehouses", "cost_centers", "number_sequences", "users", "customers"):
                cur.execute(f"SELECT COUNT(*) AS c FROM public.{tbl};")
                cnt = int(cur.fetchone()["c"])
                print(f"  - {tbl:20s}: {cnt}", flush=True)
                if tbl == "customers":
                    assert cnt == 0, f"customers must stay 0 for pre-flight ZERO_POLLUTION, got {cnt}"
                elif tbl in ("tenants", "chart_of_accounts", "fiscal_periods", "warehouses", "cost_centers", "number_sequences"):
                    assert cnt > 0, f"Expected non-empty baseline table {tbl}, got 0"


def main():
    dsn = _assert_strict_local_isolation()
    applied = _apply_schema_and_migrations(dsn)
    _seed_tenant01_baseline()
    print(f"[OK] Ephemeral PG15 bootstrap complete ({applied} migrations applied).", flush=True)


if __name__ == "__main__":
    main()
