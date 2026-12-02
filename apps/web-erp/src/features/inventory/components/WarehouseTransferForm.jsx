import React from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';

// src/features/inventory/components/WarehouseTransferForm.jsx
// نموذج مناقلة المخزون بين الفروع والمستودعات (مشترك بين النافذة الفردية ومركز العمليات)

export function WarehouseTransferForm({
  inventory = [],
  transferringItem,
  onSelectTransferItem,
  transferFrom,
  setTransferFrom,
  transferTo,
  setTransferTo,
  transferQty,
  setTransferQty,
  transferNotes,
  setTransferNotes,
  isSubmittingTransfer,
  onSubmit,
  onCancel,
}) {
  const u = inventoryUtils || {};
  const [warehouses, setWarehouses] = React.useState(() => (Array.isArray(u.WAREHOUSES) ? [...u.WAREHOUSES] : []));

  React.useEffect(() => {
    if (!transferringItem) return;
    if (Array.isArray(u.WAREHOUSES) && u.WAREHOUSES.length > 0) {
      setWarehouses([...u.WAREHOUSES]);
    } else if (u.refreshWarehouses) {
      u.refreshWarehouses().then((list) => {
        if (Array.isArray(list)) setWarehouses([...list]);
      });
    }
  }, [transferringItem]);

  if (!transferringItem) {
    return (
      <div className="p-6 text-center text-xs font-semibold" style={{ color: 'var(--lp-ws-text-muted)' }}>
        لا توجد أصناف مسجلة في المخزون لإجراء مناقلة حالياً.
      </div>
    );
  }

  const getItemName = u.getItemName || ((i) => i?.item_name || i?.name || '');
  const getItemQty = u.getItemQty || ((i) => parseFloat(i?.qty || i?.quantity || 0) || 0);
  const getItemAvail = u.getItemAvailableTotal || getItemQty;
  const getItemUnit = u.getItemUnit || ((i) => i?.unit || 'متر');
  const getWhStock = u.getItemWarehouseStock || ((i) => getItemQty(i));

  const itemsList = Array.isArray(inventory) && inventory.length > 0 ? inventory : [transferringItem];
  const unit = getItemUnit(transferringItem);
  const curQty = getWhStock(transferringItem, transferFrom);
  const totalAvail = getItemAvail(transferringItem);
  const parsedQty = parseFloat(transferQty) || 0;
  const isInvalidQty = parsedQty <= 0 || parsedQty > curQty;
  const isSameWh = Boolean(transferFrom && transferTo && transferFrom === transferTo);
  const canSubmit = !isSubmittingTransfer && Boolean(transferFrom) && Boolean(transferTo) && !isSameWh && curQty > 0 && !isInvalidQty;

  const boxStyle = { backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)' };
  const inputStyle = { backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)' };

  return (
    <form onSubmit={onSubmit} className="p-5 space-y-4 text-xs" dir="rtl">
      <div className="p-3 rounded-xl border space-y-2.5" style={boxStyle}>
        <div>
          <label className="block text-[11px] font-bold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>
            الصنف المراد نقله:
          </label>
          <select
            value={String(transferringItem.id || '')}
            onChange={(e) => onSelectTransferItem && onSelectTransferItem(e.target.value)}
            className="w-full h-10 px-3 rounded-xl border text-xs font-bold outline-none"
            style={inputStyle}
          >
            {itemsList.map((it) => {
              const iName = getItemName(it);
              const iCode = it.item_code || it.code || it.id || '';
              const iUnit = getItemUnit(it);
              const iAvail = getItemAvail(it);
              return (
                <option key={it.id} value={String(it.id)}>
                  {iName} ({iCode}) — {iUnit} — المتاح: {iAvail}
                </option>
              );
            })}
          </select>
        </div>

        <div className="flex items-center justify-between pt-1.5 border-t" style={{ borderColor: 'var(--lp-ws-border)' }}>
          <span className="text-[11px]" style={{ color: 'var(--lp-ws-text-muted)' }}>
            إجمالي رصيد الصنف:{' '}
            <strong className="font-mono tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>
              {totalAvail} {unit}
            </strong>
          </span>
          <div>
            <span className="text-[11px] ml-1.5" style={{ color: 'var(--lp-ws-text-muted)' }}>
              المتاح في مستودع المصدر:
            </span>
            <span
              className="font-mono font-extrabold text-sm tabular-nums"
              style={{ color: curQty > 0 ? 'var(--lp-ws-medallion-fg)' : 'var(--lp-ws-danger)' }}
            >
              {curQty} {unit}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
            من مستودع (المصدر):
          </label>
          <select
            value={transferFrom}
            onChange={(e) => setTransferFrom(e.target.value)}
            className="w-full h-10 px-3 rounded-xl border text-xs font-semibold outline-none"
            style={inputStyle}
          >
            {warehouses.map((w) => {
              const wid = w.id || w.code;
              const wStock = getWhStock(transferringItem, wid);
              return (
                <option key={wid} value={wid}>
                  {w.name} ({w.code || wid}) — {wStock} {unit}
                </option>
              );
            })}
          </select>
        </div>

        <div>
          <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
            إلى مستودع (الوجهة):
          </label>
          <select
            value={transferTo}
            onChange={(e) => setTransferTo(e.target.value)}
            className="w-full h-10 px-3 rounded-xl border text-xs font-semibold outline-none"
            style={inputStyle}
          >
            {warehouses.map((w) => {
              const wid = w.id || w.code;
              return (
                <option key={wid} value={wid} disabled={wid === transferFrom}>
                  {w.name} ({w.code || wid})
                </option>
              );
            })}
          </select>
        </div>
      </div>

      <div>
        <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
          الكمية المنقولة ({unit}) *:
        </label>
        <input
          type="number"
          step="any"
          min="0.01"
          max={curQty > 0 ? curQty : undefined}
          required
          value={transferQty}
          onChange={(e) => setTransferQty(e.target.value)}
          className="w-full h-10 px-3.5 rounded-xl border text-xs font-mono font-bold tabular-nums outline-none"
          style={inputStyle}
        />
        {curQty <= 0 && (
          <p className="mt-1 text-[11px] font-bold" style={{ color: 'var(--lp-ws-danger)' }}>
            لا يوجد رصيد متاح لهذا الصنف في مستودع المصدر المختار.
          </p>
        )}
        {curQty > 0 && parsedQty > curQty && (
          <p className="mt-1 text-[11px] font-bold" style={{ color: 'var(--lp-ws-danger)' }}>
            الكمية المطلوبة ({parsedQty}) تتجاوز المتاح ({curQty} {unit}).
          </p>
        )}
      </div>

      <div>
        <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
          ملاحظات ورقم إذن المناقلة:
        </label>
        <input
          type="text"
          value={transferNotes}
          onChange={(e) => setTransferNotes(e.target.value)}
          className="w-full h-10 px-3.5 rounded-xl border text-xs font-medium outline-none"
          style={inputStyle}
        />
      </div>

      <div className="flex items-center justify-end gap-2.5 pt-3 border-t" style={{ borderColor: 'var(--lp-ws-border)' }}>
        <button
          type="button"
          onClick={onCancel}
          className="px-5 py-2.5 rounded-xl border font-bold text-xs cursor-pointer"
          style={{ borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)', backgroundColor: 'var(--lp-ws-surface-muted)' }}
        >
          إلغاء
        </button>
        <button
          type="submit"
          disabled={!canSubmit}
          className="lp-brand-cta px-6 py-2.5 rounded-xl font-extrabold text-xs shadow-xs transition flex items-center gap-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <span>{isSubmittingTransfer ? 'جارٍ تحويل المخزون...' : 'تأكيد وإتمام المناقلة'}</span>
        </button>
      </div>
    </form>
  );
}

export default WarehouseTransferForm;
