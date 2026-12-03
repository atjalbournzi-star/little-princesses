import React from 'react';
import { ACCOUNT_TYPES } from '../../../config/constants.js';
import { cleanCode, getSmartSuggestedAccountCode } from '../hooks/accountHelpers.js';

export function AccountModal({
  showModal, setShowModal,
  editingAccount, formData, setFormData,
  accountsWithRollupBalances,
  handleParentChange, handleSaveAccount
}) {
  const [submitting, setSubmitting] = React.useState(false);
  if (!showModal) return null;

  const onFormSubmit = async (e) => {
    e.preventDefault();
    if (submitting || typeof handleSaveAccount !== 'function') return;
    setSubmitting(true);
    try { await handleSaveAccount(e); } finally { setSubmitting(false); }
  };

  const accountTypesList = typeof ACCOUNT_TYPES !== 'undefined' ? ACCOUNT_TYPES : ['أصول', 'خصوم', 'حقوق ملكية', 'إيرادات', 'تكلفة المبيعات', 'مصروفات', 'أخرى'];
  const inp = 'w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs font-medium text-slate-900 dark:text-slate-100 outline-none transition';
  const lbl = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5';

  return (
    <div className="fixed inset-0 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-slate-900 rounded-[24px] max-w-2xl w-full shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden flex flex-col max-h-[90vh] animate-fadeIn">
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" /></svg>
            </span>
            <span>{editingAccount ? 'تعديل بيانات الحساب المحاسبي' : 'إضافة حساب محاسبي جديد'}</span>
          </h3>
          <button type="button" onClick={() => setShowModal(false)} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={onFormSubmit} className="flex flex-col flex-1 min-h-0">
          <div className="flex-1 overflow-y-auto custom-scrollbar p-5 space-y-3.5">
            <div>
              <label className={lbl}>الحساب الأب (Parent Account)</label>
              <select value={formData.parent_id} onChange={(e) => handleParentChange(e.target.value)} className={inp}>
                <option value="">-- حساب رئيسي بدون أب (Level 1) --</option>
                {accountsWithRollupBalances.filter((a) => String(a.id) !== String(formData.id)).map((a) => (
                  <option key={a.id || a.code} value={cleanCode(a.code || a.id)}>
                    {'— '.repeat(Math.max(0, (parseInt(a.level) || 1) - 1))} {a.code} - {a.name} ({a.account_type})
                  </option>
                ))}
              </select>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 mt-1 block">تغيير الحساب الأب يحدد النوع ويقترح الكود التالي تلقائياً.</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <label className="text-[11px] font-bold text-slate-700 dark:text-slate-300">كود الحساب *</label>
                  <button type="button" onClick={() => { const nextCode = getSmartSuggestedAccountCode(formData.parent_id, accountsWithRollupBalances); setFormData((prev) => ({ ...prev, code: nextCode })); }} className="lp-crm-btn-secondary no-lift px-2 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 text-[10px] font-bold cursor-pointer">توليد كود تلقائي</button>
                </div>
                <input type="text" required value={formData.code} onChange={(e) => setFormData({ ...formData, code: e.target.value })} className={`${inp} font-mono font-bold`} dir="ltr" />
              </div>
              <div>
                <label className={lbl}>اسم الحساب (عربي) *</label>
                <input type="text" required value={formData.name} onChange={(e) => {
                  const val = e.target.value;
                  if (!editingAccount && (val.includes('شريك') || val.includes('راس مال') || val.includes('رأس مال'))) {
                    if (formData.parent_id !== '301' && !String(formData.code).startsWith('301.')) {
                      const nextCode = getSmartSuggestedAccountCode('301', accountsWithRollupBalances);
                      setFormData((prev) => ({ ...prev, name: val, parent_id: '301', code: nextCode || '301.04', account_type: 'حقوق ملكية', nature: 'credit' }));
                      return;
                    }
                  }
                  setFormData((prev) => ({ ...prev, name: val }));
                }} className={inp} />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              <div>
                <label className={lbl}>اسم الحساب (بالإنجليزية اختياري)</label>
                <input type="text" value={formData.name_en} onChange={(e) => setFormData({ ...formData, name_en: e.target.value })} className={`${inp} font-mono`} dir="ltr" />
              </div>
              <div>
                <label className={lbl}>نوع الحساب</label>
                <select value={formData.account_type} onChange={(e) => setFormData({ ...formData, account_type: e.target.value })} className={inp}>
                  {accountTypesList.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              <div>
                <label className={lbl}>طبيعة الحساب</label>
                <select value={formData.nature} onChange={(e) => setFormData({ ...formData, nature: e.target.value })} className={inp}>
                  <option value="debit">مدين (Debit)</option>
                  <option value="credit">دائن (Credit)</option>
                </select>
              </div>
              <div>
                <label className={lbl}>فئة الحساب</label>
                <select value={formData.is_group} onChange={(e) => setFormData({ ...formData, is_group: Number(e.target.value) })} className={inp}>
                  <option value={0}>حساب حركة (Posting)</option>
                  <option value={1}>حساب تجميعي (Group)</option>
                </select>
              </div>
              <div>
                <label className={lbl}>حالة الحساب</label>
                <select value={formData.is_active} onChange={(e) => setFormData({ ...formData, is_active: Number(e.target.value) })} className={inp}>
                  <option value={1}>نشط (Active)</option>
                  <option value={0}>معطل (Disabled)</option>
                </select>
              </div>
            </div>

            <div>
              <label className={lbl}>ملاحظات / وصف الحساب</label>
              <textarea rows={2} value={formData.notes} onChange={(e) => setFormData({ ...formData, notes: e.target.value })} className="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs text-slate-900 dark:text-slate-100 outline-none" />
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex justify-end gap-2 shrink-0">
            <button type="button" onClick={() => setShowModal(false)} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full font-bold text-xs border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={submitting} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs disabled:opacity-50 cursor-pointer">{submitting ? 'جاري الحفظ...' : (editingAccount ? 'حفظ التعديلات' : 'إضافة الحساب')}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
export default AccountModal;
