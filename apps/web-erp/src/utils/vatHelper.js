// vatHelper.js - Multi-Rate VAT Helper (Consumes SSOT @contracts/erp_contracts.json)

import contracts from '@contracts/erp_contracts.json';

export const VAT_OPTIONS = contracts.vat.categories;
export const VAT_REPORT_ORDER = Object.freeze(['STANDARD', 'ZERO_RATED', 'EXEMPT']);
export const VAT_BOX_LABELS = Object.freeze({
  STANDARD: 'خاضع للنسبة القياسية (15%)',
  ZERO_RATED: 'خاضع للنسبة الصفرية (0% - Zero-Rated)',
  EXEMPT: 'معفى من الضريبة (0% - Exempt)',
});
const STANDARD_RATE = Number(contracts.vat.standard_rate_num ?? 0.15);

export function normalizeVatCategory(cat) {
  const k = String(cat || 'EXEMPT').trim().toUpperCase();
  return contracts.vat.aliases[k] || 'EXEMPT';
}

export function vatRateFor(cat) {
  return normalizeVatCategory(cat) === 'STANDARD' ? STANDARD_RATE : 0;
}

export function vatShortLabel(cat) {
  const norm = normalizeVatCategory(cat);
  const found = VAT_OPTIONS.find((o) => o.value === norm);
  return found ? found.short : VAT_OPTIONS[0].short;
}

export function allocateExact(total, weights = [], decimals = 4) {
  const list = Array.isArray(weights) ? weights : [];
  if (!list.length) return [];
  const scale = 10 ** decimals;
  const totUnits = Math.round((Math.max(0, Number(total) || 0) + 1e-12) * scale);
  let wList = list.map((w) => Math.max(0, Number(w) || 0));
  let wSum = wList.reduce((acc, w) => acc + w, 0);
  if (wSum <= 0) {
    wList = list.map(() => 1);
    wSum = wList.length;
  }
  const shares = wList.map((w) => Math.round(((totUnits * w) / wSum) + 1e-12));
  const diff = totUnits - shares.reduce((acc, s) => acc + s, 0);
  if (diff !== 0) {
    for (let idx = shares.length - 1; idx >= 0; idx -= 1) {
      if (wList[idx] > 0) {
        shares[idx] += diff;
        break;
      }
    }
  }
  return shares.map((u) => Number((u / scale).toFixed(decimals)));
}

export function calcLinesVat(items = [], invoiceDiscount = 0, getLineTotal = (i) => Number(i?.total || i?.total_price || 0)) {
  const list = Array.isArray(items) ? items : [];
  const weights = list.map((it) => Math.max(0, Number(getLineTotal(it)) || 0));
  const sumW = weights.reduce((a, b) => a + b, 0);
  const disc = Math.max(0, Number(invoiceDiscount) || 0);
  const discShares = (disc > 0 && sumW > 0) ? allocateExact(disc, weights, 4) : list.map(() => 0);
  let totalVat = 0;
  const lineVats = list.map((it, idx) => {
    const taxable = Math.max(0, Number((weights[idx] - discShares[idx]).toFixed(4)));
    const rate = vatRateFor(it?.tax_category || it?.vat_category);
    const vat = rate > 0 ? Number((taxable * rate).toFixed(4)) : 0;
    totalVat += vat;
    return vat;
  });
  return { totalVat: Number(totalVat.toFixed(4)), lineVats };
}

export default {
  VAT_OPTIONS,
  VAT_REPORT_ORDER,
  VAT_BOX_LABELS,
  normalizeVatCategory,
  vatRateFor,
  vatShortLabel,
  allocateExact,
  calcLinesVat,
};
