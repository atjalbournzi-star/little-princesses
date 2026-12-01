// useCurrency.js — Global Currency State Hook (ES Module)

import { useState, useEffect } from 'react';

const CURRENCY_STORAGE_KEY = 'erp_system_currency';
const CURRENCY_CHANGE_EVENT = 'erp:currencyChanged';

export const SYSTEM_CURRENCY_OPTIONS = [
  { code: 'YER', symbol: '﷼', label: 'ريال يمني', display: 'YER ﷼', is_base: true },
  { code: 'SAR', symbol: '﷼', label: 'ريال سعودي', display: 'SAR ﷼', is_base: false },
  { code: 'USD', symbol: '$', label: 'دولار أمريكي', display: 'USD $', is_base: false },
];

export function getStoredCurrency() {
  try {
    const stored = localStorage.getItem(CURRENCY_STORAGE_KEY);
    if (stored) {
      const found = SYSTEM_CURRENCY_OPTIONS.find((c) => c.code === stored);
      if (found) return found;
    }
  } catch (e) {}
  return SYSTEM_CURRENCY_OPTIONS[0];
}

export function setStoredCurrency(code) {
  try {
    localStorage.setItem(CURRENCY_STORAGE_KEY, code);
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
