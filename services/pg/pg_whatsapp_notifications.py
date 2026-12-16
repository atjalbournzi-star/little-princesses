# services/pg/pg_whatsapp_notifications.py
# Event-Driven WhatsApp Business Customer Notifications (Idempotent, Quiet-Hours, Opt-Out, Non-Blocking)
# Architectural Standards: Strictly <= 220 lines per file

from datetime import datetime, timezone
import hashlib
import json
import os
import re
import threading
from urllib.parse import quote
import urllib.request
from db_client import get_db_cursor
from services.observability.redaction import redact_text
from services.pg.pg_feature_flags import is_feature_enabled
from services.security.tenant_context import is_valid_tenant_id

_STAGE_RE = re.compile(r'^[a-z0-9][a-z0-9_.-]{1,63}$')
_AR_DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9", "01234567890123456789")

DEFAULT_STAGE_TEMPLATES = {
    'order_confirmed': ('تأكيد الطلب واستلام العربون', 'مرحباً {customer_name}، تم تأكيد طلبك رقم {order_no} واستلام عربون {deposit_amount} {currency}. موعد التسليم المتوقع: {delivery_date}.'),
    'cutting_sewing': ('قيد القص والخياطة في المعمل', 'مرحباً {customer_name}، بدأ فريق المعمل في قص وخياطة طلبك رقم {order_no} ({model_name}) بعناية فائقة.'),
    'ready_for_fitting': ('جاهز للبروفة والقياس', 'مرحباً {customer_name}، طلبك رقم {order_no} جاهز الآن للبروفة في الصالة لتأكيد المقاس قبل التشطيب النهائي.'),
    'ready_for_pickup': ('جاهز للاستلام النهائي', 'مرحباً {customer_name}، طلبك رقم {order_no} جاهز للاستلام! المتبقي: {remaining_amount} {currency}. بانتظارك في الصالة.'),
    'invoice_sent': ('إرسال الفاتورة الإلكترونية', 'مرحباً {customer_name}، تم إصدار الفاتورة الإلكترونية للطلب رقم {order_no} بإجمالي {total_amount} {currency}. شكراً لاختيارك الأميرات الصغيرات.'),
}


def to_western_digits(text: str) -> str:
    return str(text or '').translate(_AR_DIGITS)


def normalize_whatsapp_digits(phone: str) -> str:
    digits = re.sub(r'\D+', '', to_western_digits(phone))
    return digits[2:] if digits.startswith('00') else digits


def mask_phone(phone: str) -> str:
    digits = normalize_whatsapp_digits(phone)
    return '****' if len(digits) <= 4 else f'{digits[:3]}****{digits[-4:]}'


def hash_phone(phone: str) -> str:
    return hashlib.sha256(normalize_whatsapp_digits(phone).encode('utf-8')).hexdigest()


def build_click_to_whatsapp_url(phone: str, message: str) -> str:
    digits = normalize_whatsapp_digits(phone)
    encoded = quote(to_western_digits(message), safe='')
    return f'https://wa.me/{digits}?text={encoded}' if digits else f'https://wa.me/?text={encoded}'


def is_within_quiet_hours(hour: int, start_hour: int = 22, end_hour: int = 8) -> bool:
    h, s, e = int(hour) % 24, int(start_hour) % 24, int(end_hour) % 24
    if s == e:
        return False
    return (h >= s or h < e) if s > e else (s <= h < e)


def render_stage_message(template_body: str, variables: dict | None = None) -> str:
    vals = {str(k): to_western_digits(v) for k, v in (variables or {}).items()}
    return to_western_digits(re.sub(r'\{([a-zA-Z0-9_]+)\}', lambda m: vals.get(m.group(1), ''), str(template_body or ''))).strip()


def _resolve_template(tenant_id: str, stage_key: str, cur) -> dict:
    cur.execute('SELECT stage_key, template_name, body_ar, is_active, quiet_start_hour, quiet_end_hour FROM public.customer_notification_templates WHERE tenant_id = %s AND stage_key = %s;', (tenant_id, stage_key))
    row = cur.fetchone()
    if row:
        return dict(row)
    title, body = DEFAULT_STAGE_TEMPLATES.get(stage_key, (stage_key, 'تحديث لطلبك رقم {order_no}.'))
    return {'stage_key': stage_key, 'template_name': title, 'body_ar': body, 'is_active': True, 'quiet_start_hour': 22, 'quiet_end_hour': 8}


def list_notification_templates(tenant_id: str, cur=None) -> list:
    tid = str(tenant_id or '').strip()
    if not is_valid_tenant_id(tid):
        raise ValueError('Invalid tenant_id')
    def _run(c):
        c.execute('SELECT stage_key, template_name, body_ar, is_active, quiet_start_hour, quiet_end_hour, updated_at FROM public.customer_notification_templates WHERE tenant_id = %s ORDER BY stage_key ASC;', (tid,))
        stored = {r['stage_key']: dict(r) for r in (c.fetchall() or [])}
        for sk, (title, body) in DEFAULT_STAGE_TEMPLATES.items():
            stored.setdefault(sk, {'stage_key': sk, 'template_name': title, 'body_ar': body, 'is_active': True, 'quiet_start_hour': 22, 'quiet_end_hour': 8, 'is_default': True})
        return [stored[k] for k in sorted(stored.keys())]
    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False, tenant_id=tid) as local_cur:
        return _run(local_cur)


def upsert_notification_template(tenant_id: str, stage_key: str, template_name: str, body_ar: str, *, is_active: bool = True, quiet_start_hour: int = 22, quiet_end_hour: int = 8, updated_by: str = None, cur=None) -> dict:
    tid, sk = str(tenant_id or '').strip(), str(stage_key or '').strip().lower()
    if not is_valid_tenant_id(tid) or not _STAGE_RE.match(sk):
        raise ValueError('Invalid tenant_id or stage_key')
    sql_q = ('INSERT INTO public.customer_notification_templates (tenant_id, stage_key, template_name, body_ar, is_active, quiet_start_hour, quiet_end_hour, updated_by) '
             'VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (tenant_id, stage_key) DO UPDATE SET '
             'template_name = EXCLUDED.template_name, body_ar = EXCLUDED.body_ar, is_active = EXCLUDED.is_active, '
             'quiet_start_hour = EXCLUDED.quiet_start_hour, quiet_end_hour = EXCLUDED.quiet_end_hour, updated_by = EXCLUDED.updated_by, updated_at = CURRENT_TIMESTAMP '
             'RETURNING stage_key, template_name, body_ar, is_active, quiet_start_hour, quiet_end_hour;')
    params = (tid, sk, str(template_name)[:120], str(body_ar), bool(is_active), int(quiet_start_hour), int(quiet_end_hour), updated_by)
    if cur is not None:
        cur.execute(sql_q, params); return dict(cur.fetchone())
    with get_db_cursor(commit=True, tenant_id=tid) as local_cur:
        local_cur.execute(sql_q, params); return dict(local_cur.fetchone())


def list_notification_logs(tenant_id: str, *, order_id: str = None, limit: int = 50, cur=None) -> list:
    tid = str(tenant_id or '').strip()
    if not is_valid_tenant_id(tid):
        raise ValueError('Invalid tenant_id')
    lim = max(1, min(100, int(limit or 50)))
    def _run(c):
        if order_id:
            c.execute('SELECT id, order_id, customer_id, stage_key, channel, delivery_mode, phone_masked, idempotency_key, message_preview, status, provider_message_id, error_reason, created_at, sent_at FROM public.customer_notification_logs WHERE tenant_id = %s AND order_id = %s ORDER BY created_at DESC LIMIT %s;', (tid, str(order_id), lim))
        else:
            c.execute('SELECT id, order_id, customer_id, stage_key, channel, delivery_mode, phone_masked, idempotency_key, message_preview, status, provider_message_id, error_reason, created_at, sent_at FROM public.customer_notification_logs WHERE tenant_id = %s ORDER BY created_at DESC LIMIT %s;', (tid, lim))
        return [dict(r) for r in (c.fetchall() or [])]
    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False, tenant_id=tid) as local_cur:
        return _run(local_cur)


def _send_whatsapp_cloud_api(phone_digits: str, message: str) -> dict:
    token = os.getenv('WHATSAPP_CLOUD_API_TOKEN', '').strip()
    phone_id = os.getenv('WHATSAPP_PHONE_NUMBER_ID', '').strip()
    if not (token and phone_id):
        return {'ok': False, 'error': 'WHATSAPP_CLOUD_API_UNCONFIGURED'}
    url = f'https://graph.facebook.com/v20.0/{phone_id}/messages'
    payload = {'messaging_product': 'whatsapp', 'to': phone_digits, 'type': 'text', 'text': {'body': message}}
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'), headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=5) as resp:  # nosec B310
        body = json.loads(resp.read().decode('utf-8', errors='replace') or '{}')
        return {'ok': 200 <= getattr(resp, 'status', 500) < 300, 'provider_message_id': ((body.get('messages') or [{}])[0]).get('id')}


def _dispatch_log_async(tenant_id: str, log_id: int, digits: str, msg: str, fn):
    try:
        out = fn(digits, msg) or {}
        st = 'SENT' if out.get('ok') else 'FAILED'
        err, pid = redact_text(str(out.get('error') or ''))[:200] or None, out.get('provider_message_id')
    except Exception as exc:
        st, err, pid = 'FAILED', redact_text(str(exc))[:200], None
    try:
        with get_db_cursor(commit=True, tenant_id=tenant_id) as c:
            c.execute("UPDATE public.customer_notification_logs SET status = %s, provider_message_id = %s, error_reason = %s, sent_at = CASE WHEN %s = 'SENT' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = %s;", (st, pid, err, st, log_id))
    except Exception:
        pass


def enqueue_stage_notification(
    tenant_id: str, order_id: str, stage_key: str, *, phone: str, customer_id: str = None,
    variables: dict | None = None, opt_out: bool = False, now_hour: int | None = None,
    idempotency_key: str | None = None, sender_fn=None, async_dispatch: bool = False, cur=None,
) -> dict:
    tid, sk = str(tenant_id or '').strip(), str(stage_key or '').strip().lower()
    if not is_valid_tenant_id(tid) or not _STAGE_RE.match(sk):
        raise ValueError('Invalid tenant_id or stage_key')
    idem = str(idempotency_key or hashlib.sha256(f'{tid}:{order_id}:{sk}'.encode('utf-8')).hexdigest()[:48])
    digits = normalize_whatsapp_digits(phone)
    masked, phash = mask_phone(digits), hash_phone(digits)
    def _persist(c):
        tpl = _resolve_template(tid, sk, c)
        msg = render_stage_message(tpl['body_ar'], {'order_no': order_id, **(variables or {})})
        wa_url = build_click_to_whatsapp_url(digits, msg)
        eff_hour = datetime.now(timezone.utc).hour if now_hour is None else int(now_hour)
        flag_on = is_feature_enabled(tid, 'whatsapp.auto_notify', default=False, cur=c)
        if opt_out:
            status = 'SKIPPED_OPT_OUT'
        elif not tpl.get('is_active', True) or (not flag_on and sender_fn is None):
            status = 'SKIPPED_FLAG_OFF'
        elif is_within_quiet_hours(eff_hour, tpl.get('quiet_start_hour', 22), tpl.get('quiet_end_hour', 8)):
            status = 'SKIPPED_QUIET_HOURS'
        else:
            status = 'QUEUED'
        c.execute('INSERT INTO public.customer_notification_logs (tenant_id, order_id, customer_id, stage_key, channel, delivery_mode, phone_masked, phone_hash, idempotency_key, message_preview, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (tenant_id, idempotency_key) DO NOTHING RETURNING id, status;',
                  (tid, str(order_id), customer_id, sk, 'whatsapp', 'cloud_api' if status == 'QUEUED' else 'click_to_wa', masked, phash, idem, redact_text(msg)[:240], status))
        row = c.fetchone()
        if not row:
            return {'queued': False, 'duplicate': True, 'status': 'DUPLICATE', 'phone_masked': masked, 'idempotency_key': idem, 'click_to_whatsapp_url': wa_url}
        log_id, log_status = row['id'], row['status']
        if log_status == 'QUEUED':
            fn = sender_fn or _send_whatsapp_cloud_api
            if async_dispatch:
                threading.Thread(target=_dispatch_log_async, args=(tid, log_id, digits, msg, fn), daemon=True).start()
            else:
                try:
                    out = fn(digits, msg) or {}
                    log_status = 'SENT' if out.get('ok') else 'FAILED'
                    c.execute("UPDATE public.customer_notification_logs SET status = %s, provider_message_id = %s, error_reason = %s, sent_at = CASE WHEN %s = 'SENT' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = %s;", (log_status, out.get('provider_message_id'), redact_text(str(out.get('error') or ''))[:200] or None, log_status, log_id))
                except Exception as exc:
                    c.execute("UPDATE public.customer_notification_logs SET status = 'FAILED', error_reason = %s WHERE id = %s;", (redact_text(str(exc))[:200], log_id))
                    log_status = 'FAILED'
        return {'queued': True, 'duplicate': False, 'log_id': log_id, 'status': log_status, 'phone_masked': masked, 'idempotency_key': idem, 'message': msg, 'click_to_whatsapp_url': wa_url}
    if cur is not None:
        return _persist(cur)
    with get_db_cursor(commit=True, tenant_id=tid) as local_cur:
        return _persist(local_cur)
