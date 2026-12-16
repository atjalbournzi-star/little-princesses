# services/observability/live_alerter.py
# Live Operational Alerting (Slack/SMTP + Threshold Monitors) & Automated EOD Financial Digest
# Architectural Standards: Strictly <= 220 lines per file | Decimal-Only Financial Sums

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
import json
import os
import smtplib
import urllib.request
from .alerts import emit_critical_alert
from .redaction import redact_text, redact_value

DEC_ZERO = Decimal('0.0000')
DEC_TOL = Decimal('0.01')


def _to_dec(val) -> Decimal:
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val if val is not None else '0'))
    except (InvalidOperation, ValueError, TypeError):
        return DEC_ZERO


def _send_slack(payload: dict) -> bool:
    url = os.getenv('ALERT_SLACK_WEBHOOK_URL', '').strip()
    if not url:
        return False
    if not url.lower().startswith(('http://', 'https://')):
        raise ValueError('Invalid ALERT_SLACK_WEBHOOK_URL scheme')
    text = f"*[{payload.get('severity', 'CRITICAL')}] {payload.get('category', 'OPS')}* | Tenant: `{payload.get('tenant_id', 'SYSTEM')}`\n{payload.get('message', '')}"
    body = json.dumps({'text': text}, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=3) as resp:  # nosec B310
        return 200 <= getattr(resp, 'status', 500) < 300


def _send_smtp(payload: dict) -> bool:
    host = os.getenv('ALERT_SMTP_HOST', '').strip()
    to_addr = os.getenv('ALERT_SMTP_TO', '').strip()
    if not (host and to_addr):
        return False
    port = int(os.getenv('ALERT_SMTP_PORT', '587'))
    user = os.getenv('ALERT_SMTP_USER', '').strip()
    pwd = os.getenv('ALERT_SMTP_PASSWORD', '').strip()
    from_addr = os.getenv('ALERT_SMTP_FROM', user or 'alerts@littleprincesses.erp').strip()
    msg = EmailMessage()
    msg['Subject'] = f"[LP-ERP {payload.get('severity', 'CRITICAL')}] {payload.get('category', 'OPS')}"
    msg['From'] = from_addr
    msg['To'] = to_addr
    msg.set_content(json.dumps(redact_value(payload), indent=2, ensure_ascii=False, default=str))
    with smtplib.SMTP(host, port, timeout=5) as smtp:
        smtp.ehlo()
        if port == 587:
            smtp.starttls()
        if user and pwd:
            smtp.login(user, pwd)
        smtp.send_message(msg)
    return True


def dispatch_live_alert(
    category: str,
    message: str,
    *,
    severity: str = 'CRITICAL',
    tenant_id: str = None,
    details: dict = None,
    fingerprint: str = None,
    throttle_seconds: int = None,
) -> dict:
    """Dispatches deduplicated, PII-masked alerts through core alerts.py + Slack/SMTP channels."""
    res = emit_critical_alert(
        category,
        redact_text(message),
        severity=severity,
        tenant_id=tenant_id,
        details=redact_value(details or {}),
        fingerprint=fingerprint,
        throttle_seconds=throttle_seconds,
    )
    if not res.get('dispatched'):
        return res
    alert = res['alert']
    channels = list(res.get('channels') or [])
    for name, sender in (('slack', _send_slack), ('smtp', _send_smtp)):
        try:
            if sender(alert):
                channels.append(name)
        except Exception:
            pass
    res['channels'] = channels
    return res


def evaluate_operational_alerts(
    *,
    tenant_id: str = 'SYSTEM',
    radar: dict = None,
    recon: dict = None,
    metrics: dict = None,
    throttle_seconds: int = None,
) -> list:
    """Evaluates financial integrity, pool saturation, 5xx spikes, outbox backlog & security anomalies."""
    emitted = []
    pool_pct_limit = _to_dec(os.getenv('ALERT_POOL_USAGE_PCT', '80'))
    outbox_limit = int(os.getenv('ALERT_OUTBOX_BACKLOG_THRESHOLD', '50'))
    m = metrics or {}

    if radar:
        bad_checks = [
            {'id': c.get('id'), 'diff': str(_to_dec(c.get('diff')))}
            for c in (radar.get('checks') or [])
            if abs(_to_dec(c.get('diff'))) > DEC_TOL or str(c.get('status', '')).upper() not in ('OK', 'HEALTHY', 'MATCHED', '')
        ]
        if bad_checks or str(radar.get('overall_status', 'HEALTHY')).upper() not in ('HEALTHY', 'OK'):
            emitted.append(dispatch_live_alert('INTEGRITY_RADAR_DRIFT', f'Accounting integrity drift detected ({len(bad_checks)} checks)', tenant_id=tenant_id, details={'checks': bad_checks}, fingerprint='radar:drift', throttle_seconds=throttle_seconds))

    if recon:
        tdiff = abs(_to_dec(recon.get('total_diff')))
        if tdiff > DEC_TOL or recon.get('is_balanced') is False:
            emitted.append(dispatch_live_alert('CASH_BANK_RECON_DRIFT', f'Cash/Bank reconciliation mismatch diff={tdiff}', tenant_id=tenant_id, details={'total_diff': str(tdiff)}, fingerprint='recon:drift', throttle_seconds=throttle_seconds))

    pool_pct = _to_dec(m.get('pool_usage_pct', 0))
    if pool_pct > pool_pct_limit:
        emitted.append(dispatch_live_alert('DB_POOL_SATURATION', f'Connection pool usage {pool_pct}% exceeded {pool_pct_limit}%', severity='HIGH', tenant_id=tenant_id, details={'pool_usage_pct': str(pool_pct)}, fingerprint='pool:sat', throttle_seconds=throttle_seconds))

    if int(m.get('http_5xx_count', 0)) >= int(m.get('http_5xx_threshold', 5)):
        emitted.append(dispatch_live_alert('HTTP_5XX_SPIKE', f"Elevated 5xx error count: {m.get('http_5xx_count')}", severity='HIGH', tenant_id=tenant_id, details={'http_5xx_count': int(m.get('http_5xx_count', 0))}, fingerprint='http:5xx', throttle_seconds=throttle_seconds))

    backlog = int(m.get('outbox_pending', 0)) + int(m.get('dead_letter_count', 0))
    if backlog > outbox_limit:
        emitted.append(dispatch_live_alert('SYNC_OUTBOX_BACKLOG', f'Sync outbox/DLQ backlog reached {backlog} (limit={outbox_limit})', severity='HIGH', tenant_id=tenant_id, details={'backlog': backlog}, fingerprint='sync:backlog', throttle_seconds=throttle_seconds))

    if m.get('backup_failed'):
        emitted.append(dispatch_live_alert('BACKUP_FAILURE', f"Scheduled backup failed: {m.get('backup_error') or 'unknown'}", tenant_id=tenant_id, fingerprint='backup:fail', throttle_seconds=throttle_seconds))
    if m.get('audit_chain_broken'):
        emitted.append(dispatch_live_alert('AUDIT_CHAIN_TAMPER', 'Hash-chained audit_logs integrity break detected', tenant_id=tenant_id, fingerprint='audit:tamper', throttle_seconds=throttle_seconds))
    if int(m.get('bruteforce_lockouts', 0)) >= int(m.get('bruteforce_threshold', 5)):
        emitted.append(dispatch_live_alert('SECURITY_BRUTEFORCE_BURST', f"Repeated brute-force lockouts: {m.get('bruteforce_lockouts')}", severity='HIGH', tenant_id=tenant_id, fingerprint='sec:bruteforce', throttle_seconds=throttle_seconds))

    return emitted


def run_eod_health_and_financial_digest(tenant_id: str, *, run_scale1_maintenance: bool = False, emit_on_issue: bool = True) -> dict:
    """Generates Decimal-exact EOD digest (GL balance, cash/bank recon, ZATCA pending) + optional SCALE1 maintenance."""
    from db_client import get_db_cursor
    tid = str(tenant_id or '').strip()
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute("SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0) AS gl_diff, COUNT(*) AS line_cnt FROM public.journal_entry_lines l JOIN public.journal_entries j ON j.id = l.entry_id WHERE j.status IN ('Posted', 'Reversed');")
        gl_row = cur.fetchone() or {}
        gl_diff = _to_dec(gl_row.get('gl_diff'))

        cur.execute("SELECT COUNT(*) AS c, COALESCE(SUM(current_balance), 0) AS bal FROM public.chart_of_accounts WHERE is_active = TRUE AND COALESCE(is_group, FALSE) = FALSE AND (account_category ILIKE '%%Cash%%' OR account_category ILIKE '%%Bank%%' OR account_code LIKE '101%%' OR account_code LIKE '102%%');")
        cb_row = cur.fetchone() or {}

        zatca_pending = 0
        cur.execute("SELECT to_regclass('public.zatca_invoice_chain') AS tbl;")
        if (cur.fetchone() or {}).get('tbl'):
            cur.execute("SELECT COUNT(*) AS c FROM public.zatca_invoice_chain WHERE LOWER(COALESCE(status, '')) NOT IN ('cleared', 'reported', 'accepted');")
            zatca_pending = int((cur.fetchone() or {}).get('c') or 0)

        outbox_pending = 0
        cur.execute("SELECT to_regclass('public.sync_outbox') AS tbl;")
        if (cur.fetchone() or {}).get('tbl'):
            cur.execute("SELECT COUNT(*) AS c FROM public.sync_outbox WHERE status IN ('PENDING', 'FAILED', 'DEAD_LETTER');")
            outbox_pending = int((cur.fetchone() or {}).get('c') or 0)

    scale1_info = None
    if run_scale1_maintenance:
        from services.pg.pg_reporting_views import ensure_future_partitions, refresh_reporting_views
        scale1_info = {'partitions_created': ensure_future_partitions(3), 'mvs_refreshed': refresh_reporting_views()}

    healthy = gl_diff == DEC_ZERO
    digest = {
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'tenant_id': tid,
        'healthy': healthy,
        'gl_diff': str(gl_diff),
        'gl_lines_checked': int(gl_row.get('line_cnt') or 0),
        'cash_bank_accounts': int(cb_row.get('c') or 0),
        'cash_bank_total': str(_to_dec(cb_row.get('bal'))),
        'zatca_unsubmitted_count': zatca_pending,
        'sync_outbox_pending': outbox_pending,
        'scale1_maintenance': scale1_info,
    }
    if emit_on_issue and not healthy:
        dispatch_live_alert('EOD_GL_IMBALANCE', f'EOD Digest detected non-zero GL diff={gl_diff}', tenant_id=tid, details=digest, fingerprint=f'eod:gl:{tid}')
    return digest
