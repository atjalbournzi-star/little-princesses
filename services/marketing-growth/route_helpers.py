# services/marketing-growth/route_helpers.py
# Shared Flask JSON Route Helpers for marketing-growth Microservice

from flask import jsonify, request


def json_list_call(fetcher, key='data'):
    try:
        return jsonify({'success': True, key: fetcher()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), key: []}), 400


def json_write_call(handler, message):
    try:
        data = request.get_json(silent=True) or {}
        row = handler(data)
        return jsonify({'success': True, 'data': row, 'message': message}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

def json_data_call(fetcher):
    try:
        return jsonify({'success': True, 'data': fetcher()}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


def json_update_call(handler, item_id, message):
    try:
        data = request.get_json(silent=True) or {}
        row = handler(item_id, data)
        return jsonify({'success': True, 'data': row, 'message': message}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400
