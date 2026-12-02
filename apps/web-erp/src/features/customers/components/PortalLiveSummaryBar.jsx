// src/features/customers/components/PortalLiveSummaryBar.jsx
// شريط الملخص الحي لجلسة البوابة المركزية (يعكس العميل، المستفيدة والموديل، الصافي، المدفوع، والمتبقي فورياً)
import React from 'react';

export function PortalLiveSummaryBar({ summary = null, compact = false }) {
  if (!summary) return null;

  const customerName = summary.customerName || '—';
  const wearerName = summary.wearerName || '';
  const modelName = summary.modelName || '';
  const wearerModelDisplay = [wearerName, modelName].filter((v) => v && v !== '—').join(' / ') || '—';
  const netAmount = Number(summary.netAmount || 0);
  const paidAmount = Number(summary.paidAmount || 0);
  const remainingAmount = Number(summary.remainingAmount || 0);
  const currLabel = summary.currencySymbol || summary.currencyCode || '';

  return (
    <div
      data-testid="portal-live-summary-bar"
      className={`lp-crm-summary-bar ${compact ? 'px-3 py-1.5 min-h-[30px]' : 'px-4 py-2'} bg-slate-50 dark:bg-slate-950/90 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 text-[10.5px] shrink-0`}
      dir="rtl"
    >
      <div className="flex items-center flex-wrap gap-x-3 gap-y-1 min-w-0">
        <div className="flex items-center gap-1 min-w-0">
          <span className="text-slate-500 dark:text-slate-400 font-semibold">العميل:</span>
          <span className="font-bold text-slate-900 dark:text-white truncate max-w-[160px]">{customerName}</span>
        </div>
        <span className="text-slate-300 dark:text-slate-700 hidden sm:inline">|</span>
        <div className="flex items-center gap-1 min-w-0">
          <span className="text-slate-500 dark:text-slate-400 font-semibold">المستفيدة والموديل:</span>
          <span className="font-bold text-slate-800 dark:text-slate-200 truncate max-w-[200px]">
            {wearerModelDisplay}
          </span>
        </div>
      </div>

      <div className="flex items-center flex-wrap gap-2.5 shrink-0">
        <div className="flex items-center gap-1">
          <span className="text-slate-500 dark:text-slate-400 font-semibold">الصافي:</span>
          <span className="font-sans font-bold tabular-nums text-slate-900 dark:text-white" dir="ltr">
            {netAmount.toLocaleString('en-US')} {currLabel}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <span className="text-slate-500 dark:text-slate-400 font-semibold">المدفوع:</span>
          <span className="font-sans font-bold tabular-nums text-emerald-700 dark:text-emerald-400" dir="ltr">
            {paidAmount.toLocaleString('en-US')} {currLabel}
          </span>
        </div>
        <div className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700">
          <span className="text-slate-500 dark:text-slate-400 font-semibold">المتبقي:</span>
          <span
            className={`font-sans font-extrabold tabular-nums ${
              remainingAmount > 0 ? 'text-amber-700 dark:text-amber-300' : 'text-emerald-700 dark:text-emerald-400'
            }`}
            dir="ltr"
          >
            {remainingAmount.toLocaleString('en-US')} {currLabel}
          </span>
        </div>
      </div>
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.PortalLiveSummaryBar = PortalLiveSummaryBar;
}

export default PortalLiveSummaryBar;
