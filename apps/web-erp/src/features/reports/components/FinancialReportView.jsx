import React from 'react';
import { FinancialBalanceSheetView } from './FinancialBalanceSheetView.jsx';
import { FinancialStatementsView } from './FinancialStatementsView.jsx';
import { FinancialJournalRegisterView } from './FinancialJournalRegisterView.jsx';
import { FinancialCashFlowView } from './FinancialCashFlowView.jsx';
import { FinancialVatReturnView } from './FinancialVatReturnView.jsx';
import { ArApAgingWorkspace } from './ArApAgingWorkspace.jsx';
import { BudgetVarianceWorkspace } from './BudgetVarianceWorkspace.jsx';
import { FxRevaluationWorkspace } from './FxRevaluationWorkspace.jsx';
import { IntercompanyWorkspace } from './IntercompanyWorkspace.jsx';
import { AuditorPackageWorkspace } from './AuditorPackageWorkspace.jsx';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable.jsx';

export function FinancialReportView({
  financialSubTab, setFinancialSubTab,
  pnlData, balanceSheetData, trialBalanceData,
  generalLedgerRows, cashBankReconciliation, statementData, statementType, cashFlowData, isCFLoading, dateRange,
  reportCurrency, fmtMoney, targetCode, isTBLoading, isGLLoading,
  selectedLedgerAcc, setSelectedLedgerAcc, accounts = [],
  filteredJournal = [], setJournal, setAccounts, customers = [], purchases = [], employees = [], vouchers = [], currentUser = null, showToast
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
    { id: 'ar_ap_aging', label: 'أعمار الذمم والائتمان' },
    { id: 'budgets', label: 'الموازنات التقديرية' },
    { id: 'fx_revaluation', label: 'إعادة تقييم العملات FX' },
    { id: 'intercompany', label: 'الفروع والتوحيد البيني' },
    { id: 'auditor_pkg', label: 'حزمة المدقق وHash Chain' },
  ];


  const renderSectionTable = (title, totalTxt, rows, isNeg = false) => (
    <div className="border border-slate-200/80 dark:border-slate-800 rounded-2xl overflow-hidden">
      <div className="bg-slate-50/90 dark:bg-slate-900/90 px-3.5 py-2 font-extrabold text-xs text-slate-800 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 flex justify-between">
        <span>{title}</span>
        <span dir="ltr" className="font-mono text-slate-900 dark:text-white tabular-nums">{isNeg ? `(${totalTxt})` : totalTxt}</span>
      </div>
      <DataTable
        variant="financial"
        hideHeader
        tableClassName="w-full text-[11.5px]"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38]/90"
        rowClassName="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors"
        tdClassName="px-3.5 py-1.5"
        rows={rows || []}
        rowKey="code"
        columns={[
          { key: 'code', mono: true, cellClassName: 'font-bold w-24 text-[11px]', cellStyle: { color: 'var(--lp-ws-medallion-fg)' } },
          { key: 'name', cellClassName: 'font-medium text-slate-800 dark:text-slate-200' },
          { key: 'amount', numeric: true, cellClassName: 'font-bold text-slate-900 dark:text-slate-100', render: (r) => fmtMoney(r.amount) },
        ]}
      />
    </div>
  );

  return (
    <div className="space-y-2.5 animate-fadeIn">
      <div className="print-hidden lp-crm-portal-card flex flex-wrap items-center gap-1 bg-white dark:bg-[#111C38] p-1.5 rounded-[20px] border border-slate-200 dark:border-slate-800 select-none shrink-0">
        {subTabs.map((tab) => {
          const isActive = financialSubTab === tab.id;
          return (
            <button
              key={tab.id} type="button" onClick={() => setFinancialSubTab(tab.id)}
              className={`h-7 px-2.5 rounded-full text-[10.5px] xl:text-[11px] font-bold transition-all flex items-center gap-1.5 cursor-pointer shrink-0 border ${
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
            <KpiCard label="إجمالي الإيرادات" ltr tone="slate" value={fmtMoney(pnlData.totalRevenue)} unit={reportCurrency} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" /></svg>} />
            <KpiCard label="تكلفة المبيعات (COGS)" ltr tone="slate" value={fmtMoney(pnlData.totalCOGS)} unit={reportCurrency} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg>} />
            <KpiCard
              label="مجمل الربح"
              ltr
              tone="slate"
              value={fmtMoney(pnlData.grossProfit)}
              unit={reportCurrency}
              badge={<span dir="ltr" className="lp-crm-kpi-chip text-[10px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800 px-2 py-0.2 rounded-full border font-mono font-bold shrink-0">{Number(pnlData.grossMarginPct || 0).toFixed(1)}%</span>}
              icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>}
            />
            <KpiCard
              label="صافي الربح"
              ltr
              tone={pnlData.netProfit >= 0 ? 'emerald' : 'rose'}
              value={fmtMoney(pnlData.netProfit)}
              unit={reportCurrency}
              badge={<span dir="ltr" className="lp-crm-kpi-chip text-[10px] bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800 px-2 py-0.2 rounded-full border font-mono font-bold shrink-0">{Number(pnlData.netMarginPct || 0).toFixed(1)}%</span>}
              icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>}
            />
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
      {financialSubTab === 'ar_ap_aging' && <ArApAgingWorkspace dateRange={dateRange} vouchers={vouchers} currentUser={currentUser} showToast={showToast} />}
      {financialSubTab === 'budgets' && <BudgetVarianceWorkspace accounts={accounts} currentUser={currentUser} showToast={showToast} />}
      {financialSubTab === 'fx_revaluation' && <FxRevaluationWorkspace dateRange={dateRange} currentUser={currentUser} showToast={showToast} />}
      {financialSubTab === 'intercompany' && <IntercompanyWorkspace accounts={accounts} dateRange={dateRange} currentUser={currentUser} showToast={showToast} />}
      {financialSubTab === 'auditor_pkg' && <AuditorPackageWorkspace dateRange={dateRange} currentUser={currentUser} showToast={showToast} />}
    </div>
  );
}
export default FinancialReportView;
