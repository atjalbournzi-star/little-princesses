import { apiFetch } from '../../../services/api/apiClient.js';
import React from 'react';
import { getActiveInventory, setActiveInventory } from '../../../services/activeInventoryStore.js';
import { productUtils } from '../utils/productUtils.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

// src/features/products/components/ProductBomMatrix.jsx
// مصفوفة قائمة المواد (BOM) والربط مع المخزون واستهلاك المقاسات ديناميكياً

export function ProductBomMatrix({
  actions,
  inventory = []
}) {
  const {
    targetSegment = 'kids',
    fabricsList = [],
    handleFabricChange,
    handleFabricBracketChange,
    addFabricRow,
    removeFabricRow,
    costsPerBracket = {},
    activeModelCurrencyLabel
  } = actions;

  const u = productUtils || {};
  const seg = (u.SEGMENTS && u.SEGMENTS[targetSegment]) || {
    sizes: ['1-2Y', '3-5Y', '6-9Y', '10-13Y'],
    sizeLabels: { '1-2Y': '1-2 سنة', '3-5Y': '3-5 سنوات', '6-9Y': '6-9 سنوات', '10-13Y': '10-13 سنة' }
  };
  const sizes = seg.sizes || ['1-2Y', '3-5Y', '6-9Y', '10-13Y'];
  const sizeLabels = seg.sizeLabels || {};
  const inputCls = "h-9 px-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs text-slate-900 dark:text-slate-100 focus:bg-white dark:focus:bg-slate-800 outline-none transition";

  const [localInv, setLocalInv] = React.useState(() => (Array.isArray(inventory) && inventory.length ? inventory : (getActiveInventory() || [])));

  React.useEffect(() => {
    if (Array.isArray(inventory) && inventory.length) {
      setLocalInv(inventory);
      setActiveInventory(inventory);
    } else {
      apiFetch('/api/inventory').then(r => r.json()).then(d => {
        const list = Array.isArray(d?.data) ? d.data : (Array.isArray(d) ? d : []);
        if (list.length) { setLocalInv(list); setActiveInventory(list); }
      }).catch(() => {});
    }
  }, [inventory]);

  // فلترة أصناف الأقمشة والمستلزمات من المخزون الحي مع حماية كاملة
  const fabricMaterials = React.useMemo(() => {
    const raw = (localInv && localInv.length) ? localInv : (Array.isArray(inventory) && inventory.length ? inventory : (getActiveInventory() || []));
    const rawList = Array.isArray(raw) ? raw : (raw?.data || []);
    const list = rawList.filter(item => {
      const cat = (item.category || '').toLowerCase(), typ = (item.type || '').toLowerCase(), unt = (item.unit || '').toLowerCase(), nm = (item.name || item.item_name || '').toLowerCase();
      return cat.includes('أقمش') || cat.includes('قماش') || cat.includes('خام') || cat.includes('مستلزم') ||
             typ.includes('fabric') || typ.includes('raw') || typ.includes('material') ||
             unt.includes('متر') || unt.includes('وار') || unt.includes('يارد') ||
             nm.includes('تل') || nm.includes('تفتة') || nm.includes('حرير') || nm.includes('اوركنزا') || nm.includes('شيفون') ||
             nm.includes('صدفة') || nm.includes('بطان') || nm.includes('خيط') || nm.includes('قماش');
    });
    return list.length > 0 ? list : rawList;
  }, [localInv, inventory]);

  return (
    <div className="flex-1 overflow-hidden p-3 flex flex-col justify-between space-y-2 select-none" dir="rtl">
      <div className="flex items-center justify-between gap-2 shrink-0 pb-1 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-extrabold text-slate-900 dark:text-white">
            🧵 شجرة خامات الموديل (BOM) — {seg.label || 'المواد والأقمشة'}
          </span>
          <span className="text-[10.5px] text-slate-500 dark:text-slate-400 hidden sm:inline">
            (تحديد استهلاك الأمتار لكل مقاس لحساب تكلفة القطعة)
          </span>
        </div>
        <button
          type="button"
          onClick={addFabricRow}
          className="h-7 px-3 text-[11px] font-bold bg-rose-50 hover:bg-rose-100 dark:bg-pink-950/60 dark:hover:bg-pink-900/60 text-rose-700 dark:text-pink-300 border border-rose-200 dark:border-pink-800/60 rounded-full transition cursor-pointer flex items-center gap-1"
        >
          <span>+</span>
          <span>إضافة خامة / قماش</span>
        </button>
      </div>

      {/* جدول بنود المواد المرن بنظام الشبكة الموحد بنسبة 100% */}
      <div className="space-y-1.5 flex-1 overflow-y-auto custom-scrollbar min-h-0">
        {/* ترويسة الأعمدة بنظام CSS Grid مطابق تماماً للصفوف */}
        <div
          className="grid items-center gap-1.5 text-[10.5px] font-bold text-slate-700 dark:text-slate-300 px-3 py-1.5 bg-slate-100/90 dark:bg-slate-800/80 rounded-xl border border-slate-200 dark:border-slate-700 w-full"
          style={{ gridTemplateColumns: sizes.length > 4 ? `2.8fr repeat(${sizes.length}, 1fr) 36px` : `3.2fr repeat(${sizes.length}, 1fr) 36px` }}
        >
          <span className="truncate pr-0.5">الخامة من المخزون الحي ووحدة القياس</span>
          {sizes.map(sz => (
            <span key={sz} className="whitespace-nowrap text-center font-bold font-mono text-slate-800 dark:text-slate-200">
              {sizeLabels[sz] || sz}
            </span>
          ))}
          <span className="text-center shrink-0">حذف</span>
        </div>

        {/* صفوف المواد */}
        {fabricsList.map(fab => (
          <div
            key={fab.id}
            className="grid items-center gap-1.5 min-h-[38px] py-1.5 px-3 text-xs bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 shadow-2xs w-full"
            style={{ gridTemplateColumns: sizes.length > 4 ? `2.8fr repeat(${sizes.length}, 1fr) 36px` : `3.2fr repeat(${sizes.length}, 1fr) 36px` }}
          >
            {/* اختيار الخامة من المخزون مع شارة وحدة القياس الفعلية وبدون بتر */}
            <div className="min-w-0 flex items-center gap-1.5">
              <select
                value={fab.name}
                onChange={e => {
                  const val = e.target.value;
                  const selectedInv = fabricMaterials.find(inv => (inv.item_name || inv.name) === val);
                  handleFabricChange(fab.id, 'name', val, selectedInv);
                }}
                title={fab.name ? `${fab.name} — رصيد: ${fab.available_qty || 0} ${fab.unit || 'متر'} — السعر: ${(fab.cost || 0).toFixed(2)} ${fab.currency || 'YER'}` : '-- اختر الخامة --'}
                className="h-7 px-2.5 text-xs bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white outline-none focus:border-rose-400 font-medium flex-1 cursor-pointer truncate"
              >
                <option value="">-- اختر الخامة من المخزون --</option>
                {fabricMaterials.map(inv => {
                  const itemName = inv.item_name || inv.name;
                  const itemCost = parseFloat(inv.unit_cost ?? inv.cost_price ?? inv.cost ?? inv.cost_per_meter ?? 0);
                  const itemCurr = inv.currency || 'YER';
                  const itemStock = parseFloat(inv.available_qty ?? inv.quantity ?? 0);
                  const unit = inv.unit || 'متر';
                  return (
                    <option key={inv.id || itemName} value={itemName}>
                      {itemName} — رصيد: {itemStock.toLocaleString('en-US', {maximumFractionDigits: 2})} {unit} — السعر: {itemCost.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})} {itemCurr}
                    </option>
                  );
                })}
              </select>
              <span
                className="h-7 px-2.5 text-[10px] font-bold bg-rose-50 dark:bg-pink-950/70 text-rose-700 dark:text-pink-300 border border-rose-200 dark:border-pink-800/60 rounded-full shrink-0 flex items-center justify-center font-sans"
                title={`وحدة القياس الفعلية: ${fab.unit || 'متر'}`}
              >
                {fab.unit || 'متر'}
              </span>
            </div>

            {/* حقول استهلاك الأمتار للمقاسات مع شارة وحدة القياس */}
            {sizes.map(sz => {
              const val = fab.brackets?.[sz] ?? (sz === '6-9Y' ? fab.meters_6_9 : '') ?? '';
              return (
                <div key={sz} className="w-full flex items-center justify-center min-w-0">
                  <div className="relative w-full flex items-center">
                    <input
                      type="number"
                      step="0.05"
                      min="0"
                      inputMode="decimal"
                      data-numeric="decimal"
                      value={val}
                      onChange={e => handleFabricBracketChange && handleFabricBracketChange(fab.id, sz, InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)}
                      className="w-full h-7 text-center font-mono font-bold text-slate-900 dark:text-white bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-rose-400 text-xs px-0.5 pl-5"
                      title={`استهلاك مقاس ${sz} (${fab.unit || 'متر'})`}
                    />
                    <span className="absolute left-1 text-[8.5px] text-rose-600 dark:text-pink-400 font-bold pointer-events-none select-none">
                      {fab.unit || 'متر'}
                    </span>
                  </div>
                </div>
              );
            })}

            {/* زر حذف السطر في أقصى اليسار */}
            <div className="w-full flex items-center justify-center shrink-0">
              <button
                type="button"
                onClick={() => removeFabricRow(fab.id)}
                disabled={fabricsList.length === 1}
                className="w-6 h-6 rounded-full text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/60 text-xs transition cursor-pointer disabled:opacity-20 flex items-center justify-center font-bold"
                title="حذف هذا البند"
              >
                ✕
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* ملخص تكلفة الخامات التقديرية بحسب المقاسات */}
      <div className="lp-crm-section-box p-3 bg-white dark:bg-slate-950/80 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-2 shrink-0 shadow-xs">
        <span className="text-[11px] font-bold text-slate-700 dark:text-slate-300 block">
          📊 ملخص تكلفة الخامات المحتسبة لكل مقاس:
        </span>
        <div className={`grid gap-2 ${sizes.length > 4 ? 'grid-cols-3 xl:grid-cols-6' : 'grid-cols-2 sm:grid-cols-4'}`}>
          {sizes.map(sz => {
            const cost = costsPerBracket[sz] || 0;
            return (
              <div key={sz} className="bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 flex items-center justify-between text-xs">
                <span className="font-mono font-bold text-rose-700 dark:text-pink-300 text-[10.5px] truncate max-w-[85px]">{sizeLabels[sz] || sz}</span>
                <span className="font-mono font-bold text-slate-900 dark:text-white">
                  {cost.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})} <span className="text-[9px] text-slate-500 dark:text-slate-400 font-sans">{(activeModelCurrencyLabel || 'YER').split(' ')[0]}</span>
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export const BOMFabricTree = ProductBomMatrix;

export default ProductBomMatrix;
