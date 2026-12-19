# routes/__init__.py
# Master routes registry and Blueprint exporter

from routes.accounting_bp import accounting_bp
from routes.accounting_reports_bp import accounting_reports_bp
from routes.ar_credit_bp import ar_credit_bp
from routes.atelier_bp import atelier_bp
from routes.auditor_bp import auditor_bp
from routes.auth_bp import auth_bp
from routes.auth_mfa_bp import auth_mfa_bp
from routes.bi_bp import bi_bp
from routes.bto_bp import bto_bp
from routes.budgets_bp import budgets_bp
from routes.customers_bp import customers_bp
from routes.eco1a_bp import eco1a_bp
from routes.eco1b_bp import eco1b_bp
from routes.fixed_assets_bp import fixed_assets_bp
from routes.fx_revaluation_bp import fx_revaluation_bp
from routes.hr_accruals_bp import hr_accruals_bp
from routes.hr_bp import hr_bp
from routes.intercompany_bp import intercompany_bp
from routes.internal_bp import internal_bp
from routes.inventory_bp import inventory_bp
from routes.material_custody_bp import material_custody_bp
from routes.mfg_bom_bp import mfg_bom_bp
from routes.ops_ux_bp import ops_ux_bp
from routes.orders_bp import orders_bp
from routes.periods_bp import periods_bp
from routes.products_bp import products_bp
from routes.ready_products_bp import ready_products_bp
from routes.size_matrices_bp import size_matrices_bp
from routes.sync_bp import sync_bp
from routes.system_bp import system_bp
from routes.tailoring_bp import tailoring_bp
from routes.tenants_bp import tenants_bp
from routes.treasury_ops_bp import treasury_ops_bp
from routes.warehouses_bp import warehouses_bp
from routes.zatca_bp import zatca_bp

ALL_BLUEPRINTS = [
    auth_bp,
    customers_bp,
    orders_bp,
    products_bp,
    inventory_bp,
    warehouses_bp,
    ready_products_bp,
    atelier_bp,
    accounting_bp,
    accounting_reports_bp,
    hr_bp,
    system_bp,
    periods_bp,
    size_matrices_bp,
    material_custody_bp,
    bto_bp,
    tailoring_bp,
    internal_bp,
    fixed_assets_bp,
    treasury_ops_bp,
    tenants_bp,
    sync_bp,
    fx_revaluation_bp,
    ar_credit_bp,
    mfg_bom_bp,
    auditor_bp,
    budgets_bp,
    auth_mfa_bp,
    hr_accruals_bp,
    zatca_bp,
    intercompany_bp,
    ops_ux_bp,
    eco1a_bp,
    eco1b_bp,
    bi_bp,
]


def register_blueprints(app):
    """Registers all Domain-Driven Flask Blueprints with the Flask app instance."""
    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)
