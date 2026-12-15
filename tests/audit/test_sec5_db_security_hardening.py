# tests/audit/test_sec5_db_security_hardening.py
# Wave 31 Permanent Gate 5 Check #54 (SEC5): Least-Privilege RBAC, PostgREST Lockdown,
# Isolated lp_readonly_reporting Fail-Closed RLS, Satellite search_path & scrypt Upgrade
# 100% ZERO_POLLUTION (Read-Only + ROLLBACK-ONLY Verification)

from pathlib import Path
import psycopg2
from werkzeug.security import generate_password_hash
from db_client import get_db_cursor
from domains.auth.db_init import hash_password, verify_password, is_legacy_password_hash

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ("public", "marketing", "studio")


def _verify_db_rbac_and_postgrest_lockdown() -> str:
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        cur.execute("""
            SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolcanlogin
            FROM pg_roles
            WHERE rolname IN ('lp_app_tenant', 'lp_readonly_reporting');
        """)
        roles = {r["rolname"]: dict(r) for r in (cur.fetchall() or [])}
        assert "lp_app_tenant" in roles and "lp_readonly_reporting" in roles, f"Missing expected roles: {sorted(roles)}"
        for rn, attrs in roles.items():
            assert not any(attrs[k] for k in ("rolsuper", "rolcreatedb", "rolcreaterole", "rolbypassrls", "rolcanlogin")), f"Unsafe attrs for {rn}: {attrs}"

        cur.execute("""
            SELECT table_name, privilege_type
            FROM information_schema.role_table_grants
            WHERE grantee = 'lp_app_tenant' AND table_schema = 'public'
              AND (
                (table_name IN ('schema_migrations_ledger', 'tenants') AND privilege_type IN ('INSERT', 'UPDATE', 'DELETE'))
                OR (table_name = 'audit_logs' AND privilege_type IN ('UPDATE', 'DELETE'))
              );
        """)
        bad_sys = [(r["table_name"], r["privilege_type"]) for r in (cur.fetchall() or [])]
        assert not bad_sys, f"lp_app_tenant retains forbidden system table grants: {bad_sys}"

        cur.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated');")
        supa_roles = [r["rolname"] for r in (cur.fetchall() or [])]
        if supa_roles:
            cur.execute("""
                SELECT grantee, table_schema, table_name, privilege_type
                FROM information_schema.role_table_grants
                WHERE grantee = ANY(%s) AND table_schema = ANY(%s);
            """, (supa_roles, list(SCHEMAS)))
            leaked = cur.fetchall() or []
            assert not leaked, f"Supabase anon/authenticated still have table grants: {leaked[:8]}"

            cur.execute("""
                SELECT schemaname, tablename, policyname
                FROM pg_policies
                WHERE schemaname = ANY(%s) AND roles && %s::name[];
            """, (list(SCHEMAS), supa_roles))
            leaked_pols = cur.fetchall() or []
            assert not leaked_pols, f"Permissive anon/authenticated RLS policies remain: {leaked_pols}"

        cur.execute("""
            SELECT n.nspname || '.' || p.proname AS fn
            FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = ANY(%s) AND p.prokind = 'f'
              AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
              AND (p.proacl IS NULL OR array_to_string(p.proacl, ',') ~ '(^|,)=[^/]*X/');
        """, (list(SCHEMAS),))
        pub_fns = [r["fn"] for r in (cur.fetchall() or [])]
        assert not pub_fns, f"User functions executable by PUBLIC: {pub_fns[:10]}"

        cur.execute("""
            SELECT n.nspname || '.' || c.relname AS vw
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = ANY(%s) AND c.relkind = 'v'
              AND NOT EXISTS (
                  SELECT 1 FROM unnest(COALESCE(c.reloptions, ARRAY[]::text[])) opt
                  WHERE lower(opt) = 'security_invoker=true'
              );
        """, (list(SCHEMAS),))
        unsafe_views = [r["vw"] for r in (cur.fetchall() or [])]
        assert not unsafe_views, f"Views missing security_invoker=true: {unsafe_views}"
    return f"roles=2/2,supa_locked={bool(supa_roles)},pub_fns=0"


def _verify_readonly_reporting_fail_closed() -> str:
    blocked_cnt = 0
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET LOCAL ROLE lp_readonly_reporting;")
        cur.execute("SELECT set_config('app.current_tenant_id', '', true);")
        cur.execute("SELECT COUNT(*) AS cnt FROM public.customers;")
        assert int(cur.fetchone()["cnt"]) == 0, "lp_readonly_reporting failed to fail-closed when tenant_id is empty!"

        for idx, forbidden_sql in enumerate((
            "SELECT id FROM public.users LIMIT 1;",
            "SELECT tenant_id FROM marketing.tenant_webhook_configs LIMIT 1;",
            "DELETE FROM public.customers WHERE id = '__NONE__';",
        ), 1):
            cur.execute(f"SAVEPOINT sp_sec5_ro_{idx};")
            try:
                cur.execute(forbidden_sql)
                raise AssertionError(f"lp_readonly_reporting unexpectedly allowed: {forbidden_sql}")
            except psycopg2.Error as exc:
                assert exc.pgcode == "42501", f"Expected InsufficientPrivilege (42501), got {exc.pgcode}: {exc}"
                cur.execute(f"ROLLBACK TO SAVEPOINT sp_sec5_ro_{idx};")
                blocked_cnt += 1
    return f"ro_fail_closed=True,ro_denied={blocked_cnt}/3"


def _verify_codebase_and_scrypt_contracts() -> str:
    checks = (
        ("services/sync/transport.py", ("apply_tenant_rls",), ()),
        ("services/sync/inbox_transport.py", ("apply_tenant_rls",), ()),
        ("services/marketing-growth/db.py", ("marketing, pg_temp", "lock_timeout"), ("SET LOCAL search_path TO marketing;",)),
        ("services/measurement-studio/db.py", ("studio, pg_temp", "lock_timeout"), ("SET LOCAL search_path TO studio;",)),
        ("routes/system_bp.py", ("@require_roles(ROLE_PLATFORM_SUPER_ADMIN)",), ()),
        ("services/pg/pg_system.py", ("ALLOW_DANGEROUS_SYSTEM_RESET",), ("TRUNCATE TABLE",)),
        ("domains/tailoring/dress_card_service.py", ("hashlib.sha256",), ("hashlib.md5",)),
    )
    for rel_p, must_have, must_not in checks:
        txt = (ROOT / rel_p).read_text(encoding="utf-8", errors="replace")
        for needle in must_have:
            assert needle in txt, f"{rel_p} missing required security contract: {needle}"
        for bad in must_not:
            assert bad not in txt, f"{rel_p} contains forbidden pattern: {bad}"

    h_new = hash_password("S3cur3!Wave31")
    assert h_new.startswith("scrypt:") and verify_password("S3cur3!Wave31", h_new), "scrypt hash/verify contract failed"
    assert not is_legacy_password_hash(h_new), "scrypt hash must not be flagged as legacy"
    h_old = generate_password_hash("OldPass!2026", method="pbkdf2:sha256", salt_length=16)
    assert verify_password("OldPass!2026", h_old) and is_legacy_password_hash(h_old), "pbkdf2 backward upgrade contract failed"
    return f"code_contracts={len(checks)}/{len(checks)},scrypt=True"


def run_sec5_db_rbac_rls_and_crypto_hardening():
    db_tag = _verify_db_rbac_and_postgrest_lockdown()
    ro_tag = _verify_readonly_reporting_fail_closed()
    code_tag = _verify_codebase_and_scrypt_contracts()
    return f"SEC5_PASS ({db_tag} | {ro_tag} | {code_tag})"


if __name__ == "__main__":
    print(run_sec5_db_rbac_rls_and_crypto_hardening())
