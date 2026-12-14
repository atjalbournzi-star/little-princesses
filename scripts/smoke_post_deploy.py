# scripts/smoke_post_deploy.py
# Zero-Pollution Read-Only Post-Deploy Smoke Suite (Health, Ready, SEC1, Vendor, Optional Integrity Radar)
# Architectural Standards: Strictly <= 180 lines, stdlib-only for <90s CI execution

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def _http_call(url: str, method: str = "GET", headers: dict | None = None, payload: dict | None = None, timeout: float = 10.0):
    req_headers = {"Accept": "application/json", "User-Agent": "LittlePrincesses-SmokeSuite/1.0"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return resp.status, body, resp.headers.get("Content-Type", ""), (time.perf_counter() - t0) * 1000.0
    except urllib.error.HTTPError as err:
        body = err.read() if err.fp else b""
        return err.code, body, err.headers.get("Content-Type", "") if err.headers else "", (time.perf_counter() - t0) * 1000.0


def _as_json(raw: bytes) -> dict:
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _check_health_and_ready(base: str, timeout: float) -> list[tuple[str, bool, str]]:
    results = []
    code, body, _, ms = _http_call(f"{base}/api/v1/health", timeout=timeout)
    data = _as_json(body)
    ok_h = code == 200 and data.get("status") == "ok" and data.get("api_version") == "v1"
    results.append(("HEALTH", ok_h, f"http={code} status={data.get('status')} api={data.get('api_version')} ({ms:.0f}ms)"))

    code_r, body_r, _, ms_r = _http_call(f"{base}/api/v1/ready", timeout=timeout)
    data_r = _as_json(body_r)
    st_r = str(data_r.get("status", "")).lower()
    ok_r = code_r == 200 and data_r.get("ready") is not False and st_r not in ("error", "unhealthy", "critical")
    results.append(("READY", ok_r, f"http={code_r} status={data_r.get('status')} ready={data_r.get('ready')} ({ms_r:.0f}ms)"))
    return results


def _check_sec1_and_vendor(base: str, web_url: str, timeout: float) -> list[tuple[str, bool, str]]:
    results = []
    for name, url, expected in [
        ("SEC1_UPLOADS_401", f"{base}/static/uploads/products/TENANT-01/smoke_probe.webp", 401),
        ("SEC1_MEDIA_401", f"{base}/api/v1/media/TENANT-01/smoke_probe.webp", 401),
        ("JWKS_PUBLIC_200", f"{base}/api/v1/auth/.well-known/jwks.json", 200),
    ]:
        code, body, _, ms = _http_call(url, timeout=timeout)
        ok = code == expected and (expected != 200 or b"keys" in body)
        results.append((name, ok, f"http={code} expected={expected} bytes={len(body)} ({ms:.0f}ms)"))

    vendor_origin = web_url.rstrip("/") if web_url else ""
    if not vendor_origin:
        c_root, b_root, _, _ = _http_call(f"{base}/", timeout=timeout)
        if c_root == 200 and _as_json(b_root).get("mode") == "pure-api":
            results.append(("SEC1_VENDOR_200", True, "skipped on pure-api backend (pass --web-url to probe SPA /static/vendor/*)"))
            return results
        vendor_origin = base

    c_v, b_v, _, ms_v = _http_call(f"{vendor_origin}/static/vendor/fonts/fonts.css", timeout=timeout)
    ok_v = c_v == 200 and b"Cairo" in b_v
    results.append(("SEC1_VENDOR_200", ok_v, f"http={c_v} cairo={b'Cairo' in b_v} bytes={len(b_v)} ({ms_v:.0f}ms)"))
    if web_url:
        c_p, b_p, _, ms_p = _http_call(f"{vendor_origin}/static/uploads/products/TENANT-01/smoke_probe.webp", timeout=timeout)
        results.append(("WEB_UPLOADS_PROXY_401", c_p == 401, f"http={c_p} expected=401 bytes={len(b_p)} ({ms_p:.0f}ms)"))
    return results


def _check_integrity_radar(base: str, username: str, password: str, tenant_slug: str, timeout: float) -> list[tuple[str, bool, str]]:
    login_body = {"username": username, "password": password}
    if tenant_slug:
        login_body["tenant_slug"] = tenant_slug
    code, body, _, ms = _http_call(f"{base}/api/auth/login", method="POST", payload=login_body, timeout=timeout)
    data = _as_json(body)
    token = data.get("token") or data.get("access_token") or (data.get("data") or {}).get("token")
    if code != 200 or not token:
        return [("AUTH_LOGIN", False, f"http={code} token_present={bool(token)} ({ms:.0f}ms)")]

    code_i, body_i, _, ms_i = _http_call(
        f"{base}/api/audit/integrity",
        headers={"Authorization": f"Bearer {token}"},
        timeout=timeout,
    )
    radar = _as_json(body_i)
    eqs = radar.get("equations") or []
    all_zero = len(eqs) == 5 and all(eq.get("status") == "HEALTHY" and float(eq.get("diff", 1.0)) == 0.0 for eq in eqs)
    ok_i = code_i == 200 and radar.get("overall_status") == "HEALTHY" and all_zero
    return [
        ("AUTH_LOGIN", True, f"http={code} token_issued=True ({ms:.0f}ms)"),
        ("INTEGRITY_RADAR", ok_i, f"http={code_i} overall={radar.get('overall_status')} eqs={len(eqs)} all_zero={all_zero} ({ms_i:.0f}ms)"),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-Pollution Read-Only Post-Deploy Smoke Suite")
    parser.add_argument("--base-url", default=os.getenv("SMOKE_BASE_URL", "http://127.0.0.1:5000"))
    parser.add_argument("--web-url", default=os.getenv("SMOKE_WEB_URL", ""))
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--username", default=os.getenv("SMOKE_USERNAME", ""))
    parser.add_argument("--password", default=os.getenv("SMOKE_PASSWORD", ""))
    parser.add_argument("--tenant-slug", default=os.getenv("SMOKE_TENANT_SLUG", ""))
    parser.add_argument("--require-integrity", action="store_true")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    results = []
    results.extend(_check_health_and_ready(base, args.timeout))
    results.extend(_check_sec1_and_vendor(base, args.web_url, args.timeout))

    if args.username and args.password:
        results.extend(_check_integrity_radar(base, args.username, args.password, args.tenant_slug, args.timeout))
    elif args.require_integrity:
        results.append(("INTEGRITY_RADAR", False, "required but SMOKE_USERNAME/SMOKE_PASSWORD not provided"))
    else:
        results.append(("INTEGRITY_RADAR", True, "skipped (optional; no credentials provided)"))

    print(f"=== POST-DEPLOY SMOKE SUITE (READ-ONLY) | target={base} ===")
    failed = 0
    for name, ok, detail in results:
        tag = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"  [{tag}] {name} | {detail}")
    print(f"=== SUMMARY: {len(results) - failed}/{len(results)} PASS | ZERO_POLLUTION=True ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())