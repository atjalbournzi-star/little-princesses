import React, { useState, useEffect, useMemo, useRef } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { getNextSequenceNumber, previewNextSequenceNumber } from '../../../services/api/apiCore.js';
import { CurrencyService } from '../../../services/currencyService.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

export function ReceiptVoucherModal({
  isOpen, onClose, isEdit = false, editData = null, isCapitalMode = false,
  accounts = [], customers = [], partnerAccounts = [],
  getCleanPartnerName, findPartnerAccount, onSaveVoucher, isSubmitting = false, showToast
}) {
  const [party, setParty] = useState(editData?.party || '');
  const [phone, setPhone] = useState(editData?.phone || '');
  const [currency, setCurrency] = useState(editData?.currency || 'YER ');
  const [exchangeRate, setExchangeRate] = useState(String(editData?.exchange_rate || '1.0'));
  const [voucherNo, setVoucherNo] = useState(editData?.v_no || editData?.payment_no || '');
  const [notes, setNotes] = useState(editData?.notes || '');
  const currCode = CurrencyService ? CurrencyService.normalizeCode(currency) : 'YER';

  const cashAccounts = useMemo(() => (accounts || []).filter((a) => !a.is_group && (
    a.account_category === 'cash' || a.category === 'cash' || a.type === 'أصول متداولة' ||
    ['101', '102', '103'].some((p) => String(a.code || a.acc_code || '').startsWith(p)) ||
    ['صندوق', 'بنك', 'نقد', 'محفظ'].some((k) => (a.name || a.account_name || '').includes(k))
  )), [accounts]);

  const targetAccounts = useMemo(() => {
    const list = (accounts || []).filter((a) => !a.is_group && !cashAccounts.some((c) => String(c.code || c.acc_code) === String(a.code || a.acc_code)));
    return list.length ? list : (accounts || []).filter((a) => !a.is_group);
  }, [accounts, cashAccounts]);

  const defaultCash = useMemo(() => cashAccounts.find((a) => (a.currency || '').toUpperCase() === currCode || (a.name || '').includes(currCode)) || cashAccounts[0], [cashAccounts, currCode]);
  const defaultTargetCode = useMemo(() => {
    const m = isCapitalMode
      ? (targetAccounts.find((a) => String(a.code || a.acc_code || '').startsWith('301') || (a.name || '').includes('رأس مال') || (a.name || '').includes('شريك')) || targetAccounts[0])
      : (targetAccounts.find((a) => ['عميل', 'عملاء', 'عربون', 'إيراد'].some((k) => (a.name || '').includes(k))) || targetAccounts[0]);
    return m ? String(m.code || m.acc_code) : '';
  }, [targetAccounts, isCapitalMode]);

  const [targetAcc, setTargetAcc] = useState(editData?.target_acc || defaultTargetCode);
  const defCashCode = defaultCash ? String(defaultCash.code || defaultCash.acc_code) : '';
  const defCashName = defaultCash ? (defaultCash.name || defaultCash.account_name) : 'صندوق النقدية';
  const [payments, setPayments] = useState(editData?.splitPayments || [{ id: 1, method: defCashName, acc_code: defCashCode, amount: editData?.amount || '' }]);
  const [submittingLocal, setSubmittingLocal] = useState(false);
  const nextPayId = useRef(2);

  useEffect(() => {
    if (isOpen && !isEdit && !voucherNo) {
      const getSeq = previewNextSequenceNumber || getNextSequenceNumber;
      if (getSeq) getSeq('RV').then((seq) => { if (seq) setVoucherNo(seq); });
    }
    if (isOpen && !isEdit && defaultTargetCode) setTargetAcc(defaultTargetCode);
  }, [isOpen, isEdit, voucherNo, defaultTargetCode]);

  useEffect(() => {
    if (CurrencyService && !isEdit) setExchangeRate(String(CurrencyService.getRate(currCode)));
    if (!isEdit && defaultCash && payments.length === 1 && !payments[0].amount) {
      setPayments([{ id: 1, method: defCashName, acc_code: defCashCode, amount: '' }]);
    }
  }, [currency, currCode, isEdit, defaultCash, defCashCode, defCashName]);

  const totalAmount = useMemo(() => payments.reduce((sum, r) => sum + (parseFloat(r.amount) || 0), 0), [payments]);
  if (!isOpen) return null;

  const handleAddPayment = () => setPayments((prev) => [...prev, { id: nextPayId.current++, method: defCashName, acc_code: defCashCode, amount: '' }]);
  const handleRemovePayment = (idx) => (payments.length <= 1 ? showToast?.('يجب أن يحتوي السند على طريقة دفع واحدة على الأقل', 'warning') : setPayments((prev) => prev.filter((_, i) => i !== idx)));
  const handlePaymentChange = (idx, field, val) => setPayments((prev) => prev.map((p, i) => (i === idx ? { ...p, [field]: val } : p)));

  const handleSubmit = async (e) => {
    e?.preventDefault();
    if (isSubmitting || submittingLocal) return;
    if (!party.trim()) return showToast?.('يرجى اختيار أو كتابة اسم الطرف المسدد', 'error');
    if (totalAmount <= 0) return showToast?.('يرجى إدخال مبلغ السند', 'error');
    setSubmittingLocal(true);
    try {
      const vNo = voucherNo || '', vRate = parseFloat(exchangeRate) || 1.0, vBaseAmt = totalAmount * vRate;
      const paySummary = payments.map((p) => `${p.method}: ${(parseFloat(p.amount) || 0).toLocaleString('en-US')} ${currCode}`).join(' + ');
      const cleanMethod = payments.length > 1 ? 'نقد (كاش)' : (payments[0]?.method?.includes('بنك') || payments[0]?.method?.includes('حوالة') ? 'حوالة بنكية' : 'نقد (كاش)');
      const matchedCust = (customers || []).find((c) => (c.name && c.name.trim() === party.trim()) || (c.id && c.id === party));
      const vTypeLabel = isCapitalMode ? 'إيداع رأس مال' : 'سند قبض';
      const newV = {
        id: editData?.id || undefined, v_no: vNo, voucher_no: vNo, payment_no: vNo,
        v_type: vTypeLabel, voucher_type: vTypeLabel, payment_type: 'سند قبض',
        customer_id: matchedCust?.id || editData?.customer_id || null,
        order_id: editData?.order_id || matchedCust?.latest_order_no || matchedCust?.order_id || null,
        party, party_name: party, phone, amount: totalAmount, currency: currCode, exchange_rate: vRate, base_amount: vBaseAmt,
        date: editData?.date || (typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10)),
        notes: notes ? `${notes} | ${paySummary} | الحساب المقابل: ${targetAcc}` : `${vTypeLabel} - ${party} (${paySummary}) | الحساب المقابل: ${targetAcc}`,
        pay_method: cleanMethod, payment_method: cleanMethod, acc_code: payments[0]?.acc_code || defCashCode, target_acc: targetAcc
      };
      const entries = payments.filter((p) => (parseFloat(p.amount) || 0) > 0).map((p, idx) => {
        const lineAmt = parseFloat(p.amount) || 0;
        const dObj = (accounts || []).find((a) => String(a.code || a.acc_code) === String(p.acc_code));
        const cObj = (accounts || []).find((a) => String(a.code || a.acc_code) === String(targetAcc));
        return {
          id: `${vNo}-JVL-${idx + 1}`, transaction_id: `TX-VCH-${vNo}`, entry_no: 'AUTO-VCH-' + vNo,
          debit: dObj ? `${dObj.code || dObj.acc_code} - ${dObj.name || dObj.account_name}` : p.acc_code,
          credit: cObj ? `${cObj.code || cObj.acc_code} - ${cObj.name || cObj.account_name}` : targetAcc,
          debit_code: p.acc_code, credit_code: targetAcc, amount: lineAmt, currency: currCode, exchange_rate: vRate,
          base_amount: lineAmt * vRate, ref_type: 'RECEIPT_VOUCHER', ref_id: vNo, date: newV.date,
          notes: `${vTypeLabel} [${p.method}]: ${party} - ${notes || ''}`, status: 'posted'
        };
      });
      const success = await onSaveVoucher({
        newV, generatedEntries: entries, splitPayments: payments, vRate,
        modalTargetAcc: targetAcc, isReceipt: true, vBaseAmt, customerOrderData: { custName: party, amt: totalAmount }
      });
      if (success) onClose();
    } finally { setSubmittingLocal(false); }
  };

  const inp = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium outline-none transition';
  const lbl = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';
  const createPortal = (typeof window !== 'undefined' && window.ReactDOM?.createPortal) ? window.ReactDOM.createPortal : null;
  const content = (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs animate-fadeIn" dir="rtl" onClick={onClose}>
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] text-slate-900 dark:text-white rounded-[24px] border border-slate-200 dark:border-slate-700 shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 4v12m0 0l-4-4m4 4l4-4M4 18h16" /></svg>
            </span>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">{isEdit ? 'تعديل سند قبض' : (isCapitalMode ? 'تسجيل إيداع رأس مال شريك' : 'إصدار سند قبض تحصيل')}</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">{isCapitalMode ? 'توريد حصة رأس المال إلى الخزينة وترحيل القيد تلقائياً' : 'تحصيل نقدية وتوثيق الدفعات مع الترحيل التلقائي لدفتر الأستاذ'}</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 flex flex-col min-h-0 overflow-hidden">
          <div className="p-5 overflow-y-auto flex-1 custom-scrollbar space-y-3.5">
            <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-3 gap-3 bg-slate-50 dark:bg-[#0B132B]/70 p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800">
              <div className="sm:col-span-2">
                <label className={lbl}>{isCapitalMode ? 'اسم الشريك المودِع *' : 'اسم العميل / الطرف المسدد *'}</label>
                <input list="receipt-parties" type="text" value={party} onChange={(e) => {
                  const val = e.target.value; setParty(val);
                  const f = (customers || []).find((c) => c.name === val);
                  if (f?.phone) setPhone(f.phone);
                  const pAcc = findPartnerAccount?.(val);
                  if (pAcc) { setTargetAcc(String(pAcc.code || pAcc.acc_code)); const cName = getCleanPartnerName?.(pAcc) || val; if (!notes || notes.includes('رأس المال')) setNotes(`إيداع حصة في رأس المال - ${cName}`); }
                }} className={inp} />
                <datalist id="receipt-parties">
                  {(partnerAccounts || []).map((p) => <option key={p.code || p.id} value={getCleanPartnerName?.(p) || p.name}>{p.name}</option>)}
                  {(customers || []).map((c) => <option key={c.id || c.name} value={c.name}>{c.name}</option>)}
                </datalist>
              </div>
              <div>
                <label className={lbl}>هاتف الواتساب</label>
                <input type="tel" inputMode="numeric" maxLength={15} data-numeric="phone" value={phone} onChange={(e) => setPhone(InputSanitizers ? InputSanitizers.sanitizePhone(e.target.value) : e.target.value)} dir="ltr" className={`${inp} font-mono text-left`} />
              </div>
              <div>
                <label className={lbl}>عملة السند</label>
                <select value={currency} onChange={(e) => setCurrency(e.target.value)} className={`${inp} font-bold`}>{['YER ', 'SAR ', 'USD $'].map((c) => <option key={c} value={c}>{c}</option>)}</select>
              </div>
              <div>
                <label className={lbl}>سعر الصرف (مقابل YER)</label>
                <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" value={exchangeRate} onChange={(e) => setExchangeRate(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} dir="ltr" className={`${inp} font-mono font-bold text-left`} />
              </div>
              <div>
                <label className={lbl}>الحساب المقابل (الدائن)</label>
                <select value={targetAcc} onChange={(e) => setTargetAcc(e.target.value)} className={inp}>{targetAccounts.map((a) => <option key={a.code || a.acc_code} value={a.code || a.acc_code}>{a.code || a.acc_code} - {a.name || a.account_name}</option>)}</select>
              </div>
            </div>

            <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold text-slate-800 dark:text-amber-300">توزيع دفعات الصناديق والبنوك</span>
                <button type="button" onClick={handleAddPayment} className="lp-crm-btn-secondary no-lift h-7 px-3 rounded-full border border-slate-200 dark:border-slate-700 text-[11px] font-bold cursor-pointer">+ إضافة صندوق/بنك</button>
              </div>
              {payments.map((p, idx) => (
                <div key={p.id} className="grid grid-cols-12 gap-2 items-center bg-white dark:bg-[#111C38] p-2 rounded-xl border border-slate-200 dark:border-slate-700">
                  <div className="col-span-7">
                    <select value={`${p.method}__${p.acc_code}`} onChange={(e) => { const [m, c] = e.target.value.split('__'); handlePaymentChange(idx, 'method', m); handlePaymentChange(idx, 'acc_code', c); }} className="w-full h-8 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs outline-none">
                      {cashAccounts.map((a) => <option key={a.code || a.acc_code} value={`${a.name || a.account_name}__${a.code || a.acc_code}`}>{a.code || a.acc_code} - {a.name || a.account_name}</option>)}
                    </select>
                  </div>
                  <div className="col-span-4">
                    <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0.00" value={p.amount} onChange={(e) => handlePaymentChange(idx, 'amount', InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} dir="ltr" className="w-full h-8 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-[#0F172A] text-emerald-700 dark:text-emerald-400 font-mono font-bold text-xs outline-none text-left" />
                  </div>
                  <div className="col-span-1 text-center">
                    <button type="button" onClick={() => handleRemovePayment(idx)} title="حذف السطر" className="w-6 h-6 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 inline-flex items-center justify-center text-xs cursor-pointer">✕</button>
                  </div>
                </div>
              ))}
              <div className="flex justify-between items-center px-3.5 py-2 bg-white dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800 text-xs">
                <span className="text-slate-600 dark:text-slate-300 font-bold">إجمالي المبلغ:</span>
                <span className="font-mono font-black text-emerald-700 dark:text-emerald-400" dir="ltr">{totalAmount.toLocaleString('en-US', { minimumFractionDigits: 2 })} {currCode}</span>
              </div>
            </div>

            <div>
              <label className={lbl}>البيان والشرح المحاسبي</label>
              <input type="text" value={notes} onChange={(e) => setNotes(e.target.value)} className={inp} />
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex justify-between items-center shrink-0">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">إلغاء</button>
            <button type="submit" disabled={isSubmitting || submittingLocal || totalAmount <= 0 || !party.trim()} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-40">
              {isSubmitting || submittingLocal ? 'جاري الحفظ...' : (isCapitalMode ? 'اعتماد إيداع رأس المال' : 'اعتماد سند القبض')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
  return (typeof document !== 'undefined' && createPortal) ? createPortal(content, document.body) : content;
}
export default ReceiptVoucherModal;
