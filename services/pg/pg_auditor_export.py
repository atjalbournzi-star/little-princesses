# services/pg/pg_auditor_export.py
# External Auditor SAF-T Style Package Builder (Formula-Injection Safe CSV/JSON + SHA-256 Manifest)

import csv
import datetime
import hashlib
import io
import json
import zipfile
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, today_str
from .pg_audit_chain import verify_audit_chain_integrity, _resolve_tenant_id
from .pg_financial_reports import get_trial_balance_pg

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_csv_cell(val):
    if val is None:
        return ""
    if isinstance(val, (int, float, Decimal, bool)):
        return str(val)
    text = json.dumps(val, ensure_ascii=False, sort_keys=True, default=str) if isinstance(val, (dict, list)) else str(val)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def _rows_to_safe_csv(columns, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    for r in rows:
        writer.writerow([_sanitize_csv_cell(r.get(col)) for col in columns])
    return buf.getvalue()


def _sha256_text(text):
    raw = text.encode("utf-8")
    return hashlib.sha256(raw).hexdigest(), len(raw)


def _normalize_period(start_date, end_date):
    end_d = clean_str(end_date or "") or today_str()
    start_d = clean_str(start_date or "") or f"{end_d[:4]}-01-01"
    try:
        d1 = datetime.date.fromisoformat(start_d[:10])
        d2 = datetime.date.fromisoformat(end_d[:10])
    except ValueError:
        raise ValueError("صيغة التاريخ غير صالحة؛ المطلوب YYYY-MM-DD")
    if d1 > d2:
        raise ValueError("تاريخ البداية (start_date) لا يمكن أن يكون بعد تاريخ النهاية (end_date)")
    return d1.isoformat(), d2.isoformat()


def _fetch_period_datasets(cur, tid, start_d, end_d):
    cur.execute(
        "SELECT id, account_code, account_name, account_name_en, account_type, account_category, "
        "parent_account_id, level, is_group, is_postable, is_active, normal_balance, currency, "
        "opening_balance, current_balance FROM public.chart_of_accounts ORDER BY account_code ASC, id ASC;"
    )
    coa = [dict(r) for r in (cur.fetchall() or [])]

    cur.execute(
        "SELECT id, entry_no, entry_date, description, debit_account_id, credit_account_id, "
        "amount, base_amount, currency, exchange_rate, ref_type, ref_id, status, notes, created_by, created_at "
        "FROM public.journal_entries "
        "WHERE entry_date >= %s::date AND entry_date <= %s::date "
        "ORDER BY entry_date ASC, id ASC;",
        (start_d, end_d),
    )
    jes = [dict(r) for r in (cur.fetchall() or [])]

    cur.execute(
        "SELECT l.id, l.entry_id, j.entry_no, j.entry_date, l.account_id, l.line_description, "
        "l.debit, l.credit, l.debit_base, l.credit_base "
        "FROM public.journal_entry_lines l "
        "JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no) "
        "WHERE j.entry_date >= %s::date AND j.entry_date <= %s::date "
        "ORDER BY j.entry_date ASC, l.entry_id ASC, l.id ASC;",
        (start_d, end_d),
    )
    jlines = [dict(r) for r in (cur.fetchall() or [])]

    cur.execute(
        "SELECT id, chain_seq, prev_hash, row_hash, entity_type, entity_id, action, "
        "user_id, user_name, document_no, details, ip_address, old_values, new_values, created_at "
        "FROM public.audit_logs "
        "WHERE tenant_id = %s AND created_at::date >= %s::date AND created_at::date <= %s::date "
        "ORDER BY chain_seq ASC NULLS FIRST, id ASC;",
        (tid, start_d, end_d),
    )
    audits = [dict(r) for r in (cur.fetchall() or [])]
    return coa, jes, jlines, audits


def build_auditor_package(start_date=None, end_date=None, cur=None, tenant_id=None):
    """Builds a tamper-evident external auditor export package with SHA-256 signed manifest.json."""
    start_d, end_d = _normalize_period(start_date, end_date)

    def _run(c):
        tid = _resolve_tenant_id(c, tenant_id)
        chain_status = verify_audit_chain_integrity(cur=c, tenant_id=tid)
        coa, jes, jlines, audits = _fetch_period_datasets(c, tid, start_d, end_d)
        return tid, chain_status, coa, jes, jlines, audits

    if cur is not None:
        tid, chain_status, coa, jes, jlines, audits = _run(cur)
    else:
        with get_db_cursor(commit=False) as c:
            tid, chain_status, coa, jes, jlines, audits = _run(c)

    trial_bal = get_trial_balance_pg({"start_date": start_d, "end_date": end_d})
    files = {
        "chart_of_accounts.csv": _rows_to_safe_csv(
            ["id", "account_code", "account_name", "account_name_en", "account_type", "account_category",
             "parent_account_id", "level", "is_group", "is_postable", "is_active", "normal_balance",
             "currency", "opening_balance", "current_balance"],
            coa,
        ),
        "trial_balance.json": json.dumps(trial_bal, ensure_ascii=False, indent=2, sort_keys=True, default=str),
        "journal_entries.csv": _rows_to_safe_csv(
            ["id", "entry_no", "entry_date", "description", "debit_account_id", "credit_account_id",
             "amount", "base_amount", "currency", "exchange_rate", "ref_type", "ref_id",
             "status", "notes", "created_by", "created_at"],
            jes,
        ),
        "journal_entry_lines.csv": _rows_to_safe_csv(
            ["id", "entry_id", "entry_no", "entry_date", "account_id", "line_description",
             "debit", "credit", "debit_base", "credit_base"],
            jlines,
        ),
        "audit_logs_chain.csv": _rows_to_safe_csv(
            ["id", "chain_seq", "prev_hash", "row_hash", "entity_type", "entity_id", "action",
             "user_id", "user_name", "document_no", "details", "ip_address", "old_values", "new_values", "created_at"],
            audits,
        ),
        "chain_verification.json": json.dumps(chain_status, ensure_ascii=False, indent=2, sort_keys=True, default=str),
    }

    row_counts = {
        "chart_of_accounts.csv": len(coa),
        "trial_balance.json": len(trial_bal.get("rows") or []),
        "journal_entries.csv": len(jes),
        "journal_entry_lines.csv": len(jlines),
        "audit_logs_chain.csv": len(audits),
        "chain_verification.json": chain_status.get("checked_count", 0),
    }

    manifest_files = []
    digest_lines = []
    for fname in sorted(files.keys()):
        sha, sz = _sha256_text(files[fname])
        manifest_files.append({"filename": fname, "sha256": sha, "size_bytes": sz, "row_count": row_counts[fname]})
        digest_lines.append(f"{fname}:{sha}")

    pkg_sha = hashlib.sha256("\n".join(digest_lines).encode("utf-8")).hexdigest()
    manifest = {
        "schema_version": "LP-SAFT-AUD2-1.0",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tenant_id": tid,
        "period": {"start_date": start_d, "end_date": end_d},
        "chain_integrity_valid": bool(chain_status.get("valid")),
        "chain_head_seq": chain_status.get("head_seq"),
        "chain_head_hash": chain_status.get("head_hash"),
        "trial_balance_balanced": bool(trial_bal.get("is_balanced")),
        "files": manifest_files,
        "package_sha256": pkg_sha,
    }
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
    return {"manifest": manifest, "files": files}


def build_auditor_package_zip(start_date=None, end_date=None, cur=None, tenant_id=None):
    """Packs the signed external auditor package into an in-memory ZIP archive."""
    pkg = build_auditor_package(start_date=start_date, end_date=end_date, cur=cur, tenant_id=tenant_id)
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(pkg["files"].keys()):
            zf.writestr(fname, pkg["files"][fname].encode("utf-8"))
    mem.seek(0)
    per = pkg["manifest"]["period"]
    dl_name = f"lp_auditor_package_{pkg['manifest']['tenant_id']}_{per['start_date']}_{per['end_date']}.zip"
    return mem, dl_name, pkg["manifest"]
