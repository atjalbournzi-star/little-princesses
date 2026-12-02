import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/feedback/components/FeedbackHeader.jsx
// ترويسة إدارة الجودة الشاملة الموحدة بأزرار ثلاثية متناغمة ومؤشرات أداء بالعملة الديناميكية

export function FeedbackHeader({
  metrics,
  currencyDisplay,
  timeframe = 'all',
  setTimeframe,
  onOpenModal,
  onShowFormula,
  onShowLineage,
}) {
  const activeDef = CurrencyService.getActiveCurrencyDef(currencyDisplay);
  const currCode = activeDef.code || '';
  const hasCopq = Number(metrics?.totalCOPQ || 0) > 0;
  const hasInspections = Number(metrics?.totalInspectionsCount || 0) > 0 && metrics?.oqs !== null && metrics?.oqs !== undefined;

  return (
    <div className="shrink-0 space-y-1.5 select-none text-right" dir="rtl">
      {/* 1. ترويسة مدمجة بثلاثة إجراءات متماسكة */}
      <div className="min-h-[36px] py-1 px-3 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl flex flex-wrap items-center justify-between gap-2 shrink-0 select-none">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 lp-mini-medallion flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>
          <span className="text-xs font-extrabold truncate" style={{ color: 'var(--lp-ws-text)' }}>
            إدارة الجودة الشاملة (QA)
          </span>
        </div>

        <div className="flex items-center gap-1.5 shrink-0 flex-wrap">
          {/* فلاتر الفترة الزمنية */}
          <div className="flex items-center bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 p-0.5 rounded-lg shrink-0">
            {[
              { id: '30d', label: '30 يوم' },
              { id: '90d', label: '3 أشهر' },
              { id: 'all', label: 'الكل' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTimeframe(t.id)}
                className={`no-lift px-2 py-0.5 rounded-md text-[10.5px] font-bold transition cursor-pointer whitespace-nowrap ${
                  timeframe === t.id
                    ? 'lp-brand-cta shadow-xs'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* 1. الإجراء الرئيسي: + فحص جديد */}
          <button
            type="button"
            onClick={() => onOpenModal('inspection')}
            className="lp-brand-cta h-7 px-3 text-[11px] font-extrabold rounded-lg shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0"
            title="فحص فني جديد"
          >
            <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" />
            </svg>
            <span>فحص جديد</span>
          </button>

          {/* 2. الإجراء المدمج: تسجيل حالة (عيب / شكوى / مرتجع) */}
          <button
            type="button"
            onClick={() => onOpenModal('case_hub')}
            className="h-7 px-3 text-[11px] font-bold rounded-lg border flex items-center gap-1.5 transition cursor-pointer shrink-0"
            style={{
              backgroundColor: 'var(--lp-ws-medallion-bg)',
              color: 'var(--lp-ws-medallion-fg)',
              borderColor: 'var(--lp-ws-medallion-border)',
            }}
            title="تسجيل عيب أو شكوى عميل أو مرتجع"
          >
            <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <span>تسجيل حالة (عيب / شكوى / مرتجع)</span>
          </button>

          {/* 3. الإجراء الثانوي: تقييم عميل */}
          <button
            type="button"
            onClick={() => onOpenModal('feedback')}
            className="h-7 px-3 text-[11px] font-bold rounded-lg border flex items-center gap-1.5 transition cursor-pointer shrink-0"
            style={{
              backgroundColor: 'var(--lp-ws-surface-muted)',
              color: 'var(--lp-ws-text)',
              borderColor: 'var(--lp-ws-border)',
            }}
            title="تسجيل تقييم عميل"
          >
            <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
            </svg>
            <span>تقييم عميل</span>
          </button>
        </div>
      </div>

      {/* 2. شريط المؤشرات الإحصائية الستة المدمج */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-1.5 shrink-0">
        <div
          onClick={onShowFormula}
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap cursor-pointer transition"
          title="مؤشر الجودة العام OQS - انقر لمعرفة طريقة الحساب"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>مؤشر الجودة OQS</span>
          <span className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            {hasInspections ? `${metrics.oqs}/100` : '--'}
          </span>
        </div>

        <div
          onClick={() => onShowLineage?.({ title: 'سجل العيوب والتعديلات المسجلة', records: metrics?.rawDefects || [], type: 'defects' })}
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap cursor-pointer transition"
          title="معدل العيوب - انقر لعرض التفاصيل"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>معدل العيوب</span>
          <span className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>
            {hasInspections && metrics?.defectRate !== null && metrics?.defectRate !== undefined ? `${metrics.defectRate}%` : '--'}
          </span>
        </div>

        <div
          onClick={() => onShowLineage?.({ title: 'تفاصيل التكلفة المالية للجودة الرديئة (COPQ)', records: metrics?.rawMaintenanceExpenses || [], type: 'copq' })}
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap cursor-pointer transition"
          title="تكلفة الجودة الرديئة COPQ"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>تكلفة الرديئة COPQ</span>
          <span
            dir="ltr"
            className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums"
            style={{ color: hasCopq ? 'var(--lp-ws-danger)' : 'var(--lp-ws-text)' }}
          >
            {(metrics?.totalCOPQ || 0).toLocaleString('en-US')} {currCode}
          </span>
        </div>

        <div
          onClick={() => onShowLineage?.({ title: 'سجل استبيانات ورضا العملاء', records: metrics?.rawFeedback || [], type: 'nps' })}
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap cursor-pointer transition"
          title="صافي الترويج NPS"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>صافي الترويج NPS</span>
          <span className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            {metrics?.nps !== null && metrics?.nps !== undefined ? `+${metrics.nps}` : '--'}
          </span>
        </div>

        <div
          onClick={() => onShowLineage?.({ title: 'سجل عمليات فحص الجودة (Inspections)', records: metrics?.rawInspections || [], type: 'inspections' })}
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap cursor-pointer transition"
          title="نسبة نجاح الفحص من المرة الأولى FPY"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>نجاح الفحص FPY</span>
          <span className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: 'var(--lp-ws-success)' }}>
            {metrics?.firstPassYield !== null && metrics?.firstPassYield !== undefined ? `${metrics.firstPassYield}%` : '--'}
          </span>
        </div>

        <div
          className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between whitespace-nowrap"
          title="جودة الموردين والخامات SQS"
        >
          <span className="text-[11px] font-medium" style={{ color: 'var(--lp-ws-text-muted)' }}>جودة الموردين SQS</span>
          <span className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>
            {metrics?.suppScore !== null && metrics?.suppScore !== undefined ? `${metrics.suppScore}/100` : '--'}
          </span>
        </div>
      </div>
    </div>
  );
}

export default FeedbackHeader;
