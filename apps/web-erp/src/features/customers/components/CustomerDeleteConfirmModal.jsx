import React from 'react';

// src/features/customers/components/CustomerDeleteConfirmModal.jsx
// نافذة تأكيد حذف العميل الآمنة مع فحص سلامة القيود والطلبات المرتبطة

export function CustomerDeleteConfirmModal({
  isOpen, onClose, customer, orders = [], currency = {}, onConfirm, isDeleting = false
}) {
  if (!isOpen || !customer) return null;

  const cId = String(customer.customer_id || customer.id || '');
  const cName = String(customer.name || customer.customer_name || 'عميل').trim();

  const linkedOrders = (orders || []).filter((o) =>
    (o.customer_id && String(o.customer_id) === cId) ||
    (o.customer_name && String(o.customer_name).trim() === cName)
  );

  const remainingBal = parseFloat(
    customer.ledger?.remaining ?? customer.remaining ?? customer.current_balance ?? 0
  );
  const totalDebt = (linkedOrders || []).reduce((sum, o) => {
    const rem = parseFloat(o.remaining_amount || o.remaining || 0);
    return sum + (rem > 0 ? rem : 0);
  }, remainingBal);

  const hasLinkedOrders = linkedOrders.length > 0;
  const hasUnsettledBalance = totalDebt > 0;
  const isBlocked = hasLinkedOrders || hasUnsettledBalance;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/55 backdrop-blur-xs select-none animate-fadeIn"
      dir="rtl"
      onClick={onClose}
    >
      <div
        className="lp-crm-portal-card w-full max-w-md bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden my-auto flex flex-col text-slate-900 dark:text-white"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center shrink-0">
              {isBlocked ? (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
                </svg>
              ) : (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                  <polyline points="3 6 5 6 21 6" /><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2" />
                </svg>
              )}
            </span>
            <span className="text-xs font-extrabold text-slate-900 dark:text-white">
              {isBlocked ? 'تعذر حذف العميل (ارتباطات قائمة)' : 'تأكيد حذف العميل'}
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 flex items-center justify-center rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer transition-colors text-xs"
          >
            
          </button>
        </div>

        <div className="p-5 space-y-3 text-right">
          {isBlocked ? (
            <div className="space-y-3">
              <p className="text-xs text-slate-700 dark:text-slate-200 font-semibold leading-relaxed">
                لا يمكن حذف العميل <span className="font-bold font-mono" style={{ color: 'var(--lp-ws-medallion-fg)' }}>[{cId}]</span>{' '}
                <span className="text-slate-900 dark:text-white font-extrabold">({cName})</span> لوجود قيود نشطة في النظام:
              </p>
              <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl space-y-1.5 text-[11px] text-amber-900 dark:text-amber-200 font-medium">
                {hasLinkedOrders && (
                  <div className="flex items-center gap-1.5">
                    <span></span>
                    <span>مرتبط بـ <strong className="font-bold font-mono">{linkedOrders.length}</strong> طلب/طلبات مسجلة في سجل الخياطة.</span>
                  </div>
                )}
                {hasUnsettledBalance && (
                  <div className="flex items-center gap-1.5">
                    <span></span>
                    <span>يوجد رصيد متبقي غير مسدد بذمة العميل: <strong className="font-bold font-mono" dir="ltr">{totalDebt.toLocaleString('en-US')} {currency?.display || currency?.symbol || currency?.code || ''}</strong></span>
                  </div>
                )}
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-normal">
                حفاظاً على سلامة دفتر الأستاذ والمخزون، يُرجى تصفية الطلبات أو تسوية الرصيد المالي قبل حذف العميل.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-xs text-slate-700 dark:text-slate-200 leading-relaxed font-semibold">
                هل أنت متأكد من حذف العميل <strong className="text-slate-900 dark:text-white font-extrabold">({cName})</strong>؟
              </p>
              <div className="lp-crm-section-box p-3 bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200 dark:border-slate-800 rounded-2xl text-[11px] text-slate-600 dark:text-slate-300 space-y-1 font-mono">
                <div>الكود: <span className="font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>[{cId}]</span></div>
                {customer.phone && <div className="font-sans">الهاتف: <span className="text-slate-900 dark:text-white font-mono" dir="ltr">{customer.phone}</span></div>}
              </div>
              <p className="text-[11px] text-rose-600 dark:text-rose-300/90 leading-normal font-semibold">
                تنبيه: سيتم حذف بيانات العميل والمقاسات المسجلة له بشكل نهائي.
              </p>
            </div>
          )}
        </div>

        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift h-8 px-4 text-xs font-bold rounded-full border border-slate-200 dark:border-slate-700 transition-colors cursor-pointer"
          >
            {isBlocked ? 'فهمت ذلك / إغلاق' : 'إلغاء'}
          </button>

          {!isBlocked && (
            <button
              type="button"
              disabled={isDeleting}
              onClick={onConfirm}
              className="h-8 px-4 bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold rounded-full shadow-xs transition cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2">
                <polyline points="3 6 5 6 21 6" /><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /><line x1="10" y1="11" x2="10" y2="17" /><line x1="14" y1="11" x2="14" y2="17" />
              </svg>
              <span>{isDeleting ? 'جاري الحذف...' : 'تأكيد الحذف'}</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default CustomerDeleteConfirmModal;
