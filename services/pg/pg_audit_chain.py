# services/pg/pg_audit_chain.py
# Cryptographic Audit Hash-Chain Integrity Verifier (<= 220 lines, Static SQL)

from .db_pool import get_db_cursor, clean_str

GENESIS_HASH = "0" * 64

_VERIFY_SQL = (
    "SELECT id, tenant_id, chain_seq, prev_hash, row_hash, "
    "public.fn_compute_audit_row_hash("
    "  tenant_id, chain_seq, prev_hash, id, entity_type, entity_id, action, "
    "  old_values, new_values, user_id, user_name, document_no, details, ip_address, created_at"
    ") AS computed_hash "
    "FROM public.audit_logs "
    "WHERE tenant_id = %s "
    "ORDER BY chain_seq ASC NULLS FIRST, id ASC;"
)


def _resolve_tenant_id(cur, tenant_id=None):
    tid = clean_str(tenant_id or "")
    if tid:
        return tid
    cur.execute("SELECT COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01') AS tid;")
    row = cur.fetchone()
    return clean_str((row or {}).get("tid")) or "TENANT-01"


def _evaluate_chain_rows(tid, rows):
    expected_seq = 1
    expected_prev = GENESIS_HASH
    for idx, r in enumerate(rows, 1):
        seq = r.get("chain_seq")
        prev_h = clean_str(r.get("prev_hash") or "")
        row_h = clean_str(r.get("row_hash") or "")
        comp_h = clean_str(r.get("computed_hash") or "")
        reason = None
        if seq is None or int(seq) != expected_seq:
            reason = f"chain_seq_mismatch (expected={expected_seq}, actual={seq})"
        elif prev_h != expected_prev:
            reason = "prev_hash_link_broken"
        elif not row_h or row_h != comp_h:
            reason = "row_hash_tampered"
        if reason:
            return {
                "valid": False,
                "tenant_id": tid,
                "checked_count": idx,
                "total_count": len(rows),
                "broken_at_id": r["id"],
                "broken_at_seq": seq,
                "reason": reason,
                "expected_prev_hash": expected_prev,
                "actual_prev_hash": prev_h,
                "expected_row_hash": comp_h,
                "actual_row_hash": row_h,
            }
        expected_prev = row_h
        expected_seq += 1

    return {
        "valid": True,
        "tenant_id": tid,
        "checked_count": len(rows),
        "total_count": len(rows),
        "broken_at_id": None,
        "broken_at_seq": None,
        "head_seq": expected_seq - 1,
        "head_hash": expected_prev if rows else GENESIS_HASH,
    }


def verify_audit_chain_integrity(cur=None, tenant_id=None):
    """Verifies the full cryptographic SHA-256 hash chain for a tenant and pinpoints any tampered row."""
    def _run(c):
        tid = _resolve_tenant_id(c, tenant_id)
        c.execute(_VERIFY_SQL, (tid,))
        rows = [dict(r) for r in (c.fetchall() or [])]
        return _evaluate_chain_rows(tid, rows)

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)
