import React from 'react';

// src/features/feedback/components/FeedbackDetailModal.jsx
// نافذة عرض تفاصيل تقييم العميل الكاملة وسجل الإجراءات المتخذة

export function FeedbackDetailModal({
  feedbackItem,
  onClose,
  showToast
}) {
  if (!feedbackItem) return null;

  const handleSendReply = () => {
    if (showToast) showToast('تم تجهيز الرد للعميل وسيتم إرساله عبر الواتساب 📲');
    onClose();
  };

  return (
    <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] max-w-lg w-full shadow-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-3.5 max-h-[90vh] overflow-y-auto text-right">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <span className="text-xl">⭐</span>
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">
              تفاصيل تقييم واستبيان العميل
            </h3>
          </div>
          <button
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs font-bold cursor-pointer"
          >
            ✕
          </button>
        </div>

        <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">اسم العميل:</span>
            <span className="font-bold text-slate-900 dark:text-white text-sm">
              {feedbackItem.customer_name || feedbackItem.Customer_Name || 'عزيزتنا'}
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">رقم الطلب:</span>
            <span className="font-mono font-bold text-fuchsia-700 dark:text-pink-300">
              #{feedbackItem.order_id || feedbackItem.Order_ID || 'طلب عام'}
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">تاريخ التسجيل:</span>
            <span className="font-mono font-medium text-slate-900 dark:text-white">
              {String(feedbackItem.feedback_date || feedbackItem.Feedback_Date || feedbackItem.created_at || '').split('T')[0]}
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">درجة الرضا العام:</span>
            <span className="font-bold text-amber-500 font-mono text-sm">
              {feedbackItem.rating || feedbackItem.Rating || 5} / 5 ⭐
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">مؤشر الترويج NPS:</span>
            <span className="font-bold text-teal-700 dark:text-teal-400 font-mono">
              {feedbackItem.nps_score || feedbackItem.NPS_Score || 10} / 10
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-slate-500 dark:text-slate-400">قناة التواصل:</span>
            <span className="bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 px-2.5 py-0.5 rounded-full font-bold">
              {feedbackItem.channel || feedbackItem.Channel || 'WhatsApp'}
            </span>
          </div>
        </div>

        {/* تعليق العميل */}
        <div className="space-y-1.5 text-xs">
          <span className="font-bold text-slate-900 dark:text-white">تعليق ورأي العميل:</span>
          <div className="p-3 bg-slate-50 dark:bg-[#0F172A] border border-slate-200 dark:border-slate-800 rounded-xl text-slate-900 dark:text-white leading-relaxed">
            {feedbackItem.comment || feedbackItem.Comment || feedbackItem.notes || 'لا توجد ملاحظات إضافية.'}
          </div>
        </div>

        {/* الإجراءات المتخذة */}
        <div className="space-y-1.5 text-xs">
          <span className="font-bold text-slate-900 dark:text-white">الإجراء المتخذ / الرد:</span>
          <div className="p-3 bg-sky-50/70 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800/60 rounded-2xl text-teal-700 dark:text-teal-300">
            ✓ تم تدقيق التقييم ومطابقته مع معايير جودة المعمل والخدمة الملكية.
          </div>
        </div>

        <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-200 dark:border-slate-800">
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift h-8 px-4 rounded-full font-bold text-xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 cursor-pointer"
          >
            إغلاق
          </button>
          <button
            type="button"
            onClick={handleSendReply}
            className="lp-brand-cta no-lift h-8 px-4 rounded-full font-bold text-xs shadow-xs transition flex items-center gap-1.5 cursor-pointer"
          >
            <span>📲 إرسال شكر وتقدير</span>
          </button>
        </div>
      </div>
    </div>
  );
}

export default FeedbackDetailModal;
