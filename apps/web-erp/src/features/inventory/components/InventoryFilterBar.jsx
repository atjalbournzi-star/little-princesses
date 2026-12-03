import React from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';

export function InventoryFilterBar({
  activeTab, setActiveTab, search, setSearch, categoryFilter, setCategoryFilter,
  warehouseFilter, setWarehouseFilter, stockAlertFilter, setStockAlertFilter,
  counts = {}, onRefresh, isRefreshing
}) {
  const u = inventoryUtils || {};
  const warehouses = Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : [];
  const categories = u.INVENTORY_CATEGORIES || ['أقمشة', 'بطانات', 'كلف وتطريز', 'إكسسوارات', 'فساتين جاهزة'];

  const tabs = [
    { id: 'stock', label: 'الأقمشة والخامات', count: counts.fabricsCount || 0, d: 'M16 4v16M8 4v16M4 8h16M4 16h16' },
    { id: 'ready_dresses', label: 'الفساتين التامة', count: counts.readyDressesCount || 0, d: 'M9 4l3 2 3-2 2 4-2.5 2.5L17 20H7l2.5-9.5L7 8l2-4z' },
    { id: 'purchases', label: 'فواتير التوريد', count: counts.purchasesCount || 0, d: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
    { id: 'movements', label: 'سجل الحركات', count: counts.txnsCount || 0, d: 'M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4' },
  ];

  const selCls = "h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-bold text-slate-700 dark:text-slate-200 outline-none cursor-pointer transition";
  const isItemTab = activeTab === 'stock' || activeTab === 'ready_dresses';

  return (
    <div className="space-y-2 pb-2 select-none border-b border-slate-200 dark:border-slate-800 text-right" dir="rtl">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto max-w-full">
          {tabs.map((t) => {
            const on = activeTab === t.id;
            return (
              <button key={t.id} type="button" onClick={() => setActiveTab(t.id)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition flex items-center gap-1.5 whitespace-nowrap cursor-pointer border shrink-0 ${on ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
                <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={t.d} /></svg>
                <span>{t.label}</span>
                <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${on ? 'bg-rose-100 text-rose-800 dark:bg-pink-900/70 dark:text-pink-100' : 'bg-slate-200/80 dark:bg-slate-700 text-slate-700 dark:text-slate-300'}`}>
                  {t.count}
                </span>
              </button>
            );
          })}
        </div>

        <button type="button" onClick={() => onRefresh && onRefresh(true)} disabled={isRefreshing} title="تحديث المخزون" className="h-8 px-3 bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer disabled:opacity-50 shrink-0">
          <svg className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
          <span>{isRefreshing ? 'تحديث...' : 'تحديث'}</span>
        </button>
      </div>

      <div className="flex flex-col sm:flex-row items-center justify-between gap-2">
        <div className="relative flex-1 w-full sm:max-w-sm">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="بحث باسم الصنف، الرمز أو المورد..." className="w-full h-8 pl-7 pr-8 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-medium text-slate-900 dark:text-white outline-none transition" />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
          {search && <button type="button" onClick={() => setSearch('')} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-700 dark:hover:text-white cursor-pointer">✕</button>}
        </div>

        <div className="flex items-center gap-1.5 w-full sm:w-auto flex-wrap justify-end">
          <select value={warehouseFilter} onChange={(e) => setWarehouseFilter(e.target.value)} className={selCls}>
            <option value="الكل">جميع المستودعات</option>
            {warehouses.map((w) => {
              const code = typeof w === 'object' ? (w.code || w.id) : w;
              const name = typeof w === 'object' ? w.name : w;
              return <option key={code} value={code}>{name} ({code})</option>;
            })}
          </select>

          {isItemTab && (
            <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className={selCls}>
              <option value="الكل">جميع التصنيفات</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          )}

          {isItemTab && (
            <select value={stockAlertFilter} onChange={(e) => setStockAlertFilter(e.target.value)} className={selCls}>
              <option value="all">حالة التوفر (الكل)</option>
              <option value="low">منخفض / قرب النفاد</option>
              <option value="out_of_stock">نفد من المخزون</option>
              <option value="normal">متوفر بشكل كافٍ</option>
            </select>
          )}
        </div>
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) module.exports = InventoryFilterBar;
export default InventoryFilterBar;
