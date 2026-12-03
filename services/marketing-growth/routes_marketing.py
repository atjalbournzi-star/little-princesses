# services/marketing-growth/routes_marketing.py
# Flask Blueprint for Marketing Platforms, Campaigns, Content, Comments & Conversations
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify
from security import require_marketing_roles, MARKETING_READ_ROLES, MARKETING_WRITE_ROLES
from repository import (
    list_platforms, create_platform, update_platform, list_capability_matrix,
    list_campaigns, upsert_campaign, update_campaign, list_content, create_content,
)
from repository_social import list_comments, list_conversations, list_webhooks
from repository_analytics import get_dashboard_stats
from repository_ai import trigger_manual_sync
from nlp_worker import get_worker_status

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


@marketing_bp.route('/api/v1/marketing/platforms', methods=['POST'])
@marketing_bp.route('/api/marketing/platforms', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def post_platform():
    try:
        data = request.get_json(silent=True) or {}
        row = create_platform(data)
        return jsonify({'success': True, 'data': row, 'message': 'تم حفظ بيانات المنصة بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_bp.route('/api/v1/marketing/platforms/<platform_id>', methods=['PUT'])
@marketing_bp.route('/api/marketing/platforms/<platform_id>', methods=['PUT'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def put_platform(platform_id):
    try:
        data = request.get_json(silent=True) or {}
        row = update_platform(platform_id, data)
        return jsonify({'success': True, 'data': row, 'message': 'تم تحديث حالة المنصة وحسابها بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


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
        return jsonify({'success': True, 'data': row, 'message': 'تم حفظ الحملة الإعلانية بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_bp.route('/api/v1/marketing/campaigns/<campaign_id>', methods=['PUT'])
@marketing_bp.route('/api/marketing/campaigns/<campaign_id>', methods=['PUT'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def edit_campaign(campaign_id):
    try:
        data = request.get_json(silent=True) or {}
        row = update_campaign(campaign_id, data)
        return jsonify({'success': True, 'data': row, 'message': 'تم تحديث بيانات الحملة بنجاح'}), 200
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


@marketing_bp.route('/api/v1/marketing/content', methods=['POST'])
@marketing_bp.route('/api/marketing/content', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def post_content():
    try:
        data = request.get_json(silent=True) or {}
        row = create_content(data)
        return jsonify({'success': True, 'data': row, 'message': 'تم تسجيل المحتوى ومؤشرات التفاعل بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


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


@marketing_bp.route('/api/v1/marketing/webhooks', methods=['GET'])
@marketing_bp.route('/api/marketing/webhooks', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_webhooks():
    try:
        return jsonify({'success': True, 'data': list_webhooks()}), 200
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


@marketing_bp.route('/api/v1/marketing/sync', methods=['POST'])
@marketing_bp.route('/api/marketing/sync', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def post_sync():
    try:
        return jsonify(trigger_manual_sync()), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_bp.route('/api/v1/marketing/oauth/<platform>/authorize', methods=['GET'])
@marketing_bp.route('/api/oauth/<platform>/authorize', methods=['GET'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def oauth_authorize_status(platform):
    return jsonify({
        'success': True,
        'configured': False,
        'platform': platform,
        'oauth_url': None,
        'message': f'ربط OAuth الخارجي لمنصة {platform} قيد التهيئة؛ يمكنك تفعيل المنصة وإدخال اسم الحساب يدوياً حالياً',
    }), 200
