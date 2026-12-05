"""Deep AST, SQL, SSOT & React UI Duplication Scanner (Read-Only)."""
import ast, copy, hashlib, json, os, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(".").resolve()
SKIP_DIRS = {"node_modules", "dist", "__pycache__", ".git", ".venv", "venv", "archive", "backups", ".agents"}
SKIP_FILES = {"scripts/audit_duplication_core.py", "migrate_sheets_data.py"}
KEEP = {"True", "False", "None", "len", "str", "int", "float", "round", "Decimal", "isinstance", "dict", "list", "set"}


def iter_files(exts):
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts and not (set(p.parts) & SKIP_DIRS):
            rel = p.relative_to(ROOT).as_posix()
            if rel not in SKIP_FILES:
                yield p, rel


def line_label(path, rel):
    n = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
    return f"{rel} ({n}/220{' [NEAR-220]' if n >= 195 else ''})"


class LogicNormalizer(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        node.name, node.decorator_list = "fn", []
        if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
            node.body = node.body[1:]
        return self.generic_visit(node)

    def visit_arg(self, node):
        node.arg, node.annotation = "a", None
        return node

    def visit_Name(self, node):
        if node.id not in KEEP:
            node.id = "v"
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            node.value = 0
        elif isinstance(node.value, str) and len(node.value) > 2:
            node.value = "s"
        return node


def scan_python():
    ast_b, if_b, meta = defaultdict(list), defaultdict(list), {}
    for pf, rel in iter_files({".py"}):
        meta[rel] = line_label(pf, rel)
        try:
            tree = ast.parse(pf.read_text(encoding="utf-8-sig", errors="replace"), filename=rel)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                end_ln = getattr(node, "end_lineno", node.lineno)
                if (end_ln - node.lineno) >= 4:
                    dump = ast.dump(LogicNormalizer().visit(copy.deepcopy(node)), include_attributes=False)
                    if len(dump) >= 180:
                        ast_b[hashlib.sha1(dump.encode()).hexdigest()[:12]].append((rel, node.lineno, end_ln, node.name))
            elif isinstance(node, ast.If):
                lits = sorted({n2.value for n2 in ast.walk(node.test) if isinstance(n2, ast.Constant) and isinstance(n2.value, str) and len(n2.value) >= 3})
                if len(lits) >= 2:
                    if_b[tuple(lits)].append((rel, node.lineno))
    clones = sorted([v for v in ast_b.values() if len(v) >= 2], key=lambda g: -len(g))
    rep_ifs = [(k, v) for k, v in if_b.items() if len({x[0] for x in v}) >= 2]
    return clones, rep_ifs, meta


def scan_ssot_and_sql(meta):
    cp = ROOT / "shared/contracts/erp_contracts.json"
    ct = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    r_raw = ct.get("roles", {})
    roles = set(r_raw.values()) if isinstance(r_raw, dict) else set(r_raw)
    vat_c = {c["value"] for c in ct.get("vat", {}).get("categories", []) if isinstance(c, dict) and "value" in c}
    ssot_sets = {"roles": roles, "vat_categories": vat_c, "cheque_statuses": set(ct.get("cheque_statuses", [])), "bank_recon_statuses": set(ct.get("bank_recon_statuses", []))}
    excl = {"shared/contracts/erp_contracts.json", "services/contracts_loader.py", "apps/web-erp/src/utils/vatHelper.js", "apps/web-erp/src/config/rbac.js"}
    sql_re = re.compile(r'(["\']{1,3})\s*((?:SELECT\s+[\s\S]+?\s+FROM|INSERT\s+INTO|UPDATE\s+[\w.]+\s+SET|DELETE\s+FROM)\b[\s\S]{10,500}?)\1', re.IGNORECASE)
    leaks, sql_b, r_sql = defaultdict(list), defaultdict(list), []
    for f, rel in iter_files({".py", ".js", ".jsx"}):
        if rel.startswith("scripts/"):
            continue
        lbl, txt = meta.get(rel) or line_label(f, rel), f.read_text(encoding="utf-8", errors="replace")
        if rel not in excl:
            for sn, vals in ssot_sets.items():
                if len(vals) >= 3:
                    hits = [v for v in vals if re.search(r'["\']' + re.escape(str(v)) + r'["\']', txt)]
                    if len(hits) >= 3:
                        leaks[sn].append((lbl, sorted(hits)))
        if f.suffix == ".py":
            for m in sql_re.finditer(txt):
                ln, raw = txt.count("\n", 0, m.start()) + 1, " ".join(m.group(2).split())
                norm = re.sub(r"'[^']*'|%s|\$\d+|\b\d+\b", "?", raw.upper())
                sql_b[norm[:140]].append((rel, ln, raw[:90]))
                if rel.startswith("routes/"):
                    r_sql.append((lbl, ln, raw[:85]))
    return leaks, sorted([(k, v) for k, v in sql_b.items() if len(v) >= 2], key=lambda x: -len(x[1])), r_sql


def scan_frontend():
    fetch_b, fn_b, ui_p = defaultdict(list), defaultdict(list), defaultdict(list)
    fn_re = re.compile(r"\b(?:function|const)\s+(fmt\w+|format\w+|calc\w+|compute\w+|parse\w+|validate\w+|handlePrint\w*)\b")
    f_re = re.compile(r'fetch\(\s*[`\'\"](/api/[^`\'"]+)[`\'"]')
    pats = [("Modal Overlay (fixed inset-0)", "fixed inset-0"), ("KPI Card (lp-crm-kpi-card)", "lp-crm-kpi-card"), ("Raw HTML Table (<table)", "<table")]
    for jf, rel in iter_files({".js", ".jsx"}):
        if not rel.startswith("apps/web-erp/src/"):
            continue
        lbl, txt = line_label(jf, rel), jf.read_text(encoding="utf-8", errors="replace")
        if not rel.startswith("apps/web-erp/src/services/api/"):
            for m in f_re.finditer(txt):
                ep = re.sub(r"\$\{[^}]+\}", ":id", m.group(1).split("?")[0])
                fetch_b[ep].append((lbl, txt.count("\n", 0, m.start()) + 1))
        for m in fn_re.finditer(txt):
            fn_b[m.group(1)].append((lbl, txt.count("\n", 0, m.start()) + 1))
        if jf.suffix == ".jsx":
            for pn, pat in pats:
                cnt = txt.count(pat)
                if cnt >= 1:
                    ui_p[pn].append((lbl, cnt))
    dup_f = sorted([(k, v) for k, v in fetch_b.items() if len(v) >= 2], key=lambda x: -len(x[1]))
    dup_fn = sorted([(k, v) for k, v in fn_b.items() if len(v) >= 2], key=lambda x: -len(x[1]))
    return dup_f, sum(len(v) for v in fetch_b.values()), dup_fn, ui_p


def main():
    clones, rep_ifs, meta = scan_python()
    leaks, dup_sql, r_sql = scan_ssot_and_sql(meta)
    dup_f, total_f, dup_fn, ui_p = scan_frontend()
    sc = sum(len(v) for v in leaks.values())
    out = [
        "تصرف كمهندس معماري (Software Architect) متخصص في جودة الكود والأنظمة المحاسبية (ERP).",
        "حلّل نتائج الفحص الآلي (AST + SQL + SSOT + React) لمستودع Little Princesses ERP (وضع القراءة فقط - لا تعدّل أي ملف قبل الموافقة):",
        "",
        "=== ملخص المؤشرات المكتشفة ===",
        f"- كتل منطقية متطابقة البنية (Python AST Clones): {len(clones)}",
        f"- سلاسل شرطية مكررة (Repeated if/elif): {len(rep_ifs)}",
        f"- تسريبات ثوابت العقد المشترك (SSOT Hardcoded): {sc}",
        f"- استعلامات SQL مكررة: {len(dup_sql)} | استعلامات SQL مباشرة في routes/: {len(r_sql)}",
        f"- مسارات fetch('/api/') مكررة في مكونات UI: {len(dup_f)} (إجمالي النداءات: {total_f})",
        f"- دوال تنسيق/حساب مكررة في JS/JSX: {len(dup_fn)}",
        "",
        "=== P0: التكرار المنطقي والمحاسبي (Python AST & Conditionals) ===",
    ]
    for grp in clones[:15]:
        out.append(f"- [AST-CLONE x{len(grp)}] " + ", ".join(f"{meta[r]}:L{s}-L{e} [{fn}]" for r, s, e, fn in grp))
    for lits, locs in rep_ifs[:10]:
        out.append(f"- [IF-CHAIN {list(lits)}] " + ", ".join(f"{meta[r]}:L{ln}" for r, ln in locs))
    out += ["", "=== P1: تكرار العقد المشترك (SSOT) واستعلامات SQL ==="]
    for sn, items in leaks.items():
        for lbl, hits in items[:8]:
            out.append(f"- [SSOT:{sn}] {lbl} -> {hits}")
    for _, grp in dup_sql[:12]:
        out.append(f"- [DUP-SQL x{len(grp)}] " + ", ".join(f"{meta[r]}:L{ln}" for r, ln, _ in grp) + f" | `{grp[0][2]}`")
    for lbl, ln, raw in r_sql[:15]:
        out.append(f"- [ROUTE-SQL] {lbl}:L{ln} | `{raw}`")
    out += ["", "=== P2: تكرار الواجهة (fetch / JS Helpers / UI Patterns) ==="]
    for ep, grp in dup_f[:15]:
        out.append(f"- [UI-FETCH x{len(grp)}] `{ep}` -> " + ", ".join(f"{lbl}:L{ln}" for lbl, ln in grp[:6]))
    for fn, grp in dup_fn[:12]:
        out.append(f"- [JS-HELPER x{len(grp)}] `{fn}` -> " + ", ".join(f"{lbl}:L{ln}" for lbl, ln in grp[:6]))
    for pn, grp in ui_p.items():
        top_ui = sorted(grp, key=lambda x: -x[1])[:5]
        out.append(f"- [UI-PATTERN] {pn}: {len(grp)} ملفات (الأكثر: " + ", ".join(f"{l}({c})" for l, c in top_ui) + ")")
    out += [
        "",
        "المطلوب منك الآن (بصفتك Software Architect):",
        "1. صنّف أخطر حالات التكرار أعلاه إلى موجات دمج (Wave 1 P0 مالي/محاسبي، Wave 2 P1 بيانات/SQL/API، Wave 3 P2 واجهات UI).",
        "2. لكل حالة دمج، حدد: الملفات وأرقام الأسطر، مستوى الخطورة، أسلوب الدمج (Shared Pure Module / Parameterized Query / API Client / Custom Hook)، والتأكد من بقاء كل ملف <= 220 سطراً و0 دورات استيراد.",
        "3. حدد الأرقام الجديدة المخفّضة لـ scripts/governance_baseline.json بعد كل موجة، وانتظر موافقتي قبل تعديل أي ملف.",
    ]
    tmp_md = Path(os.environ.get("TEMP", ".")) / "lp_erp_duplication_report.md"
    tmp_md.write_text("\n".join(out), encoding="utf-8")
    print(f"AST_CLONES={len(clones)} | IF_CHAINS={len(rep_ifs)} | SSOT_LEAKS={sc} | DUP_SQL={len(dup_sql)} | ROUTE_SQL={len(r_sql)} | DUP_FETCH={len(dup_f)} (TOTAL={total_f}) | JS_HELPERS={len(dup_fn)}")
    bp = ROOT / "scripts/governance_baseline.json"
    if bp.exists():
        b = json.loads(bp.read_text(encoding="utf-8"))
        lim = [
            ("SSOT_LEAKS", sc, b.get("max_ssot_leaks")),
            ("AST_CLONES", len(clones), b.get("max_ast_clones")),
            ("IF_CHAINS", len(rep_ifs), b.get("max_if_chains")),
            ("ROUTE_SQL", len(r_sql), b.get("max_route_sql_hits")),
            ("DUP_FETCH", len(dup_f), b.get("max_ui_direct_fetch_calls")),
            ("JS_HELPERS", len(dup_fn), b.get("max_js_helpers")),
        ]
        bad = [f"{k}={v} > ceiling {c}" for k, v, c in lim if c is not None and v > int(c)]
        if bad:
            print("[FAIL] DUPLICATION RATCHET BLOCKED: " + ", ".join(bad))
            sys.exit(1)
        print(f"[PASS] DUPLICATION RATCHET PASSED (SSOT<={b.get('max_ssot_leaks')}, AST<={b.get('max_ast_clones')}, IF<={b.get('max_if_chains')}, JS<={b.get('max_js_helpers')})")


if __name__ == "__main__":
    main()
