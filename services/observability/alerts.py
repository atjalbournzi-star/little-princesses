# services/observability/alerts.py
# Critical Failure Alert Dispatcher with Deduplication, Throttling & PII Masking
# Architectural Standards: Strictly <= 220 lines per file

from collections import deque
from datetime import datetime, timezone
import hashlib
import hmac
import json
import logging
import os
import threading
import time
import urllib.request
from .redaction import redact_text, redact_value
from .structured_logging import get_current_context

_ALERT_LOGGER = logging.getLogger("erp.alerts")
_LOCK = threading.Lock()
_DEDUP_STATE = {}
_ALERT_HISTORY = deque(maxlen=200)
_CUSTOM_SINKS = []

DEFAULT_THROTTLE_SECONDS = int(os.getenv("ERP_ALERT_THROTTLE_SECONDS", "300"))


def register_alert_sink(sink_fn):
    with _LOCK:
        if sink_fn not in _CUSTOM_SINKS:
            _CUSTOM_SINKS.append(sink_fn)


def unregister_alert_sink(sink_fn):
    with _LOCK:
        if sink_fn in _CUSTOM_SINKS:
            _CUSTOM_SINKS.remove(sink_fn)


def get_alert_history(limit: int = 50) -> list:
    with _LOCK:
        items = list(_ALERT_HISTORY)
    return items[-max(1, int(limit)):]


def reset_alert_state():
    with _LOCK:
        _DEDUP_STATE.clear()
        _ALERT_HISTORY.clear()


def _send_webhook(payload: dict) -> bool:
    url = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if not url:
        return False
    body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "LittlePrincesses-ERP-Alerts/1.0"}
    secret = os.getenv("ALERT_WEBHOOK_SECRET", "").strip()
    if secret:
        sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-ERP-Alert-Signature"] = f"sha256={sig}"
    if not str(url).lower().startswith(("http://", "https://")): raise ValueError("Invalid alert webhook URL scheme")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=3) as resp:  # nosec B310
        return 200 <= getattr(resp, "status", 500) < 300


def _send_telegram(payload: dict) -> bool:
    token = os.getenv("ALERT_TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("ALERT_TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return False
    text = (
        f"[{payload['severity']}] {payload['category']}\n"
        f"Tenant: {payload.get('tenant_id') or 'SYSTEM'}\n"
        f"Trace: {payload.get('trace_id') or 'n/a'}\n"
        f"Reason: {payload['message']}"
    )
    body = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=3) as resp:  # nosec B310
        return 200 <= getattr(resp, "status", 500) < 300


def emit_critical_alert(
    category: str,
    message: str,
    *,
    severity: str = "CRITICAL",
    tenant_id: str = None,
    details: dict = None,
    fingerprint: str = None,
    throttle_seconds: int = None,
) -> dict:
    """Emits a redacted, deduplicated operational alert to logs, sinks, and configured channels."""
    ctx = get_current_context()
    eff_tenant = str(tenant_id or ctx.get("tenant_id") or "SYSTEM")
    safe_msg = redact_text(message)
    safe_details = redact_value(details or {})
    dedup_key = (str(category).upper(), eff_tenant, str(fingerprint or safe_msg[:120]))
    window = DEFAULT_THROTTLE_SECONDS if throttle_seconds is None else max(0, int(throttle_seconds))
    now = time.monotonic()

    with _LOCK:
        prev = _DEDUP_STATE.get(dedup_key)
        if prev and window > 0 and (now - prev["last_sent"]) < window:
            prev["suppressed"] += 1
            return {
                "dispatched": False,
                "throttled": True,
                "suppressed_count": prev["suppressed"],
                "category": dedup_key[0],
            }
        prior_suppressed = prev["suppressed"] if prev else 0
        _DEDUP_STATE[dedup_key] = {"last_sent": now, "suppressed": 0}
        sinks = list(_CUSTOM_SINKS)

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "critical_alert",
        "severity": str(severity or "CRITICAL").upper(),
        "category": dedup_key[0],
        "message": safe_msg,
        "tenant_id": eff_tenant,
        "user_id": ctx.get("user_id"),
        "trace_id": ctx.get("trace_id"),
        "prior_suppressed": prior_suppressed,
        "details": safe_details,
    }

    with _LOCK:
        _ALERT_HISTORY.append(payload)

    _ALERT_LOGGER.error(
        "[ALERT:%s] %s",
        payload["category"],
        payload["message"],
        extra={
            "event": "critical_alert",
            "category": payload["category"],
            "severity": payload["severity"],
            "tenant_id": payload["tenant_id"],
            "details": safe_details,
        },
    )

    delivered_channels = ["structured_log"]
    for fn in sinks:
        try:
            fn(payload)
            delivered_channels.append(getattr(fn, "__name__", "custom_sink"))
        except Exception:
            pass
    for name, sender in (("webhook", _send_webhook), ("telegram", _send_telegram)):
        try:
            if sender(payload):
                delivered_channels.append(name)
        except Exception:
            pass

    return {
        "dispatched": True,
        "throttled": False,
        "channels": delivered_channels,
        "alert": payload,
    }
