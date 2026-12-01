# erp_core/sales_crm/service.py
# Isolated Sales & CRM Domain Service (Delegates accounting posts via AccountingPostingContract)
# Architectural Standards: Strictly <= 220 lines per file

from erp_core.accounting.posting_contract import post_journal_entry, resolve_account_id
from erp_core.shared.object_storage import upload_base64_image, resolve_media_url
from services.pg.pg_customers import get_customers, add_customer, delete_customer
from services.pg.pg_orders import get_orders, add_order, update_order, delete_order
from services.pg.pg_pos import is_pos_payload, process_pos_sale_atomic
from services.pg.pg_pos_exchange import exchange_pos_size_atomic
from services.pg.pg_pos_return import return_pos_order_atomic
from services.pg.pg_ready_queries import get_pos_catalog, lookup_pos_barcode, get_pos_order_items
from services.pg.pg_customer_tracking import get_customer_order_tracking, confirm_customer_fitting
from services.pg.pg_dashboard import get_dashboard_stats


class SalesCRMDomainService:
    """Authoritative facade for Sales, POS, Orders, and Customer CRM."""

    post_journal_entry = staticmethod(post_journal_entry)
    resolve_account_id = staticmethod(resolve_account_id)
    upload_media = staticmethod(upload_base64_image)
    resolve_media_url = staticmethod(resolve_media_url)

    get_customers = staticmethod(get_customers)
    add_customer = staticmethod(add_customer)
    delete_customer = staticmethod(delete_customer)

    get_orders = staticmethod(get_orders)
    add_order = staticmethod(add_order)
    update_order = staticmethod(update_order)
    delete_order = staticmethod(delete_order)

    is_pos_payload = staticmethod(is_pos_payload)
    process_pos_sale_atomic = staticmethod(process_pos_sale_atomic)
    exchange_pos_size_atomic = staticmethod(exchange_pos_size_atomic)
    return_pos_order_atomic = staticmethod(return_pos_order_atomic)
    get_pos_catalog = staticmethod(get_pos_catalog)
    lookup_pos_barcode = staticmethod(lookup_pos_barcode)
    get_pos_order_items = staticmethod(get_pos_order_items)

    get_customer_order_tracking = staticmethod(get_customer_order_tracking)
    confirm_customer_fitting = staticmethod(confirm_customer_fitting)
    get_dashboard_stats = staticmethod(get_dashboard_stats)


sales_crm_domain = SalesCRMDomainService()
