import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { customerUtils } from '../utils/customerUtils.js';

// src/features/customers/hooks/useCustomersData.js
export function useCustomersData({ customers = [], setCustomers, orders = [], currency = {} }) {
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [kpiFilter, setKpiFilter] = useState('all');
  const [sortBy, setSortBy] = useState('recent');
  const [liveOrders, setLiveOrders] = useState([]);
  const [kpiStats, setKpiStats] = useState({
    total_customers: 0, categories: [], orders_active: 0, orders_completed: 0,
    total_remaining: 0, customers_with_balance: 0, currency_code: '', currency_symbol: '',
    active_order_customer_ids: [], completed_order_customer_ids: [], due_balance_customer_ids: [],
  });
  const didFetchCustomersRef = useRef(false);
  const currCode = String(currency?.code || (currency?.display ? String(currency.display).split(' ')[0] : '') || '').trim();

  const refreshKpiStats = useCallback((overrideCurr) => {
    const cCode = overrideCurr || currCode;
    const q = cCode ? `?currency=${encodeURIComponent(cCode)}` : '';
    apiFetch(`/api/crm/customers/stats${q}`)
      .then(r => r.json())
      .then(res => {
        if (res && res.success && res.data) setKpiStats(res.data);
      })
      .catch(() => {});
  }, [currCode]);

  const refreshOrders = useCallback(() => {
    apiFetch('/api/sales/orders').then(r => r.json()).then(d => {
      const l = Array.isArray(d?.data) ? d.data : (Array.isArray(d) ? d : []);
      if (l.length) setLiveOrders(l);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    refreshKpiStats();
    if (!orders || orders.length === 0) refreshOrders();
    const onRefreshAll = () => { refreshOrders(); refreshKpiStats(); };
    const onCurrencyChanged = (e) => refreshKpiStats(e?.detail?.code || '');
    window.addEventListener('erp:customersChanged', refreshKpiStats);
    window.addEventListener('erp:ordersChanged', onRefreshAll);
    window.addEventListener('erp:financialsChanged', onRefreshAll);
    window.addEventListener('orders-updated', onRefreshAll);
    window.addEventListener('erp:currencyChanged', onCurrencyChanged);
    return () => {
      window.removeEventListener('erp:customersChanged', refreshKpiStats);
      window.removeEventListener('erp:ordersChanged', onRefreshAll);
      window.removeEventListener('erp:financialsChanged', onRefreshAll);
      window.removeEventListener('orders-updated', onRefreshAll);
      window.removeEventListener('erp:currencyChanged', onCurrencyChanged);
    };
  }, [refreshOrders, refreshKpiStats]);
  const effectiveOrders = (liveOrders && liveOrders.length > 0) ? liveOrders : (orders || []);

  const applyKpiFilter = useCallback((filterKey) => {
    const key = String(filterKey || 'all');
    setKpiFilter(key);
    if (key === 'all') {
      setCategoryFilter('all');
    } else if (key.startsWith('category:')) {
      setCategoryFilter(key.slice('category:'.length));
    } else {
      setCategoryFilter('all');
    }
  }, []);

  const handleCategoryFilterChange = useCallback((cat) => {
    setCategoryFilter(cat);
    setKpiFilter(cat === 'all' ? 'all' : `category:${cat}`);
  }, []);

  // جلب العملاء مرة واحدة تلقائياً من الخادم فقط إذا لم يتم الجلب مسبقاً وكانت القائمة فارغة
  useEffect(() => {
    if (!didFetchCustomersRef.current && (!customers || customers.length === 0) && typeof setCustomers === 'function') {
      didFetchCustomersRef.current = true;
      apiFetch('/api/customers')
        .then(r => r.json())
        .then(d => {
          const list = (d && Array.isArray(d.data)) ? d.data : (Array.isArray(d) ? d : (d?.customers || []));
          if (list.length > 0) setCustomers(list);
        })
        .catch(err => console.warn('Customers auto-fetch notice:', err));
    }
  }, [customers, setCustomers]);

  // حساب الرصيد المتبقي بدقة عبر المصدر الموحد لمتبقي عقود التنفيذ
  const getCustRem = useCallback((c) => {
    const calcFn = customerUtils?.calculateCustomerRemainingBalance;
    if (typeof calcFn === 'function') return calcFn(c, effectiveOrders);
    if (!c) return 0;
    const cid = String(c.customer_id || c.id || ''), cName = String(c.name || c.customer_name || '').trim();
    const ords = (effectiveOrders || []).filter(o => {
      if (!o) return false;
      const m = (o.customer_id && (String(o.customer_id) === cid || String(o.customer_id) === String(c.id))) || (o.customer_name && String(o.customer_name).trim() === cName);
      const st = String(o.status || '').toLowerCase();
      return m && st !== 'cancelled' && st !== 'ملغي';
    });
    if (ords.length > 0) {
      let t = 0, p = 0;
      ords.forEach(o => {
        const isPre = (o.delivery_payment_mode || c.delivery_payment_mode) === 'PREPAID_VIA_ATELIER';
        let tot = Number(o.total_price || o.total_amount || 0), fee = Number(o.delivery_fee || 0);
        if (!isPre && fee > 0 && o.subtotal && tot > Number(o.subtotal)) tot = Number(o.subtotal);
        t += tot; p += Number(o.paid_amount || o.deposit_amount || o.deposit || o.paid || 0);
      });
      return Math.max(0, t - p);
    }
    const legSales = parseFloat(c.ledger?.total_sales || c.total_sales || 0);
    const legPaid = parseFloat(c.ledger?.total_paid || c.ledger?.deposit_amount || c.ledger?.deposit || c.total_paid || c.deposit_amount || c.deposit || 0);
    return Math.max(0, legSales - legPaid);
  }, [effectiveOrders]);

  // فلترة وترتيب قائمة العملاء (مع دعم الفلترة التفاعلية من شريط المؤشرات)
  const filteredCustomers = useMemo(() => {
    const list = Array.isArray(customers) ? customers : [];
    const q = (search || '').trim().toLowerCase();
    const activeOrdSet = new Set(kpiStats.active_order_customer_ids || []);
    const compOrdSet = new Set(kpiStats.completed_order_customer_ids || []);
    const dueBalSet = new Set(kpiStats.due_balance_customer_ids || []);

    const filtered = list.filter(c => {
      if (!c) return false;
      const rawId = String(c.customer_id || c.id || '');
      if (rawId === 'CUST-GENERAL') return false;
      const cName = String(c.name || c.customer_name || '').toLowerCase();
      const cPhone = String(c.phone || '');
      const cPhoneAlt = String(c.phone_alt || '');
      const cId = rawId.toLowerCase();
      const cCity = String(c.city || c.address || '').toLowerCase();
      const cHandle = String(c.handle || '').toLowerCase();

      const matchesSearch = !q || cName.includes(q) || cPhone.includes(q) || cPhoneAlt.includes(q) || cId.includes(q) || cCity.includes(q) || cHandle.includes(q);
      if (!matchesSearch) return false;

      if (kpiFilter === 'orders:active') return activeOrdSet.has(rawId);
      if (kpiFilter === 'orders:completed') return compOrdSet.has(rawId);
      if (kpiFilter === 'balance:due') return dueBalSet.has(rawId) || getCustRem(c) > 0;
      if (kpiFilter.startsWith('category:')) return String(c.category || '') === kpiFilter.slice('category:'.length);
      return categoryFilter === 'all' || String(c.category || '') === categoryFilter;
    });

    return filtered.sort((a, b) => {
      if (sortBy === 'name') return String(a.name || '').localeCompare(String(b.name || ''), 'ar');
      if (sortBy === 'remaining') return getCustRem(b) - getCustRem(a);
      if (sortBy === 'oldest') return new Date(a.reg_date || a.created_at || 0).getTime() - new Date(b.reg_date || b.created_at || 0).getTime();
      return (new Date(b.reg_date || b.created_at || 0).getTime() || 0) - (new Date(a.reg_date || a.created_at || 0).getTime() || 0);
    });
  }, [customers, search, categoryFilter, kpiFilter, kpiStats, sortBy, getCustRem]);

  const getKnownPrincesses = useCallback((targetCust) => {
    if (!targetCust) return [];
    const list = [], seen = new Set();
    (Array.isArray(targetCust.measurements) ? targetCust.measurements : []).forEach(m => {
      const cName = String(m.child_name || m.name || '').trim();
      if (cName && !seen.has(cName)) {
        seen.add(cName);
        list.push({
          child_name: cName, selected_model: m.selected_model || m.model_name || '',
          total_height: m.total_height || m.total_len || '', dress_length: m.dress_length || m.dress_len || '',
          chest_length: m.chest_length || m.chest_len || '', skirt_length: m.skirt_length || m.skirt_len || '',
          sleeve_length: m.sleeve_length || m.sleeve_len || '', chest_circ: m.chest_circ || '',
          waist_circ: m.waist_circ || '', shoulder_width: m.shoulder_width || m.shoulder_w || '',
          armhole_circ: m.armhole_circ || m.armpit_circ || '', neck_circ: m.neck_circ || '',
          comfort_profile: Array.isArray(m.comfort_profile) ? m.comfort_profile : (typeof m.comfort_profile === 'string' && m.comfort_profile ? m.comfort_profile.split(',').map(s => s.trim()).filter(Boolean) : []),
          sewing_notes: m.sewing_notes || m.notes || '', dress_color: m.dress_color || '',
          meas_date: m.meas_date || m.date || (typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : ''), event_date: m.event_date || ''
        });
      }
    });
    if (Array.isArray(targetCust.children)) {
      targetCust.children.forEach(ch => {
        const cName = String(ch.child_name || ch.name || '').trim();
        if (cName && !seen.has(cName)) { seen.add(cName); list.push({ child_name: cName }); }
      });
    }
    return list;
  }, []);

  return {
    search, setSearch, categoryFilter, setCategoryFilter: handleCategoryFilterChange,
    kpiFilter, applyKpiFilter, kpiStats, refreshKpiStats,
    sortBy, setSortBy, filteredCustomers, getKnownPrincesses, effectiveOrders
  };
}

if (typeof window !== 'undefined') {
  window.useCustomersData = useCustomersData;
}

export default useCustomersData;
