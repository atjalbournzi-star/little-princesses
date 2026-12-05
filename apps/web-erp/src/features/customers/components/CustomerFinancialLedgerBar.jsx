import { apiFetch } from '../../../services/api/apiClient.js';
import React from 'react';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

// src/features/customers/components/CustomerFinancialLedgerBar.jsx
// شريط المؤشرات المالية الثلاثية (صافي الطلب، المدفوع، التوصيل، المتبقي) وقنوات القبض المرتبطة بشجرة الحسابات

export function CustomerFinancialLedgerBar({
  totalSales, handleTotalChange,
  deposit, setDeposit,
  delivery, handleDeliveryChange,
  deliveryPaymentMode, handleModeChange,
  voucherCurr, setVoucherCurr,
  payMethod, setPayMethod,
  selectedAccount, setSelectedAccount,
  remaining, isReadOnly = false, portalMeta = {}
}) {
  const inputWrapCls = "w-full h-8 flex items-center bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg overflow-hidden focus-within:border-fuchsia-500 transition-all";
  const metricInputCls = "w-full min-w-0 flex-1 h-full px-2 text-left font-sans tabular-nums font-bold text-xs text-slate-900 dark:text-white bg-transparent outline-none";
  const currSuffixCls = "px-2 h-full flex items-center justify-center text-[10px] font-sans font-bold text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/70 border-r border-slate-200 dark:border-slate-700 shrink-0";
  const standardInputCls = "w-full h-8 px-2.5 text-right font-semibold text-xs text-slate-900 dark:text-white bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg focus:border-fuchsia-500 outline-none transition-all cursor-pointer";
  const readOnlyBoxCls = "w-full h-8 px-2.5 text-center font-sans tabular-nums font-bold text-xs text-slate-900 dark:text-slate-200 bg-slate-100/80 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-700 rounded-lg flex items-center justify-center whitespace-nowrap";
  const barLabelCls = "block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300 mb-1.5 text-right select-none truncate w-full";

  const [dbAccounts, setDbAccounts] = React.useState([]);
  React.useEffect(() => {
    if (Array.isArray(portalMeta?.accounts) && portalMeta.accounts.length > 0) {
      setDbAccounts(portalMeta.accounts);
      return;
    }
    apiFetch('/api/accounts?is_postable=true&is_active=true').then(r => r.json()).then(d => {
      const list = Array.isArray(d?.data) ? d.data : (Array.isArray(d) ? d : []);
      if (list.length) setDbAccounts(list);
    }).catch(() => {});
  }, [portalMeta?.accounts]);

  const currencyList = React.useMemo(() => {
    const raw = Array.isArray(portalMeta?.currencies) ? portalMeta.currencies : [];
    const list = raw.map(c => (typeof c === 'string' ? { code: c, symbol: c } : c)).filter(c => c?.code);
    return list.length ? list : (voucherCurr ? [{ code: voucherCurr, symbol: voucherCurr }] : []);
  }, [portalMeta?.currencies, voucherCurr]);

  const activeCurrObj = currencyList.find(c => c.code === voucherCurr) || currencyList[0] || {};
  const currBadge = activeCurrObj.symbol || activeCurrObj.code || voucherCurr || '';

  const paymentMethods = React.useMemo(() => {
    const raw = Array.isArray(portalMeta?.payment_methods) ? portalMeta.payment_methods : [];
    return raw.length ? raw : (payMethod ? [payMethod] : []);
  }, [portalMeta?.payment_methods, payMethod]);

  const deliveryModes = React.useMemo(() => {
    const raw = Array.isArray(portalMeta?.delivery_modes) ? portalMeta.delivery_modes : [];
    return raw.length ? raw : [];
  }, [portalMeta?.delivery_modes]);

  const filteredAccounts = React.useMemo(() => {
    const pm = String(payMethod || '');
    const isBank = ['بنك', 'حوالة', 'تحويل', 'إلكترون', 'شبكة', 'بطاقة'].some(k => pm.includes(k));
    const postable = dbAccounts.filter(a => a.is_postable !== false && a.is_active !== false);
    if (isBank) {
      const banks = postable.filter(a => a.account_category === 'Banks' || String(a.account_code).startsWith('102') || (a.account_name || '').includes('بنك') || (a.account_name || '').includes('محفظ'));
      return banks.length ? banks : postable;
    }
    const cashList = postable.filter(a => a.account_category === 'Cash' || String(a.account_code).startsWith('101') || (a.account_name || '').includes('صندوق'));
    const targetCurr = String(voucherCurr || activeCurrObj.code || '').toUpperCase();
    const currMatch = targetCurr ? cashList.filter(a => String(a.currency || '').toUpperCase() === targetCurr) : [];
    return currMatch.length ? currMatch : (cashList.length ? cashList : postable);
  }, [dbAccounts, payMethod, voucherCurr, activeCurrObj.code]);

  React.useEffect(() => {
    if (filteredAccounts.length > 0 && (!selectedAccount || !filteredAccounts.some(a => a.id === selectedAccount))) {
      setSelectedAccount && setSelectedAccount(filteredAccounts[0].id);
    }
  }, [filteredAccounts, selectedAccount, setSelectedAccount]);

  const activeAccountObj = filteredAccounts.find(a => a.id === selectedAccount) || filteredAccounts[0];
  const sanitizeNum = (v) => (InputSanitizers?.sanitizeDecimal ? InputSanitizers.sanitizeDecimal(v) : v);

  return (
    <div className="lp-crm-section-box p-2.5 bg-slate-50 dark:bg-slate-950 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2" dir="rtl">
      {/* الصف 1: المؤشرات المالية الأساسية */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <div className="min-w-0">
          <label className={barLabelCls}>صافي الطلب</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls} dir="ltr">{Number(totalSales || 0).toLocaleString('en-US')} {currBadge}</div>
          ) : (
            <div className={inputWrapCls} dir="ltr">
              <span className={currSuffixCls} dir="rtl">{currBadge}</span>
              <input type="text" inputMode="decimal" data-numeric="decimal" lang="en" dir="ltr" placeholder="0" value={totalSales} onChange={e => handleTotalChange(sanitizeNum(e.target.value))} className={metricInputCls} />
            </div>
          )}
        </div>
        <div className="min-w-0">
          <label className={barLabelCls}>إجمالي المدفوع (العربون)</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls + " text-emerald-700 dark:text-emerald-400"} dir="ltr">{Number(deposit || 0).toLocaleString('en-US')} {currBadge}</div>
          ) : (
            <div className={inputWrapCls} dir="ltr">
              <span className={currSuffixCls} dir="rtl">{currBadge}</span>
              <input type="text" inputMode="decimal" data-numeric="decimal" lang="en" dir="ltr" placeholder="0" value={deposit} onChange={e => setDeposit(sanitizeNum(e.target.value))} className={metricInputCls} />
            </div>
          )}
        </div>
        <div className="min-w-0">
          <label className={barLabelCls}>كلفة التوصيل</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls} dir="ltr">{Number(delivery || 0).toLocaleString('en-US')} {currBadge}</div>
          ) : (
            <div className={inputWrapCls} dir="ltr">
              <span className={currSuffixCls} dir="rtl">{currBadge}</span>
              <input type="text" inputMode="decimal" data-numeric="decimal" lang="en" dir="ltr" placeholder="0" value={delivery} onChange={e => handleDeliveryChange(sanitizeNum(e.target.value))} className={metricInputCls} />
            </div>
          )}
        </div>
        <div className="min-w-0">
          <label className={barLabelCls}>المتبقي على الحساب</label>
          <div className={`w-full h-8 px-2.5 rounded-lg border font-sans tabular-nums font-bold text-xs flex items-center justify-center whitespace-nowrap ${parseFloat(remaining) > 0 ? 'bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-700/60 text-amber-800 dark:text-amber-300' : 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300 dark:border-emerald-700/60 text-emerald-800 dark:text-emerald-300'}`} dir="ltr">
            {Number(remaining || 0).toLocaleString('en-US')} {currBadge}
          </div>
        </div>
      </div>

      {/* الصف 2: العملة، طريقة الدفع، وحساب القبض */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-2">
        <div className="sm:col-span-3 min-w-0">
          <label className={barLabelCls}>العملة</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls}>{voucherCurr}</div>
          ) : (
            <select value={voucherCurr} onChange={e => setVoucherCurr(e.target.value)} className={standardInputCls}>
              {currencyList.map(c => <option key={c.code} value={c.code}>{c.code}{c.symbol && c.symbol !== c.code ? ` (${c.symbol})` : ''}</option>)}
            </select>
          )}
        </div>
        <div className="sm:col-span-4 min-w-0">
          <label className={barLabelCls}>طريقة الدفع</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls + " text-[11px]"}>{payMethod}</div>
          ) : (
            <select value={payMethod} onChange={e => setPayMethod(e.target.value)} className={standardInputCls}>
              {paymentMethods.map(p => <option key={p} value={p}>{p}</option>)}
            </select>
          )}
        </div>
        <div className="sm:col-span-5 min-w-0">
          <label className={barLabelCls}>حساب القبض (الخزينة / البنك)</label>
          {isReadOnly ? (
            <div className={readOnlyBoxCls + " text-[10.5px] truncate"} title={activeAccountObj?.account_name}>{activeAccountObj?.account_name || '—'}</div>
          ) : (
            <select value={selectedAccount || activeAccountObj?.id || ''} onChange={e => setSelectedAccount && setSelectedAccount(e.target.value)} className={standardInputCls}>
              {filteredAccounts.map(a => (
                <option key={a.id} value={a.id}>{a.account_code ? `${a.account_code} — ` : ''}{a.account_name} ({a.currency || voucherCurr})</option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* أزرار اختيار نمط دفع كلفة التوصيل */}
      {deliveryModes.length > 0 && (
        <div className="flex items-center justify-between flex-wrap gap-2 pt-1.5 border-t border-slate-200 dark:border-slate-800 text-[10.5px]">
          <span className="font-semibold text-slate-600 dark:text-slate-400">
            طريقة سداد كلفة التوصيل (<span className="font-sans tabular-nums" dir="ltr">{Number(delivery || 0).toLocaleString('en-US')} {currBadge}</span>):
          </span>
          <div className="flex items-center gap-1.5 flex-wrap">
            {deliveryModes.map(dm => {
              const isActive = deliveryPaymentMode === dm.code;
              return (
                <button
                  key={dm.code}
                  type="button"
                  onClick={() => handleModeChange(dm.code)}
                  className={`h-[26px] px-2.5 rounded-full text-[10.5px] font-bold border transition-all cursor-pointer flex items-center gap-1 ${
                    isActive
                      ? 'lp-brand-active dark:bg-pink-600 text-white dark:border-pink-500 shadow-xs'
                      : 'lp-crm-btn-secondary bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-300 dark:border-slate-700 hover:border-slate-400 dark:hover:border-slate-600'
                  }`}
                >
                  <span>{dm.label}</span>
                  {dm.sublabel && <span className="text-[9.5px] opacity-80">{dm.sublabel}</span>}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomerFinancialLedgerBar = CustomerFinancialLedgerBar;
}

export default CustomerFinancialLedgerBar;
