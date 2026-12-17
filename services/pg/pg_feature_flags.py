# services/pg/pg_feature_flags.py
# Tenant-Scoped Feature Flags with FORCE RLS, Thread-Safe TTL Cache & Deterministic Rollout
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import json
import os
import re
import threading
import time
from db_client import get_db_cursor
from services.security.tenant_context import is_valid_tenant_id

_KEY_RE = re.compile(r'^[a-z0-9][a-z0-9_.-]{1,99}$')
_CACHE_TTL_SEC = max(1, int(os.getenv('FEATURE_FLAGS_CACHE_TTL_SECONDS', '60')))
_CACHE_LOCK = threading.Lock()
_FLAG_CACHE = {}  # (tenant_id, flag_key) -> (expires_monotonic, record_or_none)


def _normalize_flag_key(flag_key: str) -> str:
    key = str(flag_key or '').strip().lower()
    if not _KEY_RE.match(key):
        raise ValueError(f'Invalid feature flag key: {flag_key!r}')
    return key


def _require_tenant(tenant_id: str) -> str:
    tid = str(tenant_id or '').strip()
    if not is_valid_tenant_id(tid):
        raise ValueError(f'Invalid tenant_id for feature flag operation: {tenant_id!r}')
    return tid


def invalidate_flag_cache(tenant_id: str = None, flag_key: str = None) -> int:
    """Immediately invalidates cached feature flag entries (all, tenant-wide, or single key)."""
    tid = str(tenant_id).strip() if tenant_id else None
    key = str(flag_key).strip().lower() if flag_key else None
    removed = 0
    with _CACHE_LOCK:
        if tid is None and key is None:
            removed = len(_FLAG_CACHE)
            _FLAG_CACHE.clear()
            return removed
        to_del = [
            k for k in _FLAG_CACHE.keys()
            if (tid is None or k[0] == tid) and (key is None or k[1] == key)
        ]
        for k in to_del:
            _FLAG_CACHE.pop(k, None)
            removed += 1
    return removed


def _get_cached_flag(tid: str, key: str):
    now = time.monotonic()
    with _CACHE_LOCK:
        hit = _FLAG_CACHE.get((tid, key))
        if hit and hit[0] > now:
            return True, hit[1]
    return False, None


def _put_cached_flag(tid: str, key: str, rec):
    with _CACHE_LOCK:
        _FLAG_CACHE[(tid, key)] = (time.monotonic() + _CACHE_TTL_SEC, rec)


def _within_rollout(tid: str, key: str, rollout_pct: int, subject_key: str = None) -> bool:
    pct = max(0, min(100, int(rollout_pct)))
    if pct >= 100:
        return True
    if pct <= 0:
        return False
    seed = f'{tid}:{key}:{subject_key or tid}'.encode('utf-8')
    bucket = int(hashlib.sha256(seed).hexdigest()[:8], 16) % 100
    return bucket < pct


def get_feature_flag(tenant_id: str, flag_key: str, *, use_cache: bool = True, cur=None):
    tid = _require_tenant(tenant_id)
    key = _normalize_flag_key(flag_key)
    if use_cache and cur is None:
        found, cached = _get_cached_flag(tid, key)
        if found:
            return dict(cached) if cached else None
    sql_q = (
        'SELECT flag_key, is_enabled, rollout_pct, description, config_json, updated_by, updated_at '
        'FROM public.feature_flags WHERE tenant_id = %s AND flag_key = %s;'
    )
    if cur is not None:
        cur.execute(sql_q, (tid, key))
        row = cur.fetchone()
    else:
        with get_db_cursor(commit=False, tenant_id=tid) as local_cur:
            local_cur.execute(sql_q, (tid, key))
            row = local_cur.fetchone()
    rec = dict(row) if row else None
    if cur is None:
        _put_cached_flag(tid, key, rec)
    return dict(rec) if rec else None


def is_feature_enabled(
    tenant_id: str,
    flag_key: str,
    *,
    subject_key: str = None,
    default: bool = False,
    use_cache: bool = True,
    cur=None,
) -> bool:
    """Evaluates a tenant-scoped feature flag with TTL cache and percentage rollout."""
    rec = get_feature_flag(tenant_id, flag_key, use_cache=use_cache, cur=cur)
    if not rec:
        return bool(default)
    if not bool(rec.get('is_enabled')):
        return False
    return _within_rollout(str(tenant_id).strip(), rec['flag_key'], int(rec.get('rollout_pct', 100)), subject_key)


def set_feature_flag(
    tenant_id: str,
    flag_key: str,
    is_enabled: bool,
    *,
    rollout_pct: int = 100,
    description: str = '',
    config: dict = None,
    updated_by: str = None,
    cur=None,
) -> dict:
    """Upserts a tenant feature flag and immediately invalidates its cache entry."""
    tid = _require_tenant(tenant_id)
    key = _normalize_flag_key(flag_key)
    pct = int(rollout_pct)
    if pct < 0 or pct > 100:
        raise ValueError('rollout_pct must be between 0 and 100')
    cfg_json = json.dumps(config or {}, ensure_ascii=False)
    sql_q = (
        'INSERT INTO public.feature_flags (tenant_id, flag_key, is_enabled, rollout_pct, description, config_json, updated_by) '
        'VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s) '
        'ON CONFLICT (tenant_id, flag_key) DO UPDATE SET '
        'is_enabled = EXCLUDED.is_enabled, rollout_pct = EXCLUDED.rollout_pct, '
        'description = EXCLUDED.description, config_json = EXCLUDED.config_json, '
        'updated_by = EXCLUDED.updated_by, updated_at = CURRENT_TIMESTAMP '
        'RETURNING flag_key, is_enabled, rollout_pct, description, config_json, updated_by, updated_at;'
    )
    params = (tid, key, bool(is_enabled), pct, str(description or ''), cfg_json, updated_by)
    if cur is not None:
        cur.execute(sql_q, params)
        rec = dict(cur.fetchone())
    else:
        with get_db_cursor(commit=True, tenant_id=tid) as local_cur:
            local_cur.execute(sql_q, params)
            rec = dict(local_cur.fetchone())
    invalidate_flag_cache(tenant_id=tid, flag_key=key)
    return rec


def list_feature_flags(tenant_id: str, *, cur=None) -> list:
    tid = _require_tenant(tenant_id)
    sql_q = (
        'SELECT flag_key, is_enabled, rollout_pct, description, config_json, updated_by, updated_at '
        'FROM public.feature_flags WHERE tenant_id = %s ORDER BY flag_key ASC;'
    )
    if cur is not None:
        cur.execute(sql_q, (tid,))
        return [dict(r) for r in (cur.fetchall() or [])]
    with get_db_cursor(commit=False, tenant_id=tid) as local_cur:
        local_cur.execute(sql_q, (tid,))
        return [dict(r) for r in (local_cur.fetchall() or [])]
