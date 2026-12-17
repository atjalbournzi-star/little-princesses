# routes/orders_bp.py
# Sales Orders, Deliveries, and Pricing Quotes Flask Blueprint

from flask import Blueprint, request, jsonify
import pg_service
from services.security import (
    idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_DATA_ENTRY,
    translate_shield_error, ROLES_ALL, ROLES_SALES, ROLES_SALES_FIN,
)

orders_bp = Blueprint('orders_bp', __name__)


@orders_bp.route('/api/orders', methods=['GET'])
@orders_bp.route('/api/orders/list', methods=['GET'])
@orders_bp.route('/api/sales/orders', methods=['GET'])
@require_roles(*ROLES_ALL)
def list_orders():
    from services.pg.pg_paginated_queries import try_paginated_response
    pg_resp = try_paginated_response('orders', request.args.to_dict())
    if pg_resp is not None: return jsonify(pg_resp[0]), pg_resp[1]
    try:
        orders = pg_service.get_orders()
    except Exception:
        orders = []
    return jsonify({'success': True, 'data': orders, 'count': len(orders)}), 200


@orders_bp.route('/api/orders', methods=['POST'])
@orders_bp.route('/api/orders/save', methods=['POST'])
@orders_bp.route('/api/sales/orders', methods=['POST'])
@orders_bp.route('/api/pos/orders', methods=['POST'])
@orders_bp.route('/api/orders/create', methods=['POST'])
@orders_bp.route('/api/sales/orders/create', methods=['POST'])
@require_roles(*ROLES_SALES)
@idempotent_op('create_order')
def create_order():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.add_order(data)
        return jsonify({
            'success': True,
            'data': res,
            'order': res,
            'order_id': res.get('order_id') or res.get('id'),
            'order_no': res.get('order_no'),
            'customer_id': res.get('customer_id'),
            'voucher_id': res.get('voucher_id'),
            'voucher_no': res.get('voucher_no'),
            'receipt_voucher': res.get('receipt_voucher'),
        }), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/orders/update', methods=['POST'])
@orders_bp.route('/api/sales/orders/update', methods=['POST'])
@require_roles(*ROLES_SALES_FIN)
@idempotent_op('order_update')
def update_order():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.update_order(data)
        return jsonify({'success': True, 'data': res}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/orders/delete', methods=['POST'])
@orders_bp.route('/api/sales/orders/delete', methods=['POST'])
@orders_bp.route('/api/sales/orders/<order_id>', methods=['DELETE'])
@require_roles(ROLE_ADMIN)
def delete_order(order_id=None):
    try:
        if not order_id:
            data = request.get_json(silent=True) or {}
            order_id = data.get('order_id') or data.get('id') or data.get('order_no')
        if not order_id:
            return jsonify({'success': False, 'error': 'معرف الطلب مطلوب'}), 400
        res = pg_service.delete_order({'order_id': order_id})
        return jsonify({'success': True, 'data': res}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/pricing/quick-quote', methods=['GET'])
@require_roles(*ROLES_SALES)
def quick_quote():
    model_name = request.args.get('model_name', '')
    return jsonify({
        'success': True,
        'model_name': model_name,
        'price': 150.0,
        'quote_text': f'عرض سعر تقريبي: 150 $'
    }), 200


@orders_bp.route('/api/customer/track', methods=['GET'])
@orders_bp.route('/api/track', methods=['GET'])
@require_roles(*ROLES_ALL)
def track_order():
    order_id = request.args.get('order') or request.args.get('order_id') or request.args.get('id')
    if not order_id:
        return jsonify({'success': False, 'error': 'رقم الطلب مطلوب'}), 400
    res = pg_service.get_customer_order_tracking(order_id)
    status_code = 200 if 'error' not in res else 404
    return jsonify({'success': 'error' not in res, 'data': res, 'error': res.get('error')}), status_code


@orders_bp.route('/api/orders/dress-card', methods=['GET'])
@orders_bp.route('/api/tailoring/dress-card', methods=['GET'])
@require_roles(*ROLES_ALL)
def dress_card():
    order_id = request.args.get('order') or request.args.get('order_id') or request.args.get('id')
    if not order_id:
        return jsonify({'success': False, 'error': 'رقم الطلب مطلوب'}), 400
    try:
        from domains.tailoring.dress_card_service import get_dress_card_payload
        res = get_dress_card_payload(order_id)
        return jsonify(res), (200 if res.get('success') else 404)
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/sales/orders/deliver-and-settle', methods=['POST'])
@orders_bp.route('/api/orders/deliver', methods=['POST'])
@orders_bp.route('/api/orders/<order_id>/deliver', methods=['POST'])
@require_roles(*ROLES_SALES_FIN)
@idempotent_op('order_deliver')
def deliver_and_settle(order_id=None):
    try:
        data = request.get_json(silent=True) or {}
        if order_id and not data.get('order_id'):
            data['order_id'] = order_id
        res = pg_service.deliver_and_settle_order(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/sales/orders/reverse-delivery', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('order_reverse_delivery')
def reverse_delivery():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.reverse_order_delivery(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@orders_bp.route('/api/sales/scan-to-deliver', methods=['POST'])
@require_roles(*ROLES_SALES_FIN)
@idempotent_op('order_scan_deliver')
def scan_to_deliver():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.scan_to_deliver_order(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
