# services/contracts_loader.py
# Zero-Dependency SSOT Loader for shared/contracts/erp_contracts.json

import json
from functools import lru_cache
from pathlib import Path

_CONTRACT_PATH = Path(__file__).resolve().parents[1] / "shared" / "contracts" / "erp_contracts.json"


@lru_cache(maxsize=1)
def get_erp_contracts():
    """Loads and caches the authoritative cross-stack ERP contract JSON."""
    if not _CONTRACT_PATH.exists():
        raise FileNotFoundError(f"SSOT contract file missing: {_CONTRACT_PATH}")
    return json.loads(_CONTRACT_PATH.read_text(encoding="utf-8"))


def get_contract_roles():
    return dict(get_erp_contracts().get("roles") or {})


def get_role_values():
    return tuple(get_contract_roles().values())


def get_vat_category_values():
    cats = (get_erp_contracts().get("vat") or {}).get("categories") or []
    return tuple(c["value"] for c in cats if isinstance(c, dict) and c.get("value"))


def get_cheque_statuses():
    return tuple(get_erp_contracts().get("cheque_statuses") or ())
