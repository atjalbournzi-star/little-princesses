import React from 'react';

// src/features/customers/components/CustomersFilterBar.jsx
// شريط البحث الموحد والفلترة الديناميكية والفرز لشاشة العملاء (CRM)

const KPI_FILTER_LABELS = {
  'orders:active': 'طلبات جارية',
  'orders:completed': 'طلبات منجزة',
  'balance:due': 'عملاء بذمم مستحقة',
};

export function CustomersFilterBar({
  search, setSearch,
  categoryFilter, setCategoryFilter,
  kpiFilter = 'all', onClearKpiFilter,
  portalMeta = {},
  sortBy, setSortBy,
  filteredCount = 0,
  totalCount = 0
}) {
  const dynamicCats = Array.isArray(portalMeta?.categories) ? portalMeta.categories : [];
  const categories = [
    { id: 'all', label: 'كافة العملاء' },
    ...dynamicCats.map((c) => ({ id: c, label: c })),
  ];
  const specialKpiLabel = KPI_FILTER_LABELS[kpiFilter] || '';

  return (
    <div className="min-h-[36px] py-1 px-2 flex flex-wrap items-center gap-1.5 mb-1 shrink-0 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg select-none" dir="rtl">
      <div className="relative flex-1 min-w-[160px]">
        <input
          type="text"
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="ابحث بالاسم أو رقم الهاتف أو الكود..."
          className="w-full h-7 pl-6 pr-7 rounded-md border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-[11px] font-medium text-slate-900 dark:text-white placeholder-slate-400 outline-none focus:border-fuchsia-500 transition"
          dir="rtl"
        />
        <div className="absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none">
          <svg className="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
        </div>
        {search && (
          <button
            type="button"
            onClick={() => setSearch('')}
            className="absolute left-2 top-1/2 -translate-y-1/2 text-[10px] text-slate-500 hover:text-slate-900 dark:hover:text-white cursor-pointer font-bold"
            title="مسح البحث"
          >
            ✕
          </button>
        )}
      </div>

      <div className="flex items-center flex-wrap gap-1.5 shrink-0">
        {specialKpiLabel && (
          <span className="h-7 px-2 rounded-md bg-fuchsia-50 dark:bg-pink-950/60 border border-fuchsia-300 dark:border-pink-700 text-fuchsia-800 dark:text-pink-200 text-[10.5px] font-bold flex items-center gap-1.5">
            <span>فلتر المؤشر: {specialKpiLabel}</span>
            {onClearKpiFilter && (
              <button type="button" onClick={onClearKpiFilter} className="hover:opacity-75 cursor-pointer font-bold" title="إلغاء الفلتر">
                ✕
              </button>
            )}
          </span>
        )}

        <div className="flex items-center gap-1">
          {categories.map(cat => {
            const isSelected = !specialKpiLabel && categoryFilter === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => setCategoryFilter(cat.id)}
                className={`h-7 text-[10.5px] px-2.5 rounded-md border font-semibold transition cursor-pointer whitespace-nowrap flex items-center ${
                  isSelected
                    ? 'lp-brand-active dark:bg-pink-600 text-white border-transparent shadow-xs'
                    : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {cat.label}
              </button>
            );
          })}
        </div>

        <select
          value={sortBy}
          onChange={e => setSortBy(e.target.value)}
          className="h-7 text-[11px] px-2 rounded-md border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 font-medium text-slate-900 dark:text-slate-200 outline-none cursor-pointer transition focus:border-fuchsia-500"
        >
          <option value="recent">الأحدث تسجيلاً</option>
          <option value="oldest">الأقدم تسجيلاً</option>
          <option value="name">الاسم أبجدياً</option>
          <option value="remaining">الأعلى متبقياً</option>
        </select>

        <div className="h-7 px-2 rounded-md bg-rose-50 dark:bg-pink-950/70 border border-rose-200 dark:border-pink-800/60 flex items-center justify-center text-[10px] font-bold text-rose-700 dark:text-pink-200 font-mono tabular-nums shrink-0">
          {filteredCount} / {totalCount} عميل
        </div>
      </div>
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomersFilterBar = CustomersFilterBar;
}

export default CustomersFilterBar;
