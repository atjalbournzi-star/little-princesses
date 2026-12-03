import React from 'react';
import { UiIcons } from '../../../components/icons/UiIcons.jsx';
import { CustomersKpiRibbon } from './CustomersKpiRibbon.jsx';

// src/features/customers/components/CustomersHeader.jsx
// شريط المؤشرات التنفيذية الدائم أعلى القسم + شريط التبديل الموحّد بين البوابة وسجل العملاء

export function CustomersHeader({
  kpiStats = {},
  kpiFilter = 'all',
  onSelectKpiFilter,
  viewMode = 'portal',
  setViewMode,
  canCreate = true,
  onOpenAddCustomer,
  currency = {},
}) {
  const KpiRibbonComp = CustomersKpiRibbon || window.CustomersKpiRibbon || (() => null);
  const UserPlusIcon = UiIcons.UserPlus;
  const totalCustomers = Number(kpiStats.total_customers || 0);

  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      {/* ── 1. شريط العنوان والتبويبين في سطر واحد رشيق ── */}
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
              </svg>
            </span>
            <span className="truncate">العملاء وإدارة العلاقات (CRM)</span>
          </div>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {totalCustomers.toLocaleString('en-US')} عميل
          </span>
        </div>

        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
          {canCreate && (
            <button
              type="button"
              data-testid="customers-tab-portal"
              onClick={() => (onOpenAddCustomer ? onOpenAddCustomer() : (setViewMode && setViewMode('portal')))}
              className={`h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
                viewMode === 'portal'
                  ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                  : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
              }`}
            >
              <UserPlusIcon className="w-3.5 h-3.5 shrink-0" />
              <span>بوابة إضافة عميل جديد</span>
            </button>
          )}
          <button
            type="button"
            data-testid="customers-tab-registry"
            onClick={() => setViewMode && setViewMode('registry')}
            className={`h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
              viewMode === 'registry'
                ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
            }`}
          >
            <span>سجل العملاء</span>
            <span className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${viewMode === 'registry' ? 'bg-white text-fuchsia-800 dark:bg-pink-900/70 dark:text-pink-100' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'}`}>
              {totalCustomers.toLocaleString('en-US')}
            </span>
          </button>
        </div>
      </div>

      {/* ── 2. شريط المؤشرات التنفيذية المدمج (يظهر في كلا التبويبين دون استهلاك مساحة النموذج) ── */}
      <KpiRibbonComp
        kpiStats={kpiStats}
        activeFilter={kpiFilter}
        onSelectFilter={onSelectKpiFilter}
        currency={currency}
      />
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomersHeader = CustomersHeader;
}

export default CustomersHeader;
