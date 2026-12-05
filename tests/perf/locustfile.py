# tests/perf/locustfile.py
# Production-Ready Load, Spike & Soak Test Suite for Little Princesses ERP v2.0
# Usage (against Waitress/Gunicorn WSGI server, NEVER Flask dev server):
#   set PERF_BEARER_TOKEN=<valid_rs256_jwt>
#   set PERF_PROFILE=load   (or spike | soak)
#   locust -f tests/perf/locustfile.py --host http://127.0.0.1:5000 --headless

import json
import os
import urllib.request
import uuid
from locust import HttpUser, LoadTestShape, between, events, task

_SHARED_TOKEN = os.getenv("PERF_BEARER_TOKEN", "").strip()
_PROFILE = os.getenv("PERF_PROFILE", "load").strip().lower()


@events.test_start.add_listener
def _init_shared_auth(environment, **_kwargs):
    """Logs in ONCE at test start if PERF_BEARER_TOKEN is not pre-minted (respects Wave 11A rate limiter)."""
    global _SHARED_TOKEN
    if _SHARED_TOKEN:
        return
    username = os.getenv("PERF_USERNAME", "").strip()
    password = os.getenv("PERF_PASSWORD", "").strip()
    tenant_id = os.getenv("PERF_TENANT_ID", "TENANT-PERF-01").strip()
    if not (username and password):
        return
    req = urllib.request.Request(
        f"{environment.host.rstrip('/')}/api/login",
        data=json.dumps({"username": username, "password": password, "tenant_id": tenant_id}).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Tenant-ID": tenant_id},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        _SHARED_TOKEN = body.get("access_token") or body.get("token") or ""


class ErpPerfUser(HttpUser):
    wait_time = between(0.4, 1.5)

    def _headers(self, write=False):
        h = {"Accept": "application/json"}
        if _SHARED_TOKEN:
            h["Authorization"] = f"Bearer {_SHARED_TOKEN}"
        if write:
            h["Idempotency-Key"] = f"PERF-{uuid.uuid4().hex}"
            h["Content-Type"] = "application/json"
        return h

    @task(4)
    def view_trial_balance(self):
        self.client.get("/api/reports/trial-balance", headers=self._headers(), name="GET /reports/trial-balance")

    @task(3)
    def view_balance_sheet(self):
        self.client.get("/api/reports/balance-sheet", headers=self._headers(), name="GET /reports/balance-sheet")

    @task(3)
    def view_income_statement(self):
        self.client.get("/api/reports/income-statement", headers=self._headers(), name="GET /reports/income-statement")

    @task(3)
    def view_general_ledger(self):
        self.client.get("/api/reports/general-ledger?limit=200", headers=self._headers(), name="GET /reports/general-ledger")

    @task(3)
    def view_factory_analytics(self):
        self.client.get("/api/factory/analytics", headers=self._headers(), name="GET /factory/analytics")

    @task(2)
    def view_inventory_transactions(self):
        self.client.get("/api/inventory/transactions", headers=self._headers(), name="GET /inventory/transactions")

    @task(2)
    def view_inventory_and_orders(self):
        self.client.get("/api/inventory", headers=self._headers(), name="GET /inventory")
        self.client.get("/api/factory/orders", headers=self._headers(), name="GET /factory/orders")


class ErpLoadShape(LoadTestShape):
    """Selects Load (100u/10m), Spike (500u burst), or Soak (40u/30m) via PERF_PROFILE."""
    STAGES = {
        "load": [
            {"duration": 60, "users": 30, "spawn_rate": 5},
            {"duration": 540, "users": 100, "spawn_rate": 10},
            {"duration": 600, "users": 0, "spawn_rate": 20},
        ],
        "spike": [
            {"duration": 30, "users": 25, "spawn_rate": 5},
            {"duration": 90, "users": 500, "spawn_rate": 100},
            {"duration": 150, "users": 25, "spawn_rate": 50},
        ],
        "soak": [
            {"duration": 60, "users": 40, "spawn_rate": 5},
            {"duration": 1800, "users": 40, "spawn_rate": 5},
        ],
    }

    def tick(self):
        run_time = self.get_run_time()
        for stage in self.STAGES.get(_PROFILE, self.STAGES["load"]):
            if run_time < stage["duration"]:
                return (stage["users"], stage["spawn_rate"])
        return None
