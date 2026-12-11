# services/observability/structured_logging.py
# Structured JSON Logging, Request Tracing (X-Request-ID) & Slow-Request Telemetry
# Architectural Standards: Strictly <= 220 lines per file

from collections import deque
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import threading
import time
import uuid
from flask import g, has_request_context, request
from .redaction import PIIRedactionFilter, redact_text, redact_value

_CTX_TRACE_ID: ContextVar[str] = ContextVar("erp_trace_id", default="")
_CTX_TENANT_ID: ContextVar[str] = ContextVar("erp_tenant_id", default="")
_CTX_USER_ID: ContextVar[str] = ContextVar("erp_user_id", default="")

_LOG_BUFFER_LOCK = threading.Lock()
_RECENT_LOGS = deque(maxlen=250)
_SLOW_REQUEST_MS = float(os.getenv("ERP_SLOW_REQUEST_MS", "1500"))


def set_log_context(trace_id: str = None, tenant_id: str = None, user_id: str = None):
    if trace_id is not None:
        _CTX_TRACE_ID.set(str(trace_id))
    if tenant_id is not None:
        _CTX_TENANT_ID.set(str(tenant_id))
    if user_id is not None:
        _CTX_USER_ID.set(str(user_id))


def clear_log_context():
    _CTX_TRACE_ID.set("")
    _CTX_TENANT_ID.set("")
    _CTX_USER_ID.set("")


def get_current_context() -> dict:
    trace_id = _CTX_TRACE_ID.get() or ""
    tenant_id = _CTX_TENANT_ID.get() or ""
    user_id = _CTX_USER_ID.get() or ""
    if has_request_context():
        trace_id = getattr(g, "request_id", None) or getattr(g, "correlation_id", None) or trace_id
        tenant_id = getattr(g, "tenant_id", None) or tenant_id
        user_id = getattr(g, "user_id", None) or user_id
    return {
        "trace_id": str(trace_id) if trace_id else None,
        "request_id": str(trace_id) if trace_id else None,
        "tenant_id": str(tenant_id) if tenant_id else None,
        "user_id": str(user_id) if user_id else None,
    }


def get_recent_logs(limit: int = 100) -> list:
    with _LOG_BUFFER_LOCK:
        items = list(_RECENT_LOGS)
    return items[-max(1, int(limit)):]


def clear_recent_logs():
    with _LOG_BUFFER_LOCK:
        _RECENT_LOGS.clear()


class StructuredJSONFormatter(logging.Formatter):
    """Single-line UTF-8 JSON formatter with automatic trace/user/tenant & PII redaction."""

    def format(self, record: logging.LogRecord) -> str:
        ctx = get_current_context()
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", "log"),
            "message": redact_text(record.getMessage()),
            "trace_id": getattr(record, "trace_id", None) or ctx["trace_id"],
            "request_id": getattr(record, "request_id", None) or ctx["request_id"],
            "tenant_id": getattr(record, "tenant_id", None) or ctx["tenant_id"],
            "user_id": getattr(record, "user_id", None) or ctx["user_id"],
        }
        for field in ("method", "route", "path", "status_code", "latency_ms", "error_type", "error_reason", "slow_request", "category", "severity", "details"):
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = redact_value(val)
        if record.exc_info and record.exc_info[0] is not None:
            exc_cls, exc_val, _ = record.exc_info
            payload["error_type"] = exc_cls.__name__
            payload["error_reason"] = redact_text(str(exc_val))
            payload["stack_trace"] = redact_text(self.formatException(record.exc_info))
        with _LOG_BUFFER_LOCK:
            _RECENT_LOGS.append(payload)
        return json.dumps(payload, ensure_ascii=False, default=str)


def _attach_structured_handler(target_logger: logging.Logger, log_file: str = None):
    formatter = StructuredJSONFormatter()
    redactor = PIIRedactionFilter()
    has_json_stream = any(getattr(h, "_erp_structured", False) for h in target_logger.handlers)
    if not has_json_stream:
        stream_h = logging.StreamHandler(sys.stdout)
        stream_h._erp_structured = True
        stream_h.setFormatter(formatter)
        stream_h.addFilter(redactor)
        target_logger.addHandler(stream_h)
    if log_file and not any(getattr(h, "_erp_log_file", None) == log_file for h in target_logger.handlers):
        os.makedirs(os.path.dirname(os.path.abspath(log_file)), exist_ok=True)
        file_h = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
        file_h._erp_structured = True
        file_h._erp_log_file = log_file
        file_h.setFormatter(formatter)
        file_h.addFilter(redactor)
        target_logger.addHandler(file_h)
    target_logger.setLevel(logging.INFO)
    target_logger.propagate = False


def configure_structured_logging(flask_app=None, log_file: str = None):
    file_path = log_file or os.getenv("ERP_LOG_FILE", "").strip() or None
    logger_names = ("erp.http", "erp.observability", "erp.alerts", "db_client")
    for name in logger_names:
        lg = logging.getLogger(name)
        lg.handlers = [h for h in lg.handlers if getattr(h, "_erp_structured", False)]
        _attach_structured_handler(lg, log_file=file_path)
    if flask_app is not None:
        flask_app.logger.handlers = [h for h in flask_app.logger.handlers if getattr(h, "_erp_structured", False)]
        _attach_structured_handler(flask_app.logger, log_file=file_path)


def _extract_error_reason(response) -> str:
    if response.status_code < 400 or response.direct_passthrough or not response.is_json:
        return ""
    body = response.get_json(silent=True)
    if isinstance(body, dict):
        return redact_text(body.get("error") or body.get("message") or body.get("status") or "")
    return ""


def init_request_observability(flask_app):
    """Registers trace/request-ID propagation and structured HTTP request logging."""
    configure_structured_logging(flask_app)
    http_logger = logging.getLogger("erp.http")

    @flask_app.before_request
    def _obs_begin_request():
        g._req_start_ns = time.perf_counter_ns()
        req_id = (
            (request.headers.get("X-Request-ID") or "").strip()
            or (request.headers.get("X-Correlation-ID") or "").strip()
            or getattr(g, "correlation_id", None)
            or uuid.uuid4().hex
        )
        g.request_id = req_id
        g.correlation_id = req_id

    @flask_app.after_request
    def _obs_log_request(response):
        req_id = getattr(g, "request_id", None) or getattr(g, "correlation_id", None)
        if req_id:
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Correlation-ID"] = req_id
        start_ns = getattr(g, "_req_start_ns", None)
        latency_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000.0, 2) if start_ns else 0.0
        route = request.url_rule.rule if request.url_rule else request.path
        reason = _extract_error_reason(response)
        level = logging.ERROR if response.status_code >= 500 else (logging.WARNING if response.status_code >= 400 else logging.INFO)
        http_logger.log(
            level,
            "%s %s -> %s (%.2fms)",
            request.method,
            route,
            response.status_code,
            latency_ms,
            extra={
                "event": "http_request",
                "method": request.method,
                "route": route,
                "path": request.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
                "slow_request": latency_ms >= _SLOW_REQUEST_MS,
                "error_reason": reason or None,
            },
        )
        return response
