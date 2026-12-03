import React from 'react';
import { Header } from '../../../components/Header.jsx';
import { FactoryUtils } from '../utils/factoryUtils.jsx';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';
export function DeliveryModal({
  deliveryModalData,
  setDeliveryModalData,
  deliveredSuccessData,
  deliveryForm: rawDeliveryForm,
  setDeliveryForm: rawSetDeliveryForm,
  submittingDelivery,
  handleConfirmDelivery,
  accounts = [],
  onClose
}) {
  const utils = FactoryUtils || {};
  const deliveryForm = rawDeliveryForm || {};
  const setDeliveryForm = typeof rawSetDeliveryForm === 'function' ? rawSetDeliveryForm : (() => {});
  const inputCls = "w-full h-9 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium focus:border-fuchsia-600 transition-all outline-none";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";
  const delFee = parseFloat(deliveryModalData?.delivery_fee || deliveryModalData?.order?.delivery_fee || 0);
  const delMode = deliveryModalData?.delivery_payment_mode || deliveryModalData?.order?.delivery_payment_mode || 'DIRECT_TO_COURIER';

  const ord = deliveryModalData?.order || deliveryModalData || {};
  const tot = parseFloat(ord.total_amount ?? ord.total_price ?? ord.grand_total ?? ord.total ?? ord.price ?? ord.final_total ?? deliveryModalData?.resolvedTotal ?? 0) || 0;
  const pd = parseFloat(ord.paid_amount ?? ord.advance_paid ?? ord.paid ?? ord.deposit ?? ord.deposit_amount ?? ord.paid_total ?? deliveryModalData?.resolvedPaid ?? 0) || 0;
  const rem = Math.max(0, tot - pd);

  React.useEffect(() => {
    if (deliveryModalData && typeof setDeliveryForm === 'function') {
      const defaultVal = rem > 0 ? String(rem) : '0';
      setDeliveryForm(prev => (prev && prev.amount_collected === defaultVal) ? prev : { ...(prev || {}), amount_collected: defaultVal });
    }
  }, [deliveryModalData, rem]);

  if (!deliveryModalData) return null;

  const closeModal = () => {
    if (typeof setDeliveryModalData === 'function') setDeliveryModalData(null);
    if (typeof onClose === 'function') onClose();
  };
  const onConfirm = async () => {
    try {
      const orderId = ord?.id || ord?.order_id || ord?.order_no || deliveryModalData?.id || deliveryModalData?.order_id;
      const orderNo = ord?.order_no || deliveryModalData?.order_no || orderId;
      if (typeof handleConfirmDelivery === 'function') await handleConfirmDelivery();
      window.dispatchEvent(new CustomEvent('order_status_changed', { detail: { orderId, order_no: orderNo, status: 'delivered', stage: 'تم التسليم' } }));
      window.dispatchEvent(new CustomEvent('erp:factoryChanged', { detail: { orderNo, orderId, status: 'delivered' } }));
      window.dispatchEvent(new CustomEvent('erp:ordersChanged', { detail: { orderNo, orderId, status: 'delivered' } }));
      window.dispatchEvent(new CustomEvent('erp:vouchersChanged', { detail: { orderNo, orderId } }));
      window.dispatchEvent(new CustomEvent('erp:accountsChanged', { detail: { orderNo, orderId } }));
    } catch (err) { console.error('Error confirming delivery modal:', err); } finally { closeModal(); }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-fadeIn" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] max-w-lg w-full overflow-hidden shadow-2xl border border-slate-200 dark:border-slate-700 text-right">
        {/* Header */}
        <div className="lp-crm-portal-header flex items-center justify-between px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="text-2xl">👑</span>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">تسليم فستان الأميرة والتحصيل النهائي</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">أمر رقم: {ord.order_no || deliveryModalData.order_no || deliveryModalData.id}</p>
            </div>
          </div>
          <button onClick={closeModal} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center font-bold text-xs cursor-pointer">✕</button>
        </div>

        {deliveredSuccessData ? (
          <div className="p-5 space-y-3.5">
            <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-center space-y-2">
              <span className="text-4xl block animate-bounce">🎉</span>
              <h4 className="text-sm font-black text-emerald-900 dark:text-emerald-300">تم تسليم الفستان الملكي بنجاح!</h4>
              <p className="text-xs text-emerald-800 dark:text-emerald-400">
                تم تحصيل مبلغ <strong>{deliveredSuccessData.collected_amount?.toLocaleString() || deliveryForm.amount_collected} ر.ي</strong> وإصدار سند القبض وترحيل قيد الخزينة المزدوج آلياً.
              </p>
            </div>
            <button
              type="button"
              onClick={() => utils.sendWhatsAppDeliveryGreeting && utils.sendWhatsAppDeliveryGreeting(deliveredSuccessData, deliveryModalData, deliveryForm)}
              className="w-full py-3.5 px-4 rounded-xl bg-[#25D366] hover:bg-[#20bd5a] text-white font-black text-xs shadow-md transition flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>📲</span><span>إرسال بطاقة تهنئة التسليم للأميرة عبر واتساب 🌸</span>
            </button>
            <button type="button" onClick={closeModal} className="lp-crm-btn-secondary no-lift w-full h-9 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">إغلاق النافذة</button>
          </div>
        ) : (
          <div className="p-5 space-y-3">
            <div className="lp-crm-section-box p-3.5 rounded-2xl bg-rose-50/70 dark:bg-pink-950/30 border border-rose-200 dark:border-pink-800/50 space-y-1.5 text-xs">
              <div className="flex justify-between items-center">
                <span className="font-bold text-fuchsia-700 dark:text-pink-300">👧 الأميرة: {deliveryModalData.child_name || ord.child_name || 'الأميرة'}</span>
                <span className="text-slate-500 dark:text-slate-400">العميل: {deliveryModalData.customer_name || deliveryModalData.customer || ord.customer_name || ord.customer}</span>
              </div>
              <div className="flex justify-between items-center text-[11px] pt-1 border-t border-rose-200 dark:border-pink-800/50">
                <span>👗 الموديل: <strong>{deliveryModalData.product || deliveryModalData.product_name || ord.product || ord.product_name}</strong></span>
                <span className="font-mono text-fuchsia-700 dark:text-pink-300">الكمية: {deliveryModalData.quantity || ord.qty || 1} قطعة</span>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="p-2.5 bg-slate-50 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800">
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">إجمالي الفاتورة</span>
                <span className="font-mono font-bold text-slate-900 dark:text-white mt-0.5 block">{tot.toLocaleString()} ر.ي</span>
              </div>
              <div className="p-2.5 bg-slate-50 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800">
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">العربون المسدد</span>
                <span className="font-mono font-bold text-teal-700 dark:text-teal-400 mt-0.5 block">{pd.toLocaleString()} ر.ي</span>
              </div>
              <div className="p-2.5 bg-amber-50 dark:bg-amber-950/40 rounded-xl border border-amber-200 dark:border-amber-800/60">
                <span className="text-[10.5px] text-amber-800 dark:text-amber-300 font-bold block">المتبقي للتحصيل</span>
                <span className="font-mono font-black text-fuchsia-700 dark:text-pink-300 mt-0.5 block">{rem.toLocaleString()} ر.ي</span>
              </div>
            </div>

            {delFee > 0 && (
              <div className="p-2.5 rounded-xl bg-fuchsia-50/70 dark:bg-fuchsia-950/30 border border-fuchsia-200 dark:border-fuchsia-800/50 text-xs flex justify-between items-center">
                <span className="font-semibold text-fuchsia-700 dark:text-pink-300">
                  {delMode === 'PREPAID_VIA_ATELIER' ? '🚚 رسوم التوصيل مسددة مسبقاً للأتيليه:' : '🛵 رسوم التوصيل مباشرة للسائق (لا تُحصّل للأتيليه):'}
                </span>
                <span className="font-mono font-bold text-slate-900 dark:text-white">{delFee.toLocaleString()} ر.ي</span>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>المبلغ المحصل الآن (ر.ي) <span className="text-rose-600 dark:text-rose-400 font-bold">*</span></label>
                <input type="number" step="100" min="0" className={inputCls + " font-mono font-bold text-fuchsia-700 dark:text-pink-300 text-center"} value={deliveryForm.amount_collected ?? '0'} onChange={e => setDeliveryForm({ ...deliveryForm, amount_collected: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>خصم إضافي إن وجد (ر.ي)</label>
                <input type="number" step="100" min="0" className={inputCls + " font-mono text-center"} value={deliveryForm.discount} onChange={e => setDeliveryForm({ ...deliveryForm, discount: e.target.value })} />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>حساب الخزينة / الصندوق <span className="text-rose-600 dark:text-rose-400 font-bold">*</span></label>
                <TreasuryAccountSelect value={deliveryForm.account_id || ''} onChange={v => setDeliveryForm(prev => ({ ...(prev || {}), account_id: v }))} paymentMethod={deliveryForm.payment_method || 'نقد (كاش)'} currency="YER" className={inputCls} required />
              </div>
              <div>
                <label className={labelCls}>طريقة الدفع</label>
                <select className={inputCls} value={deliveryForm.payment_method} onChange={e => setDeliveryForm({ ...deliveryForm, payment_method: e.target.value })}>
                  <option value="نقد (كاش)">💵 نقد (كاش)</option>
                  <option value="تحويل كريمي">📲 تحويل كريمي</option>
                  <option value="شبكة / بطاقة">💳 شبكة / مدى</option>
                </select>
              </div>
            </div>

            <div>
              <label className={labelCls}>ملاحظات التسليم والتسوية</label>
              <input type="text" className={inputCls} value={deliveryForm.notes} onChange={e => setDeliveryForm({ ...deliveryForm, notes: e.target.value })} />
            </div>
            {(deliveryModalData?.material_source === 'CUSTOMER_CMT' || ord?.material_source === 'CUSTOMER_CMT' || deliveryModalData?.hasCmtCustody) && (
              <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold text-amber-900 dark:text-amber-200">إغلاق عهدة قماش العميل (CMT) • المتبقي المُعاد:</span>
                <input type="number" step="0.1" min="0" placeholder="0" className="w-24 h-8 px-2 rounded-lg border border-amber-300 dark:border-amber-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-center font-mono text-xs font-bold" value={deliveryForm.leftover_returned_qty ?? ''} onChange={e => setDeliveryForm({ ...deliveryForm, leftover_returned_qty: e.target.value })} />
              </div>
            )}

            <div className="pt-2 flex items-center gap-2">
              <button
                type="button" disabled={submittingDelivery} onClick={onConfirm}
                className="lp-brand-cta no-lift flex-1 h-9 px-4 rounded-full font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <span>{submittingDelivery ? 'جاري التسليم والترحيل...' : '✅ تأكيد التسليم النهائي والترحيل المالي'}</span>
              </button>
              <button type="button" onClick={closeModal} className="lp-crm-btn-secondary no-lift h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">إلغاء</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default DeliveryModal;
