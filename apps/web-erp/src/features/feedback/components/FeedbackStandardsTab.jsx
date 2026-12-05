import React from 'react';
import { Settings } from '../../Settings.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/feedback/components/FeedbackStandardsTab.jsx
// معايير الفحص ونقاط التفتيش والمستهدفات وسجل الجودة والتقارير الرئيسي

const CHECKPOINT_COLS = [
  { key: 'stage', header: 'المرحلة الإنتاجية', cellClassName: 'font-bold text-fuchsia-700 dark:text-pink-300', render: (chk) => chk.production_stage || 'الفحص النهائي' },
  { key: 'checkpoint_name', header: 'اسم معيار الفحص', cellClassName: 'font-bold text-slate-900 dark:text-white' },
  { key: 'desc', header: 'الوصف والشروط', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs', render: (chk) => chk.criteria || chk.description || '--' },
  { key: 'tolerance', header: 'التفاوت المسموح (Tolerance)', align: 'center', mono: true, cellClassName: 'font-bold text-teal-700 dark:text-teal-400', render: (chk) => `${chk.tolerance || 0} سم` },
  { key: 'required', header: 'إلزامي', align: 'center', render: (chk) => (
    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${chk.required !== false ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'}`}>
      {chk.required !== false ? 'إلزامي ⚠️' : 'إرشادي ℹ️'}
    </span>
  ) },
  { key: 'status', header: 'الحالة', align: 'center', render: () => (
    <span className="px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 text-[10px] font-bold">
      نشط 🟢
    </span>
  ) },
];

const MASTER_EVAL_COLS = [
  { key: 'record', header: 'رقم التقييم والتاريخ', render: (ev) => (
    <>
      <div className="font-bold font-mono text-fuchsia-700 dark:text-pink-300">#{ev.record_id || ev.Record_ID}</div>
      <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">{String(ev.record_date || ev.Record_Date || '').split('T')[0]}</div>
    </>
  ) },
  { key: 'entity', header: 'نوع التقييم والكيان', cellClassName: 'font-bold text-slate-900 dark:text-white', render: (ev) => `${ev.evaluation_type || ev.Evaluation_Type}: ${ev.entity_name || ev.Entity_Name || 'عام'}` },
  { key: 'dept', header: 'القسم', cellClassName: 'text-slate-500 dark:text-slate-400', render: (ev) => ev.department || ev.Department || 'الإنتاج' },
  { key: 'score', header: 'الدرجة', align: 'center', mono: true, cellClassName: 'font-bold text-amber-600 dark:text-amber-400', render: (ev) => `${ev.score || ev.Score} / ${ev.max_score || ev.Max_Score || 5}` },
  { key: 'pct', header: 'النسبة %', align: 'center', mono: true, cellClassName: 'font-bold text-teal-700 dark:text-teal-400', render: (ev) => `${ev.percentage || ev.Percentage}%` },
  { key: 'criteria', header: 'المعيار والتعليق', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', render: (ev) => `${ev.quality_criteria || ev.Quality_Criteria}  ${ev.comment || ev.Comment || '--'}` },
  { key: 'status', header: 'الحالة', align: 'center', cellClassName: 'font-bold', render: (ev) => ev.status || ev.Status || 'Active' },
];

const COMFORTABLE_THEME = {
  variant: 'comfortable',
  wrapperClassName: 'overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800',
  theadRowClassName: 'bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800',
  tbodyClassName: 'divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]',
  rowClassName: 'hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors',
};

export function FeedbackStandardsTab({
  activeTab,
  checkpoints = [],
  qualitySettings = [],
  masterEvaluations = [],
  onOpenModal
}) {
  return (
    <div className="space-y-2.5">
      {activeTab === 'standards' && (
        <div className="space-y-2.5">
          <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
              <div>
                <h3 className="font-bold text-sm text-slate-900 dark:text-white">نقاط التفتيش ومعايير الفحص المعتمدة (Quality Checkpoints)</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">معايير فحص إجبارية واختيارية مبرمجة في خط الإنتاج ومعمل الخياطة الفاخرة</p>
              </div>
              <span className="text-xs font-bold text-rose-700 dark:text-pink-300 bg-rose-50 dark:bg-pink-950/60 px-3 py-1 rounded-xl">
                {checkpoints.length} نقاط تفتيش نشطة
              </span>
            </div>

            <DataTable
              {...COMFORTABLE_THEME}
              columns={CHECKPOINT_COLS}
              rows={checkpoints}
              rowKey={(chk, idx) => chk.id || idx}
              emptyMessage="جاري تحميل نقاط التفتيش من سوبابيز..."
            />
          </div>

          <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
            <div className="pb-3 border-b border-slate-200 dark:border-slate-800">
              <h3 className="font-bold text-sm text-slate-900 dark:text-white">مستهدفات ومحددات الجودة الإدارية (Quality Thresholds & Settings)</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">المستهدفات والحدود الحرجة المعتمدة لاحتساب كفاءة المعمل ومؤشر OQS</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {qualitySettings.map((s, idx) => (
                <div key={idx} className="lp-crm-section-box p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0B132B]/70 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-xs text-slate-900 dark:text-white">{s.metric_name}</span>
                    <span className="font-mono text-[10px] bg-white dark:bg-slate-900 px-2 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 text-fuchsia-700 dark:text-pink-300 font-bold">{s.metric_code}</span>
                  </div>
                  <div className="flex items-baseline justify-between pt-1">
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">المستهدف القياسي:</span>
                    <span className="font-mono font-bold text-sm text-teal-700 dark:text-teal-400">{s.target}%</span>
                  </div>
                  <div className="flex items-baseline justify-between text-[11px] text-slate-500 dark:text-slate-400">
                    <span>الحد التحذيري:</span>
                    <span className="font-mono text-amber-600 font-bold">{s.warning_threshold}%</span>
                  </div>
                  <div className="flex items-baseline justify-between text-[11px] text-slate-500 dark:text-slate-400">
                    <span>الحد الحرج:</span>
                    <span className="font-mono text-rose-600 dark:text-rose-400 font-bold">{s.critical_threshold}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'master_ledger' && (
        <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <h3 className="font-bold text-sm text-slate-900 dark:text-white">سجل الجودة والتقييمات الرئيسي (Master Quality Ledger)</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">سجل الجودة المؤسسي المعتمد بجميع المعايير القياسية (سوبابيز)</p>
            </div>
            <button
              onClick={() => onOpenModal('eval')}
              className="lp-brand-cta no-lift h-8 px-4 rounded-full text-xs font-bold shadow-xs cursor-pointer transition"
            >
              ➕ إضافة تقييم للسجل الرئيسي
            </button>
          </div>

          <DataTable
            {...COMFORTABLE_THEME}
            columns={MASTER_EVAL_COLS}
            rows={masterEvaluations}
            rowKey={(ev, idx) => ev.record_id || ev.Record_ID || idx}
            emptyMessage="لا توجد تقييمات رئيسية مسجلة حتى الآن"
          />
        </div>
      )}
    </div>
  );
}

export default FeedbackStandardsTab;
