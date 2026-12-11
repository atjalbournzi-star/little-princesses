# services/marketing-growth/routes_social.py
# Flask Blueprint for Social Webhooks (HMAC-SHA256 + Auto Meta Idempotency) & Social Dashboard
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import json
import os
from route_helpers import safe_error_response
from flask import Blueprint, request, jsonify, g
from config import get_webhook_verify_token, get_webhook_hmac_secret
from db import resolve_webhook_tenant_config
from security import (
    verify_webhook_hmac,
    bind_request_context,
    require_marketing_roles,
    MARKETING_READ_ROLES,
)
from repository import record_webhook_event, get_dashboard_stats
from nlp_worker import enqueue_webhook_event
from route_helpers import json_data_call

social_bp = Blueprint('social_growth_bp', __name__)
_META_OBJECT_PLATFORMS = {
    'whatsapp_business_account': 'WhatsApp Business',
    'instagram': 'Instagram',
    'page': 'Facebook',
}


def derive_webhook_idempotency_key(payload: dict, raw_body: bytes) -> str:
    """Derives a deterministic idempotency key from Meta webhook fields or raw SHA-256."""
    entries = payload.get('entry') if isinstance(payload, dict) else None
    if isinstance(entries, list) and entries and isinstance(entries[0], dict):
        e0 = entries[0]
        changes = e0.get('changes')
        if isinstance(changes, list) and changes and isinstance(changes[0], dict):
            val = changes[0].get('value') or {}
            msgs = val.get('messages')
            if isinstance(msgs, list) and msgs and isinstance(msgs[0], dict) and msgs[0].get('id'):
                return f"meta-msg-{msgs[0]['id']}"
            sts = val.get('statuses')
            if isinstance(sts, list) and sts and isinstance(sts[0], dict) and sts[0].get('id'):
                return f"meta-st-{sts[0]['id']}"
        messaging = e0.get('messaging')
        if isinstance(messaging, list) and messaging and isinstance(messaging[0], dict):
            mid = str((messaging[0].get('message') or {}).get('mid') or '').strip()
            if mid:
                return f"meta-ig-{mid}"
        if e0.get('id'):
            digest = hashlib.sha256(raw_body or b'').hexdigest()[:16]
            return f"meta-entry-{e0['id']}-{digest}"
    return f"sha256-{hashlib.sha256(raw_body or b'').hexdigest()}"


def _resolve_webhook_tenant_secrets(tenant_ref: str = None):
    default_tid = (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
    ref = str(tenant_ref or '').strip() or default_tid
    cfg = resolve_webhook_tenant_config(ref)
    if not cfg or not cfg.get('is_active'):
        return None
    tid = str(cfg['tenant_id']).strip()
    secret = str(cfg.get('webhook_secret') or '').strip()
    vtok = str(cfg.get('verify_token') or '').strip()
    if tid == default_tid:
        secret = secret or get_webhook_hmac_secret()
        vtok = vtok or get_webhook_verify_token()
    return {'tenant_id': tid, 'webhook_secret': secret, 'verify_token': vtok}


@social_bp.route('/api/v1/social/webhook', methods=['GET'])
@social_bp.route('/api/social/webhook', methods=['GET'])
@social_bp.route('/api/v1/social/webhook/<tenant_ref>', methods=['GET'])
@social_bp.route('/api/social/webhook/<tenant_ref>', methods=['GET'])
def verify_social_webhook(tenant_ref=None):
    """Per-tenant Meta/WhatsApp webhook subscription challenge verification."""
    resolved = _resolve_webhook_tenant_secrets(tenant_ref)
    if not resolved:
        return jsonify({'success': False, 'error': 'Unknown or inactive webhook tenant'}), 404
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')
    expected = resolved['verify_token']
    if mode == 'subscribe' and challenge and expected and token == expected:
        return str(challenge), 200, {'Content-Type': 'text/plain; charset=utf-8'}
    return jsonify({'success': False, 'error': 'Webhook verification failed'}), 403


@social_bp.route('/api/v1/social/webhook', methods=['POST'])
@social_bp.route('/api/social/webhook', methods=['POST'])
@social_bp.route('/api/v1/social/webhook/<tenant_ref>', methods=['POST'])
@social_bp.route('/api/social/webhook/<tenant_ref>', methods=['POST'])
def ingest_social_webhook(tenant_ref=None):
    """Resolves per-tenant HMAC secret & verifies signature BEFORE opening write tx."""
    bind_request_context()
    resolved = _resolve_webhook_tenant_secrets(tenant_ref)
    if not resolved:
        return jsonify({'success': False, 'error': 'Unknown or inactive webhook tenant'}), 404
    raw_body = request.get_data(cache=True) or b''
    signature = (
        request.headers.get('X-Hub-Signature-256')
        or request.headers.get('X-Webhook-Signature')
        or ''
    ).strip()
    if not verify_webhook_hmac(raw_body, signature, secret_override=resolved['webhook_secret']):
        return jsonify({
            'success': False,
            'error': 'Invalid or missing HMAC-SHA256 webhook signature',
            'message': 'توقيع HMAC الرقمي مفقود أو غير صالح',
        }), 401
    g.tenant_id = resolved['tenant_id']

    if not raw_body or not raw_body.strip():
        return jsonify({'success': False, 'error': 'Empty webhook payload'}), 400
    try:
        payload = json.loads(raw_body.decode('utf-8'))
    except Exception:
        return jsonify({'success': False, 'error': 'Invalid JSON payload'}), 400
    if not isinstance(payload, dict) or not payload:
        return jsonify({'success': False, 'error': 'Webhook payload must be a non-empty JSON object'}), 400
    if not any(k in payload for k in ('object', 'entry', 'platform', 'event_type', 'text', 'message', 'msg_id')):
        return jsonify({'success': False, 'error': 'Webhook payload missing required event fields'}), 400

    idem_key = (
        request.headers.get('Idempotency-Key')
        or request.headers.get('idempotency-key')
        or request.headers.get('X-Idempotency-Key')
        or ''
    ).strip() or derive_webhook_idempotency_key(payload, raw_body)

    obj_key = str(payload.get('object') or '').strip().lower()
    platform = str(payload.get('platform') or _META_OBJECT_PLATFORMS.get(obj_key) or 'WhatsApp Business').strip()
    event_type = str(payload.get('event_type') or obj_key or 'incoming_message').strip()

    try:
        tid = resolved['tenant_id']
        rec = record_webhook_event(platform, event_type, payload, idem_key, tenant_id=tid)
        event = rec['event']
        if rec['duplicate']:
            return jsonify({
                'success': True,
                'duplicate': True,
                'event_id': event.get('event_id'),
                'status': event.get('status'),
                'idempotency_key': idem_key,
            }), 200

        queued = enqueue_webhook_event(event['event_id'], platform, payload, tenant_id=tid)
        return jsonify({
            'success': True,
            'duplicate': False,
            'queued': queued,
            'event_id': event['event_id'],
            'status': 'queued',
            'idempotency_key': idem_key,
        }), 202
    except Exception as e:
        return safe_error_response(e)


@social_bp.route('/api/v1/social/dashboard', methods=['GET'])
@social_bp.route('/api/social/dashboard', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def social_dashboard():
    return json_data_call(get_dashboard_stats)
