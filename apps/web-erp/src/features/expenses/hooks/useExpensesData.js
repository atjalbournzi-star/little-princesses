import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { expenseAPI } from '../../../services/api/accountingApi.js';
import { CurrencyService } from '../../../services/currencyService.js';

export function useExpensesData({ expenses = [], setExpenses, accounts = [], vouchers = [], currency }) {
  const activeDef = CurrencyService.getActiveCurrencyDef(currency);
  const currencyDisplay = currency?.display || `${activeDef.code} ${activeDef.symbol}`.trim();
  const activeTargetCurr = activeDef.code || CurrencyService.BASE_CURRENCY;

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('الكل');
  const [accountFilter, setAccountFilter] = useState('الكل');
  const [dateFilter, setDateFilter] = useState('all');
  const [isSyncing, setIsSyncing] = useState(false);

  const fetchFreshExpenses = useCallback(async () => {
    setIsSyncing(true);
    try {
      let data = null;
      if (expenseAPI && typeof expenseAPI.getExpenses === 'function') {
        data = await expenseAPI.getExpenses();
      } else {
        const res = await apiFetch('/api/expenses').then(r => r.json());
        if (res && res.success && Array.isArray(res.data)) data = res.data;
      }

      if (Array.isArray(data)) {
        if (setExpenses) setExpenses(data);
      }
    } catch (e) {
      console.warn("fetchFreshExpenses error:", e);
    } finally {
      setIsSyncing(false);
    }
  }, [setExpenses]);

  useEffect(() => {
    fetchFreshExpenses();
  }, [fetchFreshExpenses]);

  // عرض جميع المصروفات المسجلة مباشرة أو المسجلة عبر سندات الصرف
  const allDisplayedExpenses = useMemo(() => {
    const list = [...(expenses || [])];
    const seenNos = new Set(list.map(e => String(e.expense_no || e.id || '')));

    (vouchers || []).forEach(v => {
      const vNo = String(v.v_no || v.voucher_no || v.payment_no || v.id || '');
      const rawType = v.v_type || v.voucher_type || (vNo.includes('PV') ? 'سند صرف' : 'سند قبض');
      const targetAcc = String(v.target_acc || v.debit_account || v.party || '');
      const isExpVoucher = rawType === 'سند صرف' && (
        targetAcc.includes('50') ||
        targetAcc.includes('6') ||
        targetAcc.includes('مصروف') ||
        String(v.notes || '').includes('مصروف') ||
        String(v.party || '').includes('بقالة')
      );

      if (isExpVoucher && !seenNos.has(vNo) && !seenNos.has(`PV-${vNo}`) && !vNo.startsWith('PV-EXP-')) {
        seenNos.add(vNo);
        list.push({
          id: v.id || vNo,
          expense_no: vNo,
          category: targetAcc || '',
          exp_category: targetAcc || '',
          amount: v.amount,
          currency: v.currency || CurrencyService.BASE_CURRENCY,
          account_id: v.acc_code || v.account_id || '',
          payment_source: v.acc_code || v.account_id || '',
          payment_method: v.pay_method || v.payment_method || 'نقدي',
          date: v.date || (typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10)),
          notes: v.notes || (v.party ? `سند صرف: ${v.party}` : '—'),
          isVoucher: true
        });
      }
    });

    return list;
  }, [expenses, vouchers]);

  // الفلترة الذكية للمصروفات
  const filteredExpenses = useMemo(() => {
    const todayStr = typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10);
    const currMonthStr = todayStr.substring(0, 7);

    return (allDisplayedExpenses || []).filter(item => {
      const cat = String(item.exp_category || item.category || '').toLowerCase();
      const notes = String(item.notes || '').toLowerCase();
      const no = String(item.expense_no || item.id || '').toLowerCase();
      const acc = String(item.account_id || item.payment_source || item.source_account_id || item.source_acc || '').toLowerCase();
      const q = search.trim().toLowerCase();

      if (q && !cat.includes(q) && !notes.includes(q) && !no.includes(q) && !acc.includes(q)) return false;
      if (categoryFilter !== 'الكل' && !cat.includes(categoryFilter.toLowerCase())) return false;
      if (accountFilter !== 'الكل' && !acc.includes(accountFilter.toLowerCase())) return false;

      const itemDate = String(item.date || item.expense_date || '');
      if (dateFilter === 'today' && itemDate !== todayStr) return false;
      if (dateFilter === 'month' && !itemDate.startsWith(currMonthStr)) return false;

      return true;
    });
  }, [allDisplayedExpenses, search, categoryFilter, accountFilter, dateFilter]);

  // المؤشرات المالية المجمعة بدقة مالية (Decimal Precision)
  const stats = useMemo(() => {
    const todayStr = typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10);
    const currMonthStr = todayStr.substring(0, 7);

    let total = 0;
    let todayTotal = 0;
    let monthTotal = 0;
    let pendingCount = 0;

    (allDisplayedExpenses || []).forEach(e => {
      const amt = parseFloat(e.net_amount || e.amount) || 0;
      const dStr = String(e.date || e.expense_date || '');
      total += amt;
      if (dStr === todayStr) todayTotal += amt;
      if (dStr.startsWith(currMonthStr)) monthTotal += amt;
      if (e.status === 'pending' || e.status === 'draft') pendingCount++;
    });

    return {
      total: Math.round(total * 100) / 100,
      todayTotal: Math.round(todayTotal * 100) / 100,
      monthTotal: Math.round(monthTotal * 100) / 100,
      pendingCount,
      count: allDisplayedExpenses.length
    };
  }, [allDisplayedExpenses]);

  // قائمة بنود المصروفات وحسابات الصرف للفلترة
  const filterOptions = useMemo(() => {
    const cats = new Set();
    const accs = new Set();
    allDisplayedExpenses.forEach(e => {
      if (e.exp_category || e.category) cats.add(e.exp_category || e.category);
      if (e.account_id || e.payment_source) accs.add(e.account_id || e.payment_source);
    });
    return {
      categories: Array.from(cats),
      accounts: Array.from(accs)
    };
  }, [allDisplayedExpenses]);

  return {
    allDisplayedExpenses,
    filteredExpenses,
    stats,
    filterOptions,
    isSyncing,
    fetchFreshExpenses,
    search,
    setSearch,
    categoryFilter,
    setCategoryFilter,
    accountFilter,
    setAccountFilter,
    dateFilter,
    setDateFilter,
    currencyDisplay,
    activeTargetCurr
  };
}

export default useExpensesData;
