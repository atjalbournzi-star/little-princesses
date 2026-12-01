# erp_core/supply_chain/__init__.py
# Isolated Supply Chain: Products, Inventory, Warehouses, Purchases, Suppliers, BTO

from .service import SupplyChainDomainService, supply_chain_domain

__all__ = ['SupplyChainDomainService', 'supply_chain_domain']
