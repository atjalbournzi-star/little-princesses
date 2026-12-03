import React from 'react';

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

      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
        <table className="w-full text-right text-xs">
          <thead>
            <tr className="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800">
              <th className="p-3">رقم الإجراء والتاريخ</th>
              <th className="p-3">النوع</th>
              <th className="p-3">المشكلة المرصودة</th>
              <th className="p-3">السبب الجذري</th>
              <th className="p-3">الإجراء المعتمد</th>
              <th className="p-3">المسؤول</th>
              <th className="p-3 text-center">الأولوية</th>
              <th className="p-3 text-center">الحالة</th>
              <th className="p-3 text-center">إجراء</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]">
            {correctiveActions.length === 0 ? (
              <tr><td colSpan="9" className="p-10 text-center text-slate-500 dark:text-slate-400">لا توجد إجراءات تصحيحية مسجلة حالياً 🛡️</td></tr>
            ) : (
              correctiveActions.map((act, idx) => (
                <tr key={idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="p-3">
                    <div className="font-bold font-mono text-fuchsia-700 dark:text-pink-300">#{act.id || act.action_id || `CAPA-${idx+1}`}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">{String(act.start_date || act.created_at || '').split('T')[0]}</div>
                  </td>
                  <td className="p-3 font-semibold text-slate-900 dark:text-white">
                    {act.action_type === 'preventive' ? 'وقائي 🛡️' : 'تصحيحي 🔧'}
                  </td>
                  <td className="p-3 font-bold text-slate-900 dark:text-white max-w-xs truncate">{act.problem_statement || act.problem || act.title || '--'}</td>
                  <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">{act.root_cause || '--'}</td>
                  <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">{act.action_description || act.description || '--'}</td>
                  <td className="p-3 text-slate-900 dark:text-white font-medium">{act.responsible_person || act.responsible || 'مدير المعمل'}</td>
                  <td className="p-3 text-center">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      act.priority === 'High' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                    }`}>
                      {act.priority || 'Medium'}
                    </span>
                  </td>
                  <td className="p-3 text-center">
                    <span className={`px-2 py-0.5 rounded text-[10.5px] font-bold ${
                      act.status === 'Completed' ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60' : 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60'
                    }`}>
                      {act.status === 'Completed' ? 'مكتمل ✅' : 'قيد التنفيذ ⏳'}
                    </span>
                  </td>
                  <td className="p-3 text-center">
                    {act.status !== 'Completed' && (
                      <button
                        onClick={() => onUpdateCAPAStatus(act, 'Completed')}
                        className="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/50 dark:hover:bg-emerald-900/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 rounded-full text-[10px] font-bold transition cursor-pointer"
                      >
                        إنهاء الإجراء ✅
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default FeedbackCapaTab;
