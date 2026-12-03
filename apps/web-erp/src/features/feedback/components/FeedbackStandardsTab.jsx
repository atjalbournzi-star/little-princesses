import React from 'react';
import { Settings } from '../../Settings.jsx';

// src/features/feedback/components/FeedbackStandardsTab.jsx
// معايير الفحص ونقاط التفتيش والمستهدفات وسجل الجودة والتقارير الرئيسي

export function FeedbackStandardsTab({
  activeTab,
  checkpoints = [],
  qualitySettings = [],
  masterEvaluations = [],
  onOpenModal
}) {
  return (
    <div className="space-y-2.5">
      {/* 1. تبويب نقاط التفتيش والمعايير والمستهدفات */}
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

            <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
              <table className="w-full text-right text-xs">
                <thead>
                  <tr className="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800">
                    <th className="p-3">المرحلة الإنتاجية</th>
                    <th className="p-3">اسم معيار الفحص</th>
                    <th className="p-3">الوصف والشروط</th>
                    <th className="p-3 text-center">التفاوت المسموح (Tolerance)</th>
                    <th className="p-3 text-center">إلزامي</th>
                    <th className="p-3 text-center">الحالة</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]">
                  {checkpoints.length === 0 ? (
                    <tr><td colSpan="6" className="p-10 text-center text-slate-500 dark:text-slate-400">جاري تحميل نقاط التفتيش من سوبابيز...</td></tr>
                  ) : (
                    checkpoints.map((chk, idx) => (
                      <tr key={idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                        <td className="p-3 font-bold text-fuchsia-700 dark:text-pink-300">{chk.production_stage || 'الفحص النهائي'}</td>
                        <td className="p-3 font-bold text-slate-900 dark:text-white">{chk.checkpoint_name}</td>
                        <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs">{chk.criteria || chk.description || '--'}</td>
                        <td className="p-3 text-center font-mono font-bold text-teal-700 dark:text-teal-400">±{chk.tolerance || 0} سم</td>
                        <td className="p-3 text-center">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${chk.required !== false ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'}`}>
                            {chk.required !== false ? 'إلزامي ⚠️' : 'إرشادي ℹ️'}
                          </span>
                        </td>
                        <td className="p-3 text-center">
                          <span className="px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 text-[10px] font-bold">
                            نشط 🟢
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* مستهدفات الأداء والمؤشرات */}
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

      {/* 2. تبويب سجل الجودة الرئيسي */}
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

          <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
            <table className="w-full text-right text-xs">
              <thead>
                <tr className="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800">
                  <th className="p-3">رقم التقييم والتاريخ</th>
                  <th className="p-3">نوع التقييم والكيان</th>
                  <th className="p-3">القسم</th>
                  <th className="p-3 text-center">الدرجة</th>
                  <th className="p-3 text-center">النسبة %</th>
                  <th className="p-3">المعيار والتعليق</th>
                  <th className="p-3 text-center">الحالة</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]">
                {masterEvaluations.length === 0 ? (
                  <tr><td colSpan="7" className="p-10 text-center text-slate-500 dark:text-slate-400">لا توجد تقييمات رئيسية مسجلة حتى الآن</td></tr>
                ) : (
                  masterEvaluations.map((ev, idx) => (
                    <tr key={idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="p-3">
                        <div className="font-bold font-mono text-fuchsia-700 dark:text-pink-300">#{ev.record_id || ev.Record_ID}</div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">{String(ev.record_date || ev.Record_Date || '').split('T')[0]}</div>
                      </td>
                      <td className="p-3 font-bold text-slate-900 dark:text-white">{ev.evaluation_type || ev.Evaluation_Type}: {ev.entity_name || ev.Entity_Name || 'عام'}</td>
                      <td className="p-3 text-slate-500 dark:text-slate-400">{ev.department || ev.Department || 'الإنتاج'}</td>
                      <td className="p-3 text-center font-mono font-bold text-amber-600 dark:text-amber-400">{ev.score || ev.Score} / {ev.max_score || ev.Max_Score || 5}</td>
                      <td className="p-3 text-center font-mono font-bold text-teal-700 dark:text-teal-400">{ev.percentage || ev.Percentage}%</td>
                      <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">{ev.quality_criteria || ev.Quality_Criteria} • {ev.comment || ev.Comment || '--'}</td>
                      <td className="p-3 text-center font-bold">{ev.status || ev.Status || 'Active'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default FeedbackStandardsTab;
