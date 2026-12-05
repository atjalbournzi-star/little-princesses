import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useEffect, useMemo, useRef } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/hooks/useOrdersData.js
export function useOrdersData({ orders = [], setOrders, currency }) {
  const activeDef = CurrencyService.getActiveCurrencyDef(currency);
  const currencyDisplay = activeDef.display || activeDef.code;

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('الكل');
  const [deliveryDateFilter, setDeliveryDateFilter] = useState('');
  const didSyncOrdersRef = useRef(false);

  useEffect(() => {
    if (!didSyncOrdersRef.current && (!orders || orders.length === 0) && typeof setOrders === 'function') {
      didSyncOrdersRef.current = true;
      apiFetch('/api/sales/orders')
        .then((r) => r.json())
        .then((d) => {
          const list = (d && Array.isArray(d.data)) ? d.data : (Array.isArray(d) ? d : []);
          if (list.length > 0) setOrders(list);
        })
        .catch((err) => console.warn('Orders auto-sync warning:', err));
    }
  }, [orders, setOrders]);

  const filteredOrders = useMemo(() => {
    return (orders || []).filter((o) => {
      if (!o || typeof o !== 'object') return false;
      const s = search.toLowerCase();
      const matchSearch = !search ||
        (o.order_no || '').toLowerCase().includes(s) ||
        (o.customer_name || '').toLowerCase().includes(s) ||
        (o.product_name || '').toLowerCase().includes(s) ||
        (o.child_name || '').toLowerCase().includes(s);

      const stVal = String(o.status || o.production_status || '');
      let matchStatus = true;
      if (statusFilter === '__in_progress__') {
        matchStatus = /خياطة|قص|تشطيب|تعديل|فحص|بروفة|قياس|IN_PROGRESS/i.test(stVal);
      } else if (statusFilter === '__ready__') {
        matchStatus = (/جاهز|READY/i.test(stVal)) && !(/تم التسليم|DELIVERED/i.test(stVal));
      } else if (statusFilter === '__delivered__') {
        matchStatus = /تم التسليم|DELIVERED/i.test(stVal);
      } else if (statusFilter && statusFilter !== 'الكل') {
        matchStatus = o.status === statusFilter || o.production_status === statusFilter;
      }

      const orderDelivDate = o.delivery_date ? String(o.delivery_date).split('T')[0] : '';
      const matchDate = !deliveryDateFilter || orderDelivDate === deliveryDateFilter;

      return matchSearch && matchStatus && matchDate;
    });
  }, [orders, search, statusFilter, deliveryDateFilter]);

  const stats = useMemo(() => {
    const list = Array.isArray(orders) ? orders : [];
    const todayStr = typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10);

    let totalSales = 0;
    let totalPaid = 0;
    let pendingReceivables = 0;
    let todayOrdersCount = 0;
    let inProgressCount = 0;
    let readyCount = 0;
    let deliveredCount = 0;

    for (let i = 0; i < list.length; i++) {
      const o = list[i];
      const tot = parseFloat(o.total ?? o.total_amount) || 0;
      const pd = parseFloat(o.paid ?? o.paid_amount) || 0;
      const rem = Math.max(0, tot - pd);
      const stRaw = String(o.production_status || o.status || '').toLowerCase();
      const isExcluded = stRaw.includes('return') || stRaw.includes('مرتجع') || stRaw.includes('cancel') || stRaw.includes('ملغي');

      if (!isExcluded) {
        totalSales += tot;
        totalPaid += pd;
        pendingReceivables += rem;
      }

      const ordDate = o.order_date ? String(o.order_date).split('T')[0] : '';
      if (ordDate === todayStr) todayOrdersCount++;

      const st = String(o.status || o.production_status || '');
      const isDelivered = /تم التسليم|DELIVERED/i.test(st);
      if (isDelivered) deliveredCount++;
      else if (/جاهز|READY/i.test(st)) readyCount++;
      else if (/خياطة|قص|تشطيب|تعديل|فحص|بروفة|قياس|IN_PROGRESS/i.test(st)) inProgressCount++;
    }

    return {
      totalOrders: list.length,
      totalSales,
      totalPaid,
      pendingReceivables,
      todayOrdersCount,
      inProgressCount,
      readyCount,
      deliveredCount,
      currencyDisplay,
    };
  }, [orders, currencyDisplay]);

  return {
    search,
    setSearch,
    statusFilter,
    setStatusFilter,
    deliveryDateFilter,
    setDeliveryDateFilter,
    filteredOrders,
    stats,
    currencyDisplay,
  };
}

export default useOrdersData;
