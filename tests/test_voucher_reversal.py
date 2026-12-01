# tests/test_voucher_reversal.py
# Verification suite for Voucher Immutability, Reversal Engine & GAAP/IFRS Governance

import unittest
import json
import os
import sys
import time
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pg_service
from app import app
from domains.accounting.reversing_service import reverse_voucher, ensure_reversal_columns
from services.security import generate_auth_token


class TestVoucherReversal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_reversal_columns()
        cls.client = app.test_client()
        token = generate_auth_token({'id': 'USR-000001', 'username': 'admin', 'role': 'admin'})
        cls.headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {token}',
        }

    def test_01_prevent_hard_delete_and_direct_update(self):
        """Test that hard delete of vouchers is strictly rejected by governance (No Hard Delete)"""
        res = self.client.post(
            '/api/v1/accounting/vouchers/delete',
            data=json.dumps({'id': 'TEST-VCH-1'}),
            headers=self.headers,
        )
        self.assertIn(res.status_code, (400, 403, 422))
        body = res.get_json()
        self.assertFalse(body.get('success', True))

    def test_02_reversal_engine_creates_balanced_entry(self):
        """Test creating a voucher and reversing it with atomic balanced journal entry"""
        v_no = f"RV-TEST-{int(time.time())}"
        test_payload = {
            'voucher_no': v_no,
            'voucher_type': 'سند قبض',
            'amount': 45000,
            'currency': 'YER',
            'exchange_rate': 1.0,
            'party': 'عميل تجريبي للإلغاء',
            'account_id': '101',
            'target_acc': '104',
            'notes': 'سند اختبار تجريبي'
        }
        create_res = pg_service.add_voucher(test_payload)
        self.assertIsNotNone(create_res)
        actual_v_no = create_res.get('voucher_no') or create_res.get('payment_no') or v_no

        # إلغاء السند بقيد عكسي
        reason = "خطأ في تسجيل حساب الطرف المستفيد"
        rev_res = reverse_voucher(actual_v_no, reason, user_id='auditor_user')
        self.assertTrue(rev_res['success'])
        self.assertEqual(rev_res['status'], 'reversed')
        self.assertEqual(rev_res['voucher_no'], actual_v_no)

        # التحقق من قاعدة البيانات
        with pg_service.get_db_cursor() as cur:
            # 1. السند الأصلي محفوظ ولم يُحذف نهائياً (Audit Trail)
            cur.execute("SELECT status, reversal_reason, reversal_entry_id FROM payments WHERE payment_no = %s;", (actual_v_no,))
            v_db = cur.fetchone()
            self.assertIsNotNone(v_db)
            self.assertEqual(v_db['status'], 'reversed')
            self.assertEqual(v_db['reversal_reason'], reason)
            rev_entry_no = v_db['reversal_entry_id']

            # 2. القيد العكسي متزن: مجموع المدين = مجموع الدائن
            cur.execute("""
                SELECT l.debit, l.credit
                FROM journal_entries e
                JOIN journal_entry_lines l ON e.id = l.entry_id
                WHERE e.entry_no = %s;
            """, (rev_entry_no,))
            lines = cur.fetchall()
            self.assertGreaterEqual(len(lines), 2)
            total_debit = sum(Decimal(str(r['debit'] or 0)) for r in lines)
            total_credit = sum(Decimal(str(r['credit'] or 0)) for r in lines)
            self.assertEqual(total_debit, total_credit)
            self.assertEqual(total_debit, Decimal('45000.0000'))

    def test_03_prevent_double_reversal(self):
        """Test that already reversed vouchers cannot be reversed again"""
        v_no = f"PV-TEST-{int(time.time())}"
        test_payload = {
            'voucher_no': v_no,
            'voucher_type': 'سند صرف',
            'amount': 20000,
            'currency': 'YER',
            'account_id': '101',
            'target_acc': '201',
            'party': 'مورد تجريبي'
        }
        c_res = pg_service.add_voucher(test_payload)
        actual_v_no = c_res.get('voucher_no') or c_res.get('payment_no') or v_no

        # الإلغاء للمرة الأولى -> ينجح
        r1 = reverse_voucher(actual_v_no, "إلغاء لمرة أولى")
        self.assertTrue(r1['success'])

        # الإلغاء للمرة الثانية -> يفشل ويمنع التكرار
        r2 = reverse_voucher(actual_v_no, "محاولة إلغاء ثانية")
        self.assertFalse(r2['success'])
        self.assertIn("ملغى مسبقاً", r2['error'])

    def test_04_http_api_vouchers_reverse(self):
        """Test POST /api/v1/accounting/vouchers/reverse endpoint via Flask test_client"""
        v_no = f"RV-API-{int(time.time())}"
        c_res = pg_service.add_voucher({
            'voucher_no': v_no,
            'voucher_type': 'سند قبض',
            'amount': 75000,
            'currency': 'YER',
            'party': 'عميل عبر API'
        })
        actual_v_no = c_res.get('voucher_no') or c_res.get('payment_no') or v_no

        res = self.client.post(
            '/api/v1/accounting/vouchers/reverse',
            data=json.dumps({
                'voucher_no': actual_v_no,
                'reason': 'طلب العميل إلغاء الحجز واسترداد القيد',
                'user_id': 'finance_manager'
            }),
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body['success'])
        self.assertEqual(body['status'], 'reversed')
        self.assertEqual(body['voucher_no'], actual_v_no)

if __name__ == '__main__':
    unittest.main()
