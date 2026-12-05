import { apiFetch } from '../api/apiClient.js';
// currencyRates.js — Currency Definitions & Server Sync Engine (ES Module)

const STORAGE_KEY_RATES = 'erp_exchange_rates_v1';
export const STORAGE_KEY_ACTIVE_CURRENCY = 'erp_system_currency';
export const EVENT_RATES_CHANGED = 'erp:exchangeRatesChanged';
export const BASE_CURRENCY = 'YER';

export const DEFINITIONS = [
  { code: 'YER', symbol: '﷼', name: 'ريال يمني', name_en: 'Yemeni Rial', display: 'YER', is_base: true, decimals: 0, default_rate: 1.0, status: 'active' },
  { code: 'SAR', symbol: '﷼', name: 'ريال سعودي', name_en: 'Saudi Riyal', display: 'SAR', is_base: false, decimals: 2, default_rate: 142.0, status: 'active' },
  { code: 'USD', symbol: '$', name: 'دولار أمريكي', name_en: 'US Dollar', display: 'USD', is_base: false, decimals: 2, default_rate: 535.0, status: 'active' },
];

try { localStorage.removeItem(STORAGE_KEY_RATES); } catch (e) {}

export function loadStoredRates() {
  return { YER: 1.0, SAR: 142.0, USD: 535.0 };
}

export const currentRates = loadStoredRates();

export function saveStoredRates(rates) {
  try {
    rates.YER = 1.0;
    if (rates.SAR) currentRates.SAR = Number(rates.SAR);
    if (rates.USD) currentRates.USD = Number(rates.USD);
    window.dispatchEvent(new CustomEvent(EVENT_RATES_CHANGED, { detail: { rates: currentRates } }));
    if (typeof fetch === 'function') {
      apiFetch('/api/exchange-rates', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rates }),
      }).catch(() => {});
    }
  } catch (e) {
    console.warn('[CurrencyRates] Error saving rates:', e);
  }
}

export function syncRatesFromServer() {
  if (typeof window === 'undefined' || typeof fetch !== 'function') return Promise.resolve(currentRates);
  return apiFetch('/api/exchange-rates')
    .then((res) => res.json())
    .then((json) => {
      if (json && json.success && json.rates) {
        if (json.rates.SAR && Number(json.rates.SAR) > 0) currentRates.SAR = Number(json.rates.SAR);
        if (json.rates.USD && Number(json.rates.USD) > 0) currentRates.USD = Number(json.rates.USD);
        currentRates.YER = 1.0;
        window.dispatchEvent(new CustomEvent(EVENT_RATES_CHANGED, { detail: { rates: currentRates } }));
      }
      return currentRates;
    })
    .catch((err) => {
      console.warn('[CurrencyRates] Server rates sync error:', err);
      return currentRates;
    });
}

export const CurrencyRates = {
  BASE_CURRENCY, DEFINITIONS, currentRates, loadStoredRates, saveStoredRates, syncRatesFromServer, STORAGE_KEY_ACTIVE_CURRENCY,
};
export default CurrencyRates;
