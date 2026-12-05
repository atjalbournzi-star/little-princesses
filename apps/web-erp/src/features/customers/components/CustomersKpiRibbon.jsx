// src/features/customers/components/CustomersKpiRibbon.jsx
// شريط المؤشرات التنفيذية التفاعلي لقسم العملاء (مرتبط حياً بالباك إند وبمصدر العملة الموحّد)
import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { EnterpriseIcons } from '../../../components/icons/EnterpriseDuotoneIcons.jsx';
import KpiCard from '../../../components/ui/KpiCard';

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


  return (
    <div
      data-testid="customers-kpi-ribbon"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0 select-none"
      dir="rtl"
    >
      {/* 1. إجمالي العملاء */}
      <KpiCard
        data-testid="kpi-card-total"
        onClick={() => triggerFilter('all')}
        active={activeFilter === 'all'}
        className="group min-h-[66px] dark:bg-slate-900 gap-2.5"
        icon={<EnterpriseIcons.TotalCustomers className="w-[18px] h-[18px]" />}
        label="إجمالي العملاء"
        value={totalCustomers.toLocaleString('en-US')}
        chip="100%"
        chipClassName="font-mono dark:text-pink-300"
      />

      {/* 2. تصنيفات العملاء الديناميكية من النظام */}
      <KpiCard
        data-testid="kpi-card-categories"
        active={String(activeFilter).startsWith('category:')}
        className="group min-h-[66px] dark:bg-slate-900 gap-2.5 cursor-default"
        icon={<EnterpriseIcons.Categories className="w-[18px] h-[18px]" />}
        label="التصنيفات"
        labelClassName="whitespace-nowrap"
      >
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
      </KpiCard>

      {/* 3. حالات الطلبات (جارية ومنجزة) */}
      <KpiCard
        data-testid="kpi-card-orders"
        active={activeFilter === 'orders:active' || activeFilter === 'orders:completed'}
        className="group min-h-[66px] dark:bg-slate-900 gap-2.5 cursor-default"
        icon={<EnterpriseIcons.Orders className="w-[18px] h-[18px]" />}
        label="الطلبات"
        labelClassName="whitespace-nowrap"
      >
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
      </KpiCard>

      {/* 4. إجمالي الأرصدة المتبقية بالعملة النشطة */}
      <KpiCard
        data-testid="kpi-card-remaining"
        onClick={() => triggerFilter(activeFilter === 'balance:due' ? 'all' : 'balance:due')}
        active={activeFilter === 'balance:due'}
        className="group min-h-[66px] dark:bg-slate-900 gap-2.5"
        icon={<EnterpriseIcons.Balances className="w-[18px] h-[18px]" />}
        label="الأرصدة المتبقية"
        ltr
        tone="custom"
        valueClassName="lp-crm-kpi-value text-slate-900 dark:text-emerald-400 whitespace-nowrap"
        value={formattedRemaining}
        chip={`${dueCount.toLocaleString('en-US')} ذمم`}
        chipClassName="font-mono dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800/60 tabular-nums"
      />
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomersKpiRibbon = CustomersKpiRibbon;
}

export default CustomersKpiRibbon;
