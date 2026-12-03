import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function VouchersHeader({
  totals, stats, vouchersCount = 0,
  onOpenReceiptModal, onOpenPaymentModal, onOpenCompoundModal, onOpenCapitalDeposit
}) {
  const baseCode = CurrencyService.BASE_CURRENCY;
  const targetCurr = totals?.targetCode || stats?.targetCode || CurrencyService.getActiveCurrencyCode();
  const isBase = targetCurr === baseCode;
  const count = vouchersCount || totals?.count || stats?.totalCount || 0;
  const receipts = totals?.receipts ?? stats?.totalIn ?? 0;
  const payments = totals?.payments ?? stats?.totalOut ?? 0;
  const net = totals?.net ?? stats?.netCash ?? (receipts - payments);
  const fmt = (n) => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: isBase ? 0 : 2, maximumFractionDigits: 2 });

  const actionTiles = [
    {
      key: 'receipt', title: 'سند قبض', subtitle: 'تحصيل نقدية ودفعات العملاء', onClick: onOpenReceiptModal,
      accentRing: 'hover:border-emerald-400/80 dark:hover:border-emerald-500/70',
      badgeCls: 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60',
      iconWrap: 'bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-md shadow-emerald-600/25',
      barCls: 'bg-emerald-500',
      icon: <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 4v12m0 0l-4-4m4 4l4-4M4 18h16" />
    },
    {
      key: 'payment', title: 'سند صرف', subtitle: 'صرف للموردين والمستحقات', onClick: onOpenPaymentModal,
      accentRing: 'hover:border-rose-400/80 dark:hover:border-rose-500/70',
      badgeCls: 'bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800/60',
      iconWrap: 'bg-gradient-to-br from-rose-500 to-pink-600 text-white shadow-md shadow-rose-600/25',
      barCls: 'bg-rose-500',
      icon: <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 20V8m0 0l-4 4m4-4l4 4M4 6h16" />
    },
    {
      key: 'compound', title: 'قيد مركب', subtitle: 'قيود يومية وتسويات متزنة', onClick: onOpenCompoundModal,
      accentRing: 'hover:border-indigo-400/80 dark:hover:border-indigo-500/70',
      badgeCls: 'bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800/60',
      iconWrap: 'bg-gradient-to-br from-indigo-500 to-purple-600 text-white shadow-md shadow-indigo-600/25',
      barCls: 'bg-indigo-500',
      icon: <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
    },
    {
      key: 'capital', title: 'إيداع رأس مال', subtitle: 'توريد حصص الشركاء للخزينة', onClick: onOpenCapitalDeposit,
      accentRing: 'hover:border-amber-400/80 dark:hover:border-amber-500/70',
      badgeCls: 'bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800/60',
      iconWrap: 'bg-gradient-to-br from-amber-500 to-orange-500 text-white shadow-md shadow-amber-500/25',
      barCls: 'bg-amber-500',
      icon: <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    }
  ];

  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[64px] transition-all flex items-center justify-between gap-2 min-w-0';
  const kpiIcon = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';
  const chipCls = 'lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700 font-mono shrink-0';

  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[20px] flex items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 14l6-6m-5.5.5h.01m4.99 5h.01M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16l3.5-2 3.5 2 3.5-2 3.5 2z" />
            </svg>
          </span>
          <h2 className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">السندات والمعاملات المالية</h2>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {count.toLocaleString('en-US')} سند
          </span>
        </div>
        <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 hidden sm:inline">اختر نوع العملية المالية من البطاقات أدناه</span>
      </div>

      {/* 4 Large Prominent Action Tiles to Prevent Misclicks */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {actionTiles.map((tile) => (
          <button
            key={tile.key} type="button" onClick={tile.onClick}
            className={`lp-crm-portal-card group relative overflow-hidden rounded-[22px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-4 min-h-[116px] flex flex-col items-center justify-center text-center gap-2 cursor-pointer transition-all duration-200 hover:-translate-y-0.5 active:scale-[0.98] ${tile.accentRing}`}
          >
            <span className={`absolute top-0 inset-x-0 h-1 ${tile.barCls} opacity-85`} />
            <div className={`w-12 h-12 rounded-2xl flex items-center justify-center transition-transform duration-200 group-hover:scale-105 ${tile.iconWrap}`}>
              <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">{tile.icon}</svg>
            </div>
            <div className="space-y-0.5">
              <div className="text-[13.5px] font-black text-slate-900 dark:text-white tracking-tight">{tile.title}</div>
              <div className="text-[10.5px] font-medium text-slate-500 dark:text-slate-400 leading-snug">{tile.subtitle}</div>
            </div>
            <span className={`text-[9.5px] font-bold px-2.5 py-0.5 rounded-full border ${tile.badgeCls}`}>
              إنشاء جديد +
            </span>
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي السندات</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{count.toLocaleString('en-US')}</span>
            <span className={chipCls}>سند</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v12m0 0l-4-4m4 4l4-4" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي المقبوضات</span>
          </div>
          <span dir="ltr" className="text-sm font-extrabold text-emerald-700 dark:text-teal-400 font-mono tabular-nums shrink-0">{fmt(receipts)} <span className="text-[10px] text-slate-400 font-sans">{targetCurr}</span></span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 20V8m0 0l-4 4m4-4l4 4" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي المدفوعات</span>
          </div>
          <span dir="ltr" className="text-sm font-extrabold text-rose-600 dark:text-rose-400 font-mono tabular-nums shrink-0">{fmt(payments)} <span className="text-[10px] text-slate-400 font-sans">{targetCurr}</span></span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">صافي النقدية</span>
          </div>
          <span dir="ltr" className={`text-sm font-extrabold font-mono tabular-nums shrink-0 ${net >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>{net >= 0 ? '+' : ''}{fmt(net)} <span className="text-[10px] text-slate-400 font-sans">{targetCurr}</span></span>
        </div>
      </div>
    </div>
  );
}
export default VouchersHeader;
