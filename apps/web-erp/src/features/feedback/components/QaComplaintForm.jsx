import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/feedback/components/QaComplaintForm.jsx
// نموذج تسجيل شكوى عميل جديدة (مشترك بين نافذة الحالات المجمّعة والنافذة الفردية)

export function QaComplaintForm({
  complaintForm,
  setComplaintForm,
  onSubmit,
  onCancel,
  currencyDisplay,
  isSubmitting,
}) {
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay).code;
  const inputStyle = { backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-input-border)', color: 'var(--lp-ws-text)' };

  return (
    <form onSubmit={onSubmit} className="space-y-4 text-xs" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>اسم العميل</label>
          <input
            type="text"
            value={complaintForm.customer_name}
            onChange={(e) => setComplaintForm({ ...complaintForm, customer_name: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
            required
            placeholder="اسم العميل..."
          />
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>رقم الطلب (اختياري)</label>
          <input
            type="text"
            dir="ltr"
            value={complaintForm.order_id}
            onChange={(e) => setComplaintForm({ ...complaintForm, order_id: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border font-mono outline-none"
            style={inputStyle}
            placeholder="ORD-..."
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>نوع الشكوى</label>
          <select
            value={complaintForm.complaint_type}
            onChange={(e) => setComplaintForm({ ...complaintForm, complaint_type: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option value="sizing">مقاسات وضيق/اتساع</option>
            <option value="finishing">تشطيب وخياطة وسحابات</option>
            <option value="delivery">تأخير في موعد التسليم</option>
            <option value="fabric">ملاحظة على القماش أو الخامة</option>
            <option value="service">تعامل وخدمة عملاء</option>
          </select>
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>مستوى الخطورة</label>
          <select
            value={complaintForm.severity}
            onChange={(e) => setComplaintForm({ ...complaintForm, severity: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option value="low">منخفضة (تعديل بسيط)</option>
            <option value="medium">متوسطة (إعادة ضبط وتنسيق)</option>
            <option value="high">عالية (استياء عميل / موعد ضاغط)</option>
            <option value="critical">حرجة (طلب استرداد / مناسبة قريبة)</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>تفاصيل وملاحظات الشكوى</label>
        <textarea
          rows="3"
          value={complaintForm.description}
          onChange={(e) => setComplaintForm({ ...complaintForm, description: e.target.value })}
          className="w-full p-3 rounded-xl border outline-none resize-none"
          style={inputStyle}
          required
          placeholder="اكتب تفاصيل الشكوى بدقة..."
        />
      </div>

      <div>
        <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>تكلفة التعويض المقترحة إن وجدت ({currCode})</label>
        <input
          type="number"
          min="0"
          dir="ltr"
          value={complaintForm.compensation_cost}
          onChange={(e) => setComplaintForm({ ...complaintForm, compensation_cost: e.target.value })}
          className="w-full h-10 px-3 rounded-xl border font-mono font-bold tabular-nums outline-none"
          style={{ ...inputStyle, color: 'var(--lp-ws-danger)' }}
          placeholder="0.00"
        />
      </div>

      <div className="flex justify-end gap-2.5 pt-3 border-t" style={{ borderColor: 'var(--lp-ws-border)' }}>
        <button
          type="button"
          onClick={onCancel}
          className="px-5 py-2.5 rounded-xl border font-bold text-xs cursor-pointer"
          style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}
        >
          إلغاء
        </button>
        <button
          type="submit"
          disabled={isSubmitting}
          className="lp-brand-cta px-6 py-2.5 rounded-xl font-bold text-xs shadow-xs cursor-pointer disabled:opacity-50"
        >
          {isSubmitting ? 'جاري الحفظ...' : 'تسجيل وتوثيق الشكوى'}
        </button>
      </div>
    </form>
  );
}

export default QaComplaintForm;
