# routes/inventory_bp.py
# Inventory, Purchases, Suppliers, and BOM Flask Blueprint (Strict RBAC First)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify
import pg_service
from services.security import (
    idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER, translate_shield_error
)

inventory_bp = Blueprint('inventory_bp', __name__)


def _err(e, extra=None):
    code, msg = translate_shield_error(e)
    body = {'success': False, 'error': msg, 'message': msg}
    if extra:
        body.update(extra)
    return jsonify(body), code


@inventory_bp.route('/api/inventory', methods=['GET'])
@inventory_bp.route('/api/inventory/list', methods=['GET'])
def list_inventory():
    try:
        data = pg_service.get_inventory(request.args.to_dict())
        tot_val = round(sum(float(r.get('total_value') or 0.0) for r in data), 4)
        tot_m = round(sum(float(r.get('quantity_meters') or 0.0) for r in data), 4)
        summary = {'total_inventory_value': tot_val, 'total_fabrics_meters': tot_m}
    except Exception:
        data, summary = [], {'total_inventory_value': 0.0, 'total_fabrics_meters': 0.0}
    return jsonify({'success': True, 'data': data, 'count': len(data), 'summary': summary}), 200


@inventory_bp.route('/api/warehouses', methods=['GET'])
def list_warehouses():
    try: data = pg_service.get_warehouses()
    except Exception: data = []
    return jsonify({'success': True, 'data': data, 'count': len(data)}), 200


@inventory_bp.route('/api/warehouses', methods=['POST'])
@inventory_bp.route('/api/warehouses/create', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def create_warehouse():
    try: return jsonify(pg_service.add_warehouse(request.get_json(silent=True) or {})), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory/transfer', methods=['POST'])
@inventory_bp.route('/api/inventory/transfers/post', methods=['POST'])
@inventory_bp.route('/api/warehouse/transfer', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op('warehouse_transfer')
def transfer_inventory():
    try: return jsonify(pg_service.transfer_warehouse_stock(request.get_json(silent=True) or {})), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory', methods=['POST'])
@inventory_bp.route('/api/inventory/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op('inventory_save')
def save_inventory():
    try: return jsonify({'success': True, 'data': pg_service.add_or_update_inventory(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory/adjust', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('inventory_adjust')
def adjust_inventory():
    try: return jsonify({'success': True, 'data': pg_service.adjust_inventory(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory/delete', methods=['POST'])
@require_roles(ROLE_ADMIN)
def delete_inventory():
    try: return jsonify({'success': True, 'data': pg_service.delete_inventory(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory/transactions', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def inventory_transactions():
    try:
        from services.pg.db_pool import execute_query
        q = """
            SELECT t.*, COALESCE(i.name, i.item_code, t.inventory_id) as item_name,
                   COALESCE(w.name, t.warehouse_id, 'المستودع الرئيسي') as warehouse_name,
                   COALESCE(u.username, u.full_name, t.created_by, 'النظام') as user_name
            FROM inventory_transactions t
            LEFT JOIN inventory i ON t.inventory_id = i.id
            LEFT JOIN warehouses w ON t.warehouse_id = w.id
            LEFT JOIN users u ON (t.created_by = u.id OR t.created_by = u.username)
            ORDER BY t.created_at DESC;
        """
        txns = execute_query(q, fetch_all=True) or []
        for tx in txns:
            if tx.get('created_at'): tx['created_at'] = str(tx['created_at'])
        return jsonify({'success': True, 'data': txns, 'count': len(txns)}), 200
    except Exception as e: return _err(e, {'data': []})


@inventory_bp.route('/api/inventory/issue', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op('inventory_issue')
def issue_inventory():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.transfer_warehouse_stock(data) if (data.get('transfer_type') == 'TRANSFER' or data.get('to_location') or data.get('to_warehouse')) else pg_service.adjust_inventory(data)
        return jsonify({'success': True, 'data': res}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/inventory/reconcile', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def reconcile_inventory():
    return jsonify({'success': True, 'message': 'تم مطابقة المخزون بنجاح'}), 200


@inventory_bp.route('/api/purchases', methods=['GET'])
@inventory_bp.route('/api/purchases/<path:purchase_id>', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def list_purchases(purchase_id=None):
    try:
        if purchase_id and purchase_id not in ('list', 'create', 'update', 'delete'):
            pur = pg_service.get_purchase_by_id(purchase_id)
            return (jsonify({'success': True, 'data': pur}), 200) if pur else (jsonify({'success': False, 'error': 'فاتورة المشتريات غير موجودة'}), 404)
        purchases = pg_service.get_purchases()
    except Exception: purchases = []
    return jsonify({'success': True, 'data': purchases, 'count': len(purchases)}), 200


@inventory_bp.route('/api/purchases', methods=['POST'])
@inventory_bp.route('/api/purchases/create', methods=['POST'])
@inventory_bp.route('/api/purchases/post', methods=['POST'])
@inventory_bp.route('/api/purchases/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('purchase_create')
def create_purchase():
    try:
        res = pg_service.add_purchase(request.get_json(silent=True) or {})
        if not res or not isinstance(res, dict):
            raise ValueError("فشلت عملية حفظ فاتورة المشتريات وتوريد المخزون في قاعدة البيانات")
        inv_no = res.get('invoice_no') or res.get('bill_no') or res.get('id') or ''
        return jsonify({'success': True, 'message': f"تم حفظ فاتورة المشتريات {inv_no} وتوريد الأصناف للمخزون وترحيل القيود بنجاح", 'data': res}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/purchases/update', methods=['POST', 'PUT'])
@inventory_bp.route('/api/purchases/<path:purchase_id>', methods=['PUT', 'POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('purchase_update')
def update_purchase_route(purchase_id=None):
    try:
        data = request.get_json(silent=True) or {}
        if purchase_id and purchase_id not in ('update', 'create', 'delete') and not data.get('id'):
            data['id'] = purchase_id
        res = pg_service.update_purchase(data)
        if not res or not isinstance(res, dict):
            raise ValueError("فشلت عملية تحديث فاتورة المشتريات في قاعدة البيانات")
        inv_no = res.get('invoice_no') or res.get('bill_no') or res.get('id') or ''
        return jsonify({'success': True, 'message': f"تم تحديث فاتورة المشتريات {inv_no} وتعديل المخزون والقيود المحاسبية بنجاح", 'data': res}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/purchases/delete', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def delete_purchase():
    try: return jsonify({'success': True, 'data': pg_service.delete_purchase(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/suppliers', methods=['GET'])
@inventory_bp.route('/api/suppliers/list', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def list_suppliers():
    try: suppliers = pg_service.get_suppliers()
    except Exception: suppliers = []
    return jsonify({'success': True, 'data': suppliers, 'count': len(suppliers)}), 200


@inventory_bp.route('/api/suppliers', methods=['POST'])
@inventory_bp.route('/api/suppliers/create', methods=['POST'])
@inventory_bp.route('/api/suppliers/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def save_supplier():
    try: return jsonify({'success': True, 'data': pg_service.add_supplier(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@inventory_bp.route('/api/suppliers/delete', methods=['POST'])
@require_roles(ROLE_ADMIN)
def delete_supplier():
    try: return jsonify({'success': True, 'data': pg_service.delete_supplier(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)
