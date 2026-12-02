import React from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/inventory/components/StockAdjustmentForm.jsx
// نموذج تسوية فروقات الجرد وتالف الأقمشة وتوليد القيود المحاسبية التلقائية

export function StockAdjustmentForm({
  adjustingItem,
  inventory = [],
  showItemSelector = false,
  onSelectAdjustItem,
  adjustType,
  setAdjustType,
  adjustWarehouseId,
  setAdjustWarehouseId,
  adjustQty,
  setAdjustQty,
  adjustReason,
  setAdjustReason,
  isSubmittingAdjust,
  onSubmit,
  onCancel,
  currencyDisplay,
}) {
  const u = inventoryUtils || {};
  const resolvedCurr = currencyDisplay || CurrencyService.getActiveCurrencyDef()?.display || '';
  const [warehouses, setWarehouses] = React.useState(() => (Array.isArray(u.WAREHOUSES) ? [...u.WAREHOUSES] : []));

  React.useEffect(() => {
    if (!adjustingItem) return;
    if (Array.isArray(u.WAREHOUSES) && u.WAREHOUSES.length > 0) {
      setWarehouses([...u.WAREHOUSES]);
    } else if (u.refreshWarehouses) {
      u.refreshWarehouses().then((list) => {
        if (Array.isArray(list)) setWarehouses([...list]);
      });
    }
  }, [adjustingItem]);

  if (!adjustingItem) {
    return (
      <div className="p-4 rounded-xl border text-center text-xs font-semibold" style={{ borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}>
        لا توجد أصناف مسجلة لإجراء تسوية جردية حالياً.
      </div>
    );
  }

  const getItemName = u.getItemName || ((i) => i?.item_name || i?.name || '');
  const getItemQty = u.getItemQty || ((i) => parseFloat(i?.qty || i?.quantity || 0) || 0);
  const getItemCost = u.getItemCost || ((i) => parseFloat(i?.unit_cost || i?.cost || 0) || 0);
  const getItemUnit = u.getItemUnit || ((i) => i?.unit || 'متر');
  const getWhStock = u.getItemWarehouseStock || ((i) => getItemQty(i));

  const itemsList = Array.isArray(inventory) && inventory.length > 0 ? inventory : [adjustingItem];
  const curCost = getItemCost(adjustingItem);
  const vQty = parseFloat(adjustQty) || 0;
  const accountingVal = vQty * curCost;
  const whQty = adjustWarehouseId ? getWhStock(adjustingItem, adjustWarehouseId) : getItemQty(adjustingItem);
  const selectedWhObj = warehouses.find((w) => (w.id || w.code) === adjustWarehouseId);
  const selectedWhLabel = selectedWhObj ? `${selectedWhObj.name} (${selectedWhObj.code || selectedWhObj.id})` : (adjustWarehouseId || 'غير محدد');
  const unit = getItemUnit(adjustingItem);
  const exceedsWh = adjustType === 'wastage' && vQty > whQty;

  const boxStyle = { backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)' };
  const inputStyle = { backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)' };

  return (
    <form onSubmit={onSubmit} className="space-y-3.5 text-xs" dir="rtl">
      <div className="p-3 rounded-xl border space-y-2" style={boxStyle}>
        {showItemSelector && (
          <div>
            <label className="block text-[11px] font-bold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>
              الصنف المستهدف للتسوية:
            </label>
            <select
              value={String(adjustingItem.id || '')}
              onChange={(e) => onSelectAdjustItem && onSelectAdjustItem(e.target.value)}
              className="w-full h-9 px-3 rounded-xl border text-xs font-bold outline-none"
              style={inputStyle}
            >
              {itemsList.map((it) => (
                <option key={it.id} value={String(it.id)}>
                  {getItemName(it)} ({it.item_code || it.code || it.id || ''}) — {getItemQty(it)} {getItemUnit(it)}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="flex items-center justify-between gap-2">
          <div>
            <span className="text-[11px] block" style={{ color: 'var(--lp-ws-text-muted)' }}>الصنف المستهدف:</span>
            <span className="font-bold text-sm" style={{ color: 'var(--lp-ws-text)' }}>{getItemName(adjustingItem)}</span>
            <span className="text-[10.5px] font-semibold block mt-0.5" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
              المستودع: {selectedWhLabel}
            </span>
          </div>
          <div className="text-left">
            <span className="text-[11px] block" style={{ color: 'var(--lp-ws-text-muted)' }}>الرصيد المتاح بالمستودع:</span>
            <span className="font-mono font-extrabold text-sm tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
              {whQty} {unit}
            </span>
            <span className="text-[10px] font-mono block tabular-nums" style={{ color: 'var(--lp-ws-text-muted)' }}>
              الإجمالي: {getItemQty(adjustingItem)} {unit}
            </span>
          </div>
        </div>
      </div>

      <div>
        <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
          المستودع المستهدف للتسوية *:
        </label>
        <select
          required
          value={adjustWarehouseId || ''}
          onChange={(e) => setAdjustWarehouseId && setAdjustWarehouseId(e.target.value)}
          className="w-full h-10 px-3 rounded-xl border text-xs font-semibold outline-none"
          style={inputStyle}
        >
          <option value="">-- اختر المستودع --</option>
          {warehouses.map((w) => {
            const wid = w.id || w.code;
            const wStock = getWhStock(adjustingItem, wid);
            return (
              <option key={wid} value={wid}>
                {w.name} ({w.code || wid}) — المتاح: {wStock} {unit}
              </option>
            );
          })}
        </select>
      </div>

      <div>
        <label className="block font-bold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>نوع التسوية الجردية:</label>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {[
            {
              key: 'wastage',
              title: 'إهلاك تالف / عجز جردي',
              desc: 'مدين: مصروف/تالف / دائن: مخزون المستودع',
              activeStyle: { backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-wedge-start)' },
            },
            {
              key: 'gain',
              title: 'تسوية فائض جردي',
              desc: 'مدين: مخزون المستودع / دائن: إيرادات/تسوية',
              activeStyle: { backgroundColor: 'var(--lp-ws-success-bg)', color: 'var(--lp-ws-success)', borderColor: 'var(--lp-ws-success-border)' },
            },
          ].map((opt) => (
            <button
              key={opt.key}
              type="button"
              onClick={() => setAdjustType(opt.key)}
              className="p-3 rounded-xl border text-right font-bold transition flex items-center gap-2 cursor-pointer"
              style={adjustType === opt.key ? opt.activeStyle : { backgroundColor: 'var(--lp-ws-surface)', color: 'var(--lp-ws-text-muted)', borderColor: 'var(--lp-ws-border)' }}
            >
              <div>
                <div className="text-xs">{opt.title}</div>
                <div className="text-[10px] font-normal opacity-80">{opt.desc}</div>
              </div>
            </button>
          ))}
        </div>
      </div>

      <div>
        <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>الكمية المراد تسويتها ({unit}) *:</label>
        <input
          type="number"
          step="0.01"
          min="0.01"
          max={adjustType === 'wastage' && whQty > 0 ? whQty : undefined}
          required
          value={adjustQty}
          onChange={(e) => setAdjustQty(e.target.value)}
          className="w-full h-10 px-3.5 rounded-xl border text-xs font-mono font-bold tabular-nums outline-none"
          style={inputStyle}
        />
        {exceedsWh && (
          <p className="mt-1 text-[11px] font-bold" style={{ color: 'var(--lp-ws-danger)' }}>
            الكمية المطلوبة ({vQty}) تتجاوز المتاح في المستودع ({whQty} {unit}).
          </p>
        )}
      </div>

      {vQty > 0 && (
        <div className="p-3 rounded-xl border flex items-center justify-between" style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', borderColor: 'var(--lp-ws-medallion-border)' }}>
          <span className="font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>القيمة المحاسبية للقيد:</span>
          <span dir="ltr" className="font-mono font-extrabold text-sm tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            {accountingVal.toLocaleString('en-US', { minimumFractionDigits: 2 })} {adjustingItem.currency || resolvedCurr}
          </span>
        </div>
      )}

      <div>
        <label className="block font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>سبب ومبرر التسوية الجردية:</label>
        <input type="text" value={adjustReason} onChange={(e) => setAdjustReason(e.target.value)} className="w-full h-10 px-3.5 rounded-xl border text-xs font-medium outline-none" style={inputStyle} />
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
          disabled={isSubmittingAdjust}
          className="lp-brand-cta px-6 py-2.5 rounded-xl font-extrabold text-xs shadow-xs transition flex items-center gap-2 cursor-pointer disabled:opacity-50"
        >
          <span>{isSubmittingAdjust ? 'جارٍ ترحيل القيد...' : 'اعتماد وترحيل القيد المحاسبي'}</span>
        </button>
      </div>
    </form>
  );
}

export default StockAdjustmentForm;
