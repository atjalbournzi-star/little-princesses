import React from 'react';

// src/features/orders/components/OrderQuoteModal.jsx

export function OrderQuoteModal({
  isOpen,
  onClose,
  quoteText = '',
  showToast
}) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs z-50 flex items-center justify-center p-4 animate-fadeIn" onClick={onClose} dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] w-full max-w-md shadow-2xl overflow-hidden border border-slate-200 dark:border-slate-700 flex flex-col" onClick={e => e.stopPropagation()}>
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex justify-between items-center">
          <h3 className="font-bold text-slate-900 dark:text-slate-100 text-sm flex items-center gap-2">
            📋 عرض السعر الجاهز للمراسلة
          </h3>
          <button onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer">✕</button>
        </div>
        <div className="p-5 space-y-4">
          <textarea 
            readOnly 
            value={quoteText} 
            className="w-full h-44 p-3.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-[#0F172A] text-xs font-mono text-slate-900 dark:text-slate-100 outline-none resize-none"
          ></textarea>
          <button 
            type="button"
            onClick={() => {
              navigator.clipboard.writeText(quoteText);
              showToast && showToast('تم النسخ بنجاح 📲');
            }} 
            className="lp-brand-cta no-lift w-full h-9 rounded-full font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer"
          >
            نسخ الرد لواتساب / إنستقرام 📲
          </button>
        </div>
      </div>
    </div>
  );
}

export default OrderQuoteModal;
