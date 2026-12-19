import React from 'react';
import { OrderProfitabilityReportView } from '../components/tailoring/OrderProfitabilityReportView.jsx';
import { ExecutiveCockpitView } from './bi/ExecutiveCockpitView.jsx';
import { resolveRoleFlags } from '../config/rbac.js';
import { ReportsPrintHeader as PrintHeader } from './reports/components/ReportsPrintHeader.jsx';
import { ReportsHeader as HeaderComponent } from './reports/components/ReportsHeader.jsx';
import { ReportsFilterBar as FilterBarComponent } from './reports/components/ReportsFilterBar.jsx';
import { FinancialReportView as FinancialView } from './reports/components/FinancialReportView.jsx';
import { OrdersReportView as OrdersView } from './reports/components/OrdersReportView.jsx';
import { ProductionReportView as ProductionView } from './reports/components/ProductionReportView.jsx';
import { InventoryReportView as InventoryView } from './reports/components/InventoryReportView.jsx';
import { ReportsAuditFooter as AuditFooter } from './reports/components/ReportsAuditFooter.jsx';
import { useReportExport } from './reports/hooks/useReportExport.js';
import { useReportsData } from './reports/hooks/useReportsData.js';
import { BrandService } from '../services/brandService.js';
import { CurrencyService } from '../services/currencyService.js';

// src/features/Reports.jsx

export function Reports({
  orders = [], expenses = [], vouchers = [], journal = [],
  accounts = [], purchases = [], customers = [], inventory = [],
  products = [], setJournal, setAccounts, employees = [], initialFinancialSubTab = null, currentUser = null, showToast, currency
}) {
  const brandProfile = BrandService.getProfile();
  const { isAdmin, isAccountant } = resolveRoleFlags(currentUser?.role);
  const canAccessBi = isAdmin || isAccountant;
  const activeCurrDef = CurrencyService.getActiveCurrencyDef(currency);

  const useData = useReportsData || (() => ({}));
  const useExport = useReportExport || (() => ({}));

  const {
    activeTab = 'financial', setActiveTab = () => {}, financialSubTab = 'pnl', setFinancialSubTab = () => {},
    periodPreset = 'this_month', setPeriodPreset = () => {}, dateRange = { start: '', end: '' }, setDateRange = () => {},
    reportCurrency = activeCurrDef.name || activeCurrDef.code, setReportCurrency = () => {}, selectedLedgerAcc = '', setSelectedLedgerAcc = () => {},
    statementType = 'treasury', setStatementType = () => {}, selectedPartyId = '', setSelectedPartyId = () => {},
    targetCode = activeCurrDef.code, toReportAmount = (a) => parseFloat(a) || 0, fmtMoney = (n) => String(n),
    filteredJournal = [], liveAccountsMap = {}, pnlData = {}, balanceSheetData = {},
    trialBalanceData = [], generalLedgerRows = [], cashBankReconciliation = {},
    statementData = {}, dailySalesData = [], modelProfitabilityData = [],
    productionStats = { totalOrders: 0, inProdCount: 0, completedCount: 0, totalWages: 0, totalFabricUsed: 0 },
    inventoryStats = { totalItems: 0, totalValuation: 0, lowStockCount: 0, totalFabrics: 0 },
    cashFlowData = {}, isCFLoading = false, isTBLoading = false, isGLLoading = false
  } = useData({ orders, expenses, vouchers, journal, accounts, purchases, customers, inventory, products, currency }) || {};

  React.useEffect(() => {
    if (initialFinancialSubTab) { setActiveTab('financial'); setFinancialSubTab(initialFinancialSubTab); }
  }, [initialFinancialSubTab, setActiveTab, setFinancialSubTab]);

  const { getTabTitle, handleExportExcel, handlePrint } = useExport({
    activeTab, financialSubTab, statementType, selectedLedgerAcc,
    dateRange, reportCurrency, brandProfile, accounts,
    pnlData, balanceSheetData, trialBalanceData, generalLedgerRows,
    cashBankReconciliation, statementData, cashFlowData, dailySalesData, modelProfitabilityData,
    productionStats, inventoryStats, inventory, orders, filteredJournal, showToast
  });

  const testedCount = activeTab === 'financial'
    ? (filteredJournal?.length ?? 0)
    : (activeTab === 'orders'
      ? (orders?.length ?? 0)
      : (activeTab === 'production'
        ? (productionStats?.totalOrders ?? 0)
        : (inventoryStats?.totalItems ?? 0)));

  return (
    <div className="space-y-2.5 animate-fadeIn text-right pb-6 select-none" dir="rtl">
      {/* ترويسة الطباعة الرسمية المعتمدة */}
      {PrintHeader && <PrintHeader brandProfile={brandProfile} getTabTitle={getTabTitle} dateRange={dateRange} reportCurrency={reportCurrency} />}

      {/* شريط رأس التقارير والتبويبات الرئيسية وزر التصدير */}
      {HeaderComponent && (
        <HeaderComponent
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          handleExportExcel={handleExportExcel}
          handlePrint={handlePrint}
          brandProfile={brandProfile}
          canAccessBi={canAccessBi}
        />
      )}

      {/* شريط الفلاتر والتحويل الزمني والعملات */}
      {FilterBarComponent && (
        <FilterBarComponent
          periodPreset={periodPreset}
          setPeriodPreset={setPeriodPreset}
          dateRange={dateRange}
          setDateRange={setDateRange}
          reportCurrency={reportCurrency}
          setReportCurrency={setReportCurrency}
          testedCount={testedCount}
          activeTab={activeTab}
          financialSubTab={financialSubTab}
          selectedLedgerAcc={selectedLedgerAcc}
          setSelectedLedgerAcc={setSelectedLedgerAcc}
          accounts={accounts}
          statementType={statementType}
          setStatementType={setStatementType}
          selectedPartyId={selectedPartyId}
          setSelectedPartyId={setSelectedPartyId}
          purchases={purchases}
          customers={customers}
        />
      )}

      {/* العرض 1: التقارير المالية والمحاسبية (P&L، الميزانية، ميزان المراجعة، الأستاذ العام، المطابقات) */}
      {activeTab === 'financial' && FinancialView && (
        <FinancialView
          financialSubTab={financialSubTab}
          setFinancialSubTab={setFinancialSubTab}
          pnlData={pnlData}
          balanceSheetData={balanceSheetData}
          trialBalanceData={trialBalanceData}
          generalLedgerRows={generalLedgerRows}
          cashBankReconciliation={cashBankReconciliation}
          statementData={statementData}
          cashFlowData={cashFlowData}
          isCFLoading={isCFLoading}
          dateRange={dateRange}
          statementType={statementType}
          reportCurrency={reportCurrency}
          fmtMoney={fmtMoney}
          targetCode={targetCode}
          isTBLoading={isTBLoading}
          isGLLoading={isGLLoading}
          selectedLedgerAcc={selectedLedgerAcc}
          setSelectedLedgerAcc={setSelectedLedgerAcc}
          accounts={accounts}
          filteredJournal={filteredJournal}
          setJournal={setJournal}
          setAccounts={setAccounts}
          customers={customers}
          purchases={purchases}
          employees={employees}
          vouchers={vouchers}
          currentUser={currentUser}
          showToast={showToast}
        />
      )}

      {/* العرض 2: تقارير المبيعات والطلبات وربحية الموديلات */}
      {activeTab === 'orders' && OrdersView && (
        <OrdersView
          dailySalesData={dailySalesData}
          modelProfitabilityData={modelProfitabilityData}
          reportCurrency={reportCurrency}
          fmtMoney={fmtMoney}
        />
      )}

      {/* العرض 3: تقارير إنتاجية ومراحل المعمل وأجور الفنيين */}
      {activeTab === 'production' && ProductionView && (
        <ProductionView
          productionStats={productionStats}
          orders={orders}
          reportCurrency={reportCurrency}
          fmtMoney={fmtMoney}
        />
      )}

      {/* العرض 4: تقارير حركة وتقييم المخزون وتنبيهات النواقص */}
      {activeTab === 'inventory' && InventoryView && (
        <InventoryView
          inventoryStats={inventoryStats}
          inventory={inventory}
          reportCurrency={reportCurrency}
          fmtMoney={fmtMoney}
        />
      )}

      {/* العرض 5: تقرير ربحية أوامر التشغيل والتفصيل */}
      {activeTab === 'profitability' && OrderProfitabilityReportView && (
        <OrderProfitabilityReportView dateRange={dateRange} fmtMoney={fmtMoney} />
      )}

      {/* العرض 6: ذكاء الأعمال التنفيذي (BI) */}
      {activeTab === 'bi_executive' && canAccessBi && ExecutiveCockpitView && (
        <ExecutiveCockpitView currentUser={currentUser} dateRange={dateRange} showToast={showToast} />
      )}

      {/* صندوق الاعتماد والتدقيق المالي والتوقيعات الرسمية */}
      {AuditFooter && <AuditFooter brandProfile={brandProfile} />}
    </div>
  );
}

export default Reports;
