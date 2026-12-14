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


def get_role_aliases():
    return dict(get_erp_contracts().get("role_aliases") or {})


def get_role_values():
    return tuple(get_contract_roles().values())


def get_module_permissions():
    raw = get_erp_contracts().get("module_permissions") or {}
    return {k: tuple(v) for k, v in raw.items() if isinstance(v, list)}


def get_action_permissions():
    raw = get_erp_contracts().get("action_permissions") or {}
    return {k: tuple(v) for k, v in raw.items() if isinstance(v, list)}


def get_module_roles(module_id: str):
    return tuple(get_module_permissions().get(module_id, (ROLE_ADMIN,)))


def get_action_roles(action_id: str):
    return tuple(get_action_permissions().get(action_id, (ROLE_ADMIN,)))


def get_role_permissions_map():
    roles = get_contract_roles()
    super_role = roles.get("PLATFORM_SUPER_ADMIN")
    perms = {role: [] for role in roles.values()}
    for source in (get_module_permissions(), get_action_permissions()):
        for perm_key, allowed_roles in source.items():
            for role in allowed_roles:
                if role in perms and perm_key not in perms[role]:
                    perms[role].append(perm_key)
            if super_role and super_role in perms and perm_key not in perms[super_role]:
                perms[super_role].append(perm_key)
    return perms


def get_vat_category_values():
    cats = (get_erp_contracts().get("vat") or {}).get("categories") or []
    return tuple(c["value"] for c in cats if isinstance(c, dict) and c.get("value"))


def get_cheque_statuses():
    return tuple(get_erp_contracts().get("cheque_statuses") or ())


_ROLES = get_contract_roles()
ROLE_PLATFORM_SUPER_ADMIN = _ROLES["PLATFORM_SUPER_ADMIN"]
ROLE_ADMIN = _ROLES["ADMIN"]
ROLE_ACCOUNTANT = _ROLES["ACCOUNTANT"]
ROLE_WORKSHOP_MANAGER = _ROLES["WORKSHOP_MANAGER"]
ROLE_DATA_ENTRY = _ROLES["DATA_ENTRY"]
ROLE_SALES_REP = _ROLES["SALES_REP"]
ROLE_TAILOR = _ROLES["TAILOR"]

VAT_CATEGORIES = get_vat_category_values()
_VAT_MAP = {c: c for c in VAT_CATEGORIES}
VAT_EXEMPT = _VAT_MAP["EXEMPT"]
VAT_STANDARD = _VAT_MAP["STANDARD"]
VAT_ZERO_RATED = _VAT_MAP["ZERO_RATED"]

CHEQUE_STATUSES = get_cheque_statuses()
_CHQ_MAP = {s: s for s in CHEQUE_STATUSES}
CHEQUE_RECEIVED = _CHQ_MAP["Received"]
CHEQUE_DEPOSITED = _CHQ_MAP["Deposited"]
CHEQUE_CLEARED = _CHQ_MAP["Cleared"]
CHEQUE_BOUNCED = _CHQ_MAP["Bounced"]
