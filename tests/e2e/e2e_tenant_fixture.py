# tests/e2e/e2e_tenant_fixture.py
# Isolated Playwright UI E2E Tenant Provisioner & Deterministic ZERO_POLLUTION Cleaner (Wave 15)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import json
import os
import sys
from pathlib import Path
from werkzeug.security import generate_password_hash

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db_client
from services.pg.pg_auth import sync_user_to_pg
from services.pg.pg_tenant_provisioning import provision_tenant_atomic
from services.security.tenant_context import tenant_scope
from tests.audit.test_disaster_recovery_helpers import wipe_dr_tenant

E2E_TID = os.environ.get("E2E_TENANT_ID", "TENANT-E2E-UI")
E2E_SLUG = os.environ.get("E2E_TENANT_SLUG", "e2e-ui-atelier")
E2E_ADMIN_USER = os.environ.get("E2E_ADMIN_USER", "e2e_admin")
E2E_ADMIN_PASS = os.environ.get("E2E_ADMIN_PASS", "E2ePlaywright#2026")
E2E_RESTRICTED_USER = os.environ.get("E2E_RESTRICTED_USER", "e2e_tailor")
E2E_RESTRICTED_PASS = os.environ.get("E2E_RESTRICTED_PASS", "E2eTailor#2026")


def _seed_restricted_user(tid: str) -> dict:
    """Creates a restricted-role user (tailor) inside the isolated E2E tenant for UI RBAC tests."""
    with tenant_scope(tid):
        res = sync_user_to_pg({
            "id": f"USR-E2E-TAILOR-{tid}",
            "username": E2E_RESTRICTED_USER,
            "password_hash": generate_password_hash(E2E_RESTRICTED_PASS),
            "full_name": "فني تفصيل اختبار الصلاحيات",
            "role": "tailor",
            "email": f"{E2E_RESTRICTED_USER}@e2e.local",
            "is_active": True,
        })
    if not res or res.get("error"):
        raise RuntimeError(f"Failed seeding restricted E2E user: {res}")
    return {
        "username": E2E_RESTRICTED_USER,
        "password": E2E_RESTRICTED_PASS,
        "role": "tailor",
        "saved": True,
    }


def provision_e2e_tenant(out_file: str = "") -> dict:
    """Wipes prior state and provisions a fresh isolated TENANT-E2E-UI with admin + tailor users."""
    wipe_dr_tenant(E2E_TID)
    provision_tenant_atomic({
        "tenant_id": E2E_TID,
        "name": "أتيليه اختبار الواجهة الشامل",
        "subdomain": E2E_SLUG,
        "currency": "YER",
        "admin_username": E2E_ADMIN_USER,
        "admin_password": E2E_ADMIN_PASS,
        "admin_full_name": "مدير اختبارات الواجهة",
    }, actor_id="WAVE15-E2E-RUNNER")

    restricted = _seed_restricted_user(E2E_TID)
    ctx = {
        "tenant_id": E2E_TID,
        "slug": E2E_SLUG,
        "admin": {"username": E2E_ADMIN_USER, "password": E2E_ADMIN_PASS},
        "restricted": restricted,
    }
    if out_file:
        p = Path(out_file)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(ctx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return ctx


def wipe_e2e_tenant(out_file: str = "") -> dict:
    """Deterministically wipes TENANT-E2E-UI and verifies ZERO_POLLUTION across public.tenants."""
    wipe_dr_tenant(E2E_TID)
    if out_file:
        p = Path(out_file)
        if p.exists():
            p.unlink()
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM public.tenants WHERE id = %s;", (E2E_TID,))
        rem = int(cur.fetchone()["cnt"])
    if rem != 0:
        raise RuntimeError(f"ZERO_POLLUTION violation: {rem} tenant rows remain for {E2E_TID}")
    return {"tenant_id": E2E_TID, "wiped": True, "zero_pollution": True}


def main():
    parser = argparse.ArgumentParser(description="Wave 15 E2E Isolated Tenant Fixture")
    parser.add_argument("--action", choices=["provision", "wipe"], required=True)
    parser.add_argument("--out", default="", help="Optional JSON context output path")
    args = parser.parse_args()
    result = provision_e2e_tenant(args.out) if args.action == "provision" else wipe_e2e_tenant(args.out)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
