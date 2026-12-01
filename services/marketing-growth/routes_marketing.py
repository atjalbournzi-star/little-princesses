# services/marketing-growth/routes_marketing.py
# Flask Blueprint for Marketing Campaigns, Content & AI Endpoints
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify
from security import require_marketing_roles, MARKETING_READ_ROLES, MARKETING_WRITE_ROLES
from repository import (
    list_platforms, list_capability_matrix, list_campaigns,
    upsert_campaign, list_content, list_comments, list_conversations, get_dashboard_stats,
)
from nlp_worker import calculate_content_scores, analyze_arabic_nlp_text, get_worker_status

marketing_bp = Blueprint('marketing_growth_bp', __name__)


@marketing_bp.route('/api/v1/marketing/health', methods=['GET'])
@marketing_bp.route('/health', methods=['GET'])
def marketing_health():
    return jsonify({
        'status': 'ok',
        'service': 'marketing-growth',
        'version': '2.0.0',
        'schema': 'marketing',
        'auth': 'RS256-JWKS',
        'worker': get_worker_status(),
    }), 200


@marketing_bp.route('/api/v1/marketing/platforms', methods=['GET'])
@marketing_bp.route('/api/marketing/platforms', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_platforms():
    try:
        return jsonify({'success': True, 'data': list_platforms()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/capability-matrix', methods=['GET'])
@marketing_bp.route('/api/marketing/capability-matrix', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_capability_matrix():
    try:
        return jsonify({'success': True, 'data': list_capability_matrix()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/campaigns', methods=['GET'])
@marketing_bp.route('/api/marketing/campaigns', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_campaigns():
    try:
        return jsonify({'success': True, 'data': list_campaigns()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/campaigns', methods=['POST'])
@marketing_bp.route('/api/marketing/campaigns', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def save_campaign():
    try:
        data = request.get_json(silent=True) or {}
        row = upsert_campaign(data)
        return jsonify({'success': True, 'data': row}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_bp.route('/api/v1/marketing/content', methods=['GET'])
@marketing_bp.route('/api/marketing/content', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_content():
    try:
        return jsonify({'success': True, 'data': list_content()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/comments', methods=['GET'])
@marketing_bp.route('/api/marketing/comments', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_comments():
    try:
        return jsonify({'success': True, 'data': list_comments()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/conversations', methods=['GET'])
@marketing_bp.route('/api/marketing/conversations', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_conversations():
    try:
        return jsonify({'success': True, 'data': list_conversations()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/dashboard', methods=['GET'])
@marketing_bp.route('/api/marketing/dashboard', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def marketing_dashboard():
    try:
        return jsonify({'success': True, 'data': get_dashboard_stats()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_bp.route('/api/v1/marketing/ai/analysis', methods=['GET'])
@marketing_bp.route('/api/marketing/ai/analysis', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def ai_analysis():
    try:
        scores = calculate_content_scores()
        return jsonify({'success': True, 'data': scores, 'count': len(scores)}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_bp.route('/api/v1/marketing/ai/insights', methods=['GET'])
@marketing_bp.route('/api/marketing/ai/insights', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def ai_insights():
    text = request.args.get('text', '')
    sample = analyze_arabic_nlp_text(text) if text else None
    return jsonify({'success': True, 'insights': [sample] if sample else []}), 200


@marketing_bp.route('/api/v1/marketing/ai/action', methods=['POST'])
@marketing_bp.route('/api/marketing/ai/action', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def ai_action():
    data = request.get_json(silent=True) or {}
    return jsonify({'success': True, 'action': data.get('action'), 'status': 'completed'}), 200
