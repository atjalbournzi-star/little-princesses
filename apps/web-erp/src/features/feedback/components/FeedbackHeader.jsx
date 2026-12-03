import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function FeedbackHeader({
  metrics, currencyDisplay, timeframe = 'all', setTimeframe,
  onOpenModal, onShowFormula, onShowLineage,
}) {
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay).code || '';
  const hasCopq = Number(metrics?.totalCOPQ || 0) > 0;
  const hasInsp = Number(metrics?.totalInspectionsCount || 0) > 0 && metrics?.oqs !== null && metrics?.oqs !== undefined;

  const kpiCards = [
    { label: 'مؤشر الجودة OQS', val: hasInsp ? `${metrics.oqs}/100` : '--', color: 'var(--lp-ws-medallion-fg)', onClick: onShowFormula, title: 'مؤشر الجودة العام OQS' },
    { label: 'معدل العيوب', val: (hasInsp && metrics?.defectRate != null) ? `${metrics.defectRate}%` : '--', color: 'var(--lp-ws-text)', onClick: () => onShowLineage?.({ title: 'سجل العيوب والتعديلات', records: metrics?.rawDefects || [], type: 'defects' }), title: 'معدل العيوب' },
    { label: 'تكلفة الرديئة COPQ', val: `${(metrics?.totalCOPQ || 0).toLocaleString('en-US')} ${currCode}`.trim(), ltr: true, color: hasCopq ? 'var(--lp-ws-danger)' : 'var(--lp-ws-text)', onClick: () => onShowLineage?.({ title: 'تفاصيل تكلفة الجودة الرديئة (COPQ)', records: metrics?.rawMaintenanceExpenses || [], type: 'copq' }), title: 'تكلفة الجودة الرديئة COPQ' },
    { label: 'صافي الترويج NPS', val: metrics?.nps != null ? `+${metrics.nps}` : '--', color: 'var(--lp-ws-medallion-fg)', onClick: () => onShowLineage?.({ title: 'سجل رضا العملاء', records: metrics?.rawFeedback || [], type: 'nps' }), title: 'صافي الترويج NPS' },
    { label: 'نجاح الفحص FPY', val: metrics?.firstPassYield != null ? `${metrics.firstPassYield}%` : '--', color: 'var(--lp-ws-success)', onClick: () => onShowLineage?.({ title: 'سجل عمليات الفحص', records: metrics?.rawInspections || [], type: 'inspections' }), title: 'نسبة نجاح الفحص من المرة الأولى' },
    { label: 'جودة الموردين SQS', val: metrics?.suppScore != null ? `${metrics.suppScore}/100` : '--', color: 'var(--lp-ws-text)', title: 'جودة الموردين والخامات SQS' },
  ];

  return (
    <div className="shrink-0 space-y-2 select-none text-right" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">
            إدارة الجودة الشاملة (QA)
          </span>
        </div>

        <div className="flex items-center gap-2 flex-wrap justify-end shrink-0">
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
            {[{ id: '30d', label: '30 يوم' }, { id: '90d', label: '3 أشهر' }, { id: 'all', label: 'الكل' }].map((t) => (
              <button key={t.id} type="button" onClick={() => setTimeframe(t.id)} className={`h-7 px-3 text-[11px] font-bold rounded-full transition cursor-pointer whitespace-nowrap border ${timeframe === t.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
                {t.label}
              </button>
            ))}
          </div>

          <button type="button" onClick={() => onOpenModal('feedback')} title="تسجيل تقييم عميل" className="h-8 px-3 text-[11px] font-bold bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" /></svg>
            <span>تقييم عميل</span>
          </button>

          <button type="button" onClick={() => onOpenModal('case_hub')} title="تسجيل عيب أو شكوى عميل أو مرتجع" className="lp-brand-cta h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" /></svg>
            <span>تسجيل حالة</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 shrink-0">
        {kpiCards.map((k) => (
          <div key={k.label} onClick={k.onClick} title={k.title} className={`py-2 px-3 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap transition ${k.onClick ? 'cursor-pointer hover:border-slate-300 dark:hover:border-slate-700' : ''}`}>
            <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>{k.label}</span>
            <span dir={k.ltr ? 'ltr' : undefined} className="text-[12px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: k.color }}>{k.val}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default FeedbackHeader;
