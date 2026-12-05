# services/security/rate_limiter.py
# In-Memory Sliding-Window Brute-Force & Login Rate Limiter (Thread-Safe, Zero DB Pollution)
# Architectural Standards: Strictly <= 220 lines per file

import os
import threading
import time
from collections import deque

_LOCK = threading.Lock()
_PAIR_HITS = {}   # (ip, username_lower) -> deque[float]
_IP_HITS = {}     # ip -> deque[float]
_PAIR_LOCKS = {}  # (ip, username_lower) -> unlock_ts
_IP_LOCKS = {}    # ip -> unlock_ts


def _env_int(name: str, default: int) -> int:
    try:
        val = int(str(os.environ.get(name, '')).strip() or default)
        return val if val > 0 else default
    except Exception:
        return default


def get_login_rate_limits() -> dict:
    return {
        'pair_max': _env_int('LOGIN_RATE_MAX_ATTEMPTS', 5),
        'ip_max': _env_int('LOGIN_IP_MAX_ATTEMPTS', 20),
        'window_sec': _env_int('LOGIN_RATE_WINDOW_SEC', 300),
        'lockout_sec': _env_int('LOGIN_LOCKOUT_SEC', 300),
    }


def _prune(dq: deque, cutoff: float):
    while dq and dq[0] <= cutoff:
        dq.popleft()


def _norm_key(ip_addr: str, username: str):
    ip = str(ip_addr or '127.0.0.1').strip() or '127.0.0.1'
    user = str(username or '').strip().lower()
    return ip, (ip, user)


def check_login_rate_limit(ip_addr: str, username: str):
    """Returns (allowed: bool, retry_after_seconds: int)."""
    now = time.monotonic()
    ip, pair = _norm_key(ip_addr, username)
    with _LOCK:
        rem = 0
        for store, key in ((_PAIR_LOCKS, pair), (_IP_LOCKS, ip)):
            until = store.get(key)
            if until is not None:
                if until > now:
                    rem = max(rem, int(until - now) + 1)
                else:
                    store.pop(key, None)
        if rem > 0:
            return False, rem
        return True, 0


def record_login_failure(ip_addr: str, username: str) -> int:
    """Records a failed login attempt; returns lockout Retry-After if threshold tripped, else 0."""
    cfg = get_login_rate_limits()
    now = time.monotonic()
    cutoff = now - cfg['window_sec']
    ip, pair = _norm_key(ip_addr, username)
    retry_after = 0
    with _LOCK:
        p_dq = _PAIR_HITS.setdefault(pair, deque())
        _prune(p_dq, cutoff)
        p_dq.append(now)
        if len(p_dq) >= cfg['pair_max']:
            _PAIR_LOCKS[pair] = now + cfg['lockout_sec']
            p_dq.clear()
            retry_after = max(retry_after, cfg['lockout_sec'])

        i_dq = _IP_HITS.setdefault(ip, deque())
        _prune(i_dq, cutoff)
        i_dq.append(now)
        if len(i_dq) >= cfg['ip_max']:
            _IP_LOCKS[ip] = now + cfg['lockout_sec']
            i_dq.clear()
            retry_after = max(retry_after, cfg['lockout_sec'])
    return retry_after


def reset_login_rate_limit(ip_addr: str, username: str):
    """Clears per-(ip, username) failure history after a successful authentication."""
    _, pair = _norm_key(ip_addr, username)
    with _LOCK:
        _PAIR_HITS.pop(pair, None)
        _PAIR_LOCKS.pop(pair, None)


def clear_all_rate_limits():
    """Resets all in-memory rate-limit counters (for deterministic security tests)."""
    with _LOCK:
        _PAIR_HITS.clear()
        _IP_HITS.clear()
        _PAIR_LOCKS.clear()
        _IP_LOCKS.clear()
