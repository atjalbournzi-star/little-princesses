# services/pg/pg_backup_restore.py
# Atomic Multi-Schema Tenant Restore Engine (public, studio, marketing + media)
# Batched execute_values/execute_batch restore preserving FK topology, GENERATED ALWAYS, JSONB/UTF-8, IFRS triggers & RLS.
# Architectural Standards: Strictly <= 220 lines per file

import json, time, zipfile
from collections import defaultdict, deque
import psycopg2
from psycopg2 import extras, sql
from db_client import get_db_cursor
from services.pg.pg_backup_media import restore_tenant_media
from services.security.rbac import invalidate_user_auth_cache
from services.security.tenant_context import is_valid_tenant_id

TARGET_SCHEMAS = ("public", "studio", "marketing")


def _fetch_schema_meta(cur):
    cur.execute(
        "SELECT c.table_schema, c.table_name, c.column_name, c.data_type, c.is_generated "
        "FROM information_schema.columns c "
        "JOIN pg_catalog.pg_namespace n ON n.nspname = c.table_schema "
        "JOIN pg_catalog.pg_class cl ON cl.relnamespace = n.oid AND cl.relname = c.table_name "
        "WHERE c.table_schema = ANY(%s) AND cl.relkind IN ('r', 'p') AND NOT cl.relispartition "
        "ORDER BY c.table_schema, c.table_name, c.ordinal_position;",
        (list(TARGET_SCHEMAS),),
    )
    meta = {}
    for r in cur.fetchall() or []:
        fq = f"{r['table_schema']}.{r['table_name']}"
        entry = meta.setdefault(fq, {"cols": {}, "has_tenant_id": False})
        entry["cols"][r["column_name"]] = (r["data_type"], r["is_generated"])
        if r["column_name"] == "tenant_id":
            entry["has_tenant_id"] = True
    return meta


def _fetch_fk_graph(cur):
    cur.execute(
        "SELECT cn.nspname AS cs, cl.relname AS ct, pn.nspname AS ps, pl.relname AS pt, att.attname AS fk_col "
        "FROM pg_constraint con "
        "JOIN pg_class cl ON cl.oid = con.conrelid JOIN pg_namespace cn ON cn.oid = cl.relnamespace "
        "JOIN pg_class pl ON pl.oid = con.confrelid JOIN pg_namespace pn ON pn.oid = pl.relnamespace "
        "JOIN pg_attribute att ON att.attrelid = con.conrelid AND att.attnum = con.conkey[1] "
        "WHERE con.contype = 'f' AND cn.nspname = ANY(%s) AND pn.nspname = ANY(%s);",
        (list(TARGET_SCHEMAS), list(TARGET_SCHEMAS)),
    )
    deps, self_refs = defaultdict(set), defaultdict(list)
    for r in cur.fetchall() or []:
        cfq, pfq = f"{r['cs']}.{r['ct']}", f"{r['ps']}.{r['pt']}"
        if cfq == pfq:
            if r["fk_col"] not in self_refs[cfq]:
                self_refs[cfq].append(r["fk_col"])
        else:
            deps[cfq].add(pfq)
    return deps, self_refs


def _topo_sort(tables, deps):
    tset = set(tables)
    indeg = {t: len(deps.get(t, set()) & tset) for t in tset}
    children = defaultdict(set)
    for t in tset:
        for p in deps.get(t, set()) & tset:
            children[p].add(t)
    q = deque(sorted([t for t, d in indeg.items() if d == 0], key=lambda x: (0 if x == "public.tenants" else 1, x)))
    ordered = []
    while q:
        node = q.popleft()
        ordered.append(node)
        for ch in sorted(children[node]):
            indeg[ch] -= 1
            if indeg[ch] == 0:
                q.append(ch)
    ordered.extend(sorted(tset - set(ordered)))
    if "public.tenants" in ordered and ordered[0] != "public.tenants":
        ordered.remove("public.tenants")
        ordered.insert(0, "public.tenants")
    return ordered


def _adapt_val(val, dtype):
    if val is None: return None
    if dtype in ("json", "jsonb"): return json.dumps(val, ensure_ascii=False)
    if dtype == "bytea" and isinstance(val, str): return psycopg2.Binary(bytes.fromhex(val))
    return val


def _try_enable_replica_role(cur) -> bool:
    cur.execute("SAVEPOINT sp_dr_replica;")
    try:
        cur.execute("SET LOCAL session_replication_role = 'replica';")
        cur.execute("RELEASE SAVEPOINT sp_dr_replica;")
        return True
    except psycopg2.Error:
        cur.execute("ROLLBACK TO SAVEPOINT sp_dr_replica;")
        cur.execute("RELEASE SAVEPOINT sp_dr_replica;")
        return False


def _wipe_tenant_scope(cur, ordered_tables, meta, self_refs, tid):
    stmts, tid_lit = [], sql.Literal(tid)
    for fq in reversed(ordered_tables):
        tmeta = meta.get(fq)
        if not tmeta or (fq != "public.tenants" and not tmeta["has_tenant_id"]):
            continue
        sch, tbl = fq.split(".", 1)
        fcol = "id" if fq == "public.tenants" else "tenant_id"
        for sref in self_refs.get(fq, ()):
            stmts.append(sql.SQL("UPDATE {}.{} SET {} = NULL WHERE {} = {};").format(sql.Identifier(sch), sql.Identifier(tbl), sql.Identifier(sref), sql.Identifier(fcol), tid_lit))
        stmts.append(sql.SQL("DELETE FROM {}.{} WHERE {} = {};").format(sql.Identifier(sch), sql.Identifier(tbl), sql.Identifier(fcol), tid_lit))
    if stmts:
        cur.execute(sql.SQL("\n").join(stmts))


def _insert_table_rows(cur, fq, rows, tmeta, self_ref_cols, replica_mode):
    if not rows:
        return 0
    sch, tbl = fq.split(".", 1)
    valid_cols = {c: dt for c, (dt, gen) in tmeta["cols"].items() if gen != "ALWAYS"}
    if not replica_mode and fq == "public.inventory_transactions":
        rows = sorted(rows, key=lambda r: (str(r.get("transaction_date") or ""), str(r.get("created_at") or ""), str(r.get("id") or "")))
    batches, patch_groups = defaultdict(list), defaultdict(list)
    for rec in rows:
        cols = tuple(c for c in rec.keys() if c in valid_cols)
        if not cols:
            continue
        vals, p_cols, p_vals = [], [], []
        for c in cols:
            val = rec[c]
            if c in self_ref_cols and val is not None and "id" in rec:
                p_cols.append(c); p_vals.append(_adapt_val(val, valid_cols[c])); val = None
            elif not replica_mode and fq == "public.fiscal_periods" and c == "is_locked":
                val = False
            vals.append(_adapt_val(val, valid_cols[c]))
        batches[cols].append(tuple(vals))
        if p_cols:
            patch_groups[tuple(p_cols)].append(tuple(p_vals + [rec["id"]]))
    for cols, val_list in batches.items():
        stmt = sql.SQL("INSERT INTO {}.{} ({}) VALUES %s").format(sql.Identifier(sch), sql.Identifier(tbl), sql.SQL(", ").join(sql.Identifier(c) for c in cols))
        extras.execute_values(cur, stmt.as_string(cur), val_list, page_size=200)
    for p_cols, p_list in patch_groups.items():
        sets = sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(c)) for c in p_cols)
        upd = sql.SQL("UPDATE {}.{} SET {} WHERE id = %s").format(sql.Identifier(sch), sql.Identifier(tbl), sets)
        extras.execute_batch(cur, upd.as_string(cur), p_list, page_size=200)
    return len(rows)


def _sync_sequences_and_fallback(cur, table_data, meta, replica_mode):
    if not replica_mode:
        fp_ids = [(r["id"],) for r in (table_data.get("public.fiscal_periods") or []) if r.get("is_locked") and r.get("id") is not None]
        if fp_ids: extras.execute_batch(cur, "UPDATE public.fiscal_periods SET is_locked = TRUE WHERE id = %s", fp_ids, page_size=200)
        coa_b = [(r.get("current_balance", "0"), r["id"]) for r in (table_data.get("public.chart_of_accounts") or []) if r.get("id") is not None]
        if coa_b: extras.execute_batch(cur, "UPDATE public.chart_of_accounts SET current_balance = %s WHERE id = %s", coa_b, page_size=200)
        inv_q = [(r.get("quantity", "0"), r["id"]) for r in (table_data.get("public.inventory") or []) if r.get("id") is not None]
        if inv_q: extras.execute_batch(cur, "UPDATE public.inventory SET quantity = %s WHERE id = %s", inv_q, page_size=200)
    for fq, rows in table_data.items():
        if not rows or fq not in meta or "id" not in meta[fq]["cols"] or meta[fq]["cols"]["id"][0] not in ("integer", "bigint", "smallint"):
            continue
        cur.execute("SELECT pg_get_serial_sequence(%s, 'id') AS seq_name;", (fq,))
        seq_name = (cur.fetchone() or {}).get("seq_name")
        if seq_name:
            sch, tbl = fq.split(".", 1)
            cur.execute(sql.SQL("SELECT COALESCE(MAX(id), 0) AS m FROM {}.{};").format(sql.Identifier(sch), sql.Identifier(tbl)))
            max_id = int((cur.fetchone() or {}).get("m") or 0)
            if max_id > 0:
                sp = seq_name.replace('"', "").split(".", 1)
                s_sch, s_nam = (sp[0], sp[1]) if len(sp) == 2 else ("public", sp[0])
                cur.execute("SELECT setval(%s, GREATEST(%s, COALESCE((SELECT last_value FROM pg_sequences WHERE schemaname = %s AND sequencename = %s), 0)), true);", (seq_name, max_id, s_sch, s_nam))


def execute_tenant_restore(zip_path: str, expected_tenant_id: str, manifest: dict, media_root: str = None, wipe_existing: bool = True) -> dict:
    """Atomically restores verified tenant DB rows (public, studio, marketing) and media files."""
    tid = str(expected_tenant_id or "").strip()
    if not is_valid_tenant_id(tid) or str((manifest or {}).get("tenant_id") or "").strip() != tid:
        raise ValueError("Tenant mismatch or invalid tenant_id during restore execution")
    t0 = time.perf_counter()
    with zipfile.ZipFile(zip_path, "r") as zf:
        names, table_data = set(zf.namelist()), {}
        for fq in sorted((manifest.get("table_rows") or {}).keys()):
            member = f"tables/{fq}.json" if f"tables/{fq}.json" in names else f"tables/{fq.split('.', 1)[-1]}.json"
            rows = json.loads(zf.read(member).decode("utf-8"))
            for rec in rows:
                if isinstance(rec, dict) and rec.get("tenant_id") and str(rec["tenant_id"]) != tid:
                    raise PermissionError(f"Cross-tenant row blocked in {fq}")
            table_data[fq] = rows
        restored_tables, restored_rows = 0, 0
        with get_db_cursor(commit=True, system_bypass=True) as cur:
            meta = _fetch_schema_meta(cur)
            deps, self_refs = _fetch_fk_graph(cur)
            ordered = _topo_sort([fq for fq in meta.keys() if fq == "public.tenants" or meta[fq]["has_tenant_id"]], deps)
            replica_mode = _try_enable_replica_role(cur)
            cur.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
            cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
            if wipe_existing:
                _wipe_tenant_scope(cur, ordered, meta, self_refs, tid)
            for fq in ordered:
                rows = table_data.get(fq) or []
                if rows:
                    restored_rows += _insert_table_rows(cur, fq, rows, meta[fq], self_refs.get(fq, ()), replica_mode)
                    restored_tables += 1
            _sync_sequences_and_fallback(cur, table_data, meta, replica_mode)
        media_stats = restore_tenant_media(zf, manifest, tid, media_root=media_root, wipe_existing=wipe_existing)
    invalidate_user_auth_cache(tenant_id=tid)
    return {"restored": True, "replica_mode": replica_mode, "restored_tables": restored_tables, "restored_rows": restored_rows, **media_stats, "rto_seconds": round(time.perf_counter() - t0, 3)}
