import React from 'react';
import { Icons } from '../../../components/Icons.jsx';

export function ExpensesHeader({
  stats = {},
  filteredCount = 0,
  currencyDisplay = 'YER ',
  isSyncing = false,
  onRefresh,
  onExportExcel,
  onPrint,
  onOpenAddModal
}) {
  const RefreshIcon = (Icons && Icons.Refresh) || (({ className = 'w-3.5 h-3.5' }) => (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
  ));

  const totalAmt = Number(stats.total || 0);
  const todayAmt = Number(stats.todayTotal || 0);
  const monthAmt = Number(stats.monthTotal || 0);
  const totalCount = filteredCount || stats.count || 0;
  const fmt = (n) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[66px] transition-all flex items-center justify-between gap-2.5 min-w-0';
  const kpiIcon = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';
  const chipCls = 'lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-amber-300 border-slate-200 dark:border-slate-700 font-mono shrink-0';
  const secBtn = 'lp-crm-btn-secondary no-lift h-8 px-3 text-[11px] font-bold bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 cursor-pointer transition';

  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 14l6-6m-5.5.5h.01m4.99 5h.01M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16l3.5-2 3.5 2 3.5-2 3.5 2z" />
              </svg>
            </span>
            <span className="truncate">المصروفات التشغيلية</span>
          </div>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {totalCount.toLocaleString('en-US')} بند
          </span>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap shrink-0">
          <button type="button" onClick={onRefresh} disabled={isSyncing} className={secBtn} title="تحديث سجل المصروفات">
            <RefreshIcon className={`w-3.5 h-3.5 ${isSyncing ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">{isSyncing ? 'جاري التحديث...' : 'تحديث'}</span>
          </button>
          {onExportExcel && (
            <button type="button" onClick={onExportExcel} className={secBtn} title="تصدير السجل إلى Excel">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
              <span className="hidden sm:inline">تصدير Excel</span>
            </button>
          )}
          {onPrint && (
            <button type="button" onClick={onPrint} className={secBtn} title="طباعة كشف المصروفات">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" /></svg>
              <span className="hidden sm:inline">طباعة</span>
            </button>
          )}
          <button type="button" onClick={onOpenAddModal} className="lp-brand-cta no-lift h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 cursor-pointer">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.4" d="M12 4v16m8-8H4" /></svg>
            <span>تسجيل مصروف جديد</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي المصروفات</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{fmt(totalAmt)}</span>
            <span className={chipCls}>{currencyDisplay}</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">مصروفات اليوم</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{fmt(todayAmt)}</span>
            <span className={chipCls}>{currencyDisplay}</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">مصروفات الشهر</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{fmt(monthAmt)}</span>
            <span className={chipCls}>{currencyDisplay}</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي البنود</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{totalCount.toLocaleString('en-US')}</span>
            <span className={chipCls}>سند وبند</span>
          </div>
        </div>
      </div>
    </div>
  );
}
export default ExpensesHeader;
