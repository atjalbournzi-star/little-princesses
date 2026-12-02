// useCurrency.js — Global Currency State Hook (ES Module)

import { useState, useEffect } from 'react';
import { DEFINITIONS, STORAGE_KEY_ACTIVE_CURRENCY } from '../services/currency/currencyRates.js';

const CURRENCY_CHANGE_EVENT = 'erp:currencyChanged';

export const SYSTEM_CURRENCY_OPTIONS = DEFINITIONS.map((d) => ({
  code: d.code,
  symbol: d.symbol,
  label: d.name,
  display: `${d.code} ${d.symbol}`.trim(),
  is_base: Boolean(d.is_base),
}));

export function getStoredCurrency() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY_ACTIVE_CURRENCY);
    if (stored) {
      const found = SYSTEM_CURRENCY_OPTIONS.find((c) => c.code === stored);
      if (found) return found;
    }
  } catch (e) {}
  return SYSTEM_CURRENCY_OPTIONS[0];
}

export function setStoredCurrency(code) {
  try {
    localStorage.setItem(STORAGE_KEY_ACTIVE_CURRENCY, code);
    window.dispatchEvent(new CustomEvent(CURRENCY_CHANGE_EVENT, { detail: { code } }));
  } catch (e) {}
}

export function useCurrency() {
  const [currency, setCurrency] = useState(getStoredCurrency);

  useEffect(() => {
    const handleChange = (e) => {
      const code = e.detail?.code;
      const found = SYSTEM_CURRENCY_OPTIONS.find((c) => c.code === code);
      if (found) setCurrency(found);
    };
    window.addEventListener(CURRENCY_CHANGE_EVENT, handleChange);
    return () => window.removeEventListener(CURRENCY_CHANGE_EVENT, handleChange);
  }, []);

  function updateCurrency(code) {
    const found = SYSTEM_CURRENCY_OPTIONS.find((c) => c.code === code);
    if (found) {
      setCurrency(found);
      setStoredCurrency(code);
    }
  }

  return { currency, updateCurrency, SYSTEM_CURRENCY_OPTIONS };
}

export default useCurrency;
