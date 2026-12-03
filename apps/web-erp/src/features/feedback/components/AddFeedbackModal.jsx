import React from 'react';
import { Feedback } from '../../Feedback.jsx';

// src/features/feedback/components/AddFeedbackModal.jsx
// نافذة تسجيل تقييم واستبيان عميل جديد

export function AddFeedbackModal({
  isOpen,
  onClose,
  customers = [],
  orders = [],
  feedbackForm,
  setFeedbackForm,
  onSubmit,
  isSubmitting
}) {
  if (!isOpen) return null;

  const inputCls = "w-full h-9 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium placeholder:text-slate-400 focus:border-fuchsia-600 transition-all outline-none";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";

  return (
    <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] max-w-xl w-full shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden max-h-[90vh] overflow-y-auto text-right">
        <div className="lp-crm-portal-header flex items-center justify-between border-b border-slate-200 dark:border-slate-800 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <span className="text-xl">⭐</span>
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">
              تسجيل تقييم واستبيان عميل (Customer Feedback)
            </h3>
          </div>
          <button
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs font-bold cursor-pointer"
          >
            ✕
          </button>
        </div>

        <form onSubmit={onSubmit} className="p-5 space-y-3.5">
          <div className="grid grid-cols-2 gap-3.5">
            <div>
              <label className={labelCls}>اسم العميل</label>
              <select
                value={feedbackForm.customer_name}
                onChange={e => setFeedbackForm({ ...feedbackForm, customer_name: e.target.value })}
                className={inputCls}
                required
              >
                <option value="">-- اختر العميل --</option>
                {customers.map(c => (
                  <option key={c.id || c.name} value={c.name || c['اسم_العميل']}>
                    {c.name || c['اسم_العميل']}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className={labelCls}>رقم الطلب المرتبط (اختياري)</label>
              <input
                type="text"
                value={feedbackForm.order_id || ''}
                onChange={e => setFeedbackForm({ ...feedbackForm, order_id: e.target.value })}
                className={inputCls}
                placeholder="ORD-..."
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3.5">
            <div>
              <label className={labelCls}>التقييم العام للرضا (1 - 5)</label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min="1"
                  max="5"
                  value={feedbackForm.rating}
                  onChange={e => setFeedbackForm({ ...feedbackForm, rating: e.target.value })}
                  className={inputCls + " text-center font-mono font-bold text-amber-500"}
                  required
                />
                <span className="text-sm">⭐</span>
              </div>
            </div>

            <div>
              <label className={labelCls}>قناة وصول التقييم</label>
              <select
                value={feedbackForm.channel}
                onChange={e => setFeedbackForm({ ...feedbackForm, channel: e.target.value })}
                className={inputCls}
              >
                <option value="WhatsApp">واتساب (WhatsApp)</option>
                <option value="Visit">زيارة المعرض</option>
                <option value="Phone">مكالمة هاتفية</option>
                <option value="Instagram">انستغرام</option>
              </select>
            </div>
          </div>

          <div>
            <label className={labelCls}>نوع الملاحظة</label>
            <select
              value={feedbackForm.feedback_type || 'NPS'}
              onChange={e => setFeedbackForm({ ...feedbackForm, feedback_type: e.target.value })}
              className={inputCls}
            >
              <option value="NPS">استبيان رضا عام (NPS)</option>
              <option value="Praise">إشادة ومديح بالجودة</option>
              <option value="Suggestion">اقتراح تحسين وتطوير</option>
              <option value="Complaint">ملاحظة / شكوى</option>
            </select>
          </div>

          <div>
            <label className={labelCls}>تعليق ورأي العميل</label>
            <textarea
              rows="3"
              value={feedbackForm.comment}
              onChange={e => setFeedbackForm({ ...feedbackForm, comment: e.target.value })}
              className="w-full p-3 bg-white dark:bg-[#0F172A] border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white rounded-xl text-xs outline-none resize-none focus:border-fuchsia-600"
              placeholder="اكتب تعليق العميل هنا بدقة..."
            />
          </div>

          <div className="flex justify-end gap-2.5 pt-2 border-t border-slate-200 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="lp-crm-btn-secondary no-lift h-8 px-4 rounded-full font-bold text-xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 cursor-pointer"
            >
              إلغاء
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="lp-brand-cta no-lift h-8 px-5 rounded-full font-bold text-xs shadow-xs cursor-pointer flex items-center gap-1.5"
            >
              <span>{isSubmitting ? 'جاري الحفظ...' : 'اعتماد وحفظ تقييم العميل ✓'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default AddFeedbackModal;
