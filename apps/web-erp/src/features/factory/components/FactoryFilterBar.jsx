import React from 'react';

export function FactoryFilterBar({
  filteredCount = 0,
  totalFiltered = 0,
  stageFilter = 'الكل',
  setStageFilter,
  stages = [],
  search = '',
  setSearch
}) {
  const count = filteredCount || totalFiltered || 0;
  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-1.5 pb-1 border-b border-slate-200 dark:border-slate-800 shrink-0 select-none text-right" dir="rtl">
      {/* Right: عنوان شريط لوحة التتبع الحية وشارة النبض الحي */}
      <div className="flex items-center gap-1.5 w-full sm:w-auto">
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-2 w-2 shrink-0">
            <span className="relative inline-flex rounded-full h-2 w-2 bg-teal-500"></span>
          </span>
          <h3 className="font-bold text-[11.5px] text-slate-800 dark:text-slate-100 whitespace-nowrap">
            لوحة التتبع الحية للورشة
          </h3>
        </div>
        <span
          className="text-[9.5px] font-bold px-1.5 py-0.5 rounded border font-mono tabular-nums"
          style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}
        >
          {count}
        </span>
      </div>

      {/* Left: أدوات التصفية والبحث في نسق مدمج ورشيق */}
      <div className="flex items-center gap-1.5 w-full sm:w-auto flex-wrap sm:flex-nowrap">
        <select
          value={stageFilter}
          onChange={e => setStageFilter(e.target.value)}
          className="h-8 px-3 rounded-full border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-[11px] font-medium text-slate-800 dark:text-slate-200 outline-none cursor-pointer transition hover:border-slate-300 dark:hover:border-slate-700"
        >
          <option value="الكل">جميع المراحل</option>
          {(stages || []).map(s => <option key={s} value={s}>{s}</option>)}
        </select>

        <div className="relative flex-1 sm:w-56">
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="بحث برقم الطلب، الموديل أو الفني..." className="pl-7 pr-8 h-8 rounded-full border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-[11px] font-medium w-full text-slate-900 dark:text-white outline-none transition"
          />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 dark:text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          {search && (
            <button
              type="button"
              onClick={() => setSearch("")}
              className="absolute left-1.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 dark:hover:text-white cursor-pointer"
            >
              <svg className="w-2.5 h-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default FactoryFilterBar;
