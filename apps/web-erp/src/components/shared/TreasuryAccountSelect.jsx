import { apiFetch } from '../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo } from 'react';
import { CurrencyService } from '../../services/currencyService.js';

let _cachedAccounts = null;
let _pendingFetch = null;

function loadPostableAccounts() {
  if (_cachedAccounts) return Promise.resolve(_cachedAccounts);
  if (!_pendingFetch) {
    _pendingFetch = apiFetch('/api/accounts?is_postable=true&is_active=true')
      .then((r) => r.json())
      .then((d) => {
        const list = Array.isArray(d?.data) ? d.data : (Array.isArray(d) ? d : []);
        if (list.length) _cachedAccounts = list;
        return list;
      })
      .catch(() => [])
      .finally(() => { _pendingFetch = null; });
  }
  return _pendingFetch;
}

export function TreasuryAccountSelect({
  value = '',
  onChange,
  paymentMethod = 'نقد (كاش)',
  currency = 'YER',
  mode = 'auto',
  required = false,
  className = '',
  placeholder = '-- اختر الصندوق / البنك --',
}) {
  const [accounts, setAccounts] = useState(_cachedAccounts || []);

  useEffect(() => {
    let active = true;
    loadPostableAccounts().then((list) => { if (active && list.length) setAccounts(list); });
    return () => { active = false; };
  }, []);

  const allCurr = String(currency || '').toUpperCase() === 'ALL';
  const currCode = CurrencyService ? CurrencyService.normalizeCode(allCurr ? 'YER' : (currency || 'YER')) : 'YER';

  const filtered = useMemo(() => {
    const postable = (accounts || []).filter((a) => a && a.is_postable !== false && a.is_active !== false && !a.is_group);
    const pm = String(paymentMethod || '').toLowerCase();
    const wantBank = mode === 'bank' || (mode === 'auto' && ['بنك', 'حوالة', 'تحويل', 'كريمي', 'شبك', 'مدى', 'بطاق', 'محفظ', 'إلكترون', 'الكترون', 'bank', 'card'].some((k) => pm.includes(k)));
    const wantCash = mode === 'cash' || (mode === 'auto' && !wantBank);
    const list = postable.filter((a) => {
      const code = String(a.account_code || a.code || '');
      const cat = String(a.account_category || a.category || '').toLowerCase();
      const name = String(a.account_name || a.name || '');
      const isBank = cat.includes('bank') || code.startsWith('102') || name.includes('بنك') || name.includes('كريمي') || name.includes('محفظ');
      const isCash = cat.includes('cash') || code.startsWith('101') || name.includes('صندوق') || name.includes('خزين');
      if (mode === 'all') return isCash || isBank;
      if (wantBank) return isBank;
      if (wantCash) return isCash;
      return isCash || isBank;
    });
    const currMatch = allCurr ? list : list.filter((a) => String(a.currency || '').toUpperCase() === currCode);
    return currMatch.length ? currMatch : (list.length ? list : postable);
  }, [accounts, paymentMethod, currCode, allCurr, mode]);

  useEffect(() => {
    if (!filtered.length) return;
    const v = String(value || '').trim();
    if (v && filtered.some((a) => (a.id || a.account_code) === v)) return;
    const legacy = v ? filtered.find((a) => {
      const c = String(a.account_code || a.code || '');
      return c && (v === c || v.startsWith(`${c} `) || v.startsWith(`${c}-`));
    }) : null;
    const pick = legacy || filtered[0];
    onChange && onChange(pick.id || pick.account_code);
  }, [filtered, value, onChange]);

  return (
    <select required={required} value={value || ''} onChange={(e) => onChange && onChange(e.target.value)} className={className}>
      {!filtered.length && <option value="">{placeholder}</option>}
      {filtered.map((a) => {
        const id = a.id || a.account_code || a.code;
        const code = a.account_code || a.code || '';
        const name = a.account_name || a.name || id;
        return <option key={id} value={id}>{code ? `${code} - ` : ''}{name}{a.currency ? ` (${a.currency})` : ''}</option>;
      })}
    </select>
  );
}

export default TreasuryAccountSelect;
