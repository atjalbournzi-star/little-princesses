# services/zatca/__init__.py
# Wave ECO1A: ZATCA Live Onboarding, Sealed Credential Vault & Circuit-Broken Gateway Client

from services.zatca.zatca_live_client import (
    dispatch_live_invoice,
    get_circuit_state,
    list_gateway_logs,
    reset_circuit,
)
from services.zatca.zatca_onboarding import (
    create_and_store_onboarding_csr,
    enroll_compliance_csid,
    generate_zatca_csr,
    get_tenant_zatca_status,
    promote_production_csid,
)
from services.zatca.zatca_vault import (
    is_sealed_zatca_blob,
    seal_zatca_secret,
    unseal_zatca_secret,
)

__all__ = [
    "create_and_store_onboarding_csr",
    "dispatch_live_invoice",
    "enroll_compliance_csid",
    "generate_zatca_csr",
    "get_circuit_state",
    "get_tenant_zatca_status",
    "is_sealed_zatca_blob",
    "list_gateway_logs",
    "promote_production_csid",
    "reset_circuit",
    "seal_zatca_secret",
    "unseal_zatca_secret",
]
