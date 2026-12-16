# scripts/audit_regression_guard.py
# Gate 2b - Anti-Regression & Frozen Core Shield (Policy-as-Code, <= 220 lines)
import argparse, ast, hashlib, json, re, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / "scripts" / "regression_guard_baseline.json"
GOV_BASELINE_PATH = ROOT / "scripts" / "governance_baseline.json"
AUDIT_REG_PATH = ROOT / "tests" / "audit" / "audit_registry.py"
MAX_PY_LINES = 220
EXTENDED_LINE_DIRS = ("services/sync", "services/observability", "domains", "tests/audit", "scripts")
SKIP_MARKER_RE = re.compile(r"@\s*(?:pytest\.mark\.(?:skip|skipif|xfail)|unittest\.skip\w*)|\bunittest\.skip\s*\(")

TIER_A_PATHS = (
    "sql/armor/01_shield1_double_entry_guard.sql", "domains/accounting/rules.py",
    "erp_core/shared/dag_guard.py", "scripts/audit_secrets.py", "scripts/governance_checker.py",
    "scripts/audit_duplication_core.py", "scripts/audit_zero_downtime_migrations.py",
    "scripts/audit_regression_guard.py",
)
TIER_B_PATHS = (
    "services/pg/pg_journal.py", "services/pg/pg_ifrs_reversal.py",
    "services/pg/pg_fx_revaluation.py", "services/pg/pg_fx_revaluation_calc.py",
    "services/pg/pg_intercompany.py", "services/pg/pg_audit_chain.py",
    "services/pg/pg_year_end_closing.py", "services/pg/pg_zatca_phase2.py",
    "services/pg/zatca_crypto_p2.py", "services/security/rbac.py",
    "services/security/token_auth.py", "services/security/tenant_context.py",
    "services/security/period_lock.py", "services/security/pii_crypto.py",
    "services/security/idempotency.py",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _write_json(path: Path, data: dict):
    path.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def collect_migrations(root: Path = ROOT) -> dict[str, str]:
    mig_dir = root / "migrations"
    if not mig_dir.exists():
        return {}
    return {p.relative_to(root).as_posix(): sha256_lf(p) for p in sorted(mig_dir.rglob("*.sql")) if p.is_file()}


def collect_audit_tests(reg_path: Path = AUDIT_REG_PATH) -> list[str]:
    tree = ast.parse(reg_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ALL_AUDIT_TESTS" for t in node.targets):
            if isinstance(node.value, (ast.List, ast.Tuple)):
                return [e.elts[0].value for e in node.value.elts if isinstance(e, ast.Tuple) and e.elts and isinstance(e.elts[0], ast.Constant) and isinstance(e.elts[0].value, str)]
    return []


def scan_audit_skips(root: Path = ROOT) -> list[str]:
    base = root / "tests" / "audit"
    if not base.exists():
        return []
    hits = []
    for p in sorted(base.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not ln.lstrip().startswith("#") and SKIP_MARKER_RE.search(ln):
                hits.append(f"{p.relative_to(root).as_posix()}:L{i}")
    return hits


def scan_extended_lines(dirs: tuple[str, ...], root: Path = ROOT) -> list[str]:
    over = []
    for d in dirs:
        dp = root / d
        if not dp.exists():
            continue
        for p in sorted(dp.rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            cnt = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            if cnt > MAX_PY_LINES:
                over.append(f"{p.relative_to(root).as_posix()} ({cnt}/{MAX_PY_LINES})")
    return over


def hash_existing(paths, root: Path = ROOT) -> dict[str, str]:
    return {rel: sha256_lf(root / rel) for rel in paths if (root / rel).is_file()}


def build_baseline() -> dict:
    return {
        "schema_version": 1, "updated_utc": _utc_now(),
        "frozen_migrations": collect_migrations(),
        "frozen_audit_tests": collect_audit_tests(),
        "frozen_governance_ceilings": json.loads(GOV_BASELINE_PATH.read_text(encoding="utf-8")),
        "tier_a_hard_locked": hash_existing(TIER_A_PATHS),
        "tier_b_approval_gated": hash_existing(TIER_B_PATHS),
        "extended_line_limit_dirs": list(EXTENDED_LINE_DIRS), "approval_log": [],
    }


def evaluate_guard(base: dict, migs: dict, tests: list, gov: dict, hashes: dict, skips: list, over: list) -> list[str]:
    errs = []
    for rel, exp in base.get("frozen_migrations", {}).items():
        got = migs.get(rel)
        if got is None:
            errs.append(f"[MIGRATION-DELETED] Frozen migration removed: {rel}")
        elif got != exp:
            errs.append(f"[MIGRATION-TAMPERED] Historical migration modified: {rel} (create NNN+1 instead)")
    test_set = set(tests)
    errs.extend(f"[AUDIT-REMOVED] Permanent audit check removed/renamed: {n}" for n in base.get("frozen_audit_tests", []) if n not in test_set)
    errs.extend(f"[AUDIT-SKIP-FORBIDDEN] Skip/xfail marker in permanent audit suite: {h}" for h in skips)
    for key, lim in base.get("frozen_governance_ceilings", {}).items():
        cur = gov.get(key)
        if isinstance(lim, dict):
            cur_d = cur if isinstance(cur, dict) else {}
            for sk, sv in lim.items():
                if sk not in cur_d or int(cur_d[sk]) > int(sv):
                    errs.append(f"[RATCHET-RAISED] governance_baseline.{key}.{sk}={cur_d.get(sk)} > frozen {sv}")
        elif cur is None or int(cur) > int(lim):
            errs.append(f"[RATCHET-RAISED] governance_baseline.{key}={cur} > frozen {lim}")
    for tag, sec in (("TIER-A-LOCKED", "tier_a_hard_locked"), ("TIER-B-PROTECTED", "tier_b_approval_gated")):
        for rel, exp in base.get(sec, {}).items():
            got = hashes.get(rel)
            if got is None:
                errs.append(f"[{tag}] Protected core file deleted: {rel}")
            elif got != exp:
                errs.append(f"[{tag}] Protected core file modified without approval: {rel}")
    errs.extend(f"[EXTENDED-220] File exceeds {MAX_PY_LINES} lines: {item}" for item in over)
    return errs


def apply_monotonic_freeze(base: dict) -> list[str]:
    notes = []
    for rel, h in collect_migrations().items():
        if rel not in base["frozen_migrations"]:
            base["frozen_migrations"][rel] = h; notes.append(f"+migration:{rel}")
    existing = set(base["frozen_audit_tests"])
    for name in collect_audit_tests():
        if name not in existing:
            base["frozen_audit_tests"].append(name); notes.append(f"+audit:{name}")
    gov = json.loads(GOV_BASELINE_PATH.read_text(encoding="utf-8"))
    for k, v in list(base["frozen_governance_ceilings"].items()):
        if isinstance(v, int) and k in gov and int(gov[k]) < v:
            base["frozen_governance_ceilings"][k] = int(gov[k]); notes.append(f"ratchet-down:{k}->{gov[k]}")
    base["updated_utc"] = _utc_now()
    return notes


def approve_core_edit(base: dict, rel: str, reason: str):
    norm = rel.replace("\\", "/").strip()
    if len(reason.strip()) < 10:
        raise SystemExit("[FAIL] --reason must be >= 10 chars explaining why core edit is required.")
    sec = next((s for s in ("tier_a_hard_locked", "tier_b_approval_gated") if norm in base.get(s, {})), None)
    if not sec or not (ROOT / norm).is_file():
        raise SystemExit(f"[FAIL] File not in protected core registry or missing: {norm}")
    old_h, new_h = base[sec][norm], sha256_lf(ROOT / norm)
    base[sec][norm] = new_h
    base.setdefault("approval_log", []).append({"utc": _utc_now(), "tier": sec, "file": norm, "old": old_h[:12], "new": new_h[:12], "reason": reason.strip()})
    base["updated_utc"] = _utc_now()


def main() -> int:
    ap = argparse.ArgumentParser(description="Gate 2b - Anti-Regression & Frozen Core Shield")
    ap.add_argument("--init", action="store_true", help="Initialize baseline if missing")
    ap.add_argument("--freeze-new", action="store_true", help="Monotonically freeze new migrations/tests")
    ap.add_argument("--approve-core", default="", help="Re-hash ONE approved protected core file")
    ap.add_argument("--reason", default="", help="Mandatory written justification for --approve-core")
    args = ap.parse_args()
    if args.init:
        if BASELINE_PATH.exists():
            print("[FAIL] Baseline exists; use --freeze-new or --approve-core.")
            return 1
        base = build_baseline(); _write_json(BASELINE_PATH, base)
        print(f"[INIT] Saved {BASELINE_PATH.relative_to(ROOT).as_posix()} (migs={len(base['frozen_migrations'])}, audits={len(base['frozen_audit_tests'])})")
        return 0
    if not BASELINE_PATH.exists():
        print("[FAIL] Missing scripts/regression_guard_baseline.json"); return 1
    base = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    if args.freeze_new:
        notes = apply_monotonic_freeze(base); _write_json(BASELINE_PATH, base)
        print(f"[FROZEN] Updated monotonic locks ({len(notes)} changes): {notes}")
    if args.approve_core:
        approve_core_edit(base, args.approve_core, args.reason); _write_json(BASELINE_PATH, base)
        print(f"[APPROVED] Re-hashed protected core file: {args.approve_core}")
    gov = json.loads(GOV_BASELINE_PATH.read_text(encoding="utf-8"))
    prot = list(base.get("tier_a_hard_locked", {})) + list(base.get("tier_b_approval_gated", {}))
    ext = tuple(base.get("extended_line_limit_dirs", EXTENDED_LINE_DIRS))
    errs = evaluate_guard(base, collect_migrations(), collect_audit_tests(), gov, hash_existing(prot), scan_audit_skips(), scan_extended_lines(ext))
    if errs:
        print("[FAIL] ANTI-REGRESSION SHIELD BLOCKED:")
        for e in errs: print(f"  - {e}")
        return 1
    print(f"[PASS] Gate 2b Anti-Regression Shield PASSED (migs={len(base['frozen_migrations'])}, audits={len(base['frozen_audit_tests'])}, tierA={len(base['tier_a_hard_locked'])}, tierB={len(base['tier_b_approval_gated'])}, ext220=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
