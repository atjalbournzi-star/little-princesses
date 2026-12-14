# services/marketing-growth/nlp_worker.py
# Async Background Worker for Social Webhooks Ingestion & Arabic NLP Analysis
# Strictly isolated to marketing.* schema (ZERO joins to public.products/customers)
# Architectural Standards: Strictly <= 220 lines per file

import json
import logging
import queue
import threading
import time
import uuid
from db import get_marketing_cursor

logger = logging.getLogger('marketing_nlp_worker')

_EVENT_QUEUE = queue.Queue(maxsize=1000)
_WORKER_THREAD = None
_WORKER_LOCK = threading.RLock()
MAX_RETRIES = 3


def analyze_arabic_nlp_text(text: str) -> dict:
    t = str(text or '')
    pos_words = ('جميل', 'رائع', 'روعة', 'فخم', 'ممتاز', 'شكرا', 'يسلمو', 'حلو')
    neg_words = ('غالي', 'سيء', 'تاخر', 'تأخر', 'عيب', 'خربان', 'مش حلو', 'رديء')

    if any(w in t for w in pos_words):
        sentiment, cause = 'Positive', 'Design & Quality'
    elif any(w in t for w in neg_words):
        sentiment = 'Negative'
        cause = 'Price Objection' if 'غالي' in t else 'Delivery Delay'
    else:
        sentiment, cause = 'Neutral', 'General'

    intent = 'Order Inquiry' if any(w in t for w in ('بكم', 'سعر', 'طلب', 'شراء', 'توصيل')) else 'General Question'
    return {
        'sentiment': sentiment,
        'sentiment_cause': cause,
        'intent_category': intent,
        'extracted_product': 'فستان سهرة' if 'فستان' in t else '',
        'extracted_color': 'لؤلؤي' if 'لؤلؤي' in t else ('وردي' if 'وردي' in t else ''),
        'dialect': 'Yemeni/Sanaani' if any(w in t for w in ('بكم', 'حالي', 'قوي')) else 'Mixed',
    }


def calculate_content_scores() -> list:
    """Computes AI content scores strictly from marketing.content & marketing.content_metrics."""
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT c.content_id, c.platform, c.content_type, c.caption,
                   COALESCE(c.product_name_snapshot, '') AS product_name,
                   COALESCE(SUM(cm.reach), 0) AS total_reach,
                   COALESCE(SUM(cm.likes), 0) AS total_likes,
                   COALESCE(SUM(cm.comments), 0) AS total_comments,
                   COALESCE(SUM(cm.shares), 0) AS total_shares,
                   COALESCE(SUM(cm.saves), 0) AS total_saves,
                   COALESCE(SUM(cm.orders), 0) AS total_orders
            FROM marketing.content c
            LEFT JOIN marketing.content_metrics cm ON c.content_id = cm.content_id
            GROUP BY c.content_id, c.platform, c.content_type, c.caption, c.product_name_snapshot
            ORDER BY total_reach DESC;
        """)
        rows = cur.fetchall() or []

    results = []
    for r in rows:
        reach = int(r['total_reach'] or 0)
        likes = int(r['total_likes'] or 0)
        comments = int(r['total_comments'] or 0)
        shares = int(r['total_shares'] or 0)
        saves = int(r['total_saves'] or 0)
        orders = int(r['total_orders'] or 0)
        weighted = likes + (comments * 2) + (shares * 3) + (saves * 4)
        eng_rate = round((weighted / max(reach, 100)) * 100, 2)
        virality = min(100.0, round((shares * 8.0) + (comments * 2.0) + (reach / 500.0), 1))
        intent_score = min(100.0, round((saves * 10.0) + (orders * 15.0), 1))
        overall = min(100.0, round((eng_rate * 0.4) + (virality * 0.3) + (intent_score * 0.3), 1))
        results.append({**dict(r), 'engagement_rate': eng_rate, 'virality_score': virality, 'intent_score': intent_score, 'ai_content_score': overall})
    return results


def extract_webhook_message(payload: dict) -> dict:
    """Unpacks Meta entry[0].changes[0].value.messages[0]/contacts[0] with flat fallback."""
    def _d(x): return x if isinstance(x, dict) else {}
    def _f(x): return x[0] if isinstance(x, list) and x and isinstance(x[0], dict) else {}
    p = _d(payload)
    text, phone = str(p.get('text') or p.get('message') or '').strip(), str(p.get('phone') or p.get('customer_phone') or '').strip()
    cust_name, cust_id = str(p.get('customer_name') or '').strip(), str(p.get('customer_id') or '').strip() or None
    plat_msg_id, e0 = str(p.get('id') or '').strip(), _f(p.get('entry'))
    val = _d(_f(e0.get('changes')).get('value'))
    c0, m0, dm = _f(val.get('contacts')), _f(val.get('messages')), _f(e0.get('messaging'))
    if c0:
        phone, cust_name = phone or str(c0.get('wa_id') or '').strip(), cust_name or str(_d(c0.get('profile')).get('name') or '').strip()
    if m0:
        phone, plat_msg_id = phone or str(m0.get('from') or '').strip(), plat_msg_id or str(m0.get('id') or '').strip()
        inter = _d(m0.get('interactive'))
        rep = _d(inter.get('button_reply') or inter.get('list_reply'))
        text = text or str(_d(m0.get('text')).get('body') or _d(m0.get('button')).get('text') or rep.get('title') or _d(m0.get('image')).get('caption') or '').strip()
    elif val.get('text'):
        frm = _d(val.get('from'))
        text, cust_name = text or str(val.get('text') or '').strip(), cust_name or str(frm.get('username') or frm.get('name') or '').strip()
        cust_id = cust_id or (str(frm.get('id') or '').strip() or None)
    if dm:
        msg_obj = _d(dm.get('message'))
        text, plat_msg_id = text or str(msg_obj.get('text') or '').strip(), plat_msg_id or str(msg_obj.get('mid') or '').strip()
        cust_id = cust_id or (str(_d(dm.get('sender')).get('id') or '').strip() or None)
    return {'text': text, 'phone': phone, 'customer_name': cust_name or 'عميل منصة', 'customer_id': cust_id, 'platform_message_id': plat_msg_id}


def process_webhook_event(event_id: str, platform: str, payload: dict, tenant_id: str = None):
    """Ingests a queued webhook into marketing.conversations/messages/ai_comment_nlp."""
    now_ms = int(time.time() * 1000)
    try:
        extracted = extract_webhook_message(payload or {})
        text, phone = extracted['text'], extracted['phone']
        cust_name, cust_id = extracted['customer_name'], extracted['customer_id']
        plat_msg_id = extracted['platform_message_id']
        with get_marketing_cursor(commit=True, tenant_id=tenant_id) as cur:
            cur.execute("SELECT status, COALESCE(retry_count, 0) AS rc FROM marketing.raw_platform_events WHERE event_id = %s FOR UPDATE SKIP LOCKED;", (event_id,))
            ev_st = cur.fetchone()
            if not ev_st or ev_st.get('status') in ('processed', 'dead_letter') or int(ev_st.get('rc') or 0) >= MAX_RETRIES:
                return
            if text:
                conv_id = f"CONV-{phone or now_ms}"
                cur.execute("""
                    INSERT INTO marketing.conversations (
                        conversation_id, platform, customer_id,
                        customer_name_snapshot, customer_phone_snapshot,
                        started_at, last_message_at, status
                    ) VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'open')
                    ON CONFLICT (conversation_id) DO UPDATE SET
                        last_message_at = CURRENT_TIMESTAMP,
                        customer_name_snapshot = COALESCE(EXCLUDED.customer_name_snapshot, marketing.conversations.customer_name_snapshot);
                """, (conv_id, platform, cust_id, cust_name, phone or None))

                msg_id = f"MSG-{now_ms}-{uuid.uuid4().hex[:8]}"
                cur.execute("""
                    INSERT INTO marketing.messages (
                        message_id, conversation_id, platform_message_id, sender_type, text, timestamp, raw_data
                    ) VALUES (%s, %s, %s, 'customer', %s, CURRENT_TIMESTAMP, %s::jsonb)
                    ON CONFLICT (message_id) DO NOTHING;
                """, (msg_id, conv_id, str(plat_msg_id or msg_id), text, json.dumps(payload, ensure_ascii=False)))

                nlp = analyze_arabic_nlp_text(text)
                comment_id = f"CMT-{event_id}"
                cur.execute("""
                    INSERT INTO marketing.comments (
                        comment_id, platform, customer_id, customer_name_snapshot, text, raw_data
                    ) VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (comment_id) DO NOTHING;
                """, (comment_id, platform, cust_id, cust_name, text, json.dumps(payload, ensure_ascii=False)))
                cur.execute("""
                    INSERT INTO marketing.ai_comment_nlp (
                        comment_id, sentiment, sentiment_cause, intent_category,
                        extracted_product, extracted_color, dialect
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id, comment_id) DO NOTHING;
                """, (
                    comment_id, nlp['sentiment'], nlp['sentiment_cause'],
                    nlp['intent_category'], nlp['extracted_product'], nlp['extracted_color'], nlp['dialect'],
                ))

            cur.execute("""
                UPDATE marketing.raw_platform_events
                SET status = 'processed', processed_at = CURRENT_TIMESTAMP
                WHERE event_id = %s;
            """, (event_id,))
    except Exception as exc:
        logger.warning('Async webhook processing error for %s: %s', event_id, exc)
        try:
            with get_marketing_cursor(commit=True, tenant_id=tenant_id) as cur:
                cur.execute(
                    "UPDATE marketing.raw_platform_events SET status = CASE WHEN COALESCE(retry_count, 0) + 1 >= %s THEN 'dead_letter' ELSE 'failed' END, "
                    "error = %s, retry_count = COALESCE(retry_count, 0) + 1 WHERE event_id = %s RETURNING status;",
                    (MAX_RETRIES, str(exc)[:500], event_id),
                )
                row = cur.fetchone()
                if row and row.get('status') == 'dead_letter':
                    from services.observability import emit_critical_alert
                    emit_critical_alert('WEBHOOK_DEAD_LETTER', f'Webhook {event_id} ({platform}) dead-lettered', tenant_id=tenant_id, details={'event_id': event_id, 'platform': platform})
        except Exception:
            pass


def _worker_loop():
    while True:
        item = _EVENT_QUEUE.get()
        try:
            if item is None:
                break
            process_webhook_event(item['event_id'], item['platform'], item['payload'], item.get('tenant_id'))
        finally:
            _EVENT_QUEUE.task_done()


def start_async_worker():
    global _WORKER_THREAD
    with _WORKER_LOCK:
        if _WORKER_THREAD is None or not _WORKER_THREAD.is_alive():
            _WORKER_THREAD = threading.Thread(target=_worker_loop, name='marketing-async-worker', daemon=True)
            _WORKER_THREAD.start()


def enqueue_webhook_event(event_id: str, platform: str, payload: dict, tenant_id: str = None) -> bool:
    try:
        _EVENT_QUEUE.put_nowait({'event_id': event_id, 'platform': platform, 'payload': payload, 'tenant_id': tenant_id})
        return True
    except queue.Full:
        return False


def get_worker_status() -> dict:
    return {
        'alive': bool(_WORKER_THREAD and _WORKER_THREAD.is_alive()),
        'queue_depth': _EVENT_QUEUE.qsize(),
    }
