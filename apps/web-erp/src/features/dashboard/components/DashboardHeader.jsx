import React from 'react';
import { getLocalTodayIso } from '../../../config/constants.js';

export function DashboardHeader({ timeHorizon = 'all', setTimeHorizon = () => {}, watchdogData = null, urgentOrders = [] }) {
  const horizons = [
    { id: 'today', label: 'اليوم' },
    { id: 'week', label: 'الأسبوع' },
    { id: 'month', label: 'الشهر' },
    { id: 'all', label: 'الكل' },
  ];
  const criticalCount = watchdogData?.urgent_count ?? (watchdogData?.criticalIssues?.length ?? urgentOrders.length ?? 0);
  const todayStr = getLocalTodayIso();
  const todayDeliveries = watchdogData?.fittings_today_count ?? urgentOrders.filter((o) => o.delivery_date && String(o.delivery_date).split('T')[0] === todayStr).length;
  const hasAlert = criticalCount > 0 || todayDeliveries > 0;

  return (
    <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2.5 select-none" dir="rtl">
      <div className="flex items-center gap-2.5 min-w-0 flex-wrap">
        <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
          <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
        </span>
        <h1 className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">لوحة المؤشرات التنفيذية</h1>
        <span className={`text-[10.5px] font-bold px-2.5 py-0.5 rounded-full border flex items-center gap-1.5 shrink-0 font-mono tabular-nums ${hasAlert ? 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/60' : 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/60'}`}>
          <span className={`w-1.5 h-1.5 rounded-full ${hasAlert ? 'bg-rose-500 animate-pulse' : 'bg-emerald-500'}`} />
          <span className="ltr-num">{criticalCount}</span>
          <span className="font-sans">حرج /</span>
          <span className="ltr-num">{todayDeliveries}</span>
          <span className="font-sans">تسليم اليوم</span>
        </span>
      </div>

      <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
        {horizons.map((t) => (
          <button key={t.id} type="button" onClick={() => setTimeHorizon(t.id)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition cursor-pointer whitespace-nowrap border ${timeHorizon === t.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
            {t.label}
          </button>
        ))}
      </div>
    </div>
  );
}
export const DashboardHero = DashboardHeader;
export default DashboardHeader;
