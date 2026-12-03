import React from 'react';

export function VoucherReversalModal({ voucher, reversalReason, setReversalReason, isReversing, onConfirm, onClose }) {
  if (!voucher) return null;
  const createPortal = (typeof window !== 'undefined' && window.ReactDOM?.createPortal) ? window.ReactDOM.createPortal : null;
  const content = (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs animate-fadeIn" dir="rtl" onClick={onClose}>
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-rose-200 dark:border-rose-900/50 shadow-2xl max-w-xl w-full max-h-[90vh] flex flex-col overflow-hidden text-right" onClick={(e) => e.stopPropagation()}>
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-rose-100 dark:border-rose-900/40 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 10h10a5 5 0 015 5v2m0 0l-3-3m3 3l3-3M3 10l3-3m-3 3l3 3" /></svg>
            </span>
            <div>
              <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">إلغاء السند بقيد عكسي محاسبي</h2>
              <p className="text-[11px] text-rose-600 dark:text-rose-400 font-semibold">سند رقم: {voucher.v_no} ({voucher.v_type})</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <div className="p-5 overflow-y-auto flex-1 custom-scrollbar space-y-3.5">
          <div className="p-3 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 rounded-2xl text-xs text-amber-900 dark:text-amber-200 leading-relaxed">
            <div className="font-extrabold mb-1 text-amber-950 dark:text-amber-100">تنبيه رقابي ومحاسبي صارم:</div>
            وفق معايير الحوكمة المالية، لا يُمسح السند من قاعدة البيانات، بل يُولّد قيد يومية عكسي متزن يعكس الأثر المالي في دفتر الأستاذ وذمة الطرف مع توثيق السبب في سجل التدقيق.
          </div>

          <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200 dark:border-slate-800 rounded-2xl p-3.5 space-y-2 text-xs">
            <div className="flex justify-between"><span className="text-slate-500">الطرف:</span><span className="font-bold text-slate-900 dark:text-white">{voucher.party || '—'}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">المبلغ الأصلي:</span><span className="font-bold font-mono text-slate-900 dark:text-sky-400" dir="ltr">{voucher.amount} {voucher.currency}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">تاريخ التحرير:</span><span className="font-mono text-slate-900 dark:text-white" dir="ltr">{voucher.date}</span></div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-800 dark:text-slate-200 mb-1.5">سبب الإلغاء الإلزامي <span className="text-rose-500">*</span></label>
            <textarea rows="3" className="w-full px-3 py-2 text-xs border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white rounded-xl outline-none focus:border-rose-500 resize-none" value={reversalReason} onChange={(e) => setReversalReason(e.target.value)} autoFocus />
          </div>
        </div>

        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-end gap-2 shrink-0">
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 text-xs font-bold rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">تراجع</button>
          <button type="button" onClick={onConfirm} disabled={isReversing || !reversalReason.trim()} className="h-9 px-5 text-xs font-bold text-white bg-rose-600 hover:bg-rose-700 disabled:opacity-50 rounded-full transition shadow-xs cursor-pointer">
            {isReversing ? 'جاري القيد العكسي...' : 'تأكيد الإلغاء بالقيد العكسي'}
          </button>
        </div>
      </div>
    </div>
  );
  return (typeof document !== 'undefined' && createPortal) ? createPortal(content, document.body) : content;
}
export default VoucherReversalModal;
