// currencyConverter.js — Conversion Logic, Exchange Diff & Formatter (ES Module)

import { BASE_CURRENCY, DEFINITIONS, currentRates } from './currencyRates.js';

export function normalizeCode(curr) {
  const base = BASE_CURRENCY || 'YER';
  if (!curr) return base;
  if (typeof curr === 'object') return curr.code || curr.currency || curr.value || base;
  const str = String(curr).trim().toUpperCase();
  if (str.includes('SAR') || str.includes('سعودي')) return 'SAR';
  if (str.includes('USD') || str.includes('$') || str.includes('دولار')) return 'USD';
  if (str.includes('YER') || str.includes('يمني')) return 'YER';
  return str.slice(0, 3) || base;
}

export function getCurrencyDef(curr) {
  const defs = DEFINITIONS || [];
  const code = normalizeCode(curr);
  return defs.find((c) => c.code === code) || defs[0] || { code: 'YER', symbol: '﷼', decimals: 0, display: 'YER' };
}

export function getRate(curr) {
  const base = BASE_CURRENCY || 'YER';
  const code = normalizeCode(curr);
  if (code === base) return 1.0;
  const rate = currentRates?.[code];
  if (rate && Number(rate) > 0) return Number(rate);
  const def = getCurrencyDef(code);
  return def ? def.default_rate : 1.0;
}

export function toBase(amount, fromCurr, customRate) {
  const base = BASE_CURRENCY || 'YER';
  const num = parseFloat(amount) || 0;
  const code = normalizeCode(fromCurr);
  const rate = customRate && Number(customRate) > 0 ? Number(customRate) : getRate(code);
  const baseAmount = Math.round((code === base ? num : num * rate) * 100) / 100;
  return { original_amount: num, currency: code, exchange_rate: rate, base_amount: baseAmount, rate_date: new Date().toISOString() };
}

export function fromBase(baseAmount, targetCurr, customRate, keepPrecision) {
  const base = BASE_CURRENCY || 'YER';
  const num = parseFloat(baseAmount) || 0;
  const code = normalizeCode(targetCurr);
  const rate = customRate && Number(customRate) > 0 ? Number(customRate) : getRate(code);
  const converted = code === base ? num : (rate > 0 ? num / rate : 0);
  if (keepPrecision) return Math.round(converted * 10000) / 10000;
  const def = getCurrencyDef(code);
  const decimals = code === base ? Math.max(def ? def.decimals : 2, 2) : (def ? def.decimals : 2);
  const factor = Math.pow(10, decimals);
  return Math.round(converted * factor) / factor;
}

export function convert(amount, fromCurr, toCurr, fromRate, toRate) {
  const base = BASE_CURRENCY || 'YER';
  const fromCode = normalizeCode(fromCurr);
  const toCode = normalizeCode(toCurr);
  const num = parseFloat(amount) || 0;
  if (fromCode === toCode) return num;
  const rFrom = fromCode === base ? 1.0 : (fromRate && Number(fromRate) > 0 ? Number(fromRate) : getRate(fromCode));
  const baseAmount = fromCode === base ? num : num * rFrom;
  const rTo = toCode === base ? 1.0 : (toRate && Number(toRate) > 0 ? Number(toRate) : getRate(toCode));
  const converted = toCode === base ? baseAmount : (rTo > 0 ? baseAmount / rTo : 0);
  const def = getCurrencyDef(toCode);
  const factor = Math.pow(10, def ? def.decimals : 2);
  return Math.round(converted * factor) / factor;
}

export function calculateExchangeDiff(foreignAmount, originalRate, settlementRate) {
  const amount = parseFloat(foreignAmount) || 0;
  const origR = parseFloat(originalRate) || 0;
  const settR = parseFloat(settlementRate) || 0;
  const origBase = amount * origR;
  const settBase = amount * settR;
  const diff = settBase - origBase;
  return {
    foreign_amount: amount,
    original_rate: origR,
    settlement_rate: settR,
    original_base_amount: Math.round(origBase * 100) / 100,
    settlement_base_amount: Math.round(settBase * 100) / 100,
    diff_amount: Math.round(diff * 100) / 100,
    is_gain: diff > 0,
    is_loss: diff < 0,
  };
}

export function format(amount, curr, decimals) {
  let num = parseFloat(amount);
  if (isNaN(num)) num = 0;
  const def = getCurrencyDef(curr);
  const dec = decimals !== undefined ? decimals : def.decimals;
  const formattedNum = num.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return `${formattedNum} ${def.display}`;
}

export function formatDual(amount, curr, customRate) {
  const base = BASE_CURRENCY || 'YER';
  const code = normalizeCode(curr);
  const num = parseFloat(amount) || 0;
  if (code === base) return format(num, 'YER');
  const baseObj = toBase(num, code, customRate);
  return `${format(num, code)} (${format(baseObj.base_amount, 'YER')})`;
}

export const CurrencyConverter = {
  normalizeCode, getCurrencyDef, getRate, toBase, fromBase, convert, calculateExchangeDiff, format, formatDual,
};
export default CurrencyConverter;
