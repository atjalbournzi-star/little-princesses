import React, { useState, useEffect, useMemo } from 'react';
import { CurrencyService } from '../../services/currencyService.js';

let _cachedAccounts = null;
let _pendingFetch = null;

function loadPostableAccounts() {
  if (_cachedAccounts) return Promise.resolve(_cachedAccounts);
  if (!_pendingFetch) {
    _pendingFetch = fetch('/api/accounts?is_postable=true&is_active=true')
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
  className = '',
  placeholder = '-- اختر الصندوق / البنك --',
}) {
  const [accounts, setAccounts] = useState(_cachedAccounts || []);

  useEffect(() => {
    let active = true;
    loadPostableAccounts().then((list) => { if (active && list.length) setAccounts(list); });
    return () => { active = false; };
  }, []);

  const currCode = CurrencyService ? CurrencyService.normalizeCode(currency || 'YER') : 'YER';

  const filtered = useMemo(() => {
    const postable = (accounts || []).filter((a) => a && a.is_postable !== false && a.is_active !== false && !a.is_group);
    const pm = String(paymentMethod || '').toLowerCase();
    const wantBank = mode === 'bank' || (mode === 'auto' && ['بنك', 'حوالة', 'تحويل', 'كريمي', 'شبك', 'مدى', 'بطاق', 'محفظ', 'إلكترون', 'الكترون', 'bank', 'card'].some((k) => pm.includes(k)));
    const wantCash = mode === 'cash' || (mode === 'auto' && !wantBank);
    const list = postable.filter((a) => {
      const code = String(a.account_code || a.code || '');
      const cat = String(a.account_category || a.category || '').toLowerCase();
      const name = String(a.account_name || a.name || '');
      if (wantBank) return cat.includes('bank') || code.startsWith('102') || name.includes('بنك') || name.includes('كريمي') || name.includes('محفظ');
      if (wantCash) return cat.includes('cash') || code.startsWith('101') || name.includes('صندوق') || name.includes('خزين');
      return code.startsWith('101') || code.startsWith('102');
    });
    const currMatch = list.filter((a) => String(a.currency || '').toUpperCase() === currCode);
    return currMatch.length ? currMatch : (list.length ? list : postable);
  }, [accounts, paymentMethod, currCode, mode]);

  useEffect(() => {
    if (filtered.length > 0 && (!value || !filtered.some((a) => (a.id || a.account_code) === value))) {
      onChange && onChange(filtered[0].id || filtered[0].account_code);
    }
  }, [filtered, value, onChange]);

  return (
    <select value={value || ''} onChange={(e) => onChange && onChange(e.target.value)} className={className}>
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
