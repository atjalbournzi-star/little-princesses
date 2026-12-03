import React from 'react';

export function ProductsFilterBar({
  search = "", setSearch, categoryFilter = "الكل", setCategoryFilter,
  collectionFilter = "الكل", setCollectionFilter, sortBy = "latest", setSortBy,
  availableCategories = [], availableCollections = [], filteredCount = 0, totalCount = 0
}) {
  const sel = "h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-bold text-slate-700 dark:text-slate-200 outline-none cursor-pointer transition hover:border-rose-300 dark:hover:border-slate-600";
  return (
    <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-2 pb-2.5 border-b border-slate-200 dark:border-slate-800 shrink-0 select-none" dir="rtl">
      <div className="flex items-center gap-2 shrink-0">
        <h3 className="font-extrabold text-[12px] text-slate-900 dark:text-slate-100 whitespace-nowrap">كتالوج الموديلات</h3>
        <span className="text-[10.5px] bg-rose-50 dark:bg-pink-950/60 text-rose-700 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/60 font-mono tabular-nums">
          {filteredCount} / {totalCount}
        </span>
      </div>

      <div className="flex items-center gap-1.5 flex-wrap sm:flex-nowrap flex-1 justify-end">
        <div className="relative flex-1 min-w-[180px] sm:max-w-xs">
          <input type="text" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="بحث باسم الموديل، SKU أو القماش..." className="w-full h-8 pl-7 pr-8 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-medium text-slate-900 dark:text-white focus:border-rose-400 outline-none transition" />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
          {search && <button type="button" onClick={() => setSearch("")} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-700 dark:hover:text-white cursor-pointer">✕</button>}
        </div>
        <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className={sel}>
          <option value="الكل">جميع التصنيفات</option>
          {(availableCategories || []).map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={collectionFilter} onChange={(e) => setCollectionFilter(e.target.value)} className={sel}>
          <option value="الكل">جميع التشكيلات</option>
          {(availableCollections || []).map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className={sel}>
          <option value="latest">الأحدث</option>
          <option value="name">الاسم</option>
          <option value="price_asc">السعر (الأقل)</option>
          <option value="price_desc">السعر (الأعلى)</option>
          <option value="profit_desc">الأعلى ربحاً</option>
        </select>
      </div>
    </div>
  );
}
export default ProductsFilterBar;
