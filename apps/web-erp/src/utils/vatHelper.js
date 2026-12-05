// vatHelper.js  Shared Multi-Rate VAT Options & Proportional Tax Calculator (Mirrors pg_vat.py)

export const VAT_OPTIONS = [
  { value: 'EXEMPT', label: 'معفى (0%)', short: 'معفى 0%', rate: 0 },
  { value: 'STANDARD', label: 'خاضع (15%)', short: 'VAT 15%', rate: 0.15 },
  { value: 'ZERO_RATED', label: 'صفري (0%)', short: 'صفري 0%', rate: 0 },
];

export function normalizeVatCategory(cat) {
  const k = String(cat || 'EXEMPT').trim().toUpperCase();
  if (k === 'STANDARD' || k === 'ZERO_RATED' || k === 'EXEMPT') return k;
  return 'EXEMPT';
}

export function vatRateFor(cat) {
  return normalizeVatCategory(cat) === 'STANDARD' ? 0.15 : 0;
}

export function vatShortLabel(cat) {
  const norm = normalizeVatCategory(cat);
  const found = VAT_OPTIONS.find((o) => o.value === norm);
  return found ? found.short : 'معفى 0%';
}

export function calcLinesVat(items = [], invoiceDiscount = 0, getLineTotal = (i) => Number(i?.total || i?.total_price || 0)) {
  const list = Array.isArray(items) ? items : [];
  const weights = list.map((it) => Math.max(0, Number(getLineTotal(it)) || 0));
  const sumW = weights.reduce((a, b) => a + b, 0);
  const disc = Math.max(0, Number(invoiceDiscount) || 0);
  let totalVat = 0;
  const lineVats = list.map((it, idx) => {
    const share = (disc > 0 && sumW > 0) ? (disc * (weights[idx] / sumW)) : 0;
    const taxable = Math.max(0, weights[idx] - share);
    const rate = vatRateFor(it?.tax_category || it?.vat_category);
    const vat = rate > 0 ? Number((taxable * rate).toFixed(4)) : 0;
    totalVat += vat;
    return vat;
  });
  return { totalVat: Number(totalVat.toFixed(4)), lineVats };
}

export default { VAT_OPTIONS, normalizeVatCategory, vatRateFor, vatShortLabel, calcLinesVat };