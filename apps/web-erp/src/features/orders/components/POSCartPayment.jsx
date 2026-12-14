import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

// src/features/orders/components/POSCartPayment.jsx
// منطقة التحصيل المالي ووسائل الدفع وزر الاعتماد المالي لشاشة نقاط البيع

const toAsciiDigits = (val) => String(val ?? '').replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660)).replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06F0));

const PAY_ICON_PATHS = {
  'نقد (كاش)': 'M17 9V7a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2m2 4h10a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2zm7-5a2 2 0 11-4 0 2 2 0 014 0z',
  'شبكة / مدى': 'M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z',
  'مقسّم (نقد + بنك)': 'M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4',
};
const DEFAULT_PAY_ICON = 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z';
function PayMethodIcon({ id }) {
  return (
    <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={PAY_ICON_PATHS[id] || DEFAULT_PAY_ICON} />
    </svg>
  );
}

export function POSCartPayment({
  posSubtotal = 0, posTaxTotal = 0, currCode, posDiscount = '0', setPosDiscount,
  posGiftWrap = false, setPosGiftWrap, posGiftWrapFee = '0', setPosGiftWrapFee,
  posNetTotal = 0, posPaymentMethod = 'نقد (كاش)', setPosPaymentMethod,
  posCashReceived = '', setPosCashReceived,
  posSplitCash = '', setPosSplitCash, posSplitBank = '', setPosSplitBank, posCashAccId = '', setPosCashAccId, posBankAccId = '', setPosBankAccId,
  cart = [], isSubmittingPOS = false, handleCheckoutClick
}) {
  const activeCurrCode = CurrencyService.getActiveCurrencyDef(currCode).code || '';
  const paymentMethods = [
    { id: 'نقد (كاش)', label: 'نقد' },
    { id: 'شبكة / مدى', label: 'شبكة' },
    { id: 'مقسّم (نقد + بنك)', label: 'مقسّم' },
    { id: 'آجل / جزئي', label: 'آجل' }
  ];

  const handleSplitCashChange = (raw) => {
    const val = toAsciiDigits(raw).replace(/[^0-9.]/g, '');
    setPosSplitCash && setPosSplitCash(val);
    const num = Math.max(0, Math.min(posNetTotal, parseFloat(val) || 0));
    setPosSplitBank && setPosSplitBank(String(Math.max(0, posNetTotal - num)));
  };

  const handleMethodSelect = (id) => {
    setPosPaymentMethod && setPosPaymentMethod(id);
    if (id === 'آجل / جزئي') setPosCashReceived && setPosCashReceived('');
  };

  const handlePartialPaidChange = (raw) => {
    if (!setPosCashReceived) return;
    const val = toAsciiDigits(raw);
    if (val === '') { setPosCashReceived(''); return; }
    const num = parseFloat(val);
    if (isNaN(num) || num < 0) { setPosCashReceived('0'); return; }
    if (num > posNetTotal) { setPosCashReceived(String(posNetTotal)); return; }
    setPosCashReceived(val);
  };

  const partialPaidNum = posCashReceived === '' ? 0 : Math.max(0, Math.min(posNetTotal, parseFloat(posCashReceived) || 0));
  const partialRemaining = Math.max(0, posNetTotal - partialPaidNum);

  return (
    <div className="p-2 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 shrink-0 space-y-1.5 select-none transition-colors">
      <div className="flex items-center justify-between text-[11px] font-medium text-slate-700 dark:text-slate-200">
        <span>المجموع الفرعي:</span>
        <span dir="ltr" className="font-mono text-slate-900 dark:text-white font-bold text-[11px] tabular-nums">{posSubtotal.toLocaleString('en-US')} {activeCurrCode}</span>
      </div>
      {posTaxTotal > 0 && (
        <div className="flex items-center justify-between text-[10.5px] font-bold text-pink-600 dark:text-pink-400"><span>ضريبة المخرجات (VAT 15%):</span><span dir="ltr" className="font-mono tabular-nums">+{posTaxTotal.toLocaleString('en-US')} {activeCurrCode}</span></div>
      )}

      <div className="grid grid-cols-2 gap-1.5 text-[10px]">
        <div className="flex items-center justify-between bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-md px-1.5 h-6">
          <span className="text-slate-600 dark:text-slate-300 font-bold">خصم:</span>
          <input
            type="text" inputMode="decimal" lang="en" value={toAsciiDigits(posDiscount)} dir="ltr"
            onChange={e => setPosDiscount && setPosDiscount(toAsciiDigits(e.target.value).replace(/[^0-9.]/g, ''))}
            className="w-14 h-5 bg-transparent text-[10.5px] font-mono font-bold text-center text-slate-900 dark:text-white outline-none tabular-nums"
          />
        </div>
        <div
          className="flex items-center justify-between border rounded-md px-1.5 h-6 transition"
          style={posGiftWrap ? { backgroundColor: 'var(--lp-ws-medallion-bg)', borderColor: 'var(--lp-ws-medallion-border)' } : { backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)' }}
        >
          <label className="flex items-center gap-1 cursor-pointer text-slate-700 dark:text-slate-200 font-bold">
            <input type="checkbox" checked={posGiftWrap} onChange={e => setPosGiftWrap && setPosGiftWrap(e.target.checked)} className="accent-pink-600 w-3 h-3" />
            <svg className="w-3 h-3 shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v13m0-13V6a2 2 0 112 2h-2zm0 0V5.5A2.5 2.5 0 109.5 8H12zm-7 4h14M5 12a2 2 0 110-4h14a2 2 0 110 4M5 12v7a2 2 0 002 2h10a2 2 0 002-2v-7" />
            </svg>
            <span>تغليف</span>
          </label>
          {posGiftWrap && (
            <input
              type="text" inputMode="decimal" lang="en" value={toAsciiDigits(posGiftWrapFee)} dir="ltr" placeholder="0"
              onChange={e => setPosGiftWrapFee && setPosGiftWrapFee(toAsciiDigits(e.target.value).replace(/[^0-9.]/g, ''))}
              className="w-12 h-5 bg-transparent text-[10.5px] font-mono font-bold text-center outline-none tabular-nums erp-slide-down"
              style={{ color: 'var(--lp-ws-medallion-fg)' }}
            />
          )}
        </div>
      </div>

      <div
        className="flex items-center justify-between px-2.5 py-1.5 rounded-lg border shadow-2xs"
        style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', borderColor: 'var(--lp-ws-medallion-border)' }}
      >
        <span className="text-[11.5px] font-bold" style={{ color: 'var(--lp-ws-text)' }}>الصافي المطلوب:</span>
        <span dir="ltr" className="font-mono text-[13px] font-black tracking-tight tabular-nums flex items-baseline gap-1" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
          {posNetTotal.toLocaleString('en-US')} <span className="text-[10px] font-sans font-bold">{activeCurrCode}</span>
        </span>
      </div>

      <div className="grid grid-cols-4 gap-1 h-6.5">
        {paymentMethods.map(({ id, label }) => {
          const isSel = posPaymentMethod === id;
          return (
            <button
              key={id} type="button" onClick={() => handleMethodSelect(id)}
              className={`rounded-md text-[10px] font-medium transition cursor-pointer flex items-center justify-center gap-1 ${
                isSel
                  ? 'lp-brand-cta shadow-xs font-bold'
                  : 'bg-white dark:bg-slate-800/90 text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white border border-slate-200 dark:border-slate-700'
              }`}
            >
              <PayMethodIcon id={id} />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {posPaymentMethod === 'مقسّم (نقد + بنك)' && posNetTotal > 0 && (
        <div className="grid grid-cols-2 gap-1.5 text-[10px] erp-slide-down">
          <div className="h-6 px-1.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
            <span className="text-slate-500">نقد:</span>
            <input type="text" inputMode="decimal" lang="en" dir="ltr" value={toAsciiDigits(posSplitCash)} onChange={e => handleSplitCashChange(e.target.value)}
              className="w-16 h-5 text-center font-mono font-bold text-slate-800 dark:text-white bg-transparent outline-none tabular-nums" />
          </div>
          <div className="h-6 px-1.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
            <span className="text-slate-500">بنك:</span>
            <input type="text" inputMode="decimal" lang="en" dir="ltr" value={toAsciiDigits(posSplitBank)} onChange={e => setPosSplitBank && setPosSplitBank(toAsciiDigits(e.target.value).replace(/[^0-9.]/g, ''))}
              className="w-16 h-5 text-center font-mono font-bold text-slate-800 dark:text-white bg-transparent outline-none tabular-nums" />
          </div>
        </div>
      )}

      {posPaymentMethod === 'آجل / جزئي' && posNetTotal > 0 && (
        <div className="p-2 rounded-lg border space-y-1 text-[10.5px] erp-slide-down" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border-strong)' }}>
          <label className="block font-bold text-[10px]" style={{ color: 'var(--lp-ws-text)' }}>
            المبلغ المستلم مقدماً (اختياري — 0 للآجل الكامل)
          </label>
          <div className="h-6.5 px-2 rounded-md bg-white dark:bg-slate-900 border flex items-center justify-between" style={{ borderColor: 'var(--lp-ws-input-border)' }}>
            <input
              type="text" inputMode="decimal" lang="en"
              value={toAsciiDigits(posCashReceived)} dir="ltr" placeholder="0"
              onChange={e => handlePartialPaidChange(e.target.value)}
              className="w-full h-5 text-left font-mono font-bold text-slate-900 dark:text-white bg-transparent outline-none text-[11px] tabular-nums"
            />
            <span className="text-[9.5px] text-slate-400 mr-1 shrink-0">{activeCurrCode}</span>
          </div>
          <div className="flex items-center justify-between text-[10px] pt-0.5">
            <span className="font-semibold" style={{ color: 'var(--lp-ws-text-muted)' }}>المتبقي (ذمة على العميل):</span>
            <span dir="ltr" className="font-mono font-extrabold tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
              {partialRemaining.toLocaleString('en-US')} {activeCurrCode}
            </span>
          </div>
        </div>
      )}

      {(posPaymentMethod.includes('نقد') && posPaymentMethod !== 'مقسّم (نقد + بنك)') && posNetTotal > 0 && (
        <div className="h-6 px-2 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between text-[10.5px] font-medium shadow-2xs">
          <span className="text-slate-500 dark:text-slate-400">المبلغ المستلم:</span>
          <div className="flex items-center gap-1">
            <input
              type="text" inputMode="decimal" lang="en" value={toAsciiDigits(posCashReceived)} dir="ltr"
              onChange={e => setPosCashReceived && setPosCashReceived(toAsciiDigits(e.target.value).replace(/[^0-9.]/g, ''))}
              className="w-20 h-4.5 text-center font-mono font-bold text-slate-800 dark:text-white bg-transparent outline-none text-[11px] tabular-nums"
            />
            <span className="text-[9.5px] text-slate-400">{activeCurrCode}</span>
          </div>
        </div>
      )}

      <div className={`grid ${posPaymentMethod === 'مقسّم (نقد + بنك)' ? 'grid-cols-2' : 'grid-cols-1'} gap-1 text-[10px]`}>
        {(posPaymentMethod !== 'شبكة / مدى') && (
          <TreasuryAccountSelect value={posCashAccId} onChange={setPosCashAccId} mode="cash" currency={activeCurrCode} className="w-full h-6 px-1.5 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[10px] font-bold text-slate-800 dark:text-slate-100 outline-none" />
        )}
        {(posPaymentMethod === 'شبكة / مدى' || posPaymentMethod === 'مقسّم (نقد + بنك)') && (
          <TreasuryAccountSelect value={posBankAccId} onChange={setPosBankAccId} mode="bank" currency={activeCurrCode} className="w-full h-6 px-1.5 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[10px] font-bold text-slate-800 dark:text-slate-100 outline-none" />
        )}
      </div>

      <button
        type="button" disabled={cart.length === 0 || isSubmittingPOS} onClick={handleCheckoutClick}
        className={`w-full h-9 rounded-lg font-bold text-[12px] shadow-sm flex items-center justify-center gap-1.5 transition-all cursor-pointer select-none active:scale-[0.98] ${
          cart.length > 0 && !isSubmittingPOS
            ? 'lp-brand-cta'
            : 'bg-slate-200 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border border-slate-300 dark:border-slate-700 cursor-not-allowed opacity-80'
        }`}
      >
        <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M5 13l4 4L19 7" />
        </svg>
        <span className="tracking-wide">{isSubmittingPOS ? 'جاري الاعتماد والطباعة...' : 'اعتماد البيع والطباعة'}</span>
        {posNetTotal > 0 && (
          <span dir="ltr" className="font-mono text-[10.5px] bg-black/25 px-1.5 py-0.5 rounded text-white font-bold mr-auto tabular-nums">
            {posNetTotal.toLocaleString('en-US')} {activeCurrCode}
          </span>
        )}
      </button>
    </div>
  );
}

export default POSCartPayment;
