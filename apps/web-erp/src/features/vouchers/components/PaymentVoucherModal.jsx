import React, { useState, useEffect, useMemo } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { getNextSequenceNumber, previewNextSequenceNumber } from '../../../services/api/apiCore.js';
import { CurrencyService } from '../../../services/currencyService.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

export function PaymentVoucherModal({
  isOpen, onClose, isEdit = false, editData = null,
  accounts = [], purchases = [], employees = [], partnerAccounts = [],
  getCleanPartnerName, findPartnerAccount, onSaveVoucher, isSubmitting = false, showToast
}) {
  const [party, setParty] = useState(editData?.party || '');
  const [currency, setCurrency] = useState(editData?.currency || 'YER ');
  const [exchangeRate, setExchangeRate] = useState(String(editData?.exchange_rate || '1.0'));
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

  const defaultCashCode = useMemo(() => {
    const match = cashAccounts.find((a) => (a.currency || '').toUpperCase() === currCode || (a.name || '').includes(currCode)) || cashAccounts[0];
    return match ? String(match.code || match.acc_code) : '';
  }, [cashAccounts, currCode]);

  const defaultTargetCode = useMemo(() => {
    const match = targetAccounts.find((a) => (a.name || '').includes('مورد') || (a.name || '').includes('أقمشة') || a.type === 'خصوم' || a.type === 'مصروفات') || targetAccounts[0];
    return match ? String(match.code || match.acc_code) : '';
  }, [targetAccounts]);

  const [targetAcc, setTargetAcc] = useState(editData?.target_acc || defaultTargetCode);
  const [cashAcc, setCashAcc] = useState(editData?.acc_code || defaultCashCode);
  const [voucherNo, setVoucherNo] = useState(editData?.v_no || editData?.payment_no || '');
  const [amount, setAmount] = useState(editData?.amount ? String(editData.amount) : '');
  const [payMethod, setPayMethod] = useState(editData?.pay_method || 'نقد (كاش)');
  const [notes, setNotes] = useState(editData?.notes || '');
  const [localSubmitting, setLocalSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen && !isEdit && !voucherNo) {
      const getSeq = previewNextSequenceNumber || getNextSequenceNumber;
      if (getSeq) getSeq('PV').then((seq) => { if (seq) setVoucherNo(seq); });
    }
  }, [isOpen, isEdit, voucherNo]);

  useEffect(() => {
    if (!cashAcc && defaultCashCode) setCashAcc(defaultCashCode);
    if (!targetAcc && defaultTargetCode) setTargetAcc(defaultTargetCode);
  }, [defaultCashCode, defaultTargetCode, cashAcc, targetAcc]);

  useEffect(() => {
    if (CurrencyService && !isEdit) setExchangeRate(String(CurrencyService.getRate(currCode)));
    if (!isEdit && defaultCashCode) setCashAcc(defaultCashCode);
  }, [currency, currCode, isEdit, defaultCashCode]);

  const numAmount = parseFloat(amount) || 0;
  const busy = Boolean(isSubmitting || localSubmitting);
  const supplierNames = useMemo(() => [...new Set((purchases || []).map((p) => p.supplier || p.vendor_name).filter(Boolean))], [purchases]);
  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e?.preventDefault();
    if (busy) return;
    if (!party.trim()) return showToast?.('يرجى اختيار أو كتابة اسم المستفيد', 'error');
    if (numAmount <= 0) return showToast?.('يرجى إدخال مبلغ السند', 'error');
    const vNo = voucherNo || '', vRate = parseFloat(exchangeRate) || 1.0, vBaseAmt = numAmount * vRate;
    const debitObj = (accounts || []).find((a) => String(a.code || a.acc_code) === String(targetAcc));
    const creditObj = (accounts || []).find((a) => String(a.code || a.acc_code) === String(cashAcc));
    const debitLabel = debitObj ? `${debitObj.code || debitObj.acc_code} - ${debitObj.name || debitObj.account_name}` : targetAcc;
    const creditLabel = creditObj ? `${creditObj.code || creditObj.acc_code} - ${creditObj.name || creditObj.account_name}` : cashAcc;
    const matchedSupp = (purchases || []).find((p) => (p.supplier || p.vendor_name) === party);
    const newV = {
      id: editData?.id || undefined, v_no: vNo, voucher_no: vNo, payment_no: vNo,
      v_type: 'سند صرف', voucher_type: 'سند صرف', payment_type: 'سند صرف',
      supplier_id: matchedSupp?.supplier_id || null, party, party_name: party,
      amount: numAmount, currency: currCode, exchange_rate: vRate, base_amount: vBaseAmt,
      date: editData?.date || (typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10)),
      notes: notes ? `${notes} | الحساب المقابل: ${targetAcc}` : `سند صرف: ${party} | الحساب المقابل: ${targetAcc}`,
      pay_method: payMethod, payment_method: payMethod, acc_code: cashAcc, target_acc: targetAcc,
      debit_account: debitLabel, credit_account: creditLabel
    };
    let newExp = null;
    if (debitLabel.startsWith('5') || debitLabel.startsWith('6') || debitLabel.includes('مصروف')) {
      newExp = {
        id: `${vNo}-EXP`, expense_no: vNo, category: debitLabel, exp_category: debitLabel,
        amount: numAmount, currency: currCode, exchange_rate: vRate, base_amount: vBaseAmt,
        date: newV.date, payment_method: payMethod, pay_method: payMethod,
        account_id: creditLabel, payment_source: creditLabel, recipient: party,
        notes: newV.notes || `سند صرف: ${party}`, status: 'posted'
      };
    }
    const entry = {
      id: `${vNo}-JVL`, transaction_id: `TX-VCH-${vNo}`, entry_no: 'AUTO-VCH-' + vNo,
      debit: debitLabel, credit: creditLabel, debit_code: targetAcc, credit_code: cashAcc,
      amount: numAmount, currency: currCode, exchange_rate: vRate, base_amount: vBaseAmt,
      ref_type: 'PAYMENT_VOUCHER', ref_id: vNo, date: newV.date,
      notes: `سند صرف [${payMethod}]: ${party} - ${notes || ''}`, status: 'posted'
    };
    setLocalSubmitting(true);
    try {
      const success = await onSaveVoucher({
        newV, generatedEntries: [entry], newExp,
        splitPayments: [{ id: 1, acc_code: cashAcc, amount: numAmount, method: payMethod }],
        vRate, modalTargetAcc: targetAcc, isReceipt: false, vBaseAmt
      });
      if (success) onClose();
    } finally { setLocalSubmitting(false); }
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
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 20V8m0 0l-4 4m4-4l4 4M4 6h16" /></svg>
            </span>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">{isEdit ? 'تعديل سند صرف' : 'إصدار سند صرف نقدية'}</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">صرف وسداد نقدية مع ربط الحساب المدين ومركز التكلفة آلياً</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 flex flex-col min-h-0 overflow-hidden">
          <div className="p-5 overflow-y-auto flex-1 custom-scrollbar">
            <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-50 dark:bg-[#0B132B]/70 p-4 rounded-2xl border border-slate-200 dark:border-slate-800">
              <div className="sm:col-span-2">
                <label className={lbl}>المستفيد / جهة الصرف *</label>
                <input list="payment-parties" type="text" value={party} onChange={(e) => {
                  const val = e.target.value; setParty(val);
                  const pAcc = findPartnerAccount?.(val);
                  if (pAcc) setTargetAcc(String(pAcc.code || pAcc.acc_code));
                }} className={inp} />
                <datalist id="payment-parties">
                  {supplierNames.map((s) => <option key={s} value={s}>{s}</option>)}
                  {(employees || []).map((emp) => <option key={emp.id || emp.name} value={emp.name}>{emp.name}</option>)}
                  {(partnerAccounts || []).map((p) => <option key={p.code} value={getCleanPartnerName?.(p) || p.name}>{p.name}</option>)}
                </datalist>
              </div>
              <div>
                <label className={lbl}>المبلغ المطلوب صرفه *</label>
                <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0.00" value={amount} onChange={(e) => setAmount(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} dir="ltr" className={`${inp} font-mono font-extrabold text-rose-700 dark:text-rose-400 text-left`} />
              </div>
              <div>
                <label className={lbl}>العملة</label>
                <select value={currency} onChange={(e) => setCurrency(e.target.value)} className={`${inp} font-bold`}>{['YER ', 'SAR ', 'USD $'].map((c) => <option key={c} value={c}>{c}</option>)}</select>
              </div>
              <div>
                <label className={lbl}>سعر الصرف (مقابل YER)</label>
                <input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" value={exchangeRate} onChange={(e) => setExchangeRate(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} dir="ltr" className={`${inp} font-mono font-bold text-left`} />
              </div>
              <div>
                <label className={lbl}>طريقة الدفع</label>
                <select value={payMethod} onChange={(e) => setPayMethod(e.target.value)} className={inp}>{['نقد (كاش)', 'حوالة بنكية', 'شبكة / بطاقة', 'آجل (على الحساب)'].map((p) => <option key={p} value={p}>{p}</option>)}</select>
              </div>
              <div>
                <label className={lbl}>حساب الصندوق/البنك المسحوب منه (الدائن)</label>
                <select value={cashAcc} onChange={(e) => setCashAcc(e.target.value)} className={inp}>{cashAccounts.map((a) => <option key={a.code || a.acc_code} value={a.code || a.acc_code}>{a.code || a.acc_code} - {a.name || a.account_name}</option>)}</select>
              </div>
              <div>
                <label className={lbl}>الحساب المدين / مركز التكلفة</label>
                <select value={targetAcc} onChange={(e) => setTargetAcc(e.target.value)} className={inp}>{targetAccounts.map((a) => <option key={a.code || a.acc_code} value={a.code || a.acc_code}>{a.code || a.acc_code} - {a.name || a.account_name}</option>)}</select>
              </div>
              <div className="sm:col-span-2">
                <label className={lbl}>البيان والشرح المحاسبي</label>
                <input type="text" value={notes} onChange={(e) => setNotes(e.target.value)} className={inp} />
              </div>
            </div>
          </div>
          <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex justify-between items-center shrink-0">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy || numAmount <= 0 || !party.trim()} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-40">
              {busy ? 'جاري الحفظ...' : 'اعتماد سند الصرف'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
  return (typeof document !== 'undefined' && createPortal) ? createPortal(content, document.body) : content;
}
export default PaymentVoucherModal;
