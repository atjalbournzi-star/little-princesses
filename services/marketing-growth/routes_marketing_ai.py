# services/marketing-growth/routes_marketing_ai.py
# Flask Blueprint for Marketing AI, Weights, Executive KPIs, Attribution & Intelligence
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify, g
from security import require_marketing_roles, MARKETING_READ_ROLES, MARKETING_WRITE_ROLES
from nlp_worker import calculate_content_scores, analyze_arabic_nlp_text
from repository_analytics import (
    list_weights, update_weights, get_nlp_comments,
    get_intent_conversations, get_products_intelligence, get_campaign_attribution,
)
from repository_ai import (
    get_executive_kpis, get_funnel, get_daily_brief, list_recommendations,
    approve_recommendation, get_smart_alerts, get_customer_intelligence, answer_ai_chat,
)

marketing_ai_bp = Blueprint('marketing_ai_bp', __name__)


@marketing_ai_bp.route('/api/v1/marketing/ai/analysis', methods=['GET'])
@marketing_ai_bp.route('/api/marketing/ai/analysis', methods=['GET'])
@marketing_ai_bp.route('/api/v1/marketing/ai/scores', methods=['GET'])
@marketing_ai_bp.route('/api/marketing/ai/scores', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def ai_analysis():
    try:
        scores = calculate_content_scores()
        return jsonify({'success': True, 'data': scores, 'count': len(scores)}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/insights', methods=['GET'])
@marketing_ai_bp.route('/api/marketing/ai/insights', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def ai_insights():
    text = request.args.get('text', '')
    sample = analyze_arabic_nlp_text(text) if text else None
    return jsonify({'success': True, 'insights': [sample] if sample else []}), 200


@marketing_ai_bp.route('/api/v1/marketing/ai/action', methods=['POST'])
@marketing_ai_bp.route('/api/marketing/ai/action', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def ai_action():
    data = request.get_json(silent=True) or {}
    return jsonify({'success': True, 'action': data.get('action'), 'status': 'completed'}), 200


@marketing_ai_bp.route('/api/v1/marketing/ai/weights', methods=['GET'])
@marketing_ai_bp.route('/api/marketing/ai/weights', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_weights():
    try:
        res = list_weights()
        return jsonify({'success': True, 'data': res['items'], 'weights': res['map']}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'weights': {}}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/weights', methods=['PUT'])
@marketing_ai_bp.route('/api/marketing/ai/weights', methods=['PUT'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def put_weights():
    try:
        data = request.get_json(silent=True) or {}
        res = update_weights(data)
        return jsonify({'success': True, 'data': res, 'message': 'تم حفظ وتحديث أوزان التقييم بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/nlp-comments', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def nlp_comments():
    try:
        res = get_nlp_comments()
        return jsonify({'success': True, **res}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': [], 'summary': {}}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/intent-conversations', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def intent_conversations():
    try:
        return jsonify({'success': True, 'data': get_intent_conversations()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/products', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def products_ai():
    try:
        return jsonify({'success': True, 'data': get_products_intelligence()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/attribution', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def campaign_attribution():
    try:
        return jsonify({'success': True, 'data': get_campaign_attribution()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/daily-brief', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def daily_brief():
    try:
        return jsonify({'success': True, **get_daily_brief()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'brief': {}, 'trends': {}}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/recommendations', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def get_recs():
    try:
        return jsonify({'success': True, 'data': list_recommendations()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'data': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/recommendations/<rec_id>/approve', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def post_approve_rec(rec_id):
    try:
        row = approve_recommendation(rec_id)
        return jsonify({'success': True, 'data': row, 'message': 'تم اعتماد التوصية بنجاح'}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@marketing_ai_bp.route('/api/v1/marketing/ai/chat', methods=['POST'])
@require_marketing_roles(*MARKETING_WRITE_ROLES)
def post_ai_chat():
    data = request.get_json(silent=True) or {}
    return jsonify(answer_ai_chat(data.get('question') or data.get('message') or '')), 200


@marketing_ai_bp.route('/api/v1/marketing/executive-kpis', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def executive_kpis():
    try:
        tf = request.args.get('timeframe', '30d')
        return jsonify({'success': True, 'kpis': get_executive_kpis(tf)}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'kpis': {}}), 400


@marketing_ai_bp.route('/api/v1/marketing/funnel', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def funnel():
    try:
        return jsonify({'success': True, 'funnel': get_funnel()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'funnel': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/smart-alerts', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def smart_alerts():
    try:
        return jsonify({'success': True, 'alerts': get_smart_alerts()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'alerts': []}), 400


@marketing_ai_bp.route('/api/v1/marketing/customer-intelligence', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def customer_intelligence():
    try:
        return jsonify({'success': True, 'segments': get_customer_intelligence()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'segments': {}}), 400


@marketing_ai_bp.route('/api/v1/marketing/permissions', methods=['GET'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def marketing_permissions():
    role = (getattr(g, 'user', None) or {}).get('role', 'data_entry')
    can_write = role in MARKETING_WRITE_ROLES or role == 'admin'
    return jsonify({
        'success': True,
        'permissions': {'role': role, 'can_change_budget': can_write, 'can_edit_weights': role in ('admin', 'accountant', 'workshop_manager')},
    }), 200


@marketing_ai_bp.route('/api/v1/marketing/export', methods=['POST'])
@require_marketing_roles(*MARKETING_READ_ROLES)
def export_report():
    data = request.get_json(silent=True) or {}
    fmt = str(data.get('format') or 'excel').strip()
    return jsonify({
        'success': True,
        'format': fmt,
        'kpis': get_executive_kpis('30d'),
        'message': f'تم تجهيز التقرير التسويقي بصيغة {fmt} بنجاح',
    }), 200
