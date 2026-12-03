import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/feedback/components/QaReturnForm.jsx
// نموذج تسجيل مرتجع فستان وتحديد أثر COPQ (مشترك بين نافذة الحالات المجمّعة والنافذة الفردية)

export function QaReturnForm({
  returnForm,
  setReturnForm,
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
            value={returnForm.customer_name}
            onChange={(e) => setReturnForm({ ...returnForm, customer_name: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
            required
            placeholder="اسم العميل..."
          />
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>رقم الطلب</label>
          <input
            type="text"
            dir="ltr"
            value={returnForm.order_id}
            onChange={(e) => setReturnForm({ ...returnForm, order_id: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border font-mono outline-none"
            style={inputStyle}
            placeholder="ORD-..."
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>سبب الإرجاع</label>
          <select
            value={returnForm.return_reason}
            onChange={(e) => setReturnForm({ ...returnForm, return_reason: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option value="مقاس غير ملائم">مقاس غير ملائم</option>
            <option value="عيب خياطة أو تشطيب">عيب خياطة أو تشطيب</option>
            <option value="تلف أثناء الشحن">تلف أثناء الشحن</option>
            <option value="عدم مطابقة للتصميم المعتمد">عدم مطابقة للتصميم المعتمد</option>
            <option value="رغبة العميل">رغبة العميل</option>
          </select>
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>حالة الفستان المستلم</label>
          <select
            value={returnForm.condition}
            onChange={(e) => setReturnForm({ ...returnForm, condition: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option value="repairable">قابل للإصلاح والتعديل</option>
            <option value="damaged">تالف كلياً / هالك (Scrap)</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>الإجراء المتخذ لمعالجة المرتجع</label>
        <input
          type="text"
          value={returnForm.action_taken}
          onChange={(e) => setReturnForm({ ...returnForm, action_taken: e.target.value })}
          className="w-full h-10 px-3 rounded-xl border outline-none"
          style={inputStyle}
          required
          placeholder="مثال: تعديل المقاس في المعمل وإعادة التسليم..."
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>مبلغ الاسترداد للعميل إن وجد ({currCode})</label>
          <input
            type="number"
            min="0"
            dir="ltr"
            value={returnForm.refund_amount}
            onChange={(e) => setReturnForm({ ...returnForm, refund_amount: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border font-mono font-bold tabular-nums outline-none"
            style={{ ...inputStyle, color: 'var(--lp-ws-danger)' }}
          />
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>تكلفة استبدال/إعادة تفصيل ({currCode})</label>
          <input
            type="number"
            min="0"
            dir="ltr"
            value={returnForm.replacement_cost}
            onChange={(e) => setReturnForm({ ...returnForm, replacement_cost: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border font-mono font-bold tabular-nums outline-none"
            style={{ ...inputStyle, color: 'var(--lp-ws-medallion-fg)' }}
          />
        </div>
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
          {isSubmitting ? 'جاري الحفظ...' : 'اعتماد المرتجع واحتساب الأثر'}
        </button>
      </div>
    </form>
  );
}

export default QaReturnForm;
