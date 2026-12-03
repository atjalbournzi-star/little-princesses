import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function ExecutiveKpiGrid({
  totalSales = 0, totalProfit = 0, profitMarginPct = '0.0', filteredOrdersCount = 0,
  atelierStages = {}, totalRemaining = 0, treasury = {}, targetCode,
  currency, fmt = (n) => String(n), setActiveTab = () => {}
}) {
  const activeCurrency = CurrencyService.getActiveCurrencyDef(currency);
  const resolvedCode = targetCode || activeCurrency.code || CurrencyService.BASE_CURRENCY;
  const currencyUnit = activeCurrency.symbol || activeCurrency.code || '';
  const isBaseCurr = resolvedCode === CurrencyService.BASE_CURRENCY;
  const { cashBalance = 0, totalTreasuryBalance = 0, baseCashBalance = 0, baseTreasuryBalance = 0 } = treasury;

  const cards = [
    { tab: 'orders', tip: 'أوامر المبيعات', title: 'إجمالي المبيعات', val: fmt(totalSales), unit: currencyUnit, ltr: true, badge: `${filteredOrdersCount} طلب`, badgeCls: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/60', d: 'M13 7h8m0 0v8m0-8l-8 8-4-4-6 6' },
    { tab: 'reports', tip: 'التقارير المالية', title: 'صافي الأرباح', val: fmt(totalProfit), unit: currencyUnit, ltr: true, badge: `هامش ${profitMarginPct}%`, badgeCls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/60', d: 'M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z' },
    { tab: 'factory', tip: 'خطوط الإنتاج', title: 'أوامر التشغيل (WIP)', val: atelierStages.totalActive || filteredOrdersCount, unit: 'وحدة', badge: `${atelierStages.completionRate ?? 0}% إنجاز`, badgeCls: 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700', d: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z' },
    { tab: 'orders', tip: 'المستحقات المعلقة', title: 'المستحقات المعلقة', val: fmt(totalRemaining), unit: currencyUnit, ltr: true, badge: 'دفعات معلقة', badgeCls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/60', d: 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z' },
    { tab: 'accounts', tip: 'الحسابات المالية', title: 'السيولة والخزينة', val: fmt(isBaseCurr ? baseTreasuryBalance : totalTreasuryBalance), unit: currencyUnit, ltr: true, badge: `كاش: ${fmt(isBaseCurr ? baseCashBalance : cashBalance)}`, badgeCls: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800/60', d: 'M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z' },
    { tab: 'orders', tip: 'الطلبات الجاهزة للتسليم', title: 'جاهز للتسليم', val: atelierStages.readyToDeliver || 0, unit: 'وحدة', badge: 'جاهز للشحن', badgeCls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/60', d: 'M5 13l4 4L19 7' },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2.5">
      {cards.map((c) => (
        <div key={c.title} onClick={() => setActiveTab(c.tab)} title={c.tip} className="p-3 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-rose-300 dark:hover:border-pink-700/70 hover:shadow-md transition-all flex flex-col justify-between gap-2 cursor-pointer group shadow-xs select-none">
          <div className="flex items-center justify-between gap-1.5">
            <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300 truncate">{c.title}</span>
            <span className="lp-mini-medallion w-7 h-7 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={c.d} /></svg>
            </span>
          </div>
          <div className="space-y-1.5">
            <div className="text-[15px] font-black text-slate-900 dark:text-white tracking-tight leading-tight tabular-nums font-mono flex items-baseline gap-1">
              <span dir={c.ltr ? 'ltr' : undefined} className="inline-block truncate">{c.val}</span>
              <span className="text-[10px] font-semibold text-slate-400 font-sans shrink-0">{c.unit}</span>
            </div>
            <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[9.5px] font-bold border font-mono tabular-nums max-w-full truncate ${c.badgeCls}`}>
              {c.badge}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}
export const DashboardMetricsGrid = ExecutiveKpiGrid;
export default ExecutiveKpiGrid;
