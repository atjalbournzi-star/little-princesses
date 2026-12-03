import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/feedback/components/QaDefectForm.jsx
// نموذج تسجيل عيب جودة وتكلفة الإصلاح (مشترك بين نافذة الحالات المجمّعة والنافذة الفردية)

export function QaDefectForm({
  products = [],
  defectForm,
  setDefectForm,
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
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>الموديل / الفستان</label>
          <select
            value={defectForm.product_name}
            onChange={(e) => setDefectForm({ ...defectForm, product_name: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
            required
          >
            <option value="">-- اختر الموديل --</option>
            {products.map((p) => (
              <option key={p.id} value={p.name || p.model_name}>{p.name || p.model_name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>نوع العيب</label>
          <select
            value={defectForm.defect_type}
            onChange={(e) => setDefectForm({ ...defectForm, defect_type: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option>عيب خياطة</option>
            <option>عيب قص</option>
            <option>عيب تشطيب</option>
            <option>عيب قماش</option>
            <option>عيب مقاس</option>
            <option>عيب تطريز</option>
            <option>عيب تغليف</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>الدرجة (Severity)</label>
          <select
            value={defectForm.severity}
            onChange={(e) => setDefectForm({ ...defectForm, severity: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border outline-none"
            style={inputStyle}
          >
            <option value="Critical">حرج (Critical)</option>
            <option value="High">مرتفع (High)</option>
            <option value="Medium">متوسط (Medium)</option>
            <option value="Low">منخفض (Low)</option>
          </select>
        </div>
        <div>
          <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>تكلفة الإصلاح التقديرية ({currCode})</label>
          <input
            type="number"
            min="0"
            dir="ltr"
            value={defectForm.rework_cost}
            onChange={(e) => setDefectForm({ ...defectForm, rework_cost: e.target.value })}
            className="w-full h-10 px-3 rounded-xl border font-mono font-bold tabular-nums outline-none"
            style={{ ...inputStyle, color: 'var(--lp-ws-danger)' }}
          />
        </div>
      </div>

      <div>
        <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>السبب الجذري للمشكلة (Root Cause)</label>
        <input
          type="text"
          value={defectForm.root_cause}
          onChange={(e) => setDefectForm({ ...defectForm, root_cause: e.target.value })}
          className="w-full h-10 px-3 rounded-xl border outline-none"
          style={inputStyle}
          placeholder="مثال: شد الخيط زائد، خطأ باترون..."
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
          {isSubmitting ? 'جاري الحفظ...' : 'تسجيل وتوثيق العيب'}
        </button>
      </div>
    </form>
  );
}

export default QaDefectForm;
