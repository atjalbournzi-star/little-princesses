import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/feedback/components/FeedbackCapaTab.jsx
// تبويب خطط الإجراءات التصحيحية والوقائية (CAPA Studio)

export function FeedbackCapaTab({
  correctiveActions = [],
  onOpenModal,
  onUpdateCAPAStatus
}) {
  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">خطط الإجراءات التصحيحية والوقائية (CAPA Studio)</h3>
            <span className="text-[11px] bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400 font-bold px-2 py-0.5 rounded-full border border-sky-200 dark:border-sky-800/60">
              {correctiveActions.filter(a => a.status !== 'Completed').length} خطة قيد التنفيذ
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">معالجة الأسباب الجذرية للعيوب وشكاوى المعمل لمنع تكرارها وتحقيق المطابقة الصناعية</p>
        </div>
        <button
          onClick={() => onOpenModal('capa')}
          className="lp-brand-cta no-lift h-8 px-4 rounded-full text-xs font-bold shadow-xs cursor-pointer flex items-center gap-1.5 self-start sm:self-auto transition"
        >
          <span>➕ خطة تصحيح جديدة</span>
        </button>
      </div>

      <DataTable
        variant="comfortable"
        wrapperClassName="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"
        theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
        rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors"
        emptyMessage="لا توجد إجراءات تصحيحية مسجلة حالياً 🛡️"
        rows={correctiveActions}
        rowKey={(_, idx) => idx}
        columns={[
          { key: 'id', header: 'رقم الإجراء والتاريخ', render: (act, idx) => (<><div className="font-bold font-mono text-fuchsia-700 dark:text-pink-300">#{act.id || act.action_id || `CAPA-${idx + 1}`}</div><div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">{String(act.start_date || act.created_at || '').split('T')[0]}</div></>) },
          { key: 'type', header: 'النوع', cellClassName: 'font-semibold text-slate-900 dark:text-white', render: (act) => (act.action_type === 'preventive' ? 'وقائي 🛡️' : 'تصحيحي 🔧') },
          { key: 'problem', header: 'المشكلة المرصودة', cellClassName: 'font-bold text-slate-900 dark:text-white max-w-xs truncate', render: (act) => act.problem_statement || act.problem || act.title || '--' },
          { key: 'root_cause', header: 'السبب الجذري', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', render: (act) => act.root_cause || '--' },
          { key: 'desc', header: 'الإجراء المعتمد', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', render: (act) => act.action_description || act.description || '--' },
          { key: 'responsible', header: 'المسؤول', cellClassName: 'text-slate-900 dark:text-white font-medium', render: (act) => act.responsible_person || act.responsible || 'مدير المعمل' },
          { key: 'priority', header: 'الأولوية', align: 'center', render: (act) => <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${act.priority === 'High' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'}`}>{act.priority || 'Medium'}</span> },
          { key: 'status', header: 'الحالة', align: 'center', render: (act) => <span className={`px-2 py-0.5 rounded text-[10.5px] font-bold ${act.status === 'Completed' ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60' : 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60'}`}>{act.status === 'Completed' ? 'مكتمل ✅' : 'قيد التنفيذ ⏳'}</span> },
          { key: 'actions', header: 'إجراء', align: 'center', render: (act) => (act.status !== 'Completed' ? <button onClick={() => onUpdateCAPAStatus(act, 'Completed')} className="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/50 dark:hover:bg-emerald-900/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 rounded-full text-[10px] font-bold transition cursor-pointer">إنهاء الإجراء ✅</button> : null) },
        ]}
      />
    </div>
  );
}

export default FeedbackCapaTab;
