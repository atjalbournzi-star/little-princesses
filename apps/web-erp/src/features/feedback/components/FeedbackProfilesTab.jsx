import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/feedback/components/FeedbackProfilesTab.jsx
// جداول جودة الخامات والأقمشة والموردين المتوافقة مع هوية السندات المالية

export function FeedbackProfilesTab({
  activeTab = 'materials',
  productQualityProfiles = [],
  fabricQualityProfiles = []
}) {
  return (
    <div className="space-y-1.5 select-none text-right" dir="rtl">
      {/* جدول تحليل جودة الأقمشة والخامات والموردين المدمج */}
      <div className="bg-white dark:bg-[#111C38] rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 shadow-xs space-y-2">
        <div className="flex items-center justify-between pb-1.5 border-b border-slate-200 dark:border-slate-800">
          <h3 className="font-bold text-[11.5px] text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-600 dark:text-pink-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
            </svg>
            <span>جودة الخامات والموردين</span>
          </h3>
          <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-100 dark:bg-[#0B132B] text-cyan-600 dark:text-cyan-400 border border-slate-200 dark:border-slate-700">
            {fabricQualityProfiles.length} خامة مسجلة
          </span>
        </div>

        <DataTable
          variant="dense"
          wrapperClassName="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800 custom-scrollbar"
          tableClassName="w-full text-right border-collapse"
          theadClassName="sticky top-0 z-10 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800"
          thClassName="h-7.5 py-1 px-2.5 text-[11px] font-bold text-slate-800 dark:text-slate-200 uppercase tracking-tight"
          tdClassName="py-1 px-2.5"
          emptyMessage={<p className="text-xs font-bold text-slate-800 dark:text-slate-100">لا توجد خامات أو فواتير توريد مسجلة حالياً بالمخزن</p>}
          emptyClassName="py-8 text-center bg-slate-50/50 dark:bg-[#0B132B]/50"
          rows={fabricQualityProfiles}
          rowKey={(_, idx) => idx}
          columns={[
            { key: 'name', header: 'اسم الخامة / القماش', cellClassName: 'font-bold text-slate-900 dark:text-white' },
            { key: 'modelsUsed', header: 'الموديلات المرتبطة', align: 'center', mono: true, cellClassName: 'text-slate-700 dark:text-slate-300', render: (f) => f.modelsUsed || 1 },
            { key: 'totalSold', header: 'القطع المباعة', align: 'center', mono: true, cellClassName: 'font-bold text-slate-700 dark:text-slate-200', render: (f) => f.totalSold || 0 },
            { key: 'defectRate', header: 'معدل العيوب', align: 'center', mono: true, cellClassName: 'font-bold text-rose-600 dark:text-rose-400', render: (f) => `${f.defectRate}%` },
            { key: 'returnRate', header: 'معدل المرتجعات', align: 'center', mono: true, cellClassName: 'font-bold text-amber-600 dark:text-amber-400', render: (f) => `${f.returnRate}%` },
            { key: 'satisfaction', header: 'رضا العملاء', align: 'center', cellClassName: 'font-bold text-cyan-600 dark:text-cyan-400', render: (f) => f.customerSatisfaction || '--' },
            { key: 'score', header: 'درجة الجودة', align: 'center', render: (f) => <span className="px-2 py-0.2 rounded font-bold font-mono text-[10.5px] bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60">{f.qualityScore !== null ? `${f.qualityScore} / 100` : '--'}</span> },
            { key: 'sample', header: 'العينة والثقة', align: 'center', mono: true, cellClassName: 'text-[10px] text-slate-500 dark:text-slate-400', render: (f) => `${f.sampleSize} حالة (${f.confidence})` },
            { key: 'verdict', header: 'التقييم الفني', align: 'center', cellClassName: 'font-semibold text-[10.5px] text-slate-700 dark:text-slate-300', render: (f) => f.verdict || 'مطابق للمعايير' },
          ]}
        />
      </div>
    </div>
  );
}

export default FeedbackProfilesTab;
