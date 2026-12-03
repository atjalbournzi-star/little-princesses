import React from 'react';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

export const DEPOSIT_METHODS = ['نقد (كاش)', 'حوالة بنكية / الكريمي', 'شبكة / دفع إلكتروني', 'محفظة إلكترونية'];

export function OrderFormFinancials({
  currencyDisplay = '',
  deliveryPaymentMode, setDeliveryPaymentMode,
  deliveryFee, setDeliveryFee,
  qty, setQty,
  total, setTotal,
  paid, setPaid,
  paymentMethod, setPaymentMethod,
  accountId, setAccountId,
  notes, setNotes,
  inputCls, labelCls,
}) {
  const dec = (v) => (InputSanitizers ? InputSanitizers.sanitizeDecimal(v) : v);
  const num = (v) => (InputSanitizers ? InputSanitizers.sanitizeInteger(v) : v);

  return (
    <>
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-2.5">
        <div>
          <label className={labelCls}>الكمية (عدد)</label>
          <input type="number" min="1" inputMode="numeric" data-numeric="int" value={qty} onChange={(e) => setQty(num(e.target.value))} className={`${inputCls} text-center font-mono font-bold`} />
        </div>
        <div>
          <label className={labelCls}>الإجمالي الكلي ({currencyDisplay})</label>
          <input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0" value={total} onChange={(e) => setTotal(dec(e.target.value))} className={`${inputCls} text-center font-mono font-bold`} />
        </div>
        <div>
          <label className={labelCls}>المدفوع / العربون ({currencyDisplay})</label>
          <input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0" value={paid} onChange={(e) => setPaid(dec(e.target.value))} className={`${inputCls} text-center font-mono font-bold`} />
        </div>
        <div>
          <label className={labelCls}>طريقة الدفع / حساب القبض</label>
          <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)} className={inputCls}>
            {DEPOSIT_METHODS.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
        <div className="col-span-2 lg:col-span-1">
          <label className={labelCls}>الصندوق / البنك</label>
          <TreasuryAccountSelect value={accountId} onChange={setAccountId} paymentMethod={paymentMethod} currency={currencyDisplay} className={inputCls} />
        </div>
      </div>

      <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-2 gap-2.5 p-2.5 rounded-2xl border">
        <div>
          <label className={labelCls}>طريقة دفع رسوم التوصيل</label>
          <select value={deliveryPaymentMode} onChange={(e) => setDeliveryPaymentMode(e.target.value)} className={inputCls}>
            <option value="DIRECT_TO_COURIER">دفع مباشر للسائق عند الاستلام (لا يضاف للفاتورة)</option>
            <option value="PREPAID_VIA_ATELIER">مدفوع مسبقا للمتجر (يضاف لاجمالي الفاتورة)</option>
          </select>
        </div>
        <div>
          <label className={labelCls}>رسوم التوصيل ({currencyDisplay})</label>
          <input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0" value={deliveryFee} onChange={(e) => setDeliveryFee(dec(e.target.value))} className={`${inputCls} text-center font-mono font-bold`} />
        </div>
      </div>

      <div>
        <label className={labelCls}>ملاحظات التفصيل والقص (تظهر تلقائيا في كرت المعمل)</label>
        <input type="text" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="أدخل أي ملاحظات فنية للتفصيل أو البطانة أو التعديل" className={inputCls} />
      </div>
    </>
  );
}

export default OrderFormFinancials;
