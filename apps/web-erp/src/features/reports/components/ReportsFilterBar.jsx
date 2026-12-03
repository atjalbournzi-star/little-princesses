import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function ReportsFilterBar({
  periodPreset, setPeriodPreset,
  dateRange, setDateRange,
  reportCurrency, setReportCurrency,
  testedCount = 0, activeTab, financialSubTab,
  selectedLedgerAcc, setSelectedLedgerAcc, accounts = [],
  statementType, setStatementType,
  selectedPartyId, setSelectedPartyId,
  purchases = [], customers = []
}) {
  const selectCls = 'h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-semibold text-slate-800 dark:text-slate-200 outline-none cursor-pointer transition';
  const dateBoxCls = 'flex items-center gap-1.5 bg-slate-50 dark:bg-[#0F172A] border border-slate-200 dark:border-slate-700 rounded-xl px-2.5 h-8';

  return (
    <div className="print-hidden lp-crm-portal-card py-2.5 px-4 bg-white dark:bg-[#111C38] rounded-[20px] border border-slate-200 dark:border-slate-800 space-y-2.5 select-none text-slate-800 dark:text-white" dir="rtl">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 flex-wrap flex-1 min-w-0">
          <select value={periodPreset} onChange={(e) => setPeriodPreset(e.target.value)} className={selectCls} title="الفترة الزمنية السريعة">
            <option value="this_month">الشهر الحالي (افتراضي)</option>
            <option value="today">اليوم فقط</option>
            <option value="this_quarter">الربع المالي الحالي</option>
            <option value="this_year">السنة المالية الحالية</option>
            <option value="all">كافة الفترات (شامل)</option>
            <option value="custom">فترة مخصصة</option>
          </select>

          <div className="flex items-center gap-1.5 flex-wrap">
            <div className={dateBoxCls}>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 font-semibold">من:</span>
              <input type="date" lang="en-GB" dir="ltr" value={dateRange.start} onChange={(e) => { setPeriodPreset('custom'); setDateRange({ ...dateRange, start: e.target.value }); }} className="bg-transparent text-[11px] font-mono font-bold text-slate-900 dark:text-white outline-none cursor-pointer" />
            </div>
            <div className={dateBoxCls}>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 font-semibold">إلى:</span>
              <input type="date" lang="en-GB" dir="ltr" value={dateRange.end} onChange={(e) => { setPeriodPreset('custom'); setDateRange({ ...dateRange, end: e.target.value }); }} className="bg-transparent text-[11px] font-mono font-bold text-slate-900 dark:text-white outline-none cursor-pointer" />
            </div>
          </div>

          <select value={reportCurrency} onChange={(e) => setReportCurrency(e.target.value)} className={`${selectCls} font-bold`} title="عملة العرض والتقارير">
            {CurrencyService.getSupportedCurrencies().map((c) => <option key={c.code} value={c.name}>{c.name}</option>)}
          </select>
        </div>

        <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
          {Number(testedCount || 0).toLocaleString('en-US')} سجل
        </span>
      </div>

      {activeTab === 'financial' && financialSubTab === 'general_ledger' && (
        <div className="pt-2 border-t border-slate-200/80 dark:border-slate-800 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300 shrink-0">الحساب المحاسبي لدفتر الأستاذ:</span>
          <select value={selectedLedgerAcc} onChange={(e) => setSelectedLedgerAcc(e.target.value)} className={`${selectCls} flex-1 sm:max-w-sm`}>
            {(accounts || []).filter((a) => !a.is_group).map((a) => {
              const accId = a.id || a.code;
              const code = a.code || a.account_code || a.id;
              const name = a.account_name || a.name_ar || a.name || code;
              return <option key={accId} value={accId}>{code} - {name}</option>;
            })}
          </select>
        </div>
      )}

      {activeTab === 'financial' && financialSubTab === 'statements' && (
        <div className="pt-2 border-t border-slate-200/80 dark:border-slate-800 flex flex-wrap items-center gap-2 text-xs">
          <div className="flex bg-slate-100 dark:bg-[#0F172A] p-1 rounded-full border border-slate-200 dark:border-slate-700 gap-1 flex-wrap">
            {[
              { id: 'treasury', label: 'مطابقة الصناديق والبنوك' },
              { id: 'supplier', label: 'كشف حساب الموردين' },
              { id: 'customer', label: 'كشف حساب العملاء' },
            ].map((item) => (
              <button
                key={item.id} type="button"
                onClick={() => { setStatementType(item.id); setSelectedPartyId(''); }}
                className={`h-7 px-3 rounded-full text-[11px] font-bold transition cursor-pointer border ${
                  statementType === item.id
                    ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-slate-800 dark:text-teal-400 dark:border-slate-700 shadow-2xs'
                    : 'border-transparent text-slate-600 dark:text-slate-400 hover:bg-white dark:hover:bg-slate-800/60'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {statementType === 'supplier' && (
            <select value={selectedPartyId} onChange={(e) => setSelectedPartyId(e.target.value)} className={`${selectCls} flex-1 sm:max-w-xs`}>
              <option value="">كافة الموردين (عرض شامل)</option>
              {[...new Set((purchases || []).map((p) => p.supplier || p.supplier_name || p.vendor_name).filter(Boolean))].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          )}
          {statementType === 'customer' && (
            <select value={selectedPartyId} onChange={(e) => setSelectedPartyId(e.target.value)} className={`${selectCls} flex-1 sm:max-w-xs`}>
              <option value="">كافة العملاء (عرض شامل)</option>
              {(customers || []).map((c) => <option key={c.id || c.name} value={c.id || c.name}>{c.name}</option>)}
            </select>
          )}
        </div>
      )}
    </div>
  );
}
export default ReportsFilterBar;
