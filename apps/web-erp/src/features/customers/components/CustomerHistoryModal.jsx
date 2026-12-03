import React, { useState, useEffect, useMemo } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { CustomerFinancialLedgerBar } from './CustomerFinancialLedgerBar.jsx';
import { CustomerHistoryOrdersTable } from './CustomerHistoryOrdersTable.jsx';
import { UnifiedCustomerModalLayout } from './UnifiedCustomerModalLayout.jsx';
// src/features/customers/components/CustomerHistoryModal.jsx
export function CustomerHistoryModal({
  isOpen, onClose, embedded = false, portalMeta = {}, summaryData = null, customer, orders = [], currency = {},
  onSaveLedger, isSaving = false, showToast, onPrintInvoice, onPrintJobCard,
  currentStep = 3, onSwitchStep
}) {
  const defaultPayMethod = portalMeta?.payment_methods?.[0] || '';
  const defaultDelMode = portalMeta?.delivery_modes?.[0]?.code || 'DIRECT_TO_COURIER';
  const baseCurrencyObj = (portalMeta?.currencies || []).find(c => c.is_base) || (portalMeta?.currencies || [])[0] || {};
  const defaultCurrCode = String(currency?.code || (currency?.display ? String(currency.display).split(' ')[0] : '') || baseCurrencyObj?.code || '').toUpperCase();

  const [totalSales, setTotalSales] = useState(''), [basePrice, setBasePrice] = useState(''), [totalPaid, setTotalPaid] = useState('');
  const [deposit, setDeposit] = useState(''), [delivery, setDelivery] = useState(''), [deliveryPaymentMode, setDeliveryPaymentMode] = useState(defaultDelMode);
  const [payMethod, setPayMethod] = useState(defaultPayMethod), [voucherCurr, setVoucherCurr] = useState(defaultCurrCode), [selectedAccount, setSelectedAccount] = useState('');
  const [receiptFile, setReceiptFile] = useState(null), [receiptPreview, setReceiptPreview] = useState(null), [isSubmitting, setIsSubmitting] = useState(false);
  const [errorBanner, setErrorBanner] = useState('');

  useEffect(() => { if (!payMethod && defaultPayMethod) setPayMethod(defaultPayMethod); }, [payMethod, defaultPayMethod]);
  useEffect(() => { if (!voucherCurr && defaultCurrCode) setVoucherCurr(defaultCurrCode); }, [voucherCurr, defaultCurrCode]);

  useEffect(() => {
    setErrorBanner('');
    if (customer) {
      const leg = customer.ledger || {};
      const measTotal = (customer.measurements || []).reduce((sum, m) => sum + (parseFloat(m.adjusted_price) || 0), 0);
      const tierPrice = measTotal > 0 ? measTotal : (parseFloat(leg.subtotal) || parseFloat(leg.total_sales) || parseFloat(leg.base_price) || parseFloat(customer.total_sales) || parseFloat(customer.total_amount) || 0);
      const rawDel = leg.delivery_fee !== undefined ? leg.delivery_fee : (leg.delivery !== undefined ? leg.delivery : customer.delivery_fee);
      const delFee = (rawDel !== undefined && rawDel !== null && rawDel !== '' && parseFloat(rawDel) > 0) ? String(rawDel) : '';
      setBasePrice(tierPrice > 0 ? String(tierPrice) : '');
      setDelivery(delFee);
      setDeliveryPaymentMode(leg.delivery_payment_mode || customer.delivery_payment_mode || defaultDelMode);
      setTotalSales(tierPrice > 0 ? String(tierPrice) : (leg.subtotal ? String(leg.subtotal) : (leg.total_sales ? String(leg.total_sales) : '')));
      setTotalPaid(leg.total_paid !== undefined ? String(leg.total_paid) : (customer.paid_amount !== undefined ? String(customer.paid_amount) : (customer.total_paid !== undefined ? String(customer.total_paid) : '')));
      setDeposit(leg.deposit !== undefined ? String(leg.deposit) : (customer.deposit_amount !== undefined ? String(customer.deposit_amount) : (customer.deposit !== undefined ? String(customer.deposit) : '')));
      setPayMethod(leg.pay_method || defaultPayMethod);
      setVoucherCurr(leg.currency || defaultCurrCode);
      setReceiptFile(leg.receipt_b64 || null);
      setReceiptPreview(leg.receipt_b64 || null);
    }
  }, [customer, isOpen, embedded, defaultCurrCode, defaultPayMethod, defaultDelMode]);

  const handleModeChange = (newMode) => { setDeliveryPaymentMode(newMode); };
  const handleDeliveryChange = (val) => { setDelivery(val); };
  const handleTotalChange = (val) => { setTotalSales(val); setBasePrice(val); };

  const customerOrders = useMemo(() => {
    if (!customer || customer.isNew) return [];
    const cId = String(customer.customer_id || customer.id || '');
    const cName = String(customer.name || customer.customer_name || '').trim();
    if (!cId && !cName) return [];
    return (orders || []).filter(o => (cId && o.customer_id && String(o.customer_id) === cId) || (cName && o.customer_name && String(o.customer_name).trim() === cName));
  }, [customer, orders]);

  const netOrderAmount = useMemo(() => Number(totalSales) || 0, [totalSales]);
  const deliveryFeeNum = useMemo(() => Number(delivery) || 0, [delivery]);
  const isPrepaid = deliveryPaymentMode === 'PREPAID_VIA_ATELIER';
  const totalOrderAmount = useMemo(() => isPrepaid ? (netOrderAmount + deliveryFeeNum) : netOrderAmount, [netOrderAmount, deliveryFeeNum, isPrepaid]);
  const depositNum = useMemo(() => Number(deposit || totalPaid) || 0, [deposit, totalPaid]);
  const remaining = useMemo(() => totalOrderAmount > 0 ? Math.max(0, totalOrderAmount - depositNum).toFixed(2) : '0.00', [totalOrderAmount, depositNum]);

  const handleReceiptUpload = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 4 * 1024 * 1024) return showToast && showToast('حجم الصورة كبير جداً (أقصاه 4 ميجابايت)', 'error');
    const reader = new FileReader();
    reader.onload = ev => { setReceiptFile(ev.target.result); setReceiptPreview(ev.target.result); };
    reader.readAsDataURL(file);
  };

  const handleSave = async (isConfirming = false, depositOverride = null) => {
    if (isSubmitting || isSaving) return;
    setIsSubmitting(true);
    setErrorBanner('');
    try {
      const effectiveDepStr = depositOverride !== null ? String(depositOverride) : deposit;
      const depAmt = parseFloat(effectiveDepStr) || 0, vNo = customer?.ledger?.latest_voucher_no || '';
      const paidAmt = parseFloat(depositOverride !== null ? depositOverride : (totalPaid || deposit)) || 0;
      const effRemaining = totalOrderAmount > 0 ? Math.max(0, totalOrderAmount - depAmt) : 0;
      const shouldConfirm = isConfirming || Boolean(customer?.isDraftOrder);
      const existingOrdNo = String(customer?.order_no || (customer?.latest_order_no && !String(customer.latest_order_no).startsWith('INV-') ? customer.latest_order_no : '') || customerOrders[0]?.order_no || '').trim();
      const ordNo = shouldConfirm ? '' : existingOrdNo;
      const ordId = shouldConfirm ? '' : (customerOrders[0]?.id || existingOrdNo);
      const firstM = customer?.measurements?.[0] || {};
      const delivDate = firstM.event_date || firstM.date || customer?.delivery_date || customerOrders[0]?.delivery_date || '';
      const chId = firstM.child_id || customer?.children?.[0]?.id || customerOrders[0]?.child_id || '';
      const chName = firstM.child_name || customer?.children?.[0]?.child_name || customerOrders[0]?.child_name || '';
      const decStr = (v) => (Number(v) || 0).toFixed(4);
      const ledgerPayload = {
        order_id: ordId, order_no: ordNo, child_id: chId, child_name: chName, confirm_order: shouldConfirm,
        delivery_date: delivDate, event_date: delivDate, total_sales: decStr(netOrderAmount), subtotal: decStr(netOrderAmount),
        base_price: decStr(netOrderAmount), total_paid: decStr(paidAmt), total_order_amount: decStr(totalOrderAmount),
        deposit: decStr(depAmt), delivery: decStr(deliveryFeeNum), delivery_fee: decStr(deliveryFeeNum), delivery_payment_mode: deliveryPaymentMode,
        remaining: decStr(effRemaining), currency: voucherCurr, pay_method: payMethod, account_id: selectedAccount || undefined,
        latest_voucher_no: vNo, receipt_b64: receiptFile || '', updated_at: typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10)
      };
      if (onSaveLedger) {
        const saved = await onSaveLedger(customer, ledgerPayload, { voucherNo: vNo, confirmOrder: shouldConfirm });
        if (!saved) {
          setErrorBanner('تعذر حفظ الحساب المالي وسند العربون، يرجى التحقق من المدخلات');
          return;
        }
        if (saved.order_id || saved.order_no || saved.latest_order_no) return;
      }
      onClose && onClose();
    } catch (err) {
      const errMsg = err?.name === 'AbortError'
        ? 'انتهت مهلة انتظار السيرفر (90 ثانية) — يرجى مراجعة الجدول للتأكد من اكتمال المعاملة'
        : (err?.message || 'فشل حفظ الحساب المالي وسند العربون');
      setErrorBanner(errMsg);
      showToast && showToast(errMsg, 'error');
    } finally { setIsSubmitting(false); }
  };

  if (!isOpen && !embedded) return null;
  const Layout = UnifiedCustomerModalLayout;
  const cNameClean = String(customer?.name || customer?.customer_name || '').trim();
  const modalTitle = cNameClean ? `الحساب المالي وسند العربون (${cNameClean})` : 'الحساب المالي وسند العربون';
  const realCustId = String(customer?.id || customer?.customer_id || '').trim();
  const hasPersistedCustomer = Boolean(!customer?.isNew && realCustId && !realCustId.startsWith('CUST-NEW'));
  const savedOrderId = String(customer?.order_id || customer?.order_no || (customer?.latest_order_no && !String(customer.latest_order_no).startsWith('INV-') ? customer.latest_order_no : '') || customerOrders[0]?.id || customerOrders[0]?.order_no || '').trim();
  const savedProdOrderId = String(customer?.production_order_no || customer?.production_order_id || customer?.production_orders?.[0] || '').trim();
  const canPrintInvoice = Boolean(hasPersistedCustomer && savedOrderId) && !customer?.isDraftOrder;
  const canPrintJobCard = Boolean(hasPersistedCustomer && (savedProdOrderId || savedOrderId)) && !customer?.isDraftOrder;
  const printTip = 'احفظ الطلب أولاً لتفعيل الطباعة باستخدام المعرف الفعلي من قاعدة البيانات';

  const printActions = (
    <div className="flex items-center gap-1.5">
      <button type="button" data-testid="wizard-print-invoice-btn" disabled={!canPrintInvoice} title={!canPrintInvoice ? printTip : 'طباعة فاتورة حرارية'} onClick={() => canPrintInvoice && onPrintInvoice && onPrintInvoice({ ...customer, order_id: savedOrderId, latest_order_no: savedOrderId })} className="lp-crm-btn-secondary h-[26px] px-2.5 text-[10.5px] font-bold rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-transparent text-slate-700 dark:text-slate-300 flex items-center gap-1 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"><span>فاتورة حرارية</span></button>
      <button type="button" data-testid="wizard-print-jobcard-btn" disabled={!canPrintJobCard} title={!canPrintJobCard ? printTip : 'طباعة كرت معمل'} onClick={() => canPrintJobCard && onPrintJobCard({ ...customer, order_id: savedOrderId, latest_order_no: savedOrderId, production_order_no: savedProdOrderId })} className="lp-crm-btn-secondary h-[26px] px-2.5 text-[10.5px] font-bold rounded-md border border-slate-300 dark:border-purple-800/60 bg-white dark:bg-transparent text-slate-700 dark:text-purple-300 flex items-center gap-1 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"><span>كرت معمل</span></button>
    </div>
  );

  const handleBackToStep2 = () => {
    if (customer) {
      customer.ledger = { ...(customer.ledger || {}), base_price: netOrderAmount, total_sales: netOrderAmount, subtotal: netOrderAmount, deposit: depositNum, total_paid: depositNum, delivery: deliveryFeeNum, delivery_fee: deliveryFeeNum, delivery_payment_mode: deliveryPaymentMode, total_order_amount: totalOrderAmount, remaining: Number(remaining) || 0, currency: voucherCurr, pay_method: payMethod, account_id: selectedAccount, receipt_b64: receiptFile || '' };
    }
    if (onSwitchStep) onSwitchStep(2);
  };

  const footerRightButtons = (
    <div className="flex items-center gap-1.5">
      <button type="button" onClick={onClose} className="lp-crm-btn-secondary h-7 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer">{embedded ? 'إلغاء / سجل العملاء' : 'إلغاء'}</button>
      {onSwitchStep && <button type="button" onClick={handleBackToStep2} className="lp-crm-btn-secondary h-7 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer flex items-center gap-1"><span>→</span><span>السابق: المقاسات</span></button>}
    </div>
  );

  const hasOrders = (customerOrders && customerOrders.length > 0) || Boolean(savedOrderId);
  const isDraftOrder = Boolean(customer?.isDraftOrder || !hasOrders), isReadOnly = !isDraftOrder && hasOrders;
  const hasReadyOrder = customerOrders.some(o => ['جاهز للتسليم 📦', 'ready_for_delivery', 'ready'].includes(o.stage || o.status || o.production_status));
  const footerLeftButtons = isDraftOrder ? (
    <button type="button" onClick={() => handleSave(true)} disabled={isSaving || isSubmitting} className="lp-brand-cta h-7 px-3.5 dark:bg-pink-600 dark:hover:bg-pink-700 text-white text-[11px] font-bold rounded-lg shadow-xs transition cursor-pointer disabled:opacity-60 flex items-center gap-1"><span>{isSaving || isSubmitting ? 'جاري الاعتماد والحفظ...' : 'اعتماد وحفظ الكل'}</span></button>
  ) : (
    <div className="flex items-center gap-1.5">
      {parseFloat(remaining) > 0 && (
        <button type="button" disabled={isSaving || isSubmitting} onClick={() => {
          const ord = customerOrders[0], payAmt = window.prompt(`أدخل مبلغ الدفعة المراد قبضها لحساب الطلب [${ord?.order_no || savedOrderId || ''}]:`, remaining);
          if (payAmt && parseFloat(payAmt) > 0) { const nextDep = ((parseFloat(deposit) || 0) + parseFloat(payAmt)).toFixed(2); setDeposit(nextDep); handleSave(false, nextDep); }
        }} className={`h-7 px-3 bg-emerald-600 hover:bg-emerald-700 text-white text-[11px] font-bold rounded-lg shadow-xs transition flex items-center gap-1 cursor-pointer disabled:opacity-50 ${hasReadyOrder ? 'animate-pulse ring-2 ring-emerald-400/50' : ''}`}><span>تسجيل سند قبض</span></button>
      )}
      {onSwitchStep && <button type="button" onClick={() => onSwitchStep(2)} className="lp-brand-cta h-7 px-3 text-[11px] font-bold dark:bg-purple-700 dark:hover:bg-purple-800 text-white rounded-lg transition cursor-pointer">+ طلب جديد</button>}
      <button type="button" onClick={onClose} className="lp-crm-btn-secondary h-7 px-3 dark:bg-slate-700 dark:hover:bg-slate-600 dark:text-white text-[11px] font-bold rounded-lg transition cursor-pointer">إغلاق</button>
    </div>
  );

  const activeCurrSym = (portalMeta?.currencies || []).find(c => c.code === voucherCurr)?.symbol || voucherCurr || currency?.symbol || '';
  const liveSummary = {
    ...(summaryData || {}),
    customerName: cNameClean || summaryData?.customerName || '—',
    wearerName: customer?.measurements?.[0]?.child_name || summaryData?.wearerName || '—',
    modelName: customer?.measurements?.[0]?.selected_model || customer?.measurements?.[0]?.model_name || summaryData?.modelName || '—',
    netAmount: totalOrderAmount, paidAmount: depositNum, remainingAmount: parseFloat(remaining) || 0, currencySymbol: activeCurrSym,
  };

  return (
    <Layout isOpen={isOpen} embedded={embedded} onClose={onClose} step={3} onSwitchStep={onSwitchStep} canJumpForward={hasPersistedCustomer} onBlockedStepClick={(_, msg) => showToast && showToast(msg, 'warning')} summaryData={liveSummary} title={modalTitle} customerCode={hasPersistedCustomer ? realCustId : ''} extraHeaderLeft={printActions} footerRight={footerRightButtons} footerLeft={footerLeftButtons}>
      <div className="space-y-2">
        {errorBanner && (
          <div className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/90 border border-rose-300 dark:border-rose-600/80 text-rose-800 dark:text-rose-200 text-xs flex items-center justify-between animate-fadeIn">
            <span className="font-bold">{errorBanner}</span>
            <button type="button" onClick={() => setErrorBanner('')} className="text-rose-600 dark:text-rose-300 text-xs px-1 cursor-pointer">✕</button>
          </div>
        )}
        {CustomerFinancialLedgerBar && (
          <CustomerFinancialLedgerBar portalMeta={portalMeta} totalSales={totalSales} handleTotalChange={handleTotalChange} deposit={deposit} setDeposit={setDeposit} delivery={delivery} handleDeliveryChange={handleDeliveryChange} deliveryPaymentMode={deliveryPaymentMode} handleModeChange={handleModeChange} voucherCurr={voucherCurr} setVoucherCurr={setVoucherCurr} payMethod={payMethod} setPayMethod={setPayMethod} selectedAccount={selectedAccount} setSelectedAccount={setSelectedAccount} remaining={remaining} isReadOnly={isReadOnly} />
        )}
        <div className="lp-crm-section-box py-1.5 px-2.5 bg-slate-50 dark:bg-[#0B132B] rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between flex-wrap gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-[10.5px] font-bold text-slate-700 dark:text-slate-300">مرفق إيصال السداد:</span>
            <label className="lp-crm-btn-secondary h-7 px-2.5 bg-white dark:bg-[#0F172A] hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-cyan-300 border border-slate-300 dark:border-slate-700 rounded-lg text-[10.5px] font-bold flex items-center gap-1.5 cursor-pointer transition">
              <span>{receiptPreview ? 'تغيير صورة الإيصال' : 'إرفاق صورة الإيصال'}</span>
              <input type="file" accept="image/*" onChange={handleReceiptUpload} className="hidden" />
            </label>
          </div>
          {receiptPreview && (
            <div className="flex items-center gap-2">
              <img src={receiptPreview} alt="السند" className="w-6 h-6 object-cover rounded-md border border-slate-300 dark:border-cyan-500" />
              <button type="button" onClick={() => { setReceiptFile(null); setReceiptPreview(null); }} className="text-rose-600 dark:text-rose-400 text-[10.5px] hover:underline cursor-pointer">إزالة</button>
            </div>
          )}
        </div>
        {hasPersistedCustomer && CustomerHistoryOrdersTable && <CustomerHistoryOrdersTable customerOrders={customerOrders} voucherCurr={voucherCurr} />}
      </div>
    </Layout>
  );
}
export const CustomerFinancialModal = CustomerHistoryModal;
export const BespokeFinancialModal = CustomerHistoryModal;
export const OrderVoucherModal = CustomerHistoryModal;
export default CustomerHistoryModal;
