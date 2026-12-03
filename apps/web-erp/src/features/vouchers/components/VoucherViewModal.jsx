import React from 'react';

export function VoucherViewModal({ voucher, onClose, onPrint }) {
  if (!voucher) return null;
  const createPortal = (typeof window !== 'undefined' && window.ReactDOM?.createPortal) ? window.ReactDOM.createPortal : null;
  const rowCls = 'flex justify-between items-center border-b border-slate-200/70 dark:border-slate-800 pb-2';
  const content = (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs animate-fadeIn" dir="rtl" onClick={onClose}>
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden shadow-2xl border border-slate-200 dark:border-slate-700 text-right" onClick={(e) => e.stopPropagation()}>
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
            </span>
            <div>
              <h3 className="font-extrabold text-sm text-slate-900 dark:text-white">تفاصيل {voucher.v_type}</h3>
              <span className="text-xs font-mono font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }} dir="ltr">{voucher.v_no}</span>
            </div>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <div className="p-5 overflow-y-auto flex-1 custom-scrollbar">
          <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-50 dark:bg-[#0B132B]/70 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 text-xs">
            <div className={rowCls}><span className="text-slate-500 font-semibold">{voucher.isReceipt ? 'استلمنا من:' : 'صرفنا إلى:'}</span><span className="font-bold text-slate-900 dark:text-white">{voucher.party}</span></div>
            <div className={rowCls}><span className="text-slate-500 font-semibold">المبلغ:</span><span className="font-extrabold font-mono text-sm text-emerald-700 dark:text-emerald-400" dir="ltr">{Number(voucher.amount).toLocaleString('en-US', { minimumFractionDigits: 2 })} {voucher.currency}</span></div>
            <div className={rowCls}><span className="text-slate-500 font-semibold">طريقة الدفع:</span><span className="font-bold text-slate-900 dark:text-white">{voucher.pay_method}</span></div>
            <div className={rowCls}><span className="text-slate-500 font-semibold">الحساب المالي:</span><span className="font-bold text-slate-900 dark:text-white">{voucher.account}</span></div>
            <div className={rowCls}><span className="text-slate-500 font-semibold">تاريخ السند:</span><span className="font-mono text-slate-900 dark:text-white" dir="ltr">{voucher.date}</span></div>
            <div className={rowCls}><span className="text-slate-500 font-semibold">رقم السند:</span><span className="font-mono text-slate-900 dark:text-white" dir="ltr">{voucher.v_no}</span></div>
            <div className="sm:col-span-2 pt-1">
              <span className="text-slate-500 font-semibold block mb-1">البيان والملاحظات:</span>
              <p className="text-slate-800 dark:text-white font-medium bg-white dark:bg-[#0F172A] p-3 rounded-xl border border-slate-200 dark:border-slate-800">{voucher.notes || '—'}</p>
            </div>
          </div>
        </div>

        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex gap-2.5 justify-end shrink-0">
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 font-bold text-xs cursor-pointer">إغلاق</button>
          <button type="button" onClick={() => { onPrint?.(voucher); onClose(); }} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs cursor-pointer">طباعة السند الرسمي</button>
        </div>
      </div>
    </div>
  );
  return (typeof document !== 'undefined' && createPortal) ? createPortal(content, document.body) : content;
}
export default VoucherViewModal;
