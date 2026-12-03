import React from 'react';

export function ExpensesFilterBar({
  search = '', setSearch,
  categoryFilter = 'الكل', setCategoryFilter,
  accountFilter = 'الكل', setAccountFilter,
  dateFilter = 'all', setDateFilter,
  filterOptions = { categories: [], accounts: [] },
  filteredCount = 0
}) {
  const hasActiveFilters = search.trim() !== '' || categoryFilter !== 'الكل' || accountFilter !== 'الكل' || dateFilter !== 'all';
  const handleResetFilters = () => {
    setSearch && setSearch('');
    setCategoryFilter && setCategoryFilter('الكل');
    setAccountFilter && setAccountFilter('الكل');
    setDateFilter && setDateFilter('all');
  };
  const selectCls = 'h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-semibold text-slate-800 dark:text-slate-200 outline-none transition cursor-pointer';

  return (
    <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-2 pb-2.5 border-b border-slate-200/80 dark:border-slate-800">
      <div className="relative flex-1 min-w-[200px]">
        <input
          type="text" value={search} onChange={(e) => setSearch && setSearch(e.target.value)}
          placeholder="بحث بالبند، البيان، رقم المصروف، أو حساب الصرف..."
          className="w-full h-8 pr-8 pl-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-medium text-slate-900 dark:text-white placeholder:text-slate-400 outline-none transition text-right"
          dir="rtl"
        />
        <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <select value={categoryFilter} onChange={(e) => setCategoryFilter && setCategoryFilter(e.target.value)} className={selectCls}>
          <option value="الكل">كل التصنيفات والبنود</option>
          {(filterOptions.categories || []).map((cat) => <option key={cat} value={cat}>{cat}</option>)}
        </select>
        <select value={accountFilter} onChange={(e) => setAccountFilter && setAccountFilter(e.target.value)} className={selectCls}>
          <option value="الكل">كل حسابات الصرف</option>
          {(filterOptions.accounts || []).map((acc) => <option key={acc} value={acc}>{acc}</option>)}
        </select>
        <select value={dateFilter} onChange={(e) => setDateFilter && setDateFilter(e.target.value)} className={selectCls}>
          <option value="all">كل الفترات</option>
          <option value="today">مصروفات اليوم</option>
          <option value="month">مصروفات هذا الشهر</option>
        </select>
        {hasActiveFilters && (
          <button type="button" onClick={handleResetFilters} className="h-8 px-3 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/40 text-[11px] font-bold transition cursor-pointer">
            تصفير
          </button>
        )}
        <span className="lp-crm-kpi-chip h-8 px-3 rounded-full bg-slate-50 dark:bg-slate-800/80 text-slate-700 dark:text-amber-300 border border-slate-200 dark:border-slate-700/60 flex items-center gap-1 text-[11px] font-bold">
          <span className="text-slate-500 dark:text-slate-400 text-[10px]">النتائج:</span>
          <span className="font-mono tabular-nums">{filteredCount}</span>
        </span>
      </div>
    </div>
  );
}
export default ExpensesFilterBar;
