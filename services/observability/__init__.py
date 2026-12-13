# services/observability/__init__.py
# Unified Production Observability, PII Redaction, Readiness & Alerting Package

from .redaction import PIIRedactionFilter, redact_text, redact_value, is_sensitive_key
from .structured_logging import (
    StructuredJSONFormatter,
    configure_structured_logging,
    init_request_observability,
    set_log_context,
    clear_log_context,
    get_current_context,
    get_recent_logs,
    clear_recent_logs,
)
from .alerts import (
    emit_critical_alert,
    register_alert_sink,
    unregister_alert_sink,
    get_alert_history,
    reset_alert_state,
)
from .health import (
    evaluate_readiness,
    register_readiness_probe,
    unregister_readiness_probe,
)

__all__ = [
    "PIIRedactionFilter", "redact_text", "redact_value", "is_sensitive_key",
    "StructuredJSONFormatter", "configure_structured_logging", "init_request_observability",
    "set_log_context", "clear_log_context", "get_current_context", "get_recent_logs", "clear_recent_logs",
    "emit_critical_alert", "register_alert_sink", "unregister_alert_sink", "get_alert_history", "reset_alert_state",
    "evaluate_readiness", "register_readiness_probe", "unregister_readiness_probe",
]
