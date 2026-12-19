# services/pg/pg_shipping_cod_accounting.py
# Wave ECO1B: COD Clearing, RTO Accounting/Restock & Batch Settlement GL Posting (<= 200L)

from contextlib import nullcontext
from decimal import ROUND_HALF_UP, Decimal

from services.security import assert_period_open

from .coa_guards import assert_postable_account
from .db_pool import generate_id, get_db_cursor, today_str
from .decimal_math import DEC_0, to_dec
from .journal_lines_helper import post_journal_entry_atomic
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_inventory_tx_helper import record_inventory_tx
from .pg_sequences import get_next_sequence_number
from .pg_shipping_cod import _Q2, _dec2, resolve_carrier_accounts

_RATE_ONE = Decimal("1.000000")

def _resolve_actor_fk(cur, actor: str | None) -> str | None:
    key = str(actor or "").strip()
    if not key:
        return None
    cur.execute("SELECT id FROM public.users WHERE id = %s OR username = %s LIMIT 1;", (key, key))
    row = cur.fetchone()
    return row["id"] if row else None



def post_cod_delivery_clearing(cur, tenant_id: str, shipment: dict, carrier: dict, actor: str | None = None) -> str | None:
    cod_amt = to_dec(shipment["cod_amount"])
    if not shipment["is_cod"] or cod_amt <= DEC_0 or shipment.get("cod_journal_entry_id"):
        return shipment.get("cod_journal_entry_id")
    j_date = today_str()
    assert_period_open(cur, j_date)
    accs = resolve_carrier_accounts(cur, carrier, shipment["currency"])
    jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
    desc = f"ترحيل ذمة COD لشركة الشحن ({carrier['code']}) - شحنة {shipment['tracking_no']}"
    lines = [
        (accs["cod_clearing"], f"مدين وسيط COD - {shipment['tracking_no']}", cod_amt, DEC_0, cod_amt, DEC_0),
        (accs["ar"], f"إقفال ذمة العميلة بالتحصيل - {shipment['order_id']}", DEC_0, cod_amt, DEC_0, cod_amt),
    ]
    jv_id = post_journal_entry_atomic(
        cur, entry_no=jv_no, entry_date=j_date, description=desc,
        debit_account_id=accs["cod_clearing"], credit_account_id=accs["ar"],
        amount=cod_amt, total_amount=cod_amt, base_amount=cod_amt,
        ref_type="SHIPMENT_COD", ref_id=str(shipment["id"]),
        currency=shipment["currency"], exchange_rate=_RATE_ONE, created_by=_resolve_actor_fk(cur, actor), lines=lines,
    )
    refresh_chart_balances_atomic(cur)
    cur.execute(
        "UPDATE public.shipments SET cod_collected_at=CURRENT_TIMESTAMP, cod_journal_entry_id=%s, updated_at=CURRENT_TIMESTAMP WHERE tenant_id=%s AND id=%s;",
        (jv_id, tenant_id, shipment["id"]),
    )
    return jv_id


def post_rto_accounting_and_restock(cur, tenant_id: str, shipment: dict, carrier: dict, payload: dict, actor: str | None = None) -> dict:
    rto_fee = to_dec(payload.get("rto_fee") if payload.get("rto_fee") not in (None, "") else shipment["rto_fee"])
    jv_id = shipment.get("rto_journal_entry_id")
    if rto_fee > DEC_0 and not jv_id:
        j_date = today_str()
        assert_period_open(cur, j_date)
        accs = resolve_carrier_accounts(cur, carrier, shipment["currency"])
        ap_acc = assert_postable_account(cur, "201", shipment["currency"])
        jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
        desc = f"تكلفة شحن مرتجع RTO - شحنة {shipment['tracking_no']}"
        lines = [
            (accs["shipping_expense"], desc, rto_fee, DEC_0, rto_fee, DEC_0),
            (ap_acc, f"مستحق شركة الشحن عن المرتجع - {carrier['code']}", DEC_0, rto_fee, DEC_0, rto_fee),
        ]
        jv_id = post_journal_entry_atomic(
            cur, entry_no=jv_no, entry_date=j_date, description=desc,
            debit_account_id=accs["shipping_expense"], credit_account_id=ap_acc,
            amount=rto_fee, total_amount=rto_fee, base_amount=rto_fee,
            ref_type="SHIPMENT_RTO", ref_id=str(shipment["id"]),
            currency=shipment["currency"], exchange_rate=_RATE_ONE, created_by=_resolve_actor_fk(cur, actor), lines=lines,
        )
        refresh_chart_balances_atomic(cur)
    restock_tx_id = None
    inv_id, wh_id = payload.get("inventory_id"), payload.get("warehouse_id")
    qty = _dec2(payload.get("restock_qty"), "0")
    if shipment.get("garment_type") == "ready" and inv_id and wh_id and qty > DEC_0:
        cur.execute("UPDATE public.inventory SET quantity = COALESCE(quantity, 0) + %s WHERE id = %s;", (qty, inv_id))
        restock_tx_id = record_inventory_tx(
            cur, inventory_id=inv_id, warehouse_id=wh_id, transaction_type="RTO_RETURN",
            quantity=qty, unit_cost=_dec2(payload.get("unit_cost"), "0"),
            reference_type="SHIPMENT_RTO", reference_id=str(shipment["id"]),
            notes=f"RTO restock {shipment['tracking_no']}", created_by=_resolve_actor_fk(cur, actor),
        )
    cn_ref = str(payload.get("credit_note_id") or "").strip() or None
    cur.execute(
        "UPDATE public.shipments SET rto_journal_entry_id=COALESCE(%s, rto_journal_entry_id), "
        "credit_note_id=COALESCE(%s, credit_note_id), updated_at=CURRENT_TIMESTAMP WHERE tenant_id=%s AND id=%s;",
        (jv_id, cn_ref, tenant_id, shipment["id"]),
    )
    return {"rto_journal_entry_id": jv_id, "restock_tx_id": restock_tx_id, "deposit_retained": shipment.get("garment_type") == "atelier"}


def settle_cod_batch(tenant_id: str, payload: dict, *, actor: str | None = None, cur=None) -> dict:
    """Locks shipments ascending by ID, creates COD batch & posts one balanced compound GL entry."""
    carrier_id = int(payload.get("carrier_id") or 0)
    bank_ref = str(payload.get("bank_account_id") or "102.01").strip()
    ids = sorted({int(x) for x in (payload.get("shipment_ids") or []) if int(x) > 0})
    if carrier_id <= 0 or not ids:
        raise ValueError("carrier_id and non-empty shipment_ids are required.")
    s_date = str(payload.get("settlement_date") or today_str()).strip()
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        assert_period_open(c, s_date)
        c.execute("SELECT * FROM public.shipping_carriers WHERE tenant_id=%s AND id=%s FOR UPDATE;", (tenant_id, carrier_id))
        car = c.fetchone()
        if not car:
            raise ValueError(f"Carrier {carrier_id} not found.")
        c.execute(
            "SELECT * FROM public.shipments WHERE tenant_id=%s AND carrier_id=%s AND id = ANY(%s) ORDER BY id ASC FOR UPDATE;",
            (tenant_id, carrier_id, ids),
        )
        rows = [dict(r) for r in c.fetchall()]
        if len(rows) != len(ids):
            raise ValueError("One or more shipment_ids do not belong to carrier/tenant.")
        for r in rows:
            if r["status"] != "DELIVERED" or not r["is_cod"] or r["settled_at"] is not None:
                raise ValueError(f"Shipment {r['tracking_no']} is not eligible for COD settlement.")
        tot_cod = sum((to_dec(r["cod_amount"]) for r in rows), DEC_0).quantize(_Q2, rounding=ROUND_HALF_UP)
        tot_fee = sum((to_dec(r["shipping_fee"]) for r in rows), DEC_0).quantize(_Q2, rounding=ROUND_HALF_UP)
        net_bank = (tot_cod - tot_fee).quantize(_Q2, rounding=ROUND_HALF_UP)
        if tot_cod <= DEC_0 or net_bank < DEC_0:
            raise ValueError("Invalid COD batch totals (net_bank must be >= 0 and total_cod > 0).")
        curr = rows[0]["currency"]
        accs = resolve_carrier_accounts(c, dict(car), curr)
        bank_acc = assert_postable_account(c, bank_ref, curr)
        batch_no = str(payload.get("batch_no") or generate_id("CODB")).strip()
        jv_no = get_next_sequence_number(c, "JV", fallback_prefix="JV-")
        desc = f"تسوية دفعة COD ({batch_no}) - {car['name_ar']} ({len(rows)} شحنات)"
        lines = [(bank_acc, f"صافي تحويل البنك - {batch_no}", net_bank, DEC_0, net_bank, DEC_0)]
        if tot_fee > DEC_0:
            lines.append((accs["shipping_expense"], f"رسوم الشحن المخصومة - {batch_no}", tot_fee, DEC_0, tot_fee, DEC_0))
        lines.append((accs["cod_clearing"], f"إقفال وسيط COD - {batch_no}", DEC_0, tot_cod, DEC_0, tot_cod))
        jv_id = post_journal_entry_atomic(
            c, entry_no=jv_no, entry_date=s_date, description=desc,
            debit_account_id=bank_acc, credit_account_id=accs["cod_clearing"],
            amount=tot_cod, total_amount=tot_cod, base_amount=tot_cod,
            ref_type="COD_BATCH", ref_id=batch_no, currency=curr, exchange_rate=_RATE_ONE,
            created_by=_resolve_actor_fk(cur, actor), lines=lines,
        )
        refresh_chart_balances_atomic(c)
        c.execute(
            "INSERT INTO public.cod_settlement_batches ("
            "tenant_id, batch_no, carrier_id, settlement_date, bank_account_id, currency, "
            "shipment_count, total_cod_collected, total_shipping_fees, net_bank_amount, journal_entry_id, bank_reference, created_by"
            ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *;",
            (tenant_id, batch_no, carrier_id, s_date, bank_acc, curr, len(rows), tot_cod, tot_fee, net_bank, jv_id, payload.get("bank_reference"), actor),
        )
        batch = dict(c.fetchone())
        c.execute(
            "UPDATE public.shipments SET settled_at=CURRENT_TIMESTAMP, settlement_batch_id=%s, updated_at=CURRENT_TIMESTAMP "
            "WHERE tenant_id=%s AND id = ANY(%s);",
            (batch["id"], tenant_id, ids),
        )
        for k in ("total_cod_collected", "total_shipping_fees", "net_bank_amount"):
            batch[k] = str(batch[k])
        return batch
