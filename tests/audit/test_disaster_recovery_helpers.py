# tests/audit/test_disaster_recovery_helpers.py
# Isolated Disaster Recovery Drill Fixtures, SHA-256 Fingerprinting & Crash-Probe Helpers (DR1)
# Architectural Standards: Strictly <= 220 lines per file

import base64
import datetime
import hashlib
import hmac
import io
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from psycopg2 import sql
import db_client
from scripts.backup_erp_daily import discover_base_tables, serialize_cell
from services.pg.pg_backup_media import collect_tenant_media
from services.pg.pg_backup_restore import _fetch_fk_graph, _fetch_schema_meta, _topo_sort, _try_enable_replica_role, _wipe_tenant_scope
from services.pg.pg_tenant_provisioning import provision_tenant_atomic
from services.security.rbac import invalidate_user_auth_cache
from services.security.tenant_context import apply_tenant_rls
from tests.audit.test_multitenancy_pentest_helpers import PNG_1X1, ROOT_DIR

DR_TID = "TENANT-DR-DRILL"
DR_SLUG = "dr-drill-atelier"


def wipe_dr_tenant(tid: str = DR_TID, extra_dirs=()):
    """Deterministically wipes an isolated DR tenant across public, studio, marketing & storage."""
    invalidate_user_auth_cache(tenant_id=tid)
    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
        meta = _fetch_schema_meta(cur)
        deps, self_refs = _fetch_fk_graph(cur)
        ordered = _topo_sort([fq for fq in meta.keys() if fq == "public.tenants" or meta[fq]["has_tenant_id"]], deps)
        _try_enable_replica_role(cur)
        cur.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
        _wipe_tenant_scope(cur, ordered, meta, self_refs, tid)

    st_dir = ROOT_DIR / "storage" / tid
    if st_dir.exists():
        shutil.rmtree(st_dir, ignore_errors=True)
    for d in extra_dirs:
        if d and os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)


def provision_dr_tenant(erp_client, tid: str = DR_TID, slug: str = DR_SLUG) -> dict:
    """Provisions an isolated tenant with Arabic UTF-8 metadata and signs an RS256 admin JWT."""
    wipe_dr_tenant(tid)
    pwd = "DrDrillPass#2026"
    prov = provision_tenant_atomic({
        "tenant_id": tid,
        "name": "أتيليه أميراتي للتعافي من الكوارث",
        "subdomain": slug,
        "currency": "YER",
        "admin_username": "dr_admin",
        "admin_password": pwd,
        "admin_full_name": "مدير التعافي",
    }, actor_id="DR1-RUNNER")
    r_login = erp_client.post("/api/auth/login", json={"username": "dr_admin", "password": pwd, "subdomain": slug})
    assert r_login.status_code == 200, f"DR login failed: {r_login.status_code} {r_login.get_data(as_text=True)}"
    body = r_login.get_json()
    tok = body["token"]
    return {
        "tid": tid,
        "slug": slug,
        "token": tok,
        "headers": {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        "auth": {"Authorization": f"Bearer {tok}"},
        "webhook_secret": prov["webhook_config"]["webhook_secret"],
    }


def seed_dr_workload(erp_client, studio_client, mkt_client, ctx: dict) -> dict:
    """Seeds real multi-schema data (accounting, orders, inventory, factory, studio rawMm + photo, marketing, Arabic UTF-8)."""
    tid, hdrs, auth = ctx["tid"], ctx["headers"], ctx["auth"]
    today = datetime.date.today().isoformat()

    with db_client.get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute("SELECT id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
        wh_id = cur.fetchone()["id"]
        cur.execute(
            "SELECT id FROM public.chart_of_accounts WHERE is_group = FALSE AND "
            "(account_code LIKE '101%' OR account_name ILIKE '%صندوق%' OR account_name ILIKE '%نقد%') "
            "ORDER BY account_code ASC LIMIT 1;"
        )
        cash_acc = cur.fetchone()["id"]

    r_cust = erp_client.post("/api/customers", headers={**hdrs, "Idempotency-Key": f"dr-c-{uuid.uuid4().hex[:8]}"}, json={"name": "أميرة التعافي الملكي", "phone": "771234509"})
    assert r_cust.status_code == 200, r_cust.get_data(as_text=True)
    cust_id = r_cust.get_json()["customer_id"]

    r_pur = erp_client.post("/api/purchases/save", headers={**hdrs, "Idempotency-Key": f"dr-p-{uuid.uuid4().hex[:8]}"}, json={
        "supplier_name": "مورد الحرير الملكي", "supplier_phone": "779001122",
        "invoice_date": today, "currency": "YER", "payment_method": "آجل", "warehouse_id": wh_id,
        "items": [{"item_name": "حرير طبيعي أبيض للتعافي", "unit": "متر", "qty": 15, "cost": 600}],
    })
    assert r_pur.status_code == 200, r_pur.get_data(as_text=True)

    r_ord = erp_client.post("/api/orders", headers={**hdrs, "Idempotency-Key": f"dr-o-{uuid.uuid4().hex[:8]}"}, json={
        "customer_id": cust_id, "customer_name": "أميرة التعافي الملكي", "child_name": "ليان",
        "order_date": today, "currency": "YER", "payment_method": "نقد (كاش)", "account_id": cash_acc,
        "total_amount": 32000, "paid_amount": 12000,
        "item_mode": "CUSTOM_BESPOKE", "custom_design_title": "فستان أميرة ملكي للتعافي",
    })
    assert r_ord.status_code == 200, r_ord.get_data(as_text=True)
    ord_body = r_ord.get_json()
    ord_id = ord_body.get("id") or (ord_body.get("data") or {}).get("id") or ord_body.get("order_id")
    assert ord_id, f"Order ID missing: {ord_body}"

    r_exp = erp_client.post("/api/expenses", headers={**hdrs, "Idempotency-Key": f"dr-e-{uuid.uuid4().hex[:8]}"}, json={
        "category": "مصروفات خيوط وإكسسوارات", "subtotal_amount": 1750, "date": today,
    })
    assert r_exp.status_code == 200, r_exp.get_data(as_text=True)

    r_up = erp_client.post("/api/uploads/product-image", headers=auth, data={"image": (io.BytesIO(PNG_1X1), "dr_dress.png")}, content_type="multipart/form-data")
    assert r_up.status_code == 200, r_up.get_data(as_text=True)
    prod_img_url = r_up.get_json()["url"]

    b64_png = "data:image/png;base64," + base64.b64encode(PNG_1X1).decode("ascii")
    raw_lines = [{"id": "chest", "nameAr": "محيط الصدر", "rawMm": 640, "garmentMm": 640, "finalCm": "64.00"}]
    r_st = studio_client.post("/api/v1/studio/save", headers=hdrs, json={
        "order_id": ord_id, "customer_name": "أميرة التعافي الملكي", "image_data": b64_png, "measurements_data": raw_lines,
    })
    assert r_st.status_code == 200, r_st.get_data(as_text=True)
    st_data = r_st.get_json().get("data") or r_st.get_json().get("session") or {}

    wh_body = json.dumps({"object": "whatsapp_business_account", "entry": [{"id": f"dr-msg-{uuid.uuid4().hex[:8]}", "note": "استفسار فستان أطفال"}]}).encode("utf-8")
    wh_sig = "sha256=" + hmac.new(ctx["webhook_secret"].encode("utf-8"), wh_body, hashlib.sha256).hexdigest()
    r_wh = mkt_client.post(f"/api/v1/social/webhook/{ctx['slug']}", data=wh_body, headers={"Content-Type": "application/json", "X-Hub-Signature-256": wh_sig})
    assert r_wh.status_code in (200, 202), r_wh.get_data(as_text=True)
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        with db_client.get_db_cursor(commit=False, tenant_id=tid) as cur:
            cur.execute("SELECT COUNT(*) AS c FROM marketing.raw_platform_events WHERE status = 'queued';")
            if int(cur.fetchone()["c"]) == 0:
                break
        time.sleep(0.05)

    return {
        "customer_id": cust_id,
        "order_id": ord_id,
        "product_image_url": prod_img_url,
        "studio_media_url": st_data.get("image_url") or "",
        "studio_session_id": st_data.get("id"),
        "today": today,
    }


def compute_tenant_fingerprint(tid: str) -> dict:
    """Computes canonical SHA-256 fingerprint of all tenant rows (public, studio, marketing) and media files."""
    db_hasher = hashlib.sha256()
    table_counts, total_rows = {}, 0
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;")
        apply_tenant_rls(cur, tenant_id=tid, system_bypass=False)
        for sch, tbl in discover_base_tables(cur):
            fq = f"{sch}.{tbl}"
            cur.execute(sql.SQL("SELECT * FROM {}.{};").format(sql.Identifier(sch), sql.Identifier(tbl)))
            canon = sorted(
                json.dumps({k: serialize_cell(v) for k, v in dict(r).items()}, sort_keys=True, ensure_ascii=False)
                for r in (cur.fetchall() or [])
            )
            table_counts[fq] = len(canon)
            total_rows += len(canon)
            db_hasher.update(fq.encode("utf-8"))
            for line in canon:
                db_hasher.update(line.encode("utf-8"))

    media_bytes, media_entries = collect_tenant_media(tid)
    m_hasher = hashlib.sha256()
    for rel in sorted(media_bytes.keys()):
        m_hasher.update(rel.encode("utf-8"))
        m_hasher.update(media_bytes[rel])
    return {
        "db_sha256": db_hasher.hexdigest(),
        "media_sha256": m_hasher.hexdigest(),
        "table_counts": table_counts,
        "total_rows": total_rows,
        "media_count": len(media_entries),
    }


def spawn_crash_worker(tid: str, idem_key: str, endpoint: str, req_hash: str, ghost_cust_id: str, ready_file: str):
    """Spawns a real OS subprocess that locks idempotency_key + opens an uncommitted DB txn, then waits to be SIGKILLed."""
    code = (
        "import json, os, sys, time\n"
        f"sys.path.insert(0, {str(ROOT_DIR)!r})\n"
        "import db_client\n"
        f"tid, ik, ep, rh, cid, rf = {tid!r}, {idem_key!r}, {endpoint!r}, {req_hash!r}, {ghost_cust_id!r}, {ready_file!r}\n"
        "with db_client.get_db_cursor(commit=True, tenant_id=tid) as cur:\n"
        "    cur.execute(\"INSERT INTO public.idempotency_keys (idempotency_key, endpoint, request_hash, state) VALUES (%s,%s,%s,'processing')\", (ik, ep, rh))\n"
        "with db_client.get_db_cursor(commit=True, tenant_id=tid) as cur:\n"
        "    cur.execute('SELECT pg_backend_pid() AS pid')\n"
        "    pid = int(cur.fetchone()['pid'])\n"
        "    cur.execute(\"INSERT INTO public.customers (id, name, phone, status) VALUES (%s, 'شبح لم يرحل', '770000000', 'Active')\", (cid,))\n"
        "    open(rf, 'w', encoding='utf-8').write(json.dumps({'backend_pid': pid}))\n"
        "    time.sleep(60)\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", code], cwd=str(ROOT_DIR))
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if os.path.isfile(ready_file):
            raw = Path(ready_file).read_text(encoding="utf-8").strip()
            if raw:
                return proc, int(json.loads(raw)["backend_pid"])
        if proc.poll() is not None:
            raise RuntimeError(f"Crash worker exited prematurely with code {proc.returncode}")
        time.sleep(0.15)
    proc.kill()
    raise TimeoutError("Timed out waiting for crash worker ready signal")
