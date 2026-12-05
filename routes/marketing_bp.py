# routes/marketing_bp.py
# Marketing Campaigns, Content, Social Webhooks & AI Flask Blueprint (Zero Direct SQL)

from flask import Blueprint, request, jsonify
from services.security import translate_shield_error, require_roles, ROLES_SALES
from services.pg.pg_marketing_queries import (
    get_marketing_platforms_pg,
    get_capability_matrix_pg,
    list_campaigns_pg,
    save_campaign_pg,
    list_content_pg,
    get_marketing_dashboard_pg,
    get_marketing_ai_analysis_pg,
    record_social_webhook_pg,
    get_marketing_ai_insights_pg,
    execute_marketing_ai_action_pg,
)

marketing_bp = Blueprint('marketing_bp', __name__)


def _query_json(fetcher, *, soft_empty=False, error_extra=None):
    try:
        return jsonify({'success': True, 'data': fetcher()}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        if soft_empty:
            return jsonify({'success': True, 'data': [], 'error': msg}), 200
        body = {'success': False, 'error': msg}
        if error_extra:
            body.update(error_extra)
        return jsonify(body), code


@marketing_bp.route('/api/marketing/platforms', methods=['GET'])
@require_roles(*ROLES_SALES)
def marketing_platforms():
    return _query_json(get_marketing_platforms_pg, error_extra={'data': []})


@marketing_bp.route('/api/marketing/capability-matrix', methods=['GET'])
@require_roles(*ROLES_SALES)
def capability_matrix():
    return _query_json(get_capability_matrix_pg, error_extra={'data': []})


@marketing_bp.route('/api/marketing/campaigns', methods=['GET'])
@marketing_bp.route('/api/campaigns', methods=['GET'])
@require_roles(*ROLES_SALES)
def list_campaigns():
    return _query_json(list_campaigns_pg, soft_empty=True)


@marketing_bp.route('/api/marketing/campaigns', methods=['POST'])
@marketing_bp.route('/api/campaigns', methods=['POST'])
@require_roles(*ROLES_SALES)
def save_campaign():
    data = request.get_json(silent=True) or {}
    return _query_json(lambda: save_campaign_pg(data))


@marketing_bp.route('/api/marketing/content', methods=['GET'])
@require_roles(*ROLES_SALES)
def list_content():
    return _query_json(list_content_pg, soft_empty=True)


@marketing_bp.route('/api/marketing/dashboard', methods=['GET'])
@marketing_bp.route('/api/social/dashboard', methods=['GET'])
@require_roles(*ROLES_SALES)
def marketing_dashboard():
    return _query_json(get_marketing_dashboard_pg)


def _mkt_call(fn, err_extra=None):
    try:
        payload, code = fn()
        return jsonify(payload), code
    except Exception as e:
        code, msg = translate_shield_error(e)
        body = {'success': False, 'error': msg}
        if err_extra:
            body.update(err_extra)
        return jsonify(body), code


@marketing_bp.route('/api/social/webhook', methods=['POST'])
@require_roles(*ROLES_SALES)
def social_webhook():
    def _do():
        data = request.get_json(silent=True) or {}
        idem = (request.headers.get('Idempotency-Key') or request.headers.get('X-Idempotency-Key') or '').strip()
        res = record_social_webhook_pg(data, idem_key=idem)
        return {'success': True, 'received': True, **res}, (200 if res.get('duplicate') else 202)
    return _mkt_call(_do)


@marketing_bp.route('/api/marketing/ai/analysis', methods=['GET'])
@require_roles(*ROLES_SALES)
def ai_analysis():
    return _mkt_call(lambda: (get_marketing_ai_analysis_pg(), 200), {'recommendations': []})


@marketing_bp.route('/api/marketing/ai/insights', methods=['GET'])
@require_roles(*ROLES_SALES)
def ai_insights():
    def _do():
        items = get_marketing_ai_insights_pg()
        return {'success': True, 'insights': items, 'count': len(items)}, 200
    return _mkt_call(_do, {'insights': []})


@marketing_bp.route('/api/marketing/ai/action', methods=['POST'])
@require_roles(*ROLES_SALES)
def ai_action():
    def _do():
        res = execute_marketing_ai_action_pg(request.get_json(silent=True) or {})
        return {'success': True, **res}, 200
    return _mkt_call(_do)
