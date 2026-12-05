# services/pg/pg_user_lookup.py
# Lightweight User ID/Username Lookup Helper (Zero-Cycle Leaf Module)


def lookup_user_id(cur, raw_user, fallback_first=False):
    """Resolves a user UUID/ID from an id or username hint; optionally falls back to first user."""
    val = str(raw_user or "").strip()
    if val:
        cur.execute("SELECT id FROM public.users WHERE id = %s OR username = %s LIMIT 1;", (val, val))
        row = cur.fetchone()
        if row:
            return row["id"]
    if fallback_first:
        cur.execute("SELECT id FROM public.users ORDER BY id ASC LIMIT 1;")
        first_u = cur.fetchone()
        return first_u["id"] if first_u else None
    return None
