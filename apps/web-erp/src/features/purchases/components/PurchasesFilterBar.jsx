import React from 'react';

export function PurchasesFilterBar({
  search = "", setSearch, payTypeFilter = "الكل", setPayTypeFilter,
  sortBy = "latest", setSortBy, filteredPurchasesCount = 0, totalCount = 0
}) {
  const count = filteredPurchasesCount || 0;
  const total = totalCount || count;
  const pills = [
    { val: 'الكل', label: 'الكل' },
    { val: 'نقدي', label: 'نقدي' },
    { val: 'حوالة بنكية', label: 'حوالة بنكية' },
    { val: 'آجل', label: 'آجل (ذمم)' },
  ];

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-2 pb-2 border-b border-slate-200 dark:border-slate-800 shrink-0 select-none" dir="rtl">
      <div className="flex items-center gap-2 flex-wrap w-full sm:w-auto">
        <h3 className="font-extrabold text-[12px] text-slate-800 dark:text-slate-100 whitespace-nowrap">سجل فواتير المشتريات</h3>
        <span className="text-[10.5px] bg-rose-50 dark:bg-pink-950/60 text-rose-700 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/60 font-mono tabular-nums">
          {count} {total > 0 && total !== count ? `/ ${total}` : ''}
        </span>
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-0.5 rounded-full border border-slate-200 dark:border-slate-700">
          {pills.map(p => (
            <button key={p.val} type="button" onClick={() => setPayTypeFilter && setPayTypeFilter(p.val)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition cursor-pointer whitespace-nowrap border ${payTypeFilter === p.val ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center gap-2 w-full sm:w-auto flex-wrap sm:flex-nowrap justify-end">
        <select value={sortBy} onChange={e => setSortBy && setSortBy(e.target.value)} className="h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-bold text-slate-700 dark:text-slate-200 outline-none cursor-pointer transition">
          <option value="latest">الأحدث</option>
          <option value="oldest">الأقدم</option>
          <option value="amount_desc">المبلغ (الأعلى)</option>
          <option value="amount_asc">المبلغ (الأقل)</option>
          <option value="supplier">المورد</option>
        </select>

        <div className="relative flex-1 sm:w-56">
          <input type="text" value={search} placeholder="بحث برقم الفاتورة أو المورد..." onChange={e => setSearch(e.target.value)} className="w-full h-8 pl-7 pr-8 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-medium text-slate-900 dark:text-white outline-none transition" />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
          {search && <button type="button" onClick={() => setSearch("")} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-700 dark:hover:text-white cursor-pointer">✕</button>}
        </div>
      </div>
    </div>
  );
}

export default PurchasesFilterBar;
