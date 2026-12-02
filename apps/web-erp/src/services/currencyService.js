// currencyService.js — Central Multi-Currency Engine Facade (ES Module)

import { CurrencyRates } from './currency/currencyRates.js';
import { CurrencyConverter } from './currency/currencyConverter.js';

export const CurrencyService = {
  get BASE_CURRENCY() {
    return CurrencyRates.BASE_CURRENCY;
  },
  getActiveCurrencyCode: () => {
    try {
      return (typeof localStorage !== 'undefined' && localStorage.getItem(CurrencyRates.STORAGE_KEY_ACTIVE_CURRENCY)) || CurrencyRates.BASE_CURRENCY;
    } catch (e) {
      return CurrencyRates.BASE_CURRENCY;
    }
  },
  getActiveCurrencyDef: (curr) => {
    const code = curr ? CurrencyConverter.normalizeCode(curr) : CurrencyService.getActiveCurrencyCode();
    return CurrencyConverter.getCurrencyDef(code);
  },
  normalizeCode: (curr) => CurrencyConverter.normalizeCode(curr),
  getCurrencyDef: (curr) => CurrencyConverter.getCurrencyDef(curr),
  getSupportedCurrencies: () => (CurrencyRates.DEFINITIONS || []).map((c) => ({ ...c, rate: CurrencyConverter.getRate(c.code) })),
  getRate: (curr) => CurrencyConverter.getRate(curr),
  setRate: (curr, newRate) => {
    const code = CurrencyConverter.normalizeCode(curr);
    if (code === CurrencyRates.BASE_CURRENCY) return 1.0;
    const numRate = parseFloat(newRate);
    if (isNaN(numRate) || numRate <= 0) throw new Error('سعر الصرف يجب أن يكون رقماً موجباً أكبر من الصفر');
    CurrencyRates.currentRates[code] = Number(numRate.toFixed(4));
    CurrencyRates.saveStoredRates(CurrencyRates.currentRates);
    return CurrencyRates.currentRates[code];
  },
  getAllRates: () => ({ ...CurrencyRates.currentRates, YER: 1.0 }),
  toBase: (amount, fromCurr, customRate) => CurrencyConverter.toBase(amount, fromCurr, customRate),
  fromBase: (baseAmount, targetCurr, customRate, keepPrecision) => CurrencyConverter.fromBase(baseAmount, targetCurr, customRate, keepPrecision),
  convert: (amount, fromCurr, toCurr, fromRate, toRate) => CurrencyConverter.convert(amount, fromCurr, toCurr, fromRate, toRate),
  calculateExchangeDiff: (foreignAmount, originalRate, settlementRate) => CurrencyConverter.calculateExchangeDiff(foreignAmount, originalRate, settlementRate),
  format: (amount, curr, decimals) => CurrencyConverter.format(amount, curr, decimals),
  formatDual: (amount, curr, customRate) => CurrencyConverter.formatDual(amount, curr, customRate),
};

export default CurrencyService;
