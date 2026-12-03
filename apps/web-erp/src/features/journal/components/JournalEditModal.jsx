import React from 'react';
import { Icons } from '../../../components/Icons.jsx';
import { JournalUtils } from '../utils/journalUtils.js';
import { CurrencyService } from '../../../services/currencyService.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

// src/features/journal/components/JournalEditModal.jsx
// Edit journal entry modal: form with all entry fields + save/cancel buttons

export function JournalEditModal({ editingEntry, editFormData, setEditFormData, handleSaveEdit, setEditingEntry, isSubmittingEdit, postingAccounts }) {
  const { inputCls, labelCls } = JournalUtils || {};
  const REF_TYPES = ["قيد يدوي","إيجارات","مرتبات وأجور","مشتريات","مصروفات تشغيلية","سند صرف","سند قبض","تسوية"];
  const CURRENCIES = ["YER ﷼","SAR ﷼","USD $"];

  if (!editingEntry) return null;

  const isEditForeign = CurrencyService
    ? CurrencyService.normalizeCode(editFormData.currency) !== 'YER'
    : false;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 animate-fadeIn">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-700 shadow-2xl max-w-2xl w-full overflow-hidden text-right" dir="rtl">
        {/* رأس النافذة */}
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between lp-crm-portal-header">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400 flex items-center justify-center text-sm font-bold border border-sky-200 dark:border-sky-800/60">✏️</div>
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">تعديل القيد المحاسبي: {editFormData.entry_no}</h2>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">تعديل الحسابات والمبالغ وتحديث دفتر الأستاذ والسندات آلياً</p>
            </div>
          </div>
          <button type="button" onClick={() => setEditingEntry(null)} className="w-8 h-8 rounded-lg text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-900 dark:text-white flex items-center justify-center transition-colors cursor-pointer">✕</button>
        </div>

        {/* نموذج التعديل */}
        <form onSubmit={handleSaveEdit} className="p-4 space-y-3 max-h-[80vh] overflow-y-auto">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>رقم القيد</label>
              <input type="text" className={inputCls + " font-mono"} value={editFormData.entry_no} onChange={e => setEditFormData({...editFormData, entry_no: e.target.value})} />
            </div>
            <div>
              <label className={labelCls}>تاريخ القيد</label>
              <input type="date" lang="en-GB" dir="ltr" className={inputCls} value={editFormData.date} onChange={e => setEditFormData({...editFormData, date: e.target.value})} />
            </div>
            <div>
              <label className={labelCls}>من حساب (المدين) <span className="text-[#D64545] font-bold">*</span></label>
              <select className={inputCls} value={editFormData.debit} onChange={e => setEditFormData({...editFormData, debit: e.target.value})}>
                <option value="">-- اختر حساب حركة --</option>
                {postingAccounts.map(a => { const code = a.code || a.acc_code || a.id; const rawName = a.name || a.account_name || a.acc_name || ''; const name = (rawName && !rawName.includes('???')) ? rawName : (a.name_en || code); return <option key={code} value={code}>{code} - {name}</option>; })}
              </select>
            </div>
            <div>
              <label className={labelCls}>إلى حساب (الدائن) <span className="text-[#D64545] font-bold">*</span></label>
              <select className={inputCls} value={editFormData.credit} onChange={e => setEditFormData({...editFormData, credit: e.target.value})}>
                <option value="">-- اختر حساب حركة --</option>
                {postingAccounts.map(a => { const code = a.code || a.acc_code || a.id; const rawName = a.name || a.account_name || a.acc_name || ''; const name = (rawName && !rawName.includes('???')) ? rawName : (a.name_en || code); return <option key={code} value={code}>{code} - {name}</option>; })}
              </select>
            </div>
            <div>
              <label className={labelCls}>العملة <span className="text-[#D64545] font-bold">*</span></label>
              <select className={inputCls} value={editFormData.currency} onChange={e => {
                const cCode = CurrencyService ? CurrencyService.normalizeCode(e.target.value) : 'YER';
                const newRate = CurrencyService ? CurrencyService.getRate(cCode) : 1.0;
                setEditFormData({...editFormData, currency: e.target.value, exchange_rate: String(newRate)});
              }}>
                {CURRENCIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label className={labelCls}>المبلغ <span className="text-[#D64545] font-bold">*</span></label>
              <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" required className={inputCls + " font-mono font-bold"} value={editFormData.amount} onChange={e => setEditFormData({...editFormData, amount: InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value})} />
            </div>
            {isEditForeign && (
              <div>
                <label className={labelCls}>سعر الصرف (مقابل YER) <span className="text-[#D64545] font-bold">*</span></label>
                <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" required className={inputCls + " font-mono font-bold text-fuchsia-700 dark:text-pink-300"} value={editFormData.exchange_rate} onChange={e => setEditFormData({...editFormData, exchange_rate: InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value})} />
              </div>
            )}
            <div>
              <label className={labelCls}>نوع المرجع</label>
              <select className={inputCls} value={editFormData.ref_type} onChange={e => setEditFormData({...editFormData, ref_type: e.target.value})}>
                {REF_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className={labelCls}>رقم المرجع / السند</label>
              <input type="text" className={inputCls + " font-mono"} value={editFormData.ref_id} onChange={e => setEditFormData({...editFormData, ref_id: e.target.value})} />
            </div>
            <div className="sm:col-span-2">
              <label className={labelCls}>البيان والشرح <span className="text-[#D64545] font-bold">*</span></label>
              <input type="text" className={inputCls} value={editFormData.notes} onChange={e => setEditFormData({...editFormData, notes: e.target.value})} />
            </div>
          </div>
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={() => setEditingEntry(null)} className="px-5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-[#0F172A] font-bold text-xs transition cursor-pointer">إلغاء</button>
            <button type="submit" disabled={isSubmittingEdit} className="px-6 py-2.5 rounded-xl font-bold text-xs text-white lp-brand-cta no-lift rounded-full transition flex items-center gap-2 cursor-pointer shadow-xs disabled:opacity-50">
              <Icons.Check className="w-4 h-4" />
              <span>{isSubmittingEdit ? 'جاري الحفظ...' : 'حفظ التعديلات والمزامنة 💾'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default JournalEditModal;
