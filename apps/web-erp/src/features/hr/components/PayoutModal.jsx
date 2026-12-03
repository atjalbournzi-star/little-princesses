import React from 'react';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

export function PayoutModal({
  selectedTailorForPayout, onClose, onSubmitPayout,
  payoutCashAccount, setPayoutCashAccount,
  payoutMethod, setPayoutMethod,
  payoutDeductions, setPayoutDeductions,
  payoutNotes, setPayoutNotes,
  submittingPayout, currencyDisplay = 'YER',
}) {
  React.useEffect(() => {
    if (!selectedTailorForPayout) return;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedTailorForPayout, onClose]);

  if (!selectedTailorForPayout) return null;

  const inputCls = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium outline-none transition';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';
  const totalAmount = parseFloat(selectedTailorForPayout.unpaid_total_amount || 0);
  const netAmount = Math.max(0, totalAmount - (parseFloat(payoutDeductions) || 0));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none" dir="rtl" onClick={onClose}>
      <div className="lp-crm-portal-card w-full max-w-lg bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden flex flex-col text-right animate-fadeIn" onClick={(e) => e.stopPropagation()}>
        <div className="lp-crm-portal-header px-5 py-3.5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            </span>
            <div className="min-w-0">
              <h3 className="font-extrabold text-sm text-slate-900 dark:text-white truncate">إصدار سند صرف مستحقات</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">{selectedTailorForPayout.employee_name}</p>
            </div>
          </div>
          <button type="button" onClick={onClose} title="إغلاق (Esc)" className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={onSubmitPayout} className="flex flex-col">
          <div className="p-5 space-y-3.5">
            <div className="lp-crm-section-box bg-slate-50 dark:bg-slate-900/80 p-3 rounded-2xl border border-slate-200 dark:border-slate-800 grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">القطع المنجزة المعتمدة</span>
                <span className="font-mono font-extrabold text-slate-900 dark:text-white mt-0.5 block">{selectedTailorForPayout.unpaid_pieces_count || 0} قطعة</span>
              </div>
              <div>
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">إجمالي أجور القطع</span>
                <span dir="ltr" className="font-mono font-extrabold mt-0.5 block text-right" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{totalAmount.toLocaleString('en-US')} {currencyDisplay}</span>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>طريقة الدفع</label>
                <select value={payoutMethod} onChange={(e) => setPayoutMethod(e.target.value)} className={inputCls}>
                  <option value="نقدي / كاش">نقدي / كاش</option>
                  <option value="تحويل بنكي / كريمي">تحويل بنكي / كريمي</option>
                </select>
              </div>
              <div>
                <label className={labelCls}>سلف أو خصميات (إن وجدت)</label>
                <input type="number" min="0" step="any" dir="ltr" value={payoutDeductions} onChange={(e) => setPayoutDeductions(e.target.value)} className={`${inputCls} font-mono font-bold text-rose-600 dark:text-rose-400`} />
              </div>
            </div>

            <div>
              <label className={labelCls}>الخزينة / الصندوق المنصرف منه <span className="text-rose-500">*</span></label>
              <TreasuryAccountSelect value={payoutCashAccount} onChange={setPayoutCashAccount} paymentMethod={payoutMethod} currency={currencyDisplay || 'YER'} className={inputCls} required />
            </div>

            <div className="bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-500/30 p-3 rounded-2xl flex justify-between items-center">
              <div>
                <span className="text-xs font-extrabold text-emerald-800 dark:text-emerald-400 block">صافي المبلغ المنصرف للخياط</span>
                <span className="text-[10px] text-slate-600 dark:text-slate-400 block">يُخصم مباشرة من الخزينة ويُقيّد أجور تشغيل</span>
              </div>
              <div dir="ltr" className="font-mono font-black text-base text-emerald-700 dark:text-emerald-400 tabular-nums">
                {netAmount.toLocaleString('en-US')} <span className="text-xs font-bold font-sans">{currencyDisplay}</span>
              </div>
            </div>

            <div>
              <label className={labelCls}>ملاحظات وبيان السند</label>
              <input type="text" value={payoutNotes} onChange={(e) => setPayoutNotes(e.target.value)} className={inputCls} />
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 font-bold text-xs cursor-pointer">إلغاء</button>
            <button type="submit" disabled={submittingPayout} className="lp-brand-cta no-lift h-9 px-5 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-50">
              {submittingPayout ? 'جاري الترحيل...' : 'تأكيد الصرف وترحيل السند'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
export const DisburseCommissionModal = PayoutModal;
export default PayoutModal;
