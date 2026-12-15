"""
Little Princesses ERP - System Settings & Transactional Clear Services
"""

from .db_pool import get_db_cursor, clean_str, clean_num, logger
from .ref_cache import get_cached_ref, invalidate_ref, clear_all_ref_cache
from .pg_audit import log_audit_event
from .pg_backup import get_backup_status, create_backup_snapshot, restore_backup_data


def _fetch_system_settings_uncached():
    with get_db_cursor() as cur:
        cur.execute("SELECT * FROM company_profile WHERE id = 1 LIMIT 1;")
        cp = cur.fetchone()
        if cp:
            cp = dict(cp)
            if cp.get('establishment_date'):
                cp['establishment_date'] = str(cp['establishment_date'])
        else:
            cp = {
                "id": 1,
                "company_name": "",
                "phone": "",
                "address": "",
                "email": "",
                "fiscal_date": "",
                "theme_mode": "light",
                "base_currency": "YER",
                "tax_number": "",
                "commercial_register": "",
                "vat_enabled": False,
                "default_vat_rate": 0.15
            }

        cur.execute("SELECT key, value, category, description FROM system_settings;")
        settings_map = {r['key']: r['value'] for r in cur.fetchall()}

        cur.execute("SELECT code, exchange_rate, is_base FROM currencies;")
        c_rows = cur.fetchall()
        rates = {cr['code']: float(cr['exchange_rate'] or 1.0) for cr in c_rows}

        return {
            "company": {
                "company_name": cp.get('company_name') or '',
                "phone": cp.get('phone') or '',
                "address": cp.get('address') or '',
                "email": cp.get('email') or '',
                "logo_url": cp.get('logo_url') or '',
                "fiscal_date": cp.get('fiscal_date') or str(cp.get('establishment_date') or ''),
                "theme_mode": cp.get('theme_mode') or 'light',
                "base_currency": cp.get('base_currency') or 'YER',
                "tax_number": cp.get('tax_number') or '',
                "commercial_register": cp.get('commercial_register') or '',
                "vat_enabled": bool(cp.get('vat_enabled', False)),
                "default_vat_rate": float(cp.get('default_vat_rate') if cp.get('default_vat_rate') is not None else 0.15)
            },
            "currency": {
                "base_currency": cp.get('base_currency') or 'YER',
                "rates": rates if rates else {"YER": 1.0}
            },
            "theme": {
                "mode": cp.get('theme_mode') or 'light',
                "primary_color": "#B0005A"
            },
            "settings": settings_map
        }


def get_system_settings(params=None):
    return get_cached_ref('system_settings', _fetch_system_settings_uncached, ttl=180)


def save_system_settings(payload):
    data = payload.get('data') or payload
    c_name = clean_str(data.get('company_name') or data.get('companyName') or '')
    phone = clean_str(data.get('phone') or '')
    address = clean_str(data.get('address') or '')
    email = clean_str(data.get('email') or '')
    f_date = clean_str(data.get('fiscal_date') or data.get('fiscalDate') or '2026-01-01')
    theme = clean_str(data.get('theme_mode') or data.get('theme') or 'light')
    base_cur = clean_str(data.get('base_currency') or 'YER')
    logo_u = clean_str(data.get('logo_url') or data.get('logoUrl') or '')
    tax_num = clean_str(data.get('tax_number') or data.get('taxNumber') or data.get('tax_id') or '')
    cr_num = clean_str(data.get('commercial_register') or data.get('commercialRegister') or data.get('cr_number') or '')
    raw_vat = data.get('vat_enabled', data.get('vatEnabled', False))
    vat_en = raw_vat if isinstance(raw_vat, bool) else str(raw_vat).strip().lower() in ('1', 'true', 'yes', 'on')
    def_vat = clean_num(data.get('default_vat_rate', data.get('defaultVatRate', 0.15)))
    if def_vat < 0 or def_vat > 1:
        def_vat = 0.15
    rates = data.get('rates') or {}

    old_settings = get_system_settings()

    with get_db_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO company_profile (id, company_name, phone, address, email, fiscal_date, theme_mode, base_currency, logo_url, tax_number, commercial_register, vat_enabled, default_vat_rate)
            VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (tenant_id, id) DO UPDATE SET
                company_name = COALESCE(EXCLUDED.company_name, company_profile.company_name),
                phone = COALESCE(EXCLUDED.phone, company_profile.phone),
                address = COALESCE(EXCLUDED.address, company_profile.address),
                email = COALESCE(EXCLUDED.email, company_profile.email),
                fiscal_date = COALESCE(EXCLUDED.fiscal_date, company_profile.fiscal_date),
                theme_mode = COALESCE(EXCLUDED.theme_mode, company_profile.theme_mode),
                base_currency = COALESCE(EXCLUDED.base_currency, company_profile.base_currency),
                logo_url = CASE WHEN EXCLUDED.logo_url IS NOT NULL AND EXCLUDED.logo_url != '' THEN EXCLUDED.logo_url ELSE company_profile.logo_url END,
                tax_number = EXCLUDED.tax_number,
                commercial_register = EXCLUDED.commercial_register,
                vat_enabled = EXCLUDED.vat_enabled,
                default_vat_rate = EXCLUDED.default_vat_rate;
        """, (c_name, phone, address, email, f_date, theme, base_cur, logo_u, tax_num, cr_num, vat_en, def_vat))

        if rates and isinstance(rates, dict):
            for code, rate in rates.items():
                r_val = clean_num(rate)
                if r_val > 0:
                    cur.execute("UPDATE currencies SET exchange_rate = %s, last_updated = CURRENT_TIMESTAMP WHERE code = %s;", (r_val, code))

    invalidate_ref('system_settings', 'currencies')
    log_audit_event('SETTINGS', 'SYSTEM', 'UPDATE',
                    old_values=old_settings.get('company'),
                    new_values={"company_name": c_name, "phone": phone, "email": email, "tax_number": tax_num, "commercial_register": cr_num, "vat_enabled": vat_en, "rates": rates})
    return {"success": True, "message": "تم حفظ وتحديث إعدادات النظام بنجاح 👑"}


def clear_all_transactional_data(payload=None):
    data = payload if isinstance(payload, dict) else {}
    raw_keep = data.get('keep_core_employees', False)
    keep_core_employees = raw_keep if isinstance(raw_keep, bool) else str(raw_keep).strip().lower() in ('1', 'true', 'yes', 'on')

    tables_to_truncate = [
        "tax_notes", "quality_actions", "quality_returns", "quality_complaints", "quality_feedback", "quality_defects", "quality_inspections",
        "fitting_alterations", "tailor_commissions", "customer_material_custody", "production_orders", "order_stages", "order_items", "orders",
        "attribution_records", "ai_comment_nlp", "ai_conversation_intent", "comments", "content_metrics", "content",
        "messages", "conversations", "customer_platform_mappings", "campaigns", "raw_platform_events",
        "ai_daily_briefs", "ai_recommendations", "purchase_items", "purchase_order_items", "purchase_orders", "purchases",
        "warehouse_stock", "inventory_transactions", "product_variants", "ready_products", "inventory", "products", "materials", "bom",
        "piece_rate_logs", "employee_advances", "payroll_items", "payroll_runs", "payroll",
        "vouchers", "payments", "expense_transactions", "expenses", "journal_entry_lines", "journal_entries",
        "garment_measurements_studio", "measurements", "customer_measurements", "children",
        "idempotency_keys"
    ]
    if not keep_core_employees:
        tables_to_truncate.append("employees")

    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE';")
            existing_tables = {r['table_name'] for r in cur.fetchall()}
            import os as _os
            if (_os.environ.get("ALLOW_DANGEROUS_SYSTEM_RESET") or "").strip().lower() != "true":
                raise PermissionError("محظور أمنياً: عملية تصفير البيانات مقفلة افتراضياً (يتطلب تفعيل ALLOW_DANGEROUS_SYSTEM_RESET=true).")
            from psycopg2 import sql as pg_sql
            for tbl in tables_to_truncate:
                if tbl in existing_tables:
                    cur.execute(pg_sql.SQL("DELETE FROM {};").format(pg_sql.Identifier(tbl)))

            cur.execute("DELETE FROM customers WHERE id != 'CUST-GENERAL';")
            cur.execute("""
                INSERT INTO customers (id, name, phone, category, city, current_balance, status, notes)
                VALUES ('CUST-GENERAL', 'عميل عام / زائر صالة العرض', '000000000', 'عام', 'صنعاء', 0.0000, 'Active', 'الحساب العام للمبيعات النقدية المباشرة')
                ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, current_balance = 0.0000, status = 'Active';
            """)
            cur.execute("DELETE FROM suppliers;")
            cur.execute("UPDATE chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")
            if 'fiscal_periods' in existing_tables:
                cur.execute("UPDATE fiscal_periods SET is_locked = FALSE, locked_by = NULL, locked_at = NULL, notes = NULL;")
            cur.execute("UPDATE number_sequences SET current_number = 0;")

            remaining_emp = 0
            if keep_core_employees and 'employees' in existing_tables:
                cur.execute("""
                    DELETE FROM employees
                    WHERE COALESCE(name, '') ILIKE '%[UAT]%'
                       OR COALESCE(full_name, '') ILIKE '%[UAT]%'
                       OR COALESCE(notes, '') ILIKE '%[UAT]%'
                       OR COALESCE(id, '') ILIKE '%UAT%';
                """)
                cur.execute("SELECT COUNT(*) AS cnt FROM employees;")
                emp_row = cur.fetchone()
                remaining_emp = int((emp_row['cnt'] if isinstance(emp_row, dict) else emp_row[0]) or 0)
                cur.execute("UPDATE number_sequences SET current_number = %s WHERE sequence_key = 'EMP' OR id = 'SEQ-EMP';", (remaining_emp,))

            log_audit_event(
                'SYSTEM', 'CLEAR_ALL_DATA', 'CLEAR_ALL_DATA',
                details=f'تصفير البيانات التشغيلية مع الاحتفاظ الكامل بسجل التدقيق (keep_core_employees={keep_core_employees}, remaining_emp={remaining_emp})',
                cur=cur
            )
    except Exception as e:
        logger.error(f"❌ فشل تصفير قاعدة البيانات السحابية (PostgreSQL): {e}")
        raise

    try:
        import clean_slate_reset
        clean_slate_reset.step3_wipe_and_reset_sqlite()
    except Exception as _sq_err:
        logger.warning(f"تنبيه أثناء تصفير قاعدة البيانات المحلية SQLite: {_sq_err}")

    clear_all_ref_cache()
    logger.info("🧹 تم مسح وتصفير كافة البيانات التشغيلية والبدء بقاعدة بيانات نظيفة من الصفر بنجاح.")
    return {"cleared": True, "success": True, "keep_core_employees": keep_core_employees, "message": "تم تصفير كافة البيانات التشغيلية والبدء بقاعدة بيانات نظيفة 100% مع الحفاظ على الهيكل والبيانات الأساسية."}
