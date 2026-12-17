"""
Little Princesses ERP - Database Pool & Common Utilities
Provides cursor context managers, converters, ID generators, and system seed init.
"""

import os
import logging
import time
import uuid
import datetime
from decimal import Decimal
from db_client import get_db_cursor, execute_query, logger


def generate_id(prefix="LP"):
    ts = int(time.time() % 10000000)
    rand_suffix = uuid.uuid4().hex[:10].upper()
    return f"{prefix}-{ts}-{rand_suffix}"


def _business_tz():
    tz_name = os.environ.get("APP_TIMEZONE", "Asia/Aden")
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(tz_name)
    except Exception:
        hrs = float(os.environ.get("APP_TIMEZONE_OFFSET_HOURS", "3"))
        return datetime.timezone(datetime.timedelta(hours=hrs))


def now_iso():
    return datetime.datetime.now(_business_tz()).strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.datetime.now(_business_tz()).strftime("%Y-%m-%d")


def generate_sequential_order_no(cur, order_date_str=None):
    dt = clean_str(order_date_str) or today_str()
    parts = dt.split('-')
    prefix = f"ORD-{parts[0]}-{parts[1]}{parts[2]}-" if len(parts) >= 3 else f"ORD-{today_str().replace('-', '')[:8]}-"
    cur.execute("SELECT pg_advisory_xact_lock(hashtext('lp_order_no:' || %s));", (prefix,))
    cur.execute("SELECT order_no FROM orders WHERE order_no LIKE %s ORDER BY LENGTH(order_no) DESC, order_no DESC LIMIT 1;", (f"{prefix}%",))
    row = cur.fetchone()
    if row and row.get('order_no'):
        try:
            last_seq = int(row['order_no'].split('-')[-1])
            return f"{prefix}{last_seq + 1:02d}"
        except Exception:
            pass
    return f"{prefix}01"


def clean_num(val, default=0.0):
    if val is None or val == "":
        return default
    try:
        if isinstance(val, str):
            val = val.replace(",", "").replace("$", "").replace("YER", "").replace("SAR", "").strip()
        return float(val)
    except (ValueError, TypeError):
        return default


def clean_str(val, default=""):
    if val is None:
        return default
    return str(val).strip()


def to_decimal(val):
    if val is None:
        return Decimal("0.00")
    try:
        return Decimal(str(val))
    except Exception:
        return Decimal("0.00")


_SEED_INITIALIZED = False


def ensure_base_system_seed():
    """غرس إعدادات المؤسسة والعملات والمستخدم الافتراضي عند أول تشغيل"""
    global _SEED_INITIALIZED
    if _SEED_INITIALIZED:
        return
    _SEED_INITIALIZED = True
    init_pwd = os.environ.get('INITIAL_ADMIN_PASSWORD') or ''
    init_pwd_hash = None
    if init_pwd:
        from werkzeug.security import generate_password_hash
        init_pwd_hash = generate_password_hash(str(init_pwd), method='scrypt:32768:8:1', salt_length=16)
    try:
        with get_db_cursor(commit=True) as cur:
            # 1. Company Profile
            cur.execute("""
                INSERT INTO company_profile (id, company_name, phone, address, email, fiscal_date, theme_mode, base_currency)
                VALUES (1, 'مؤسسة الأميرات الصغيرات للأزياء الراقية', '776773458', 'اليمن - صنعاء - شارع حدة', 'info@littleprincesses.com', '2026-01-01', 'light', 'YER')
                ON CONFLICT (tenant_id, id) DO NOTHING;
            """)
            # 2. Base Currencies
            cur.execute("""
                INSERT INTO currencies (code, name, symbol, exchange_rate, is_base) VALUES
                ('YER', 'ريال يمني', 'ر.ي', 1.00, TRUE),
                ('SAR', 'ريال سعودي', 'ر.س', 142.00, FALSE),
                ('USD', 'دولار أمريكي', '$', 535.00, FALSE)
                ON CONFLICT (tenant_id, code) DO NOTHING;
            """)
            # 3. Default Admin User (pre-hashed outside tx; never store plaintext password)
            if init_pwd_hash:
                cur.execute("SELECT 1 FROM users WHERE username = 'admin' LIMIT 1;")
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO users (id, username, password_hash, full_name, role, is_active) VALUES ('USR-000001', 'admin', %s, 'المدير العام', 'admin', TRUE) ON CONFLICT (tenant_id, username) DO NOTHING;",
                        (init_pwd_hash,)
                    )
            # 4. System Settings
            cur.execute("""
                INSERT INTO system_settings (key, value, category, description) VALUES
                ('auto_backup_daily', 'true', 'general', 'النسخ الاحتياطي التلقائي اليومي'),
                ('enable_cloud_sync', 'true', 'sync', 'المزامنة السحابية الفورية'),
                ('default_tax_percent', '0', 'finance', 'نسبة الضريبة الافتراضية'),
                ('currency_precision', '2', 'finance', 'دقة المنازل العشرية للعملة')
                ON CONFLICT (tenant_id, key) DO NOTHING;
            """)
            # 5. Schema DDL is strictly managed by numbered migrations (migrations/001..003) — No Runtime DDL.
            # 6. Standard Chart of Accounts Seeder (DML idempotent check only)
            try:
                from .pg_chart_seed import ensure_chart_of_accounts_seed
                ensure_chart_of_accounts_seed(cur)
            except Exception as e_coa:
                logger.warning(f"⚠️ Chart of Accounts seed notice: {e_coa}")
        logger.info("✅ تم التحقق من البيانات التأسيسية للنظام (Seed Data Checked)")
    except Exception as e:
        logger.warning(f"⚠️ تنبيه أثناء غرس البيانات التأسيسية: {e}")
