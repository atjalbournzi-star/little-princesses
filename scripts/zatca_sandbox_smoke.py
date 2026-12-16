# scripts/zatca_sandbox_smoke.py
# Wave ECO1A: Manual Live Smoke Test for ZATCA Fatoora Sandbox/Simulation Onboarding (OTP-Gated)
# NEVER executed by automated CI or audit suites. Run manually only when holding a fresh Fatoora OTP.

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.zatca.zatca_live_client import execute_zatca_call
from services.zatca.zatca_onboarding import generate_zatca_csr


def main() -> int:
    ap = argparse.ArgumentParser(description="Manual ZATCA Fatoora Sandbox/Simulation CSR + CCSID smoke test")
    ap.add_argument("--env", choices=("mock", "sandbox", "simulation"), default="sandbox")
    ap.add_argument("--vat", default="399999999900003", help="15-digit Saudi VAT (starts & ends with 3)")
    ap.add_argument("--org-name", default="Little Princesses Trading")
    ap.add_argument("--common-name", default="LP-EGS-SANDBOX-01")
    ap.add_argument("--otp", default="", help="6-digit Fatoora portal OTP (required unless --dry-run)")
    ap.add_argument("--tenant", default="TENANT-01")
    ap.add_argument("--dry-run", action="store_true", help="Generate & validate CSR locally without network call")
    args = ap.parse_args()

    gen = generate_zatca_csr(
        org_identifier=args.vat, org_name=args.org_name, common_name=args.common_name, environment=args.env
    )
    print(json.dumps({
        "step": "csr_generated", "environment": gen["environment"], "template_name": gen["template_name"],
        "egs_serial_number": gen["egs_serial_number"], "csr_b64_length": len(gen["csr_b64"]),
    }, ensure_ascii=False, indent=2))
    if args.dry_run:
        print("[OK] Dry-run completed locally (zero network calls).")
        return 0
    if len(args.otp.strip()) < 6:
        print("[FAIL] --otp (6 digits from Fatoora portal) is required for live call.", file=sys.stderr)
        return 2

    res = execute_zatca_call(
        tenant_id=args.tenant, environment=args.env, operation="COMPLIANCE_CSID",
        payload={"csr": gen["csr_b64"]}, headers={"OTP": args.otp.strip()}, bypass_flag=True,
    )
    print(json.dumps({
        "http_status": res["http_status"], "outcome": res["outcome"], "latency_ms": res["latency_ms"],
        "has_ccsid_token": bool((res.get("raw_response") or {}).get("binarySecurityToken")),
        "warnings": res.get("warnings"), "errors": res.get("errors"),
    }, ensure_ascii=False, indent=2))
    return 0 if res["outcome"] in ("SUCCESS", "WARNING") else 1


if __name__ == "__main__":
    raise SystemExit(main())
