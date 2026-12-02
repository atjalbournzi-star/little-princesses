// marketingFormatters.js — Zero-Float Safe Numeric & Decimal-String Parsers

export function toNum(val, fallback = 0) {
  if (val === null || val === undefined || val === '') return fallback;
  const n = Number(val);
  return Number.isFinite(n) ? n : fallback;
}

export function fmtNum(val, maxFractionDigits = 0) {
  const n = toNum(val, 0);
  return n.toLocaleString('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: maxFractionDigits,
  });
}

export function fmtDec(val, digits = 2) {
  const n = toNum(val, 0);
  return n.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}
