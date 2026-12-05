// useReportsData.js — Server-sourced Financial & Operational Reports Hook (ES Module)

import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useEffect, useMemo, useCallback } from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import {
  cleanCode, cleanCurrencyName, getAccountCategory, isInDateRange as checkDateRange,
  toReportAmount as toRepAmt, fmtMoney as fmtMon, computeLiveAccounts,
  filterCashBankAccounts, buildCashBankReconciliation,
  computeDailySalesData, computeModelProfitabilityData, computeProductionStats, computeInventoryStats,
} from '../utils/reportUtils.js';

export function useReportsData({ orders = [], expenses = [], vouchers = [], journal = [], accounts = [], purchases = [], customers = [], inventory = [], products = [], currency }) {
  const [activeTab, setActiveTab] = useState('financial');
  const [financialSubTab, setFinancialSubTab] = useState('pnl');
  const [periodPreset, setPeriodPreset] = useState('this_month');
  const [dateRange, setDateRange] = useState({ start: '', end: TODAY_STR_ISO || new Date().toISOString().split('T')[0] });
  const [reportCurrency, setReportCurrencyRaw] = useState(() => cleanCurrencyName(currency));
  const setReportCurrency = useCallback((val) => setReportCurrencyRaw(cleanCurrencyName(val)), []);
  const [selectedLedgerAcc, setSelectedLedgerAcc] = useState('');
  const [statementType, setStatementType] = useState('treasury');
  const [selectedPartyId, setSelectedPartyId] = useState('');

  useEffect(() => {
    if (accounts?.length > 0 && (!selectedLedgerAcc || selectedLedgerAcc === '1111')) {
      const def = accounts.find((a) => !a.is_group && (a.id === 'ACC-101' || cleanCode(a.code || a.id) === '101')) || accounts.find((a) => !a.is_group) || accounts[0];
      if (def) setSelectedLedgerAcc(def.id || def.code);
    }
  }, [accounts, selectedLedgerAcc]);

  useEffect(() => {
    const today = new Date(), y = today.getFullYear(), m = today.getMonth();
    const toYMD = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    if (periodPreset === 'all') setDateRange({ start: '', end: '' });
    else if (periodPreset === 'today') { const iso = toYMD(today); setDateRange({ start: iso, end: iso }); }
    else if (periodPreset === 'this_month') setDateRange({ start: toYMD(new Date(y, m, 1)), end: toYMD(new Date(y, m + 1, 0)) });
    else if (periodPreset === 'this_quarter') { const q = Math.floor(m / 3) * 3; setDateRange({ start: toYMD(new Date(y, q, 1)), end: toYMD(new Date(y, q + 3, 0)) }); }
    else if (periodPreset === 'this_year') setDateRange({ start: `${y}-01-01`, end: `${y}-12-31` });
  }, [periodPreset]);

  useEffect(() => { if (currency) setReportCurrencyRaw(cleanCurrencyName(currency)); }, [currency]);

  const targetCode = CurrencyService.normalizeCode(reportCurrency);
  const toReportAmount = useCallback((orig, curr, rate) => toRepAmt(orig, curr, rate, targetCode), [targetCode]);
  const fmtMoney = useCallback((val, dec) => fmtMon(val, dec, targetCode), [targetCode]);
  const isInDateRange = useCallback((dStr) => checkDateRange(dStr, dateRange), [dateRange]);

  const filteredJournal = useMemo(() => (Array.isArray(journal) ? journal : []).filter((j) => {
    const d = (j.date || j.entry_date || '').split('T')[0];
    return (!dateRange.start || d >= dateRange.start) && (!dateRange.end || d <= dateRange.end);
  }), [journal, dateRange]);

  const liveAccountsMap = useMemo(() => computeLiveAccounts(accounts, filteredJournal, targetCode), [accounts, filteredJournal, targetCode]);

  const [serverTB, setServerTB] = useState(null);
  const [serverIS, setServerIS] = useState(null);
  const [serverBS, setServerBS] = useState(null);
  const [isTBLoading, setIsTBLoading] = useState(false);
  const [serverGL, setServerGL] = useState([]);
  const [isGLLoading, setIsGLLoading] = useState(false);
  const [serverCF, setServerCF] = useState(null);
  const [isCFLoading, setIsCFLoading] = useState(false);

  useEffect(() => {
    let active = true;
    if (activeTab === 'financial') {
      const qStart = dateRange.start ? `?start_date=${encodeURIComponent(dateRange.start)}` : '';
      const qs = `${qStart}${dateRange.end ? `${qStart ? '&' : '?'}end_date=${encodeURIComponent(dateRange.end)}` : ''}`;
      if (financialSubTab === 'pnl' || financialSubTab === 'balance_sheet') {
        apiFetch(`/api/reports/income-statement${qs}`).then((r) => r.json()).then((res) => { if (active && res?.success && res.data) setServerIS(res.data); }).catch(() => {});
      }
      if (financialSubTab === 'balance_sheet') {
        apiFetch(`/api/reports/balance-sheet${qs}`).then((r) => r.json()).then((res) => { if (active && res?.success && res.data) setServerBS(res.data); }).catch(() => {});
      }
      if (financialSubTab === 'trial_balance' || financialSubTab === 'balance_sheet') {
        setIsTBLoading(true);
        apiFetch(`/api/reports/trial-balance${qs}`).then((r) => r.json()).then((res) => { if (active && res?.success && res.data) setServerTB(res.data); }).catch(() => {}).finally(() => { if (active) setIsTBLoading(false); });
      }
      if (financialSubTab === 'cash_flow') {
        setIsCFLoading(true);
        apiFetch(`/api/reports/cash-flow${qs}`).then((r) => r.json()).then((res) => { if (active && res?.success && res.data) setServerCF(res.data); }).catch(() => {}).finally(() => { if (active) setIsCFLoading(false); });
      }
    }
    return () => { active = false; };
  }, [activeTab, financialSubTab, dateRange]);

  useEffect(() => {
    let active = true;
    if (activeTab === 'financial' && financialSubTab === 'general_ledger' && selectedLedgerAcc) {
      setIsGLLoading(true);
      const qAcc = encodeURIComponent(selectedLedgerAcc);
      const qStart = dateRange.start ? `&start_date=${encodeURIComponent(dateRange.start)}` : '';
      const qEnd = dateRange.end ? `&end_date=${encodeURIComponent(dateRange.end)}` : '';
      apiFetch(`/api/reports/general-ledger?account=${qAcc}${qStart}${qEnd}`)
        .then((r) => r.json())
        .then((res) => { if (active && res?.success && res.data) setServerGL(Array.isArray(res.data.rows) ? res.data.rows : []); })
        .catch(() => {})
        .finally(() => { if (active) setIsGLLoading(false); });
    } else setIsGLLoading(false);
    return () => { active = false; setIsGLLoading(false); };
  }, [activeTab, financialSubTab, selectedLedgerAcc, dateRange]);

  const toTgtExact = useCallback((amt) => CurrencyService.fromBase(amt, targetCode, null, true), [targetCode]);

  const pnlData = useMemo(() => {
    const s = serverIS || {};
    const revAccounts = (s.revAccounts || []).map((r) => ({ ...r, amount: toTgtExact(r.amount) }));
    const cogsAccounts = (s.cogsAccounts || []).map((c) => ({ ...c, amount: toTgtExact(c.amount) }));
    const opexAccounts = (s.opexAccounts || []).map((o) => ({ ...o, amount: toTgtExact(o.amount) }));
    const totalRevenue = toTgtExact(s.totalRevenue || 0), totalCOGS = toTgtExact(s.totalCOGS || 0);
    const grossProfit = s.grossProfit !== undefined ? toTgtExact(s.grossProfit) : (totalRevenue - totalCOGS);
    const totalOPEX = toTgtExact(s.totalOPEX || 0);
    const totalExpenses = s.totalExpenses !== undefined ? toTgtExact(s.totalExpenses) : (totalCOGS + totalOPEX);
    const netProfit = s.netProfit !== undefined ? toTgtExact(s.netProfit) : (grossProfit - totalOPEX);
    return {
      revAccounts, totalRevenue, cogsAccounts, totalCOGS, grossProfit,
      grossMarginPct: totalRevenue > 0 ? (grossProfit / totalRevenue) * 100 : 0,
      opexAccounts, totalOPEX, totalExpenses, netProfit,
      netMarginPct: totalRevenue > 0 ? (netProfit / totalRevenue) * 100 : 0,
    };
  }, [serverIS, toTgtExact]);

  const balanceSheetData = useMemo(() => {
    const s = serverBS || {};
    const currentAssets = (s.currentAssets || []).map((a) => ({ ...a, amount: toTgtExact(a.amount) }));
    const fixedAssets = (s.fixedAssets || []).map((f) => ({ ...f, amount: toTgtExact(f.amount) }));
    const totalCurrentAssets = s.totalCurrentAssets !== undefined ? toTgtExact(s.totalCurrentAssets) : currentAssets.reduce((acc, a) => acc + a.amount, 0);
    const totalFixedAssets = s.totalFixedAssets !== undefined ? toTgtExact(s.totalFixedAssets) : fixedAssets.reduce((acc, a) => acc + a.amount, 0);
    const totalAssets = s.totalAssets !== undefined ? toTgtExact(s.totalAssets) : (totalCurrentAssets + totalFixedAssets);
    const currentLiabilities = (s.currentLiabilities || []).map((l) => ({ ...l, amount: toTgtExact(l.amount) }));
    const totalLiabilities = s.totalLiabilities !== undefined ? toTgtExact(s.totalLiabilities) : currentLiabilities.reduce((acc, l) => acc + l.amount, 0);
    const equityAccounts = (s.equityAccounts || []).map((e) => ({ ...e, amount: toTgtExact(e.amount) }));
    const totalEquityAccounts = s.totalEquityAccounts !== undefined ? toTgtExact(s.totalEquityAccounts) : equityAccounts.reduce((acc, e) => acc + e.amount, 0);
    const periodProfit = s.periodProfit !== undefined ? toTgtExact(s.periodProfit) : pnlData.netProfit;
    const totalEquity = s.totalEquity !== undefined ? toTgtExact(s.totalEquity) : (totalEquityAccounts + periodProfit);
    const totalLiabilitiesAndEquity = s.totalLiabilitiesAndEquity !== undefined ? toTgtExact(s.totalLiabilitiesAndEquity) : (totalLiabilities + totalEquity);
    const diff = Math.round(Math.abs(totalAssets - totalLiabilitiesAndEquity) * 100) / 100;
    return { currentAssets, totalCurrentAssets, fixedAssets, totalFixedAssets, totalAssets, currentLiabilities, totalLiabilities, equityAccounts, totalEquityAccounts, periodProfit, totalEquity, totalLiabilitiesAndEquity, isBalanced: diff < 0.05, diff };
  }, [serverBS, pnlData.netProfit, toTgtExact]);

  const trialBalanceData = useMemo(() => {
    const rawTB = serverTB || { rows: [] };
    const rows = (rawTB.rows || []).map((r) => ({
      ...r,
      opening_target: toTgtExact(r.opening_balance_base || 0),
      total_debit_target: toTgtExact(r.total_debit_base || 0),
      total_credit_target: toTgtExact(r.total_credit_base || 0),
      debit_balance_target: toTgtExact(r.debit_balance_base || 0),
      credit_balance_target: toTgtExact(r.credit_balance_base || 0),
    }));
    const hasSrv = rawTB.grand_total_debit !== undefined && rawTB.grand_total_credit !== undefined;
    const grandOpening = hasSrv ? toTgtExact(rawTB.grand_total_opening || 0) : rows.reduce((s, r) => s + r.opening_target, 0);
    const grandDebit = hasSrv ? toTgtExact(rawTB.grand_total_debit || 0) : rows.reduce((s, r) => s + r.total_debit_target, 0);
    const grandCredit = hasSrv ? toTgtExact(rawTB.grand_total_credit || 0) : rows.reduce((s, r) => s + r.total_credit_target, 0);
    const grandDebitBal = hasSrv ? toTgtExact(rawTB.grand_total_debit_balance || 0) : rows.reduce((s, r) => s + r.debit_balance_target, 0);
    const grandCreditBal = hasSrv ? toTgtExact(rawTB.grand_total_credit_balance || 0) : rows.reduce((s, r) => s + r.credit_balance_target, 0);
    return { rows, grandOpening, grandDebit, grandCredit, grandDebitBal, grandCreditBal, isBalanced: Math.abs(grandDebit - grandCredit) < 0.05 && Math.abs(grandDebitBal - grandCreditBal) < 0.05 };
  }, [serverTB, toTgtExact]);

  const cashFlowData = useMemo(() => {
    const s = serverCF || {};
    const mapAct = (arr) => (arr || []).map((x) => ({ ...x, amount: toTgtExact(x.amount || 0) }));
    return { ...s, openingCash: toTgtExact(s.openingCash || 0), netOperatingCash: toTgtExact(s.netOperatingCash || 0), netInvestingCash: toTgtExact(s.netInvestingCash || 0), netFinancingCash: toTgtExact(s.netFinancingCash || 0), netCashFlow: toTgtExact(s.netCashFlow || 0), closingCash: toTgtExact(s.closingCash || 0), balanceSheetCash: toTgtExact(s.balanceSheetCash || 0), diff: toTgtExact(s.diff || 0), operatingActivities: mapAct(s.operatingActivities), investingActivities: mapAct(s.investingActivities), financingActivities: mapAct(s.financingActivities) };
  }, [serverCF, toTgtExact]);

  const generalLedgerRows = useMemo(() => (serverGL || []).map((r) => ({
    ...r,
    debit_target: toTgtExact(r.debit_base || 0),
    credit_target: toTgtExact(r.credit_base || 0),
    running_target: toTgtExact(r.running_balance_base !== undefined ? r.running_balance_base : (r.running_target || 0)),
  })), [serverGL, toTgtExact]);

  const cashBankReconciliation = useMemo(() => {
    const cashAccs = filterCashBankAccounts(accounts, cleanCode, getAccountCategory);
    return buildCashBankReconciliation(cashAccs, trialBalanceData?.rows || [], liveAccountsMap, targetCode, cleanCode);
  }, [accounts, trialBalanceData, liveAccountsMap, targetCode]);

  const statementData = useMemo(() => {
    if (statementType === 'customer') {
      return (customers || []).filter((c) => !selectedPartyId || String(c.id || c.name) === String(selectedPartyId)).map((cust) => {
        const cOrders = (orders || []).filter((o) => (String(o.customer_id || o.customer_name || o.client_name) === String(cust.id) || String(o.customer_name) === String(cust.name)) && isInDateRange(o.order_date || o.date || o.created_at));
        const cVouchers = (vouchers || []).filter((v) => (v.v_type === 'سند قبض' || v.voucher_type === 'سند قبض' || v.payment_type === 'Receipt') && (String(v.party || v.party_name) === String(cust.name) || String(v.customer_id) === String(cust.id)) && isInDateRange(v.date || v.voucher_date || v.created_at));
        const totSales = cOrders.reduce((s, o) => s + toReportAmount(o.total || o.total_amount, o.currency, o.exchange_rate), 0);
        const totPaid = cVouchers.reduce((s, v) => s + toReportAmount(v.amount, v.currency, v.exchange_rate), 0);
        return { id: cust.id, name: cust.name, phone: cust.phone || '—', ordersCount: cOrders.length, totalSales: totSales, totalPaid: totPaid, balanceDue: Math.max(0, totSales - totPaid) };
      });
    }
    const supMap = {};
    (purchases || []).forEach((p) => { const n = String(p.supplier || p.supplier_name || p.vendor_name || '').trim(); if (n && !supMap[n]) supMap[n] = { id: p.supplier_id || n, name: n, phone: p.supplier_phone || p.phone || '—' }; });
    (vouchers || []).forEach((v) => { const isPay = v.v_type === 'سند صرف' || v.voucher_type === 'سند صرف' || v.payment_type === 'Payment', p = String(v.party || v.party_name || '').trim(); if (isPay && p && !supMap[p]) supMap[p] = { id: v.supplier_id || p, name: p, phone: '—' }; });
    return Object.values(supMap).filter((s) => !selectedPartyId || s.name === selectedPartyId || s.id === selectedPartyId).map((sup) => {
      const sPurchases = (purchases || []).filter((p) => (String(p.supplier || p.supplier_name || p.vendor_name || '').trim() === sup.name || (sup.id && String(p.supplier_id || '') === sup.id)) && isInDateRange(p.invoice_date || p.date || p.created_at));
      const sVouchers = (vouchers || []).filter((v) => (v.v_type === 'سند صرف' || v.voucher_type === 'سند صرف' || v.payment_type === 'Payment') && (String(v.party || v.party_name || '').includes(sup.name) || (sup.id && String(v.supplier_id || '') === sup.id)) && isInDateRange(v.date || v.voucher_date || v.created_at));
      let cashPur = 0, credPur = 0, totPur = 0;
      sPurchases.forEach((p) => { const amt = toReportAmount(p.total || p.amount || p.total_amount, p.currency, p.exchange_rate); totPur += amt; if (String(p.payment_method || '').includes('آجل')) credPur += amt; else cashPur += amt; });
      const vPaid = sVouchers.reduce((s, v) => s + toReportAmount(v.amount, v.currency, v.exchange_rate), 0), totPaid = cashPur + vPaid;
      return { id: sup.id, name: sup.name, phone: sup.phone, purchasesCount: sPurchases.length, totalPurchases: totPur, cashPurchases: cashPur, creditPurchases: credPur, vouchersPaid: vPaid, totalPaid: totPaid, balanceDue: Math.max(0, totPur - totPaid), advancePaid: Math.max(0, totPaid - totPur) };
    });
  }, [statementType, selectedPartyId, customers, purchases, orders, vouchers, toReportAmount, isInDateRange]);

  const dailySalesData = useMemo(() => computeDailySalesData(orders, dateRange, toReportAmount, isInDateRange), [orders, dateRange, toReportAmount, isInDateRange]);
  const modelProfitabilityData = useMemo(() => computeModelProfitabilityData(products, orders), [products, orders]);
  const productionStats = useMemo(() => computeProductionStats(orders), [orders]);
  const inventoryStats = useMemo(() => computeInventoryStats(inventory), [inventory]);

  return {
    activeTab, setActiveTab, financialSubTab, setFinancialSubTab, periodPreset, setPeriodPreset, dateRange, setDateRange,
    reportCurrency, setReportCurrency, selectedLedgerAcc, setSelectedLedgerAcc, statementType, setStatementType, selectedPartyId, setSelectedPartyId,
    targetCode, toReportAmount, fmtMoney, filteredJournal, liveAccountsMap, pnlData, balanceSheetData, trialBalanceData,
    generalLedgerRows, cashBankReconciliation, statementData, cashFlowData, isCFLoading, dailySalesData, modelProfitabilityData, productionStats, inventoryStats, isTBLoading, isGLLoading,
  };
}

export default useReportsData;
