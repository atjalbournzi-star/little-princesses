import React from 'react';
import { FinancialBalanceSheetView } from './FinancialBalanceSheetView.jsx';
import { FinancialStatementsView } from './FinancialStatementsView.jsx';
import { FinancialJournalRegisterView } from './FinancialJournalRegisterView.jsx';
import { FinancialCashFlowView } from './FinancialCashFlowView.jsx';
import { FinancialVatReturnView } from './FinancialVatReturnView.jsx';

export function FinancialReportView({
  financialSubTab, setFinancialSubTab,
  pnlData, balanceSheetData, trialBalanceData,
  generalLedgerRows, cashBankReconciliation, statementData, statementType, cashFlowData, isCFLoading, dateRange,
  reportCurrency, fmtMoney, targetCode, isTBLoading, isGLLoading,
  selectedLedgerAcc, setSelectedLedgerAcc, accounts = [],
  filteredJournal = [], setJournal, setAccounts, customers = [], purchases = [], employees = [], showToast
}) {
  const subTabs = [
    { id: 'pnl', label: 'قائمة الدخل والأرباح (P&L)' },
    { id: 'balance_sheet', label: 'الميزانية العمومية والمركز المالي' },
    { id: 'trial_balance', label: 'ميزان المراجعة بالمجاميع والأرصدة' },
    { id: 'cash_flow', label: 'التدفقات النقدية (IAS 7)' },
    { id: 'vat_return', label: 'الإقرار الضريبي (VAT)' },
    { id: 'general_ledger', label: 'دفتر الأستاذ العام' },
    { id: 'statements', label: 'كشوفات المطابقات والذمم' },
    { id: 'journal_register', label: 'سجل القيود اليومية' },
  ];

  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[64px] transition-all flex items-center justify-between gap-2 min-w-0';
  const kpiIcon = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';

  const renderSectionTable = (title, totalTxt, rows, isNeg = false) => (
    <div className="border border-slate-200/80 dark:border-slate-800 rounded-2xl overflow-hidden">
      <div className="bg-slate-50/90 dark:bg-slate-900/90 px-3.5 py-2 font-extrabold text-xs text-slate-800 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 flex justify-between">
        <span>{title}</span>
        <span dir="ltr" className="font-mono text-slate-900 dark:text-white tabular-nums">{isNeg ? `(${totalTxt})` : totalTxt}</span>
      </div>
      <table className="w-full text-[11.5px]">
        <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38]/90">
          {(rows || []).map((r) => (
            <tr key={r.code} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
              <td className="px-3.5 py-1.5 font-mono font-bold w-24 text-[11px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{r.code}</td>
              <td className="px-3.5 py-1.5 font-medium text-slate-800 dark:text-slate-200">{r.name}</td>
              <td dir="ltr" className="px-3.5 py-1.5 text-left font-mono font-bold text-slate-900 dark:text-slate-100 tabular-nums">{fmtMoney(r.amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="space-y-2.5 animate-fadeIn">
      <div className="print-hidden lp-crm-portal-card flex items-center gap-1 overflow-x-auto no-scrollbar bg-white dark:bg-[#111C38] p-1.5 rounded-[20px] border border-slate-200 dark:border-slate-800 select-none shrink-0">
        {subTabs.map((tab) => {
          const isActive = financialSubTab === tab.id;
          return (
            <button
              key={tab.id} type="button" onClick={() => setFinancialSubTab(tab.id)}
              className={`h-7 px-3.5 rounded-full text-[11px] font-bold transition-all flex items-center gap-1.5 cursor-pointer shrink-0 border ${
                isActive
                  ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-600 dark:text-white dark:border-pink-500 shadow-2xs'
                  : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/60'
              }`}
            >
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {financialSubTab === 'pnl' && (
        <div className="space-y-2.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0 select-none">
            <div className={kpiCard}>
              <div className="flex items-center gap-2.5 min-w-0">
                <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" /></svg></span>
                <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي الإيرادات</span>
              </div>
              <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-slate-100 font-mono tabular-nums">{fmtMoney(pnlData.totalRevenue)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></span>
            </div>

            <div className={kpiCard}>
              <div className="flex items-center gap-2.5 min-w-0">
                <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg></span>
                <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">تكلفة المبيعات (COGS)</span>
              </div>
              <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-slate-100 font-mono tabular-nums">{fmtMoney(pnlData.totalCOGS)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></span>
            </div>

            <div className={kpiCard}>
              <div className="flex items-center gap-2 min-w-0">
                <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg></span>
                <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">مجمل الربح</span>
                <span dir="ltr" className="lp-crm-kpi-chip text-[10px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800 px-2 py-0.2 rounded-full border font-mono font-bold">{Number(pnlData.grossMarginPct || 0).toFixed(1)}%</span>
              </div>
              <span dir="ltr" className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-slate-100 font-mono tabular-nums">{fmtMoney(pnlData.grossProfit)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></span>
            </div>

            <div className={kpiCard}>
              <div className="flex items-center gap-2 min-w-0">
                <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg></span>
                <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">صافي الربح</span>
                <span dir="ltr" className="lp-crm-kpi-chip text-[10px] bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800 px-2 py-0.2 rounded-full border font-mono font-bold">{Number(pnlData.netMarginPct || 0).toFixed(1)}%</span>
              </div>
              <span dir="ltr" className={`text-sm font-extrabold font-mono tabular-nums ${pnlData.netProfit >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>{fmtMoney(pnlData.netProfit)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></span>
            </div>
          </div>

          <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
            <div className="lp-crm-portal-header px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
                  <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
                </span>
                <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100">قائمة الدخل المفصلة (Statement of Profit or Loss)</h3>
              </div>
              <span className="lp-crm-kpi-chip text-[10.5px] font-bold px-2.5 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 font-mono">العملة: {reportCurrency}</span>
            </div>

            <div className="p-3.5 space-y-3">
              {renderSectionTable('1. الإيرادات التشغيلية (Revenues)', fmtMoney(pnlData.totalRevenue), pnlData.revAccounts)}
              {renderSectionTable('2. تكلفة المبيعات المباشرة (Cost of Goods Sold - COGS)', fmtMoney(pnlData.totalCOGS), pnlData.cogsAccounts, true)}

              <div className="lp-crm-section-box bg-slate-50 dark:bg-slate-900/90 px-4 py-2.5 rounded-2xl border border-slate-200 dark:border-slate-700/80 flex items-center justify-between font-extrabold text-xs text-slate-900 dark:text-slate-200">
                <div className="flex items-center gap-2">
                  <span>مجمل الربح التجاري (Gross Profit)</span>
                  <span className="lp-crm-kpi-chip text-[10px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:border-pink-700/60 dark:text-pink-300 border px-2 py-0.2 rounded-full font-mono">هامش: {Number(pnlData.grossMarginPct || 0).toFixed(1)}%</span>
                </div>
                <span dir="ltr" className="font-mono text-xs font-extrabold tabular-nums">{fmtMoney(pnlData.grossProfit)} {reportCurrency}</span>
              </div>

              {renderSectionTable('3. المصروفات التشغيلية والإدارية والعمومية (Operating Expenses - OPEX)', fmtMoney(pnlData.totalOPEX), pnlData.opexAccounts, true)}
            </div>

            <div className="lp-crm-portal-footer px-4 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between font-extrabold text-xs text-slate-900 dark:text-white">
              <div className="flex items-center gap-2">
                <span>صافي الربح الفعلي للفترة (Net Profit / Loss)</span>
                <span dir="ltr" className="text-[10px] bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-300 border px-2.5 py-0.5 rounded-full font-mono">هامش: {Number(pnlData.netMarginPct || 0).toFixed(1)}%</span>
              </div>
              <span dir="ltr" className={`font-mono text-sm font-black tabular-nums ${pnlData.netProfit >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>{fmtMoney(pnlData.netProfit)} {reportCurrency}</span>
            </div>
          </div>
        </div>
      )}

      {financialSubTab === 'cash_flow' && (<FinancialCashFlowView cashFlowData={cashFlowData} reportCurrency={reportCurrency} fmtMoney={fmtMoney} isCFLoading={isCFLoading} />)}
      {financialSubTab === 'vat_return' && (<FinancialVatReturnView dateRange={dateRange} reportCurrency={reportCurrency} fmtMoney={fmtMoney} targetCode={targetCode} />)}
      {(financialSubTab === 'balance_sheet' || financialSubTab === 'trial_balance') && (
        <FinancialBalanceSheetView subTab={financialSubTab} balanceSheetData={balanceSheetData} trialBalanceData={trialBalanceData} reportCurrency={reportCurrency} fmtMoney={fmtMoney} targetCode={targetCode} isTBLoading={isTBLoading} />
      )}

      {(financialSubTab === 'general_ledger' || financialSubTab === 'statements') && (
        <FinancialStatementsView subTab={financialSubTab} generalLedgerRows={generalLedgerRows} cashBankReconciliation={cashBankReconciliation} statementData={statementData} statementType={statementType} targetCode={targetCode} reportCurrency={reportCurrency} fmtMoney={fmtMoney} isGLLoading={isGLLoading} selectedLedgerAcc={selectedLedgerAcc} setSelectedLedgerAcc={setSelectedLedgerAcc} accounts={accounts} />
      )}
      {financialSubTab === 'journal_register' && (
        <FinancialJournalRegisterView filteredJournal={filteredJournal} accounts={accounts} setJournal={setJournal} setAccounts={setAccounts} customers={customers} purchases={purchases} employees={employees} showToast={showToast} reportCurrency={reportCurrency} fmtMoney={fmtMoney} targetCode={targetCode} />
      )}
    </div>
  );
}
export default FinancialReportView;
