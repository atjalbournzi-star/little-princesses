import React from 'react';
import { Feedback } from '../../Feedback.jsx';

// src/features/feedback/components/FeedbackList.jsx
// جدول استبيانات ورضا العملاء (Customer Feedback & NPS)

export function FeedbackList({
  feedback = [],
  onOpenFeedbackModal,
  onViewFeedbackDetail
}) {
  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">سجل استبيانات ورضا العملاء (Customer Feedback & NPS)</h3>
            <span className="text-[11px] bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400 font-bold px-2.5 py-0.5 rounded-full border border-sky-200 dark:border-sky-800/60">
              {(feedback || []).length} استبيان مسجل
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">سجل حقيقي متصل بقاعدة بيانات PostgreSQL السحابية (سوبابيز)</p>
        </div>
        <button
          onClick={onOpenFeedbackModal}
          className="lp-brand-cta no-lift h-8 px-4 rounded-full text-xs font-bold shadow-xs transition flex items-center gap-1.5 cursor-pointer self-start sm:self-auto"
        >
          <span>➕ تقييم عميل جديد</span>
        </button>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
        <table className="w-full text-right text-xs">
          <thead>
            <tr className="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800">
              <th className="p-3">التاريخ والطلب</th>
              <th className="p-3">اسم العميل</th>
              <th className="p-3 text-center">التقييم (1-5)</th>
              <th className="p-3 text-center">مؤشر NPS</th>
              <th className="p-3">نوع التقييم</th>
              <th className="p-3">التعليق والملاحظات</th>
              <th className="p-3 text-center">القناة</th>
              <th className="p-3 text-center">تفاصيل</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]">
            {(!feedback || feedback.length === 0) ? (
              <tr>
                <td colSpan="8" className="p-10 text-center text-slate-500 dark:text-slate-400">
                  لا توجد تقييمات مسجلة حتى الآن ⭐
                </td>
              </tr>
            ) : (
              feedback.map((fb, idx) => (
                <tr key={idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="p-3">
                    <div className="font-bold font-mono text-fuchsia-700 dark:text-pink-300">
                      #{fb.order_id || fb.Order_ID || 'طلب'}
                    </div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                      {String(fb.feedback_date || fb.Feedback_Date || fb.created_at || '').split('T')[0]}
                    </div>
                  </td>
                  <td className="p-3 font-bold text-slate-900 dark:text-white">
                    {fb.customer_name || fb.Customer_Name || 'عزيزتنا'}
                  </td>
                  <td className="p-3 text-center font-bold font-mono text-amber-600 dark:text-amber-400">
                    {fb.rating || fb.Rating || 5} ⭐
                  </td>
                  <td className="p-3 text-center font-bold font-mono text-teal-700 dark:text-teal-400">
                    {fb.nps_score || fb.NPS_Score || 10} / 10
                  </td>
                  <td className="p-3 text-slate-500 dark:text-slate-400">
                    {fb.feedback_type || fb.Feedback_Type || 'NPS'}
                  </td>
                  <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">
                    {fb.comment || fb.Comment || fb.notes || '--'}
                  </td>
                  <td className="p-3 text-center font-semibold text-[11px]">
                    {fb.channel || fb.Channel || 'WhatsApp'}
                  </td>
                  <td className="p-3 text-center">
                    <button
                      onClick={() => onViewFeedbackDetail(fb)}
                      className="lp-crm-btn-secondary no-lift h-7 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 transition cursor-pointer"
                    >
                      عرض 👁️
                    </button>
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

export default FeedbackList;
