// AppRouter.jsx  Central Tab & Workspace Router with RBAC + Full React.lazy Code Splitting

import React, { Suspense, lazy, useCallback } from 'react';
import { ErrorBoundary } from './ErrorBoundary.jsx';
import { canAccessTab, getDefaultTabForUser } from '../../config/rbac.js';

const lazyPage = (loader, name) => lazy(() => loader().then((m) => ({ default: m.default || m[name] })));

const Dashboard = lazyPage(() => import('../../features/Dashboard.jsx'), 'Dashboard');
const Customers = lazyPage(() => import('../../features/Customers.jsx'), 'Customers');
const Products = lazyPage(() => import('../../features/Products.jsx'), 'Products');
const Orders = lazyPage(() => import('../../features/Orders.jsx'), 'Orders');
const Purchases = lazyPage(() => import('../../features/Purchases.jsx'), 'Purchases');
const Inventory = lazyPage(() => import('../../features/Inventory.jsx'), 'Inventory');
const Accounts = lazyPage(() => import('../../features/Accounts.jsx'), 'Accounts');
const Factory = lazyPage(() => import('../../features/Factory.jsx'), 'Factory');
const Vouchers = lazyPage(() => import('../../features/Vouchers.jsx'), 'Vouchers');
const Expenses = lazyPage(() => import('../../features/Expenses.jsx'), 'Expenses');
const Reports = lazyPage(() => import('../../features/Reports.jsx'), 'Reports');
const HR = lazyPage(() => import('../../features/HR.jsx'), 'HR');
const Feedback = lazyPage(() => import('../../features/Feedback.jsx'), 'Feedback');
const Settings = lazyPage(() => import('../../features/Settings.jsx'), 'Settings');
const Marketing = lazyPage(() => import('../../features/Marketing.jsx'), 'Marketing');
const MeasurementStudio = lazyPage(() => import('../../features/measurement/MeasurementStudio.jsx'), 'MeasurementStudio');
const FixedAssets = lazyPage(() => import('../../features/FixedAssets.jsx'), 'FixedAssets');
const TreasuryOps = lazyPage(() => import('../../features/TreasuryOps.jsx'), 'TreasuryOps');

const TAB_LABELS = {
  dashboard: 'لوحة التحكم',
  customers: 'العملاء (CRM)',
  products: 'المنتجات والموديلات',
  orders: 'الطلبات ونقاط البيع',
  purchases: 'المشتريات والموردين',
  inventory: 'المخزون والمستودعات',
  accounts: 'شجرة الحسابات',
  factory: 'خطوط التصنيع والورشة',
  vouchers: 'السندات المالية',
  expenses: 'المصروفات التشغيلية',
  journal: 'القيود اليومية',
  fixed_assets: 'الأصول الثابتة والإهلاك',
  treasury_ops: 'الشيكات والتسوية البنكية',
  reports: 'التقارير المالية',
  hr: 'الموارد البشرية والرواتب',
  feedback: 'إدارة الجودة',
  settings: 'إعدادات النظام',
  marketing: 'التسويق ونمو الأعمال',
  measurement: 'استوديو المقاسات (A4)',
};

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
  const homeTab = getDefaultTabForUser(currentUser);
  const fullHeight = activeTab === 'orders' || activeTab === 'hr' || activeTab === 'measurement';
  const isCompactTab = activeTab === 'customers';
  const mainPadCls = fullHeight
    ? 'h-full flex flex-col overflow-hidden p-0 m-0 max-w-none'
    : isCompactTab
      ? 'px-1 sm:px-2 py-0.5 max-w-[1600px] mx-auto'
      : 'px-3 sm:px-4 md:px-6 lg:px-8 py-4 sm:py-6 max-w-[1600px] mx-auto pb-20';

  return (
    <main className={`flex-1 w-full ${mainPadCls}`}>
      <ErrorBoundary key={activeTab} resetKey={activeTab} inline sectionTitle={activeTab} onGoHome={() => setActiveTab(homeTab)}>
        {!isAllowed ? (
          <div className="flex flex-col items-center justify-center p-12 text-center min-h-[350px] animate-fadeIn">
            <p className="text-sm font-bold text-rose-500 mb-3">عفواً، لا تملك الصلاحية للوصول إلى هذا القسم ({activeTab}).</p>
            <button type="button" onClick={() => setActiveTab(homeTab)} className="px-4 py-2 rounded-xl bg-pink-600 text-white text-xs font-bold cursor-pointer">العودة للشاشة الرئيسية</button>
          </div>
        ) : (
          <Suspense fallback={<LazyFallback label={TAB_LABELS[activeTab] || activeTab} />}>
            {activeTab === 'dashboard' && <Dashboard setActiveTab={setActiveTab} orders={orders} accounts={accounts} journal={journal} vouchers={vouchers} purchases={purchases} expenses={expenses} factory={factory} customers={customers} inventory={inventory} currency={systemCurrency} />}
            {activeTab === 'customers' && <Customers customers={customers} setCustomers={setCustomers} products={products} orders={orders} inventory={inventory} currentUser={currentUser} showToast={showToast} currency={systemCurrency} onSendToFactory={handleSendToFactory} />}
            {activeTab === 'products' && <Products currentUser={currentUser} products={products} setProducts={setProducts} inventory={inventory} jobRoles={jobRoles} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'orders' && <Orders currentUser={currentUser} orders={orders} setOrders={setOrders} customers={customers} products={products} campaigns={campaigns} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'purchases' && <Purchases purchases={purchases} setPurchases={setPurchases} inventory={inventory} setInventory={setInventory} accounts={accounts} setAccounts={setAccounts} vouchers={vouchers} setVouchers={setVouchers} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'inventory' && <Inventory inventory={inventory} setInventory={setInventory} purchases={purchases} orders={orders} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'accounts' && <Accounts accounts={accounts} setAccounts={setAccounts} journal={journal} setJournal={setJournal} vouchers={vouchers} setVouchers={setVouchers} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'factory' && <Factory currentUser={currentUser} factory={factory} setFactory={setFactory} employees={employees} setEmployees={setEmployees} orders={orders} setOrders={setOrders} products={products} setProducts={setProducts} inventory={inventory} setInventory={setInventory} customers={customers} setCustomers={setCustomers} accounts={accounts} jobRoles={jobRoles} showToast={showToast} currency={systemCurrency} targetJob={targetProductionJob} onClearTargetJob={handleClearTargetJob} />}
            {activeTab === 'vouchers' && <Vouchers vouchers={vouchers} setVouchers={setVouchers} accounts={accounts} setAccounts={setAccounts} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} customers={customers} setCustomers={setCustomers} orders={orders} setOrders={setOrders} expenses={expenses} setExpenses={setExpenses} purchases={purchases} employees={employees} />}
            {activeTab === 'expenses' && <Expenses expenses={expenses} setExpenses={setExpenses} accounts={accounts} setAccounts={setAccounts} vouchers={vouchers} setVouchers={setVouchers} journal={journal} setJournal={setJournal} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'journal' && <Reports currentUser={currentUser} initialFinancialSubTab="journal_register" orders={orders} expenses={expenses} vouchers={vouchers} journal={journal} setJournal={setJournal} accounts={accounts} setAccounts={setAccounts} purchases={purchases} customers={customers} inventory={inventory} products={products} employees={employees} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'fixed_assets' && <FixedAssets accounts={accounts} setAccounts={setAccounts} setJournal={setJournal} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'treasury_ops' && <TreasuryOps accounts={accounts} setAccounts={setAccounts} setJournal={setJournal} customers={customers} showToast={showToast} />}
            {activeTab === 'reports' && <Reports currentUser={currentUser} orders={orders} expenses={expenses} vouchers={vouchers} journal={journal} setJournal={setJournal} accounts={accounts} setAccounts={setAccounts} purchases={purchases} customers={customers} inventory={inventory} products={products} employees={employees} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'hr' && <HR currentUser={currentUser} employees={employees} setEmployees={setEmployees} payroll={payroll} setPayroll={setPayroll} accounts={accounts} journal={journal} setJournal={setJournal} factory={factory} jobRoles={jobRoles} setJobRoles={setJobRoles} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'feedback' && <Feedback feedback={feedback} setFeedback={setFeedback} customers={customers} setCustomers={setCustomers} products={products} orders={orders} setOrders={setOrders} factory={factory} setFactory={setFactory} inventory={inventory} purchases={purchases} expenses={expenses} setExpenses={setExpenses} journal={journal} setJournal={setJournal} employees={employees} campaigns={campaigns} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'settings' && <Settings currentUser={currentUser} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'marketing' && <Marketing campaigns={campaigns} setCampaigns={setCampaigns} products={products} accounts={accounts} showToast={showToast} currency={systemCurrency} />}
            {activeTab === 'measurement' && <MeasurementStudio showToast={showToast} currency={systemCurrency} />}
          </Suspense>
        )}
      </ErrorBoundary>
    </main>
  );
}

export default AppRouter;
