// useAppData.js — App Domain State Management & Lazy Per-Tab Sync Hook (No loadAllData)

import { useState, useEffect, useCallback, useRef } from 'react';
import { canAccessTab } from '../../config/rbac.js';

const PRESERVED_KEYS = new Set([
  'erp_active_user', 'lp_user', 'currentUser', 'token', 'authToken', 'erp_token', 'erp_user_id',
  'erp_auth_token', 'lp_erp_token', 'lp_active_tenant_id', 'lp_active_tenant_info',
  'lp_theme', 'theme', 'lp_nav_mode', 'erp_system_currency', 'erp_company_name', 'erp_phone', 'erp_address',
  'erp_company_profile_v1', 'erp_sidebar_collapsed', 'RESET_V1',
]);

const getInitialCache = (key, fallback = []) => {
  try {
    const stored = localStorage.getItem(key);
    if (stored) {
      const parsed = JSON.parse(stored);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (e) {}
  return fallback;
};

const syncCache = (key, data) => {
  try {
    if (Array.isArray(data)) {
      if (data.length === 0) localStorage.removeItem(key);
      else localStorage.setItem(key, JSON.stringify(data));
    }
  } catch (e) {}
};

export function useAppData({ activeTab = 'dashboard', isAuthenticated = false, currentUser = null } = {}) {
  useEffect(() => {
    ['lp_cache_vouchers', 'lp_cache_expenses', 'lp_cache_journal', 'lp_cache_payroll', 'lp_cache_accounts', 'erp_exchange_rates_v1'].forEach((k) => {
      try { localStorage.removeItem(k); } catch (e) {}
    });
    try {
      if (localStorage.getItem('lp_zero_state_purged_v1') !== 'true') {
        Object.keys(localStorage).forEach((k) => { if (!PRESERVED_KEYS.has(k)) localStorage.removeItem(k); });
        sessionStorage.clear();
        localStorage.setItem('lp_zero_state_purged_v1', 'true');
      }
    } catch (e) {}
  }, []);

  const [customers, setCustState] = useState(() => getInitialCache('lp_cache_customers', []));
  const [inventory, setInvState] = useState(() => getInitialCache('lp_cache_inventory', []));
  const [accounts, setAccounts] = useState([]);
  const [products, setProdState] = useState(() => getInitialCache('lp_cache_products', []));
  const [orders, setOrdState] = useState(() => getInitialCache('lp_cache_orders', []));
  const [purchases, setPurState] = useState(() => getInitialCache('lp_cache_purchases', []));
  const [factory, setFactState] = useState(() => getInitialCache('lp_cache_factory', []));
  const [vouchers, setVouchers] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [journal, setJournal] = useState([]);
  const [feedback, setFeedState] = useState(() => getInitialCache('lp_cache_feedback', []));
  const [campaigns, setCampState] = useState(() => getInitialCache('lp_cache_campaigns', []));
  const [employees, setEmpState] = useState(() => getInitialCache('lp_cache_employees', []));
  const [payroll, setPayroll] = useState([]);
  const [jobRoles, setJobRolesState] = useState(() => getInitialCache('lp_cache_job_roles', []));
  const [targetProductionJob, setTargetProductionJob] = useState(null);

  const makeSyncSetter = (setter, key) => (updater) => {
    setter((prev) => {
      const next = typeof updater === 'function' ? updater(prev) : updater;
      syncCache(key, next);
      return next;
    });
  };

  const setCustomers = useCallback(makeSyncSetter(setCustState, 'lp_cache_customers'), []);
  const setInventory = useCallback(makeSyncSetter(setInvState, 'lp_cache_inventory'), []);
  const setProducts = useCallback(makeSyncSetter(setProdState, 'lp_cache_products'), []);
  const setOrders = useCallback(makeSyncSetter(setOrdState, 'lp_cache_orders'), []);
  const setPurchases = useCallback(makeSyncSetter(setPurState, 'lp_cache_purchases'), []);
  const setFactory = useCallback(makeSyncSetter(setFactState, 'lp_cache_factory'), []);
  const setFeedback = useCallback(makeSyncSetter(setFeedState, 'lp_cache_feedback'), []);
  const setCampaigns = useCallback(makeSyncSetter(setCampState, 'lp_cache_campaigns'), []);
  const setEmployees = useCallback(makeSyncSetter(setEmpState, 'lp_cache_employees'), []);
  const setJobRoles = useCallback(makeSyncSetter(setJobRolesState, 'lp_cache_job_roles'), []);

  const loadedTabsRef = useRef(new Set());
  const lastFetchedRef = useRef({});
  const isMountedRef = useRef(true);
  useEffect(() => {
    isMountedRef.current = true;
    return () => { isMountedRef.current = false; };
  }, []);

  const fetchBackground = useCallback((url, setter, ttlMs = 15000) => {
    const now = Date.now();
    if (ttlMs > 0 && lastFetchedRef.current[url] && now - lastFetchedRef.current[url] < ttlMs) return;
    lastFetchedRef.current[url] = now;
    const isSat = /\/(marketing|social|studio)(\/|$)/.test(String(url || ''));
    fetch(url, isSat ? { silent: true } : undefined)
      .then((r) => r.json())
      .then((d) => {
        if (!isMountedRef.current) return;
        const list = d && Array.isArray(d.data) ? d.data : (Array.isArray(d) ? d : null);
        if (list !== null) setter(list);
      })
      .catch(() => { delete lastFetchedRef.current[url]; });
  }, []);

  useEffect(() => {
    if (!isAuthenticated || !currentUser) return;
    const isStaff = canAccessTab(currentUser, 'dashboard');
    const isFin = canAccessTab(currentUser, 'journal') || canAccessTab(currentUser, 'vouchers');
    if (isStaff) fetchBackground('/api/accounts/list', setAccounts);
    fetchBackground('/api/sales/orders', setOrders);
    fetchBackground('/api/factory', setFactory);
    if (isFin) fetchBackground('/api/journal', setJournal);
    const onCustChanged = () => { if (isStaff) fetchBackground('/api/customers', setCustomers, 0); };
    const onOrdChanged = () => {
      fetchBackground('/api/sales/orders', setOrders, 0);
      if (isStaff) fetchBackground('/api/customers', setCustomers, 0);
      fetchBackground('/api/factory', setFactory, 0);
      if (isStaff) fetchBackground('/api/accounts/list', setAccounts, 0);
      if (isFin) fetchBackground('/api/vouchers', setVouchers, 0);
      if (isFin) fetchBackground('/api/journal', setJournal, 0);
    };
    window.addEventListener('erp:customersChanged', onCustChanged);
    window.addEventListener('erp:ordersChanged', onOrdChanged);
    window.addEventListener('erp:financialsChanged', onOrdChanged);
    return () => {
      window.removeEventListener('erp:customersChanged', onCustChanged);
      window.removeEventListener('erp:ordersChanged', onOrdChanged);
      window.removeEventListener('erp:financialsChanged', onOrdChanged);
    };
  }, [isAuthenticated, currentUser, fetchBackground, setAccounts, setOrders, setFactory, setJournal, setCustomers, setVouchers]);

  useEffect(() => {
    if (!isAuthenticated || !activeTab) return;
    if (activeTab !== 'hr') {
      if (loadedTabsRef.current.has(activeTab)) return;
      loadedTabsRef.current.add(activeTab);
    }
    switch (activeTab) {
      case 'orders':
      case 'pos':
        fetchBackground('/api/customers', setCustomers);
        fetchBackground('/api/products', setProducts);
        if (canAccessTab(currentUser, 'marketing')) fetchBackground('/api/v1/marketing/campaigns', setCampaigns);
        break;
      case 'factory':
      case 'quality':
        if (canAccessTab(currentUser, 'dashboard')) fetchBackground('/api/customers', setCustomers);
        fetchBackground('/api/products', setProducts);
        if (canAccessTab(currentUser, 'dashboard')) fetchBackground('/api/hr/employees', setEmployees);
        break;
      case 'vouchers':
        fetchBackground('/api/vouchers', setVouchers);
        break;
      case 'expenses':
        fetchBackground('/api/expenses', setExpenses);
        fetchBackground('/api/vouchers', setVouchers);
        break;
      case 'journal':
        fetchBackground('/api/journal', setJournal);
        break;
      case 'customers':
        fetchBackground('/api/customers', setCustomers);
        fetchBackground('/api/products', setProducts);
        fetchBackground('/api/inventory', setInventory);
        break;
      case 'products':
        fetchBackground('/api/products', setProducts);
        fetchBackground('/api/hr/job-roles', setJobRoles);
        break;
      case 'inventory':
        fetchBackground('/api/inventory', setInventory);
        fetchBackground('/api/purchases', setPurchases);
        break;
      case 'purchases':
        fetchBackground('/api/purchases', setPurchases);
        break;
      case 'hr':
        fetchBackground('/api/hr/employees', setEmployees);
        fetchBackground('/api/hr/payroll', setPayroll);
        fetchBackground('/api/hr/job-roles', setJobRoles);
        break;
      case 'feedback':
        fetchBackground('/api/feedback', setFeedback);
        break;
      case 'marketing':
        if (canAccessTab(currentUser, 'marketing')) fetchBackground('/api/v1/marketing/campaigns', setCampaigns);
        break;
      case 'reports':
        fetchBackground('/api/journal', setJournal);
        fetchBackground('/api/vouchers', setVouchers);
        fetchBackground('/api/expenses', setExpenses);
        fetchBackground('/api/purchases', setPurchases);
        fetchBackground('/api/inventory', setInventory);
        fetchBackground('/api/customers', setCustomers);
        fetchBackground('/api/products', setProducts);
        break;
      default:
        break;
    }
  }, [isAuthenticated, activeTab, currentUser, fetchBackground, setJournal, setCustomers, setProducts, setInventory, setPurchases, setEmployees, setPayroll, setJobRoles, setFeedback, setCampaigns, setVouchers, setExpenses]);

  return {
    customers, setCustomers, inventory, setInventory, accounts, setAccounts,
    products, setProducts, orders, setOrders, purchases, setPurchases,
    factory, setFactory, vouchers, setVouchers, expenses, setExpenses,
    journal, setJournal, feedback, setFeedback, campaigns, setCampaigns,
    employees, setEmployees, payroll, setPayroll, jobRoles, setJobRoles,
    targetProductionJob, setTargetProductionJob,
  };
}

export default useAppData;
