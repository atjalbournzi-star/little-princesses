# erp_core/supply_chain/service.py
# Isolated Supply Chain Domain Service (Products, Inventory, Warehouses, Purchases, Suppliers)
# Architectural Standards: Strictly <= 220 lines per file

from erp_core.accounting.posting_contract import post_journal_entry, resolve_account_id
from erp_core.shared.object_storage import upload_base64_image, resolve_media_url
from services.pg.pg_products import (
    get_products, add_product, delete_product,
    get_bom_models, save_bom_model, delete_bom_model, get_product_by_id,
    get_next_product_sku, get_product_categories, add_product_category,
)
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_inventory import (
    get_inventory, add_or_update_inventory,
    update_inventory_qty, adjust_inventory, delete_inventory,
)
from services.pg.pg_warehouses import (
    get_warehouses, add_warehouse, update_warehouse, toggle_warehouse_status,
    delete_warehouse_if_empty, transfer_warehouse_stock, get_item_stock_by_warehouse,
)
from services.pg.pg_warehouse_accounts import (
    sync_all_warehouses_accounts, create_or_link_warehouse_account,
)
from services.pg.pg_purchases import (
    get_purchases, get_purchase_by_id, add_purchase, update_purchase, delete_purchase,
    purge_purchases, cancel_purchase, reconcile_inventory_governance,
)
from services.pg.pg_suppliers import get_suppliers, add_supplier, delete_supplier
from services.pg.pg_bto_purchase import (
    record_bto_purchase, return_bto_leftover, issue_production_materials,
)


class SupplyChainDomainService:
    """Authoritative facade for Products, Inventory, Warehouses, Purchases, and Suppliers."""

    post_journal_entry = staticmethod(post_journal_entry)
    resolve_account_id = staticmethod(resolve_account_id)
    upload_media = staticmethod(upload_base64_image)
    resolve_media_url = staticmethod(resolve_media_url)

    get_products = staticmethod(get_products)
    add_product = staticmethod(add_product)
    delete_product = staticmethod(delete_product)
    get_bom_models = staticmethod(get_bom_models)
    save_bom_model = staticmethod(save_bom_model)
    delete_bom_model = staticmethod(delete_bom_model)
    get_product_by_id = staticmethod(get_product_by_id)
    get_next_product_sku = staticmethod(get_next_product_sku)
    get_product_categories = staticmethod(get_product_categories)
    add_product_category = staticmethod(add_product_category)
    create_ready_product_with_variants = staticmethod(create_ready_product_with_variants)

    get_inventory = staticmethod(get_inventory)
    add_or_update_inventory = staticmethod(add_or_update_inventory)
    update_inventory_qty = staticmethod(update_inventory_qty)
    adjust_inventory = staticmethod(adjust_inventory)
    delete_inventory = staticmethod(delete_inventory)

    get_warehouses = staticmethod(get_warehouses)
    add_warehouse = staticmethod(add_warehouse)
    update_warehouse = staticmethod(update_warehouse)
    toggle_warehouse_status = staticmethod(toggle_warehouse_status)
    delete_warehouse_if_empty = staticmethod(delete_warehouse_if_empty)
    transfer_warehouse_stock = staticmethod(transfer_warehouse_stock)
    get_item_stock_by_warehouse = staticmethod(get_item_stock_by_warehouse)
    sync_all_warehouses_accounts = staticmethod(sync_all_warehouses_accounts)
    create_or_link_warehouse_account = staticmethod(create_or_link_warehouse_account)

    get_purchases = staticmethod(get_purchases)
    get_purchase_by_id = staticmethod(get_purchase_by_id)
    add_purchase = staticmethod(add_purchase)
    update_purchase = staticmethod(update_purchase)
    delete_purchase = staticmethod(delete_purchase)
    purge_purchases = staticmethod(purge_purchases)
    cancel_purchase = staticmethod(cancel_purchase)
    reconcile_inventory_governance = staticmethod(reconcile_inventory_governance)

    get_suppliers = staticmethod(get_suppliers)
    add_supplier = staticmethod(add_supplier)
    delete_supplier = staticmethod(delete_supplier)

    record_bto_purchase = staticmethod(record_bto_purchase)
    return_bto_leftover = staticmethod(return_bto_leftover)
    issue_production_materials = staticmethod(issue_production_materials)


supply_chain_domain = SupplyChainDomainService()
