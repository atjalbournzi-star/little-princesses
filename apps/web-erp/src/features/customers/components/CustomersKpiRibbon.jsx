// src/features/customers/components/CustomersKpiRibbon.jsx
// شريط المؤشرات التنفيذية التفاعلي لقسم العملاء (مرتبط حياً بالباك إند وبمصدر العملة الموحّد)
import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { EnterpriseIcons } from '../../../components/icons/EnterpriseDuotoneIcons.jsx';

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
    'lp-crm-kpi-card group w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-2.5 min-h-[66px] transition-all cursor-pointer flex items-center justify-between gap-2.5 min-w-0';
  const activeCls =
    'lp-crm-kpi-card-active ring-1 ring-fuchsia-500/40 dark:border-pink-500 dark:bg-pink-950/30';
  const iconBase = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';

  return (
    <div
      data-testid="customers-kpi-ribbon"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0 select-none"
      dir="rtl"
    >
      {/* 1. إجمالي العملاء */}
      <button
        type="button"
        data-testid="kpi-card-total"
        onClick={() => triggerFilter('all')}
        className={`${cardBase} ${activeFilter === 'all' ? activeCls : ''}`}
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <span className={iconBase}><EnterpriseIcons.TotalCustomers className="w-[18px] h-[18px]" /></span>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي العملاء</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">
            {totalCustomers.toLocaleString('en-US')}
          </span>
          <span className="lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-pink-300 border-slate-200 dark:border-slate-700">
            100%
          </span>
        </div>
      </button>

      {/* 2. تصنيفات العملاء الديناميكية من النظام */}
      <div
        data-testid="kpi-card-categories"
        className={`${cardBase} cursor-default min-w-0 ${String(activeFilter).startsWith('category:') ? activeCls : ''}`}
      >
        <div className="flex items-center gap-2.5 shrink-0">
          <span className={iconBase}><EnterpriseIcons.Categories className="w-[18px] h-[18px]" /></span>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200 whitespace-nowrap">التصنيفات</span>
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
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold border transition cursor-pointer flex items-center gap-1 shrink-0 ${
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
        <div className="flex items-center gap-2.5 shrink-0">
          <span className={iconBase}><EnterpriseIcons.Orders className="w-[18px] h-[18px]" /></span>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200 whitespace-nowrap">الطلبات</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            data-testid="kpi-orders-active"
            onClick={() => triggerFilter(activeFilter === 'orders:active' ? 'all' : 'orders:active')}
            className={`px-2 py-0.5 rounded-full text-[10px] font-bold border transition cursor-pointer flex items-center gap-1 ${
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
            className={`px-2 py-0.5 rounded-full text-[10px] font-bold border transition cursor-pointer flex items-center gap-1 ${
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
        <div className="flex items-center gap-2.5 min-w-0">
          <span className={iconBase}><EnterpriseIcons.Balances className="w-[18px] h-[18px]" /></span>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">الأرصدة المتبقية</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-emerald-400 font-mono tabular-nums whitespace-nowrap" dir="ltr">
            {formattedRemaining}
          </span>
          <span className="lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border bg-slate-50 dark:bg-emerald-950/40 text-slate-700 dark:text-emerald-300 border-slate-200 dark:border-emerald-800/60 tabular-nums">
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
