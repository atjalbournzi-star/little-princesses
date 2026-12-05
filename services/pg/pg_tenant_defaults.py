# services/pg/pg_tenant_defaults.py
# Default Seed Catalog & Transactional Core Seeder for New Tenants
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal
from .pg_chart_seed import DEFAULT_CHART_OF_ACCOUNTS
from .pg_sequences import scope_sequence_prefix

DEFAULT_TENANT_SEQUENCES = (
    ('chart_of_accounts', 'ACC', 'ACC-', 4), ('product_variants', 'BARCODE', 'LP80', 6),
    ('bank_reconciliations', 'BREC', 'BREC-', 6), ('children', 'CHLD', 'CHLD-', 6),
    ('cheques', 'CHQ', 'CHQ-', 6), ('customer_material_custody', 'CMT', 'CMT-', 6),
    ('customers', 'CUST', 'CUST-', 6), ('employees', 'EMP', 'EMP-', 6),
    ('expenses', 'EXP', 'EXP-', 6), ('fixed_assets', 'FA', 'FA-', 6),
    ('gen', 'GEN', 'GEN-', 6), ('inventory_transactions', 'INV-TXN', 'INV-TXN-', 6),
    ('journal_entries', 'JV', 'JV-', 6), ('inventory_items', 'MAT', 'MAT-', 6),
    ('measurements', 'MEAS', 'MEAS-', 6), ('orders', 'ORD', 'ORD-', 6),
    ('payments', 'PAY', 'PAY-', 6), ('orders', 'POS', 'POS-', 6),
    ('products', 'PROD', 'PROD-', 6), ('production_orders', 'PROD-ORD', 'PROD-ORD-', 6),
    ('purchases', 'PUR', 'PUR-', 6), ('payments', 'PV', 'PV-', 6),
    ('inventory', 'RDY', 'RDY-', 6), ('job_roles', 'ROLE', 'ROLE-', 4),
    ('payments', 'RV', 'RV-', 6), ('inventory', 'STYLE', 'LP-RD-', 4),
    ('suppliers', 'SUP', 'SUP-', 6), ('product_variants', 'VAR', 'VAR-', 6),
)

DEFAULT_TENANT_WAREHOUSES = (
    ('WH-MAIN', 'المستودع الرئيسي', 'المقر الرئيسي'),
    ('WH-WORKSHOP', 'معمل وورشة الخياطة', 'معمل التفصيل والإنتاج'),
    ('WH-SHOWROOM', 'معرض وصالة التسليم', 'صالة العرض والمبيعات'),
)

DEFAULT_TENANT_CURRENCIES = (
    ('YER', 'ريال يمني', 'ر.ي', Decimal('1.0000')),
    ('SAR', 'ريال سعودي', 'ر.س', Decimal('142.0000')),
    ('USD', 'دولار أمريكي', '$', Decimal('535.0000')),
)

DEFAULT_TENANT_SETTINGS = (
    ('auto_backup_daily', 'true', 'general', 'Daily Backup'),
    ('enable_cloud_sync', 'true', 'sync', 'Cloud Sync'),
    ('default_tax_percent', '0', 'finance', 'Default Tax'),
    ('currency_precision', '2', 'finance', 'Currency Precision'),
)


def seed_tenant_core_data(cur, tid, name, subdomain, currency, phone, address, admin_email, wh_secret, wh_verify):
    """Seeds profile, currencies, COA, sequences, warehouses, settings, and webhook config inside active tx."""
    cur.execute(
        "INSERT INTO public.company_profile (tenant_id, id, company_name, phone, address, email, fiscal_date, theme_mode, base_currency) "
        "VALUES (%s, 1, %s, %s, %s, %s, '2026-01-01', 'light', %s) ON CONFLICT (tenant_id, id) DO NOTHING;",
        (tid, name, phone, address, admin_email, currency),
    )

    curr_list = list(DEFAULT_TENANT_CURRENCIES)
    if currency not in {c[0] for c in curr_list}:
        curr_list.append((currency, currency, currency, Decimal('1.0000')))
    for c_code, c_name, c_sym, c_rate in curr_list:
        rate = Decimal('1.0000') if c_code == currency else c_rate
        cur.execute(
            "INSERT INTO public.currencies (tenant_id, code, name, symbol, exchange_rate, is_base, is_active) "
            "VALUES (%s, %s, %s, %s, %s, %s, TRUE) ON CONFLICT (tenant_id, code) DO NOTHING;",
            (tid, c_code, c_name, c_sym, rate, c_code == currency),
        )

    coa_sql = """
        INSERT INTO public.chart_of_accounts (
            tenant_id, id, account_code, account_name, account_name_en, account_type,
            account_category, parent_account_id, parent_account_code, level,
            is_group, is_postable, normal_balance, currency
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (tenant_id, account_code) DO NOTHING;
    """
    for item in DEFAULT_CHART_OF_ACCOUNTS:
        acc_id = f"{tid}-{item[0]}"
        parent_id = f"{tid}-{item[6]}" if item[6] else None
        cur.execute(
            coa_sql,
            (tid, acc_id, item[1], item[2], item[3], item[4], item[5], parent_id, item[7], item[8], item[9], item[10], item[11], item[12]),
        )

    for ent, skey, pfx, pad in DEFAULT_TENANT_SEQUENCES:
        cur.execute(
            "INSERT INTO public.number_sequences (tenant_id, id, entity, sequence_key, prefix, current_number, padding, description) "
            "VALUES (%s, %s, %s, %s, %s, 0, %s, %s) ON CONFLICT (tenant_id, sequence_key) DO NOTHING;",
            (tid, f"SEQ-{tid}-{skey}", ent, skey, scope_sequence_prefix(pfx, tid), pad, f"Sequence {skey}"),
        )

    for wh_code, wh_name, wh_loc in DEFAULT_TENANT_WAREHOUSES:
        cur.execute(
            "INSERT INTO public.warehouses (tenant_id, id, code, name, location, is_active) "
            "VALUES (%s, %s, %s, %s, %s, TRUE) ON CONFLICT (tenant_id, code) DO NOTHING;",
            (tid, f"{tid}-{wh_code}", wh_code, wh_name, wh_loc),
        )

    for sk, sv, sc, sd in DEFAULT_TENANT_SETTINGS:
        cur.execute(
            "INSERT INTO public.system_settings (tenant_id, key, value, category, description) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (tenant_id, key) DO NOTHING;",
            (tid, sk, sv, sc, sd),
        )

    cur.execute(
        "INSERT INTO marketing.tenant_webhook_configs (tenant_id, tenant_slug, webhook_secret, verify_token, is_active) "
        "VALUES (%s, %s, %s, %s, TRUE) ON CONFLICT (tenant_id) DO NOTHING;",
        (tid, subdomain, wh_secret, wh_verify),
    )

    return {
        'coa_accounts': len(DEFAULT_CHART_OF_ACCOUNTS),
        'sequences': len(DEFAULT_TENANT_SEQUENCES),
        'warehouses': len(DEFAULT_TENANT_WAREHOUSES),
    }
