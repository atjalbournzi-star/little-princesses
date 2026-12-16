#!/usr/bin/env python3
"""
scripts/generate_openapi_contract.py
Wave 41 (API1): Official OpenAPI 3.1.0 Contract Generator & Backward-Compatibility Gate
Architectural Standards: Strictly <= 220 lines per file, Deterministic LF JSON Snapshot
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / "erp_core" / ".env")
load_dotenv(ROOT / ".env")

from erp_core.api.openapi_compat import (
    audit_frontend_api_alignment,
    collect_satellite_paths,
    detect_breaking_changes,
    validate_openapi_31_document,
)
from erp_core.api.openapi_spec import build_openapi_31_spec

DEFAULT_OUT = ROOT / "contracts" / "openapi_v1.json"
FRONTEND_API_DIR = ROOT / "apps" / "web-erp" / "src" / "services" / "api"


def build_live_contract(flask_app=None) -> dict:
    if flask_app is None:
        from app import create_app
        flask_app = create_app()
    sats = collect_satellite_paths(ROOT)
    return build_openapi_31_spec(flask_app, include_all_api=True, satellite_paths=sats)


def serialize_contract(spec: dict) -> str:
    return json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify contracts/openapi_v1.json")
    parser.add_argument("--output", default=str(DEFAULT_OUT), help="Target contract JSON path")
    parser.add_argument("--check", action="store_true", help="Fail on drift, breaking changes, or dead frontend routes")
    parser.add_argument("--allow-breaking", action="store_true", help="Allow intentional breaking changes when writing")
    args = parser.parse_args(argv)

    out_path = Path(args.output)
    live_spec = build_live_contract()
    schema_errs = validate_openapi_31_document(live_spec)
    if schema_errs:
        print(f"[FAIL] OpenAPI 3.1 validation errors ({len(schema_errs)}):")
        for e in schema_errs[:10]:
            print(f"  - {e}")
        return 1

    fe_report = audit_frontend_api_alignment(live_spec, FRONTEND_API_DIR)
    if fe_report["dead_routes"]:
        print(f"[FAIL] Dead frontend API routes detected ({len(fe_report['dead_routes'])}):")
        for d in fe_report["dead_routes"]:
            print(f"  - {d['file']}: {d['raw']} -> {d['normalized']}")
        return 1

    baseline = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else None
    if baseline is not None:
        breaking = detect_breaking_changes(baseline, live_spec)
        if breaking and (args.check or not args.allow_breaking):
            print(f"[FAIL] Backward-compatibility breaking changes detected ({len(breaking)}):")
            for b in breaking[:15]:
                print(f"  - [{b['code']}] {b['detail']}")
            return 1

    rendered = serialize_contract(live_spec)
    if args.check:
        if baseline is None:
            print(f"[FAIL] Missing OpenAPI contract snapshot: {out_path}")
            return 1
        saved_text = out_path.read_text(encoding="utf-8")
        if saved_text != rendered:
            print("[FAIL] OpenAPI contract drift detected! Run: python -X utf8 scripts/generate_openapi_contract.py")
            return 1
        print(
            f"[PASS] OpenAPI 3.1 contract verified: paths={len(live_spec['paths'])}, "
            f"satellites={len(live_spec.get('x-satellite-paths') or [])}, "
            f"frontend_calls={fe_report['scanned_calls']} (dead=0)"
        )
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path.relative_to(ROOT).as_posix()} "
        f"(paths={len(live_spec['paths'])}, satellites={len(live_spec.get('x-satellite-paths') or [])}, "
        f"frontend_calls={fe_report['scanned_calls']}, dead=0)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
