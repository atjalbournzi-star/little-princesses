# erp_core/identity/__init__.py
# Isolated Identity, RBAC, Audit, and System Configuration Domain

from .service import IdentityDomainService, identity_domain

__all__ = ['IdentityDomainService', 'identity_domain']
