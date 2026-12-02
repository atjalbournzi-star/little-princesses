// src/features/customers/components/CustomersKpiRibbon.jsx
// شريط المؤشرات التنفيذية التفاعلي لقسم العملاء (مرتبط حياً بالباك إند وبمصدر العملة الموحّد)
import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function CustomersKpiRibbon({
  kpiStats = {},
  activeFilter = 'all',
  onSelectFilter,
  currency = {},
}) {
  const totalCustomers = Number(kpiStats.total_customers || 0);
  const categories = Array.isArray(kpiStats.categories) ? kpiStats.categories : [];
  const ordersActive = Number(kpiStats.orders_active || 0);
  const ordersCompleted = Number(kpiStats.orders_completed || 0);
  const totalRemaining = Number(kpiStats.total_remaining || 0);
  const dueCount = Number(kpiStats.customers_with_balance || 0);
  const activeCurrencySource = currency?.code ? currency : (kpiStats.currency_code || currency);
  const formattedRemaining = CurrencyService?.format
    ? CurrencyService.format(totalRemaining, activeCurrencySource)
    : `${totalRemaining.toLocaleString('en-US')} ${currency?.display || currency?.code || ''}`.trim();

  const triggerFilter = (filterKey) => {
    if (typeof onSelectFilter === 'function') {
      onSelectFilter(filterKey);
    }
  };

  const cardBase =
    'lp-crm-kpi-card group w-full text-right rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-2 py-1 min-h-[30px] transition-all cursor-pointer flex items-center justify-between gap-1.5 min-w-0';
  const activeCls =
    'lp-crm-kpi-card-active ring-1 ring-fuchsia-500/40 dark:border-pink-500 dark:bg-pink-950/30';
  const iconBase = 'lp-crm-kpi-icon w-4.5 h-4.5 rounded-md flex items-center justify-center shrink-0';

  return (
    <div
      data-testid="customers-kpi-ribbon"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-1.5 shrink-0 select-none"
      dir="rtl"
    >
      {/* 1. إجمالي العملاء */}
      <button
        type="button"
        data-testid="kpi-card-total"
        onClick={() => triggerFilter('all')}
        className={`${cardBase} ${activeFilter === 'all' ? activeCls : ''}`}
      >
        <div className="flex items-center gap-1.5 min-w-0">
          <span className={`${iconBase} bg-rose-50 dark:bg-pink-950/70 text-rose-600 dark:text-pink-400`}>
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
            </svg>
          </span>
          <span className="text-[10.5px] font-bold text-slate-600 dark:text-slate-300 truncate">إجمالي العملاء</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="lp-crm-kpi-value text-xs font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">
            {totalCustomers.toLocaleString('en-US')}
          </span>
          <span className="lp-crm-kpi-chip px-1.5 py-0.5 rounded text-[9.5px] font-mono font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-pink-300 border-slate-200 dark:border-slate-700">
            100%
          </span>
        </div>
      </button>

      {/* 2. تصنيفات العملاء الديناميكية من النظام */}
      <div
        data-testid="kpi-card-categories"
        className={`${cardBase} cursor-default min-w-0 ${String(activeFilter).startsWith('category:') ? activeCls : ''}`}
      >
        <div className="flex items-center gap-1.5 shrink-0">
          <span className={`${iconBase} bg-purple-50 dark:bg-purple-950/70 text-purple-600 dark:text-purple-400`}>
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z" />
            </svg>
          </span>
          <span className="text-[10.5px] font-bold text-slate-600 dark:text-slate-300 whitespace-nowrap">التصنيفات</span>
        </div>
        <div className="flex items-center flex-wrap gap-1.5 min-w-0 justify-end">
          {categories.length > 0 ? categories.map((item) => {
            const fKey = `category:${item.category}`;
            const isSel = activeFilter === fKey;
            return (
              <button
                key={item.category}
                type="button"
                data-testid={`kpi-cat-${item.category}`}
                onClick={() => triggerFilter(isSel ? 'all' : fKey)}
                className={`px-1.5 py-0.5 rounded text-[9.5px] font-bold border transition cursor-pointer flex items-center gap-1 shrink-0 ${
                  isSel
                    ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70'
                    : 'lp-crm-kpi-chip bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700'
                }`}
              >
                <span>{item.category}</span>
                <span className="font-mono tabular-nums opacity-85" dir="ltr">{Number(item.count || 0).toLocaleString('en-US')}</span>
              </button>
            );
          }) : (
            <span className="text-[10px] text-slate-400">—</span>
          )}
        </div>
      </div>

      {/* 3. حالات الطلبات (جارية ومنجزة) */}
      <div
        data-testid="kpi-card-orders"
        className={`${cardBase} cursor-default ${(activeFilter === 'orders:active' || activeFilter === 'orders:completed') ? activeCls : ''}`}
      >
        <div className="flex items-center gap-1.5 shrink-0">
          <span className={`${iconBase} bg-amber-50 dark:bg-amber-950/70 text-amber-600 dark:text-amber-400`}>
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
            </svg>
          </span>
          <span className="text-[10.5px] font-bold text-slate-600 dark:text-slate-300 whitespace-nowrap">الطلبات</span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            data-testid="kpi-orders-active"
            onClick={() => triggerFilter(activeFilter === 'orders:active' ? 'all' : 'orders:active')}
            className={`px-1.5 py-0.5 rounded text-[9.5px] font-bold border transition cursor-pointer flex items-center gap-1 ${
              activeFilter === 'orders:active'
                ? 'lp-brand-active dark:bg-amber-600 text-white border-transparent'
                : 'lp-crm-kpi-chip bg-amber-50/70 dark:bg-amber-950/40 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800/60'
            }`}
          >
            <span>جارية</span>
            <span className="font-mono tabular-nums" dir="ltr">{ordersActive.toLocaleString('en-US')}</span>
          </button>
          <button
            type="button"
            data-testid="kpi-orders-completed"
            onClick={() => triggerFilter(activeFilter === 'orders:completed' ? 'all' : 'orders:completed')}
            className={`px-1.5 py-0.5 rounded text-[9.5px] font-bold border transition cursor-pointer flex items-center gap-1 ${
              activeFilter === 'orders:completed'
                ? 'lp-brand-active dark:bg-emerald-600 text-white border-transparent'
                : 'lp-crm-kpi-chip bg-emerald-50/70 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60'
            }`}
          >
            <span>منجزة</span>
            <span className="font-mono tabular-nums" dir="ltr">{ordersCompleted.toLocaleString('en-US')}</span>
          </button>
        </div>
      </div>

      {/* 4. إجمالي الأرصدة المتبقية بالعملة النشطة */}
      <button
        type="button"
        data-testid="kpi-card-remaining"
        onClick={() => triggerFilter(activeFilter === 'balance:due' ? 'all' : 'balance:due')}
        className={`${cardBase} ${activeFilter === 'balance:due' ? activeCls : ''}`}
      >
        <div className="flex items-center gap-1.5 min-w-0">
          <span className={`${iconBase} bg-emerald-50 dark:bg-emerald-950/70 text-emerald-600 dark:text-emerald-400`}>
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 9V7a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2m2 4h10a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2zm7-5a2 2 0 11-4 0 2 2 0 014 0z" />
            </svg>
          </span>
          <span className="text-[10.5px] font-bold text-slate-600 dark:text-slate-300 truncate">الأرصدة المتبقية</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="lp-crm-kpi-value text-xs font-extrabold text-slate-900 dark:text-emerald-400 font-mono tabular-nums whitespace-nowrap" dir="ltr">
            {formattedRemaining}
          </span>
          <span className="lp-crm-kpi-chip px-1.5 py-0.5 rounded text-[9.5px] font-mono font-bold border bg-slate-50 dark:bg-emerald-950/40 text-slate-700 dark:text-emerald-300 border-slate-200 dark:border-emerald-800/60 tabular-nums">
            {dueCount.toLocaleString('en-US')} ذمم
          </span>
        </div>
      </button>
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomersKpiRibbon = CustomersKpiRibbon;
}

export default CustomersKpiRibbon;
