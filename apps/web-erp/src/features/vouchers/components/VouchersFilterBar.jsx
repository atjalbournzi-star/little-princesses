import React from 'react';

export function VouchersFilterBar({
  search, setSearch, typeFilter, setTypeFilter,
  isRefreshing, onRefresh, filteredCount = 0
}) {
  return (
    <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-2 pb-2.5 border-b border-slate-200/80 dark:border-slate-800 shrink-0 select-none">
      <div className="flex items-center gap-2">
        <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
          <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" /></svg>
        </span>
        <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100 whitespace-nowrap">سجل السندات المالية</h3>
        <span className="lp-crm-kpi-chip text-[10px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-teal-950/70 dark:text-teal-300 font-bold px-2 py-0.2 rounded-full border dark:border-teal-800/50 font-mono">
          {filteredCount}
        </span>
      </div>

      <div className="flex items-center gap-1.5 flex-wrap sm:flex-nowrap">
        <select
          value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}
          className="h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-semibold text-slate-800 dark:text-slate-200 outline-none cursor-pointer transition"
        >
          <option value="الكل">جميع السندات والمعاملات</option>
          <option value="سند قبض">سندات القبض (مقبوضات)</option>
          <option value="سند صرف">سندات الصرف (مدفوعات)</option>
          <option value="إيداع رأس مال">إيداعات رأس المال</option>
          <option value="قيود يومية">القيود المحاسبية والتسويات</option>
        </select>

        <div className="relative flex-1 sm:w-56">
          <input
            value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="ابحث برقم السند أو اسم الطرف..."
            className="pl-2.5 pr-8 h-8 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-medium w-full text-slate-900 dark:text-white placeholder:text-slate-400 outline-none transition"
          />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
        </div>

        <button
          type="button" onClick={onRefresh} disabled={isRefreshing}
          title="تحديث ومزامنة السندات"
          className="lp-crm-btn-secondary no-lift h-8 px-3 bg-white dark:bg-[#0F172A] text-slate-700 dark:text-teal-400 border border-slate-200 dark:border-slate-700 rounded-full text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer disabled:opacity-50 shrink-0"
        >
          <svg className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span className="hidden sm:inline">{isRefreshing ? 'جاري التحديث...' : 'تحديث'}</span>
        </button>
      </div>
    </div>
  );
}
export default VouchersFilterBar;
