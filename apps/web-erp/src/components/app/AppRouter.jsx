// AppRouter.jsx — Central Tab & Workspace Router with RBAC + React.lazy Code Splitting

import React, { Suspense, lazy, useCallback } from 'react';
import { ErrorBoundary } from './ErrorBoundary.jsx';
import { canAccessTab } from '../../config/rbac.js';
import { Dashboard } from '../../features/Dashboard.jsx';
import { Customers } from '../../features/Customers.jsx';
import { Products } from '../../features/Products.jsx';
import { Orders } from '../../features/Orders.jsx';
import { Purchases } from '../../features/Purchases.jsx';
import { Inventory } from '../../features/Inventory.jsx';
import { Accounts } from '../../features/Accounts.jsx';
import { Factory } from '../../features/Factory.jsx';
import { Vouchers } from '../../features/Vouchers.jsx';
import { Expenses } from '../../features/Expenses.jsx';
import { Journal } from '../../features/Journal.jsx';
import { Reports } from '../../features/Reports.jsx';
import { HR } from '../../features/HR.jsx';
import { Feedback } from '../../features/Feedback.jsx';
import { Settings } from '../../features/Settings.jsx';

const Marketing = lazy(() => import('../../features/Marketing.jsx'));
const MeasurementStudio = lazy(() => import('../../features/measurement/MeasurementStudio.jsx'));
const FixedAssets = lazy(() => import('../../features/FixedAssets.jsx'));
const TreasuryOps = lazy(() => import('../../features/TreasuryOps.jsx'));

const LazyFallback = ({ label }) => (
  <div className="flex flex-col items-center justify-center p-12 text-center min-h-[350px] animate-fadeIn">
    <div className="w-9 h-9 border-2 border-pink-500/30 border-t-pink-600 rounded-full animate-spin mb-3" />
    <p className="text-xs text-slate-400 font-bold">جاري تحميل وحدة {label}...</p>
  </div>
);

export function AppRouter(props) {
  const {
    activeTab, setActiveTab, currentUser,
    orders, setOrders, accounts, setAccounts, journal, setJournal,
    vouchers, setVouchers, purchases, setPurchases, expenses, setExpenses,
    factory, setFactory, customers, setCustomers, inventory, setInventory,
    products, setProducts, campaigns, setCampaigns, employees, setEmployees,
    payroll, setPayroll, jobRoles, setJobRoles, feedback, setFeedback,
    systemCurrency, showToast, targetProductionJob, setTargetProductionJob,
  } = props;

  const handleSendToFactory = useCallback((jobData) => {
    setTargetProductionJob(jobData);
    setActiveTab('factory');
  }, [setTargetProductionJob, setActiveTab]);

  const handleClearTargetJob = useCallback(() => {
    setTargetProductionJob(null);
  }, [setTargetProductionJob]);

  const isAllowed = canAccessTab(currentUser, activeTab);
  const fullHeight = activeTab === 'orders' || activeTab === 'hr' || activeTab === 'measurement';
  const isCompactTab = activeTab === 'customers';
  const mainPadCls = fullHeight
    ? 'h-full flex flex-col overflow-hidden p-0 m-0 max-w-none'
    : isCompactTab
      ? 'px-1 sm:px-2 py-0.5 max-w-[1600px] mx-auto'
      : 'px-3 sm:px-4 md:px-6 lg:px-8 py-4 sm:py-6 max-w-[1600px] mx-auto pb-20';

  return (
    <main className={`flex-1 w-full ${mainPadCls}`}>
      <ErrorBoundary key={activeTab} resetKey={activeTab} inline sectionTitle={activeTab} onGoHome={() => setActiveTab('dashboard')}>
        {!isAllowed && (
          <div className="flex flex-col items-center justify-center p-12 text-center min-h-[350px] animate-fadeIn">
            <p className="text-sm font-bold text-rose-500 mb-3">عفواً، لا تملك الصلاحية للوصول إلى هذا القسم ({activeTab}).</p>
            <button type="button" onClick={() => setActiveTab('dashboard')} className="px-4 py-2 rounded-xl bg-pink-600 text-white text-xs font-bold cursor-pointer">العودة للوحة التحكم</button>
          </div>
        )}
        {isAllowed && activeTab === 'dashboard' && <Dashboard setActiveTab={setActiveTab} orders={orders} accounts={accounts} journal={journal} vouchers={vouchers} purchases={purchases} expenses={expenses} factory={factory} customers={customers} inventory={inventory} currency={systemCurrency} />}
        {isAllowed && activeTab === 'customers' && <Customers customers={customers} setCustomers={setCustomers} products={products} orders={orders} inventory={inventory} currentUser={currentUser} showToast={showToast} currency={systemCurrency} onSendToFactory={handleSendToFactory} />}
        {isAllowed && activeTab === 'products' && <Products products={products} setProducts={setProducts} inventory={inventory} jobRoles={jobRoles} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'orders' && <Orders orders={orders} setOrders={setOrders} customers={customers} products={products} campaigns={campaigns} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'purchases' && <Purchases purchases={purchases} setPurchases={setPurchases} inventory={inventory} setInventory={setInventory} accounts={accounts} setAccounts={setAccounts} vouchers={vouchers} setVouchers={setVouchers} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'inventory' && <Inventory inventory={inventory} setInventory={setInventory} purchases={purchases} orders={orders} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'accounts' && <Accounts accounts={accounts} setAccounts={setAccounts} journal={journal} setJournal={setJournal} vouchers={vouchers} setVouchers={setVouchers} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'factory' && <Factory factory={factory} setFactory={setFactory} employees={employees} setEmployees={setEmployees} orders={orders} setOrders={setOrders} products={products} setProducts={setProducts} inventory={inventory} setInventory={setInventory} customers={customers} setCustomers={setCustomers} accounts={accounts} jobRoles={jobRoles} showToast={showToast} currency={systemCurrency} targetJob={targetProductionJob} onClearTargetJob={handleClearTargetJob} />}
        {isAllowed && activeTab === 'vouchers' && <Vouchers vouchers={vouchers} setVouchers={setVouchers} accounts={accounts} setAccounts={setAccounts} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} customers={customers} setCustomers={setCustomers} orders={orders} setOrders={setOrders} expenses={expenses} setExpenses={setExpenses} purchases={purchases} employees={employees} />}
        {isAllowed && activeTab === 'expenses' && <Expenses expenses={expenses} setExpenses={setExpenses} accounts={accounts} setAccounts={setAccounts} vouchers={vouchers} setVouchers={setVouchers} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'journal' && <Reports initialFinancialSubTab="journal_register" orders={orders} expenses={expenses} vouchers={vouchers} journal={journal} setJournal={setJournal} accounts={accounts} setAccounts={setAccounts} purchases={purchases} customers={customers} inventory={inventory} products={products} employees={employees} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'fixed_assets' && (<Suspense fallback={<LazyFallback label="الأصول الثابتة والإهلاك" />}><FixedAssets accounts={accounts} setAccounts={setAccounts} setJournal={setJournal} showToast={showToast} currency={systemCurrency} /></Suspense>)}
        {isAllowed && activeTab === 'treasury_ops' && (<Suspense fallback={<LazyFallback label="الشيكات والتسوية البنكية" />}><TreasuryOps accounts={accounts} setAccounts={setAccounts} setJournal={setJournal} customers={customers} showToast={showToast} /></Suspense>)}
        {isAllowed && activeTab === 'reports' && <Reports orders={orders} expenses={expenses} vouchers={vouchers} journal={journal} setJournal={setJournal} accounts={accounts} setAccounts={setAccounts} purchases={purchases} customers={customers} inventory={inventory} products={products} employees={employees} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'hr' && <HR employees={employees} setEmployees={setEmployees} payroll={payroll} setPayroll={setPayroll} accounts={accounts} journal={journal} setJournal={setJournal} factory={factory} jobRoles={jobRoles} setJobRoles={setJobRoles} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'feedback' && <Feedback feedback={feedback} setFeedback={setFeedback} customers={customers} setCustomers={setCustomers} products={products} orders={orders} setOrders={setOrders} factory={factory} setFactory={setFactory} inventory={inventory} purchases={purchases} expenses={expenses} setExpenses={setExpenses} journal={journal} setJournal={setJournal} employees={employees} campaigns={campaigns} showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'settings' && <Settings showToast={showToast} currency={systemCurrency} />}
        {isAllowed && activeTab === 'marketing' && (
          <Suspense fallback={<LazyFallback label="التسويق ونمو الأعمال" />}>
            <Marketing campaigns={campaigns} setCampaigns={setCampaigns} products={products} accounts={accounts} showToast={showToast} currency={systemCurrency} />
          </Suspense>
        )}
        {isAllowed && activeTab === 'measurement' && (
          <Suspense fallback={<LazyFallback label="استوديو المقاسات (A4)" />}>
            <MeasurementStudio showToast={showToast} currency={systemCurrency} />
          </Suspense>
        )}
      </ErrorBoundary>
    </main>
  );
}

export default AppRouter;
