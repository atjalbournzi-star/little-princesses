import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function PurchasesHeader({ stats = {}, onOpenAdd, payTypeFilter = 'الكل', setPayTypeFilter }) {
  const activeDef = CurrencyService.getActiveCurrencyDef(stats.currencyCode || stats.currencyDisplay);
  const currCode = activeDef.code || (stats.currencyDisplay || '').split(' ')[0];
  const isBase = stats.isBaseCurrency ?? (currCode === CurrencyService.BASE_CURRENCY);
  const fmt = (v) => (v || 0).toLocaleString('en-US', { minimumFractionDigits: isBase ? 0 : 2, maximumFractionDigits: isBase ? 0 : 2 });
  const togglePay = (k) => setPayTypeFilter && setPayTypeFilter(payTypeFilter === k ? 'الكل' : k);

  const cards = [
    { label: 'إجمالي الفواتير', val: `${(stats.totalInvoices || 0).toLocaleString('en-US')} فاتورة`, cls: 'text-slate-900 dark:text-slate-100' },
    { label: 'إجمالي المشتريات', val: `${fmt(stats.totalAmountYER)} ${currCode}`, ltr: true, cls: 'text-slate-900 dark:text-slate-100' },
    { key: 'نقدي', label: 'المشتريات النقدية', val: `${fmt(stats.cashYER)} ${currCode}`, ltr: true, cls: 'text-emerald-600 dark:text-emerald-400', ring: 'border-emerald-400 bg-emerald-50/50 dark:bg-emerald-950/30' },
    { key: 'آجل', label: 'الآجل والذمم', val: `${fmt(stats.creditYER)} ${currCode}`, ltr: true, cls: 'text-amber-600 dark:text-amber-400', ring: 'border-amber-400 bg-amber-50/50 dark:bg-amber-950/30' },
  ];

  return (
    <div className="shrink-0 space-y-2 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 3h2l.4 2M7 13h10l4-8H5.4M7 13L5.4 5M7 13l-2.293 2.293c-.63.63-.184 1.707.707 1.707H17m0 0a2 2 0 100 4 2 2 0 000-4zm-8 2a2 2 0 11-4 0 2 2 0 014 0z" />
            </svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">المشتريات وإدارة الموردين</span>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {(stats.totalInvoices || 0).toLocaleString('en-US')} فاتورة
          </span>
        </div>

        <button type="button" onClick={onOpenAdd} title="إضافة فاتورة مشتريات جديدة" className="lp-brand-cta h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0">
          <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" /></svg>
          <span>فاتورة جديدة</span>
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-2 shrink-0">
        {cards.map((c) => {
          const active = c.key && payTypeFilter === c.key;
          return (
            <div key={c.label} onClick={c.key ? () => togglePay(c.key) : undefined} className={`py-2 px-3 rounded-2xl border flex items-center justify-between whitespace-nowrap transition ${c.key ? 'cursor-pointer' : ''} ${active ? c.ring : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'}`}>
              <span className="text-[11px] font-medium text-slate-600 dark:text-slate-300">{c.label}</span>
              <span dir={c.ltr ? 'ltr' : undefined} className={`text-[12px] font-extrabold font-mono tracking-tight tabular-nums ${c.cls}`}>{c.val}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default PurchasesHeader;
