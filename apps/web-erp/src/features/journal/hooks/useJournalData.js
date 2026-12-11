// useJournalData.js — Server-sourced General Ledger & Trial Balance hook (Single Source of Truth)

import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useEffect, useMemo } from 'react';
import { getLocalTodayIso } from '../../../config/constants.js';

export function useJournalData({ accounts }) {
  const [ledgerAccount, setLedgerAccount] = useState('ALL');
  const [ledgerDateRange, setLedgerDateRange] = useState({ start: '', end: getLocalTodayIso() });
  const [ledgerSearch, setLedgerSearch] = useState('');
  const [serverLedgerRows, setServerLedgerRows] = useState([]);
  const [isLedgerLoading, setIsLedgerLoading] = useState(false);
  const [serverTrialBalance, setServerTrialBalance] = useState({
    rows: [], grand_total_debit: 0, grand_total_credit: 0, is_balanced: true, diff: 0,
  });
  const [isTrialLoading, setIsTrialLoading] = useState(false);

  const postingAccounts = useMemo(
    () => (accounts || []).filter((a) => Number(a.is_group) !== 1 && Number(a.is_active) !== 0),
    [accounts]
  );

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 25000);

    const fetchLedger = async () => {
      setIsLedgerLoading(true);
      try {
        const qAcc = ledgerAccount && ledgerAccount !== 'ALL' ? encodeURIComponent(ledgerAccount) : '';
        const qStart = ledgerDateRange.start ? `&start_date=${encodeURIComponent(ledgerDateRange.start)}` : '';
        const qEnd = ledgerDateRange.end ? `&end_date=${encodeURIComponent(ledgerDateRange.end)}` : '';
        const res = await apiFetch(`/api/reports/general-ledger?account=${qAcc}${qStart}${qEnd}`, {
          signal: controller.signal,
        }).then((r) => r.json());
        if (active && res?.success && res.data) {
          setServerLedgerRows(Array.isArray(res.data.rows) ? res.data.rows : []);
        }
      } catch (err) {
        if (err.name !== 'AbortError') console.warn('Server ledger fetch warning:', err);
      } finally {
        clearTimeout(timeoutId);
        if (active) setIsLedgerLoading(false);
      }
    };
    fetchLedger();
    return () => {
      active = false;
      clearTimeout(timeoutId);
      controller.abort();
    };
  }, [ledgerAccount, ledgerDateRange]);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 25000);

    const fetchTB = async () => {
      setIsTrialLoading(true);
      try {
        const qStart = ledgerDateRange.start ? `?start_date=${encodeURIComponent(ledgerDateRange.start)}` : '';
        const qEnd = ledgerDateRange.end ? `${qStart ? '&' : '?'}end_date=${encodeURIComponent(ledgerDateRange.end)}` : '';
        const res = await apiFetch(`/api/reports/trial-balance${qStart}${qEnd}`, {
          signal: controller.signal,
        }).then((r) => r.json());
        if (active && res?.success && res.data) {
          setServerTrialBalance(res.data);
        }
      } catch (err) {
        if (err.name !== 'AbortError') console.warn('Server TB fetch warning:', err);
      } finally {
        clearTimeout(timeoutId);
        if (active) setIsTrialLoading(false);
      }
    };
    fetchTB();
    return () => {
      active = false;
      clearTimeout(timeoutId);
      controller.abort();
    };
  }, [ledgerDateRange]);

  const filteredLedgerRows = useMemo(() => {
    if (!ledgerSearch.trim()) return serverLedgerRows;
    const q = ledgerSearch.toLowerCase();
    return serverLedgerRows.filter((r) =>
      (r.entry_no && r.entry_no.toLowerCase().includes(q)) ||
      (r.account_name && r.account_name.toLowerCase().includes(q)) ||
      (r.account_code && String(r.account_code).toLowerCase().includes(q)) ||
      (r.notes && r.notes.toLowerCase().includes(q))
    );
  }, [serverLedgerRows, ledgerSearch]);

  const groupedLedgerAccounts = useMemo(() => {
    if (!filteredLedgerRows || filteredLedgerRows.length === 0) return [];
    const groups = {};
    filteredLedgerRows.forEach((r) => {
      const code = r.account_code || r.account_id || 'UNKNOWN';
      if (!groups[code]) {
        groups[code] = {
          account_code: code,
          account_name: r.account_name || code,
          account_nature: r.account_nature || 'debit',
          rows: [],
          final_balance_base: 0,
          final_balance_orig: 0,
          primary_currency: 'YER',
          has_foreign: false,
        };
      }
      groups[code].rows.push(r);
      groups[code].final_balance_base = r.running_balance_base !== undefined ? r.running_balance_base : (r.running_target || 0);
      groups[code].final_balance_orig = r.running_balance_orig !== undefined ? r.running_balance_orig : (r.running_balance_base || 0);
      const c = r.currency || 'YER';
      if (c && !String(c).includes('YER')) {
        groups[code].has_foreign = true;
        groups[code].primary_currency = c;
      }
    });
    return Object.values(groups);
  }, [filteredLedgerRows]);

  return {
    ledgerAccount, setLedgerAccount,
    ledgerDateRange, setLedgerDateRange,
    ledgerSearch, setLedgerSearch,
    postingAccounts,
    ledgerRows: serverLedgerRows,
    filteredLedgerRows,
    groupedLedgerAccounts,
    trialBalance: serverTrialBalance,
    isLedgerLoading,
    isTrialLoading,
  };
}

export default useJournalData;
