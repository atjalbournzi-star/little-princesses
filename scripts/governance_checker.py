# scripts/governance_checker.py
# Automated Governance Enforcer: SSOT, Search-Before-Write, Layer Boundaries & Ratchet Gate

import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / "scripts" / "governance_baseline.json"
CONTRACT_PATH = ROOT / "shared" / "contracts" / "erp_contracts.json"
PY_DIRS = ("routes", "services", "domains", "erp_core")
UI_ROOT = ROOT / "apps" / "web-erp" / "src"
TRACKED_DUP_HELPERS = ("_d", "_q4", "_err", "normalize_role")
MAX_LINES = 220


def _iter_py(dirs=PY_DIRS):
    for d in dirs:
        p = ROOT / d
        if p.exists():
            for f in sorted(p.rglob("*.py")):
                if "__pycache__" not in f.parts:
                    yield f


def _iter_top_imports(stmts):
    for node in stmts:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, (ast.If, ast.Try, ast.With)):
            for attr in ("body", "orelse", "finalbody"):
                yield from _iter_top_imports(getattr(node, attr, []) or [])
            for h in getattr(node, "handlers", []) or []:
                yield from _iter_top_imports(h.body)


def _find_cycles(top_level_only=True):
    mod_map = {}
    for f in _iter_py():
        mod = f.relative_to(ROOT).as_posix()[:-3].replace("/", ".")
        mod_map[mod[:-9] if mod.endswith(".__init__") else mod] = f

    graph = defaultdict(set)
    for mod, f in mod_map.items():
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        pkg = mod.split(".") if f.name == "__init__.py" else mod.split(".")[:-1]
        for node in (_iter_top_imports(tree.body) if top_level_only else ast.walk(tree)):
            if isinstance(node, ast.Import):
                graph[mod].update(a.name for a in node.names if a.name in mod_map and a.name != mod)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                tgt = ".".join(p for p in (*pkg[: len(pkg) - node.level + 1], base) if p) if node.level > 0 else base
                if tgt in mod_map and tgt != mod:
                    graph[mod].add(tgt)
                for a in node.names:
                    sub = f"{tgt}.{a.name}" if tgt else a.name
                    if sub in mod_map and sub != mod:
                        graph[mod].add(sub)

    idx_c, stack, on_s, idx, low, cycles = [0], [], set(), {}, {}, []
    def dfs(v):
        idx[v] = low[v] = idx_c[0]; idx_c[0] += 1
        stack.append(v); on_s.add(v)
        for w in graph.get(v, ()):
            if w not in idx:
                dfs(w); low[v] = min(low[v], low[w])
            elif w in on_s:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            scc = []
            while True:
                w = stack.pop(); on_s.remove(w); scc.append(w)
                if w == v: break
            if len(scc) > 1:
                cycles.append(sorted(scc))

    for m in sorted(mod_map):
        if m not in idx:
            dfs(m)
    return cycles


def _collect_metrics():
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    ssot = {
        "pg_vat_uses_contract": "get_erp_contracts" in (ROOT / "services/pg/pg_vat.py").read_text(encoding="utf-8"),
        "vatHelper_uses_contract": "@contracts/erp_contracts.json" in (UI_ROOT / "utils/vatHelper.js").read_text(encoding="utf-8"),
        "rbac_js_uses_contract": "@contracts/erp_contracts.json" in (UI_ROOT / "config/rbac.js").read_text(encoding="utf-8"),
        "contract_roles_count": len(contract.get("roles") or {}),
    }

    sec_top_pg, sec_lazy_pg = [], []
    for f in sorted((ROOT / "services/security").glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        top_nodes = set(_iter_top_imports(tree.body))
        for n in ast.walk(tree):
            is_pg = (isinstance(n, ast.ImportFrom) and (n.module or "").startswith("services.pg")) or (
                isinstance(n, ast.Import) and any(a.name.startswith("services.pg") for a in n.names)
            )
            if is_pg:
                (sec_top_pg if n in top_nodes else sec_lazy_pg).append(f"{f.relative_to(ROOT).as_posix()}:L{n.lineno}")

    sql_re = re.compile(r"\b(SELECT\s+.+\s+FROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|get_db_cursor|cur\.execute)\b", re.I)
    route_sql = sum(
        1 for f in sorted((ROOT / "routes").glob("*.py"))
        for ln in f.read_text(encoding="utf-8").splitlines()
        if not ln.lstrip().startswith("#") and sql_re.search(ln)
    )
    ui_fetch = sum(
        len(re.findall(r"\bfetch\s*\(\s*['\"`]/api/", f.read_text(encoding="utf-8")))
        for f in sorted(UI_ROOT.rglob("*.js*"))
        if "/services/api/" not in f.relative_to(ROOT).as_posix() and not f.relative_to(ROOT).as_posix().endswith("/services/api.js")
    )
    ui_fixed_inset = sum(1 for f in sorted(UI_ROOT.rglob("*.jsx")) if "fixed inset-0" in f.read_text(encoding="utf-8"))
    ui_raw_tables = sum(1 for f in sorted(UI_ROOT.rglob("*.jsx")) if "<table" in f.read_text(encoding="utf-8"))
    ui_raw_kpis = sum(1 for f in sorted(UI_ROOT.rglob("*.jsx")) if "lp-crm-kpi-card" in f.read_text(encoding="utf-8"))

    dup_counts = {k: 0 for k in TRACKED_DUP_HELPERS}
    for f in _iter_py():
        try:
            for n in ast.parse(f.read_text(encoding="utf-8")).body:
                if isinstance(n, ast.FunctionDef) and n.name in dup_counts:
                    dup_counts[n.name] += 1
        except Exception:
            pass

    over_220 = [
        f"{f.relative_to(ROOT).as_posix()} ({len(f.read_text(encoding='utf-8').splitlines())})"
        for f in _iter_py(("routes", "services/pg", "services/security", "erp_core"))
        if len(f.read_text(encoding="utf-8").splitlines()) > MAX_LINES
    ]

    return {
        "ssot": ssot,
        "top_level_cycles": _find_cycles(True),
        "all_cycles": _find_cycles(False),
        "security_top_pg_imports": sec_top_pg,
        "security_lazy_pg_imports": sec_lazy_pg,
        "route_sql_hits": route_sql,
        "ui_direct_fetch_calls": ui_fetch,
        "ui_fixed_inset_files": ui_fixed_inset,
        "ui_raw_table_files": ui_raw_tables,
        "ui_raw_kpi_files": ui_raw_kpis,
        "duplicate_helpers": dup_counts,
        "over_220_backend": over_220,
    }


def main():
    m = _collect_metrics()
    if "--init-baseline" in sys.argv or not BASELINE_PATH.exists():
        prev = json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.exists() else {}
        base = {
            **prev,
            "max_top_level_cycles": len(m["top_level_cycles"]),
            "max_all_cycles": len(m["all_cycles"]),
            "max_security_top_pg_imports": 0,
            "max_security_lazy_pg_imports": len(m["security_lazy_pg_imports"]),
            "max_route_sql_hits": m["route_sql_hits"],
            "max_ui_direct_fetch_calls": m["ui_direct_fetch_calls"],
            "max_ui_fixed_inset_files": m["ui_fixed_inset_files"],
            "max_ui_raw_table_files": m["ui_raw_table_files"],
            "max_ui_raw_kpi_files": m["ui_raw_kpi_files"],
            "max_duplicate_helpers": m["duplicate_helpers"],
            "max_over_220_backend": len(m["over_220_backend"]),
        }
        BASELINE_PATH.write_text(json.dumps(base, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[BASELINE SAVED] {BASELINE_PATH.relative_to(ROOT).as_posix()}")

    base = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    failures = [f"SSOT violation: {k} is False" for k in ("pg_vat_uses_contract", "vatHelper_uses_contract", "rbac_js_uses_contract") if not m["ssot"][k]]
    checks = [
        (len(m["security_top_pg_imports"]) > base["max_security_top_pg_imports"], f"Security top-level pg import(s): {m['security_top_pg_imports']}"),
        (len(m["top_level_cycles"]) > base["max_top_level_cycles"], f"Top-level cycles grew: {len(m['top_level_cycles'])} > {base['max_top_level_cycles']}"),
        (len(m["all_cycles"]) > base["max_all_cycles"], f"Circular cycles grew: {len(m['all_cycles'])} > {base['max_all_cycles']}"),
        (m["route_sql_hits"] > base["max_route_sql_hits"], f"Direct SQL in routes/ grew: {m['route_sql_hits']} > {base['max_route_sql_hits']}"),
        (m["ui_direct_fetch_calls"] > base["max_ui_direct_fetch_calls"], f"Direct UI fetch('/api/') grew: {m['ui_direct_fetch_calls']} > {base['max_ui_direct_fetch_calls']}"),
        (m["ui_fixed_inset_files"] > base.get("max_ui_fixed_inset_files", 12), f"UI fixed inset-0 files grew: {m['ui_fixed_inset_files']} > {base.get('max_ui_fixed_inset_files', 12)}"),
        (m["ui_raw_table_files"] > base.get("max_ui_raw_table_files", 8), f"UI raw <table> files grew: {m['ui_raw_table_files']} > {base.get('max_ui_raw_table_files', 8)}"),
        (m["ui_raw_kpi_files"] > base.get("max_ui_raw_kpi_files", 1), f"UI raw lp-crm-kpi-card files grew: {m['ui_raw_kpi_files']} > {base.get('max_ui_raw_kpi_files', 1)}"),
        (len(m["over_220_backend"]) > base["max_over_220_backend"], f"Backend files > {MAX_LINES} lines grew: {m['over_220_backend']}"),
    ]
    failures.extend(msg for bad, msg in checks if bad)
    for sym, cnt in m["duplicate_helpers"].items():
        lim = int((base.get("max_duplicate_helpers") or {}).get(sym, 0))
        if cnt > lim:
            failures.append(f"Duplicated helper '{sym}' grew: {cnt} > {lim}")

    print("=================================================================")
    print(" Little Princesses ERP - Governance Audit (SSOT / Layers / AST)")
    print("=================================================================")
    print(f"  SSOT Contract Linked     : {all(m['ssot'][k] for k in ('pg_vat_uses_contract','vatHelper_uses_contract','rbac_js_uses_contract'))} (roles={m['ssot']['contract_roles_count']})")
    print(f"  Top-Level Python Cycles  : {len(m['top_level_cycles'])} / ceiling {base['max_top_level_cycles']} {m['top_level_cycles'] or ''}")
    print(f"  Security->PG Top Imports : {len(m['security_top_pg_imports'])} / ceiling {base['max_security_top_pg_imports']} (lazy={len(m['security_lazy_pg_imports'])})")
    print(f"  Direct SQL in routes/    : {m['route_sql_hits']} / ceiling {base['max_route_sql_hits']}")
    print(f"  UI Direct fetch('/api/') : {m['ui_direct_fetch_calls']} / ceiling {base['max_ui_direct_fetch_calls']}")
    print(f"  UI Modal fixed inset-0   : {m['ui_fixed_inset_files']} / ceiling {base.get('max_ui_fixed_inset_files', 12)}")
    print(f"  UI Raw <table> Files     : {m['ui_raw_table_files']} / ceiling {base.get('max_ui_raw_table_files', 8)}")
    print(f"  UI Raw KPI Card Files    : {m['ui_raw_kpi_files']} / ceiling {base.get('max_ui_raw_kpi_files', 1)}")
    print(f"  Tracked Dup Helpers      : {m['duplicate_helpers']} / ceiling {base['max_duplicate_helpers']}")
    print(f"  Backend > {MAX_LINES} Lines      : {len(m['over_220_backend'])} / ceiling {base['max_over_220_backend']}")
    if failures:
        print("\n[FAIL] GOVERNANCE GATE BLOCKED:\n" + "\n".join(f"  - {f}" for f in failures))
        sys.exit(1)
    print("\n[PASS] GOVERNANCE GATE PASSED (Zero Regressions)")


if __name__ == "__main__":
    main()