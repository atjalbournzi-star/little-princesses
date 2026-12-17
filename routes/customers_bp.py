# routes/customers_bp.py
# Customer CRM & Princess Profiles Flask Blueprint
# Architectural Standards: Strictly < 220 lines per file

from flask import Blueprint, request, jsonify
import pg_service
from services.security import (
    idempotent_op, require_roles, ROLE_ADMIN, ROLE_DATA_ENTRY, ROLE_SALES_REP,
    translate_shield_error, ROLE_WORKSHOP_MANAGER, ROLES_STAFF, ROLES_SALES_FIN,
)

customers_bp = Blueprint('customers_bp', __name__)

@customers_bp.route('/api/customers/metadata', methods=['GET'])
@customers_bp.route('/api/crm/customers/metadata', methods=['GET'])
@require_roles(*ROLES_STAFF)
def customer_portal_metadata():
    try:
        meta = pg_service.get_customer_portal_metadata()
        return jsonify({'success': True, 'data': meta}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@customers_bp.route('/api/customers/stats', methods=['GET'])
@customers_bp.route('/api/crm/customers/stats', methods=['GET'])
@require_roles(*ROLES_SALES_FIN)
def customer_kpi_stats():
    try:
        curr = request.args.get('currency') or request.args.get('currency_code')
        stats = pg_service.get_customer_kpi_stats(curr)
        return jsonify({'success': True, 'data': stats}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code

@customers_bp.route('/api/customers', methods=['GET'])
@customers_bp.route('/api/customers/list', methods=['GET'])
@customers_bp.route('/api/crm/customers', methods=['GET'])
@require_roles(*ROLES_STAFF)
def list_customers():
    from services.pg.pg_paginated_queries import try_paginated_response
    pg_resp = try_paginated_response('customers', request.args.to_dict())
    if pg_resp is not None: return jsonify(pg_resp[0]), pg_resp[1]
    try: customers = pg_service.get_customers()
    except Exception: customers = []
    return jsonify({'success': True, 'data': customers, 'customers': customers, 'count': len(customers)}), 200

@customers_bp.route('/api/customers/<customer_id>', methods=['GET'])
@customers_bp.route('/api/crm/customers/<customer_id>', methods=['GET'])
@require_roles(*ROLES_STAFF)
def get_customer_detail(customer_id):
    try:
        cust = pg_service.get_customer_by_id(customer_id)
        if not cust:
            return jsonify({'success': False, 'error': 'العميل غير موجود', 'message': 'العميل غير موجود'}), 404
        return jsonify({'success': True, 'data': cust, 'customer': cust}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code

@customers_bp.route('/api/customers', methods=['POST', 'PUT'])
@customers_bp.route('/api/crm/customers', methods=['POST', 'PUT'])
@customers_bp.route('/api/customers/create', methods=['POST', 'PUT'])
@customers_bp.route('/api/customers/update', methods=['POST', 'PUT'])
@require_roles(ROLE_ADMIN, ROLE_DATA_ENTRY, ROLE_SALES_REP)
@idempotent_op('save_customer')
def save_customer():
    try:
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({'success': False, 'error': 'لم يتم استلام بيانات صالحة ⚠️'}), 400
        name = str(data.get('name') or data.get('customer_name') or '').strip()
        phone = str(data.get('phone') or data.get('phone_number') or '').strip()
        if not name:
            return jsonify({'success': False, 'error': 'اسم العميل / المنشأة مطلوب ⚠️'}), 400
        if not phone:
            return jsonify({'success': False, 'error': 'رقم هاتف العميل مطلوب ⚠️'}), 400
        res = pg_service.add_customer(data)
        return jsonify({
            'success': True,
            'data': res,
            'customer': res,
            'customer_id': res.get('customer_id') or res.get('id'),
            'order_id': res.get('order_id') or res.get('latest_order_no'),
            'order_no': res.get('order_no') or res.get('latest_order_no'),
            'production_order_id': res.get('production_order_id') or res.get('production_order_no'),
            'production_order_no': res.get('production_order_no'),
            'production_orders': res.get('production_orders') or [],
            'voucher_id': res.get('voucher_id'),
            'voucher_no': res.get('voucher_no') or res.get('latest_voucher_no'),
            'receipt_voucher': res.get('receipt_voucher'),
            'message': 'تم حفظ بيانات العميل بنجاح 👑'
        }), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code

@customers_bp.route('/api/crm/customers/<customer_id>', methods=['DELETE'])
@customers_bp.route('/api/customers/<customer_id>', methods=['DELETE'])
@customers_bp.route('/api/crm/customers/delete', methods=['POST'])
@customers_bp.route('/api/customers/delete', methods=['POST'])
@require_roles(ROLE_ADMIN)
def delete_customer(customer_id=None):
    try:
        if not customer_id:
            data = request.get_json(silent=True) or {}
            customer_id = data.get('customer_id') or data.get('id')
        if not customer_id:
            return jsonify({'success': False, 'error': 'معرف العميلة مطلوب'}), 400
        res = pg_service.delete_customer({'customer_id': customer_id})
        return jsonify({'success': True, 'message': 'تم حذف بيانات العميلة بنجاح', 'data': res}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code

@customers_bp.route('/api/crm/customers/<customer_id>/tracking', methods=['GET'])
@customers_bp.route('/api/customers/<customer_id>/tracking', methods=['GET'])
@require_roles(*ROLES_STAFF)
def customer_tracking(customer_id):
    try:
        data = pg_service.get_customer_order_tracking(customer_id)
        if isinstance(data, dict) and 'error' in data:
            return jsonify({'success': False, 'error': data['error'], 'message': data['error'], 'data': None}), 404
        return jsonify({'success': True, 'data': data}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code

@customers_bp.route('/api/crm/customers/confirm-fitting', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_WORKSHOP_MANAGER, ROLE_DATA_ENTRY, ROLE_SALES_REP)
def confirm_fitting():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.confirm_customer_fitting(data)
        return jsonify({'success': True, 'data': res}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
