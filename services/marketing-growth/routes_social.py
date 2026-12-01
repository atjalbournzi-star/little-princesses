# services/marketing-growth/routes_social.py
# Flask Blueprint for Social Webhooks (Strict HMAC-SHA256 + Idempotency-Key) & Social Dashboard
# Architectural Standards: Strictly <= 220 lines per file

import json
from flask import Blueprint, request, jsonify
from config import get_webhook_verify_token
from security import (
    verify_webhook_hmac,
    bind_request_context,
    require_marketing_roles,
    MARKETING_READ_ROLES,
)
from repository import record_webhook_event, get_dashboard_stats
from nlp_worker import enqueue_webhook_event

social_bp = Blueprint('social_growth_bp', __name__)


@social_bp.route('/api/v1/social/webhook', methods=['GET'])
@social_bp.route('/api/social/webhook', methods=['GET'])
def verify_social_webhook():
    """Meta/WhatsApp webhook subscription challenge verification."""
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')
    expected = get_webhook_verify_token()
    if mode == 'subscribe' and challenge and expected and token == expected:
        return str(challenge), 200, {'Content-Type': 'text/plain; charset=utf-8'}
    return jsonify({'success': False, 'error': 'Webhook verification failed'}), 403


@social_bp.route('/api/v1/social/webhook', methods=['POST'])
@social_bp.route('/api/social/webhook', methods=['POST'])
def ingest_social_webhook():
    """
    Strictly enforces HMAC-SHA256 signature verification AND mandatory Idempotency-Key
    BEFORE accepting or queuing any external webhook payload.
    """
    bind_request_context()
    raw_body = request.get_data(cache=True) or b''

    signature = (
        request.headers.get('X-Hub-Signature-256')
        or request.headers.get('X-Webhook-Signature')
        or ''
    ).strip()
    if not verify_webhook_hmac(raw_body, signature):
        return jsonify({
            'success': False,
            'error': 'Invalid or missing HMAC-SHA256 webhook signature',
            'message': 'توقيع HMAC الرقمي مفقود أو غير صالح',
        }), 401

    idem_key = (
        request.headers.get('Idempotency-Key')
        or request.headers.get('idempotency-key')
        or request.headers.get('X-Idempotency-Key')
        or ''
    ).strip()
    if not idem_key:
        return jsonify({
            'success': False,
            'error': 'Idempotency-Key header is mandatory for social webhooks',
            'message': 'مفتاح منع التكرار (Idempotency-Key) إلزامي لاستقبال الـ Webhook',
        }), 400

    try:
        payload = json.loads(raw_body.decode('utf-8')) if raw_body else {}
    except Exception:
        return jsonify({'success': False, 'error': 'Invalid JSON payload'}), 400

    platform = str(payload.get('platform') or 'WhatsApp Business').strip()
    event_type = str(payload.get('event_type') or 'incoming_message').strip()

    try:
        rec = record_webhook_event(platform, event_type, payload, idem_key)
        event = rec['event']
        if rec['duplicate']:
            return jsonify({
                'success': True,
                'duplicate': True,
                'event_id': event.get('event_id'),
                'status': event.get('status'),
                'idempotency_key': idem_key,
            }), 200

        queued = enqueue_webhook_event(event['event_id'], platform, payload)
        return jsonify({
            'success': True,
            'duplicate': False,
            'queued': queued,
            'event_id': event['event_id'],
            'status': 'queued',
            'idempotency_key': idem_key,
        }), 202
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@social_bp.route('/api/v1/social/dashboard', methods=['GET'])
@social_bp.route('/api/social/dashboard', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def social_dashboard():
    try:
        return jsonify({'success': True, 'data': get_dashboard_stats()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400
