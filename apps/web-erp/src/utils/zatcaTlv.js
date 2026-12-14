// apps/web-erp/src/utils/zatcaTlv.js
// ZATCA Phase 1 (Fatoora) TLV Base64 QR Encoder/Decoder & Invoice Tax Breakdown

function fmtAmount(val) {
  const n = Number(val ?? 0);
  return Number.isFinite(n) ? n.toFixed(2) : '0.00';
}

function toBase64(bytes) {
  if (typeof Buffer !== 'undefined') {
    return Buffer.from(bytes).toString('base64');
  }
  let bin = '';
  for (let i = 0; i < bytes.length; i += 1) {
    bin += String.fromCharCode(bytes[i]);
  }
  return btoa(bin);
}

function fromBase64(b64) {
  if (typeof Buffer !== 'undefined') {
    return new Uint8Array(Buffer.from(b64, 'base64'));
  }
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

function tlvChunk(tag, value) {
  const raw = new TextEncoder().encode(String(value ?? '').trim()).slice(0, 255);
  const out = new Uint8Array(2 + raw.length);
  out[0] = tag;
  out[1] = raw.length;
  out.set(raw, 2);
  return out;
}

export function encodeZatcaTlv({ sellerName, vatNumber, timestampIso, totalWithVat, vatAmount }) {
  const parts = [
    tlvChunk(1, sellerName || ''),
    tlvChunk(2, vatNumber || ''),
    tlvChunk(3, timestampIso || ''),
    tlvChunk(4, fmtAmount(totalWithVat)),
    tlvChunk(5, fmtAmount(vatAmount)),
  ];
  const totalLen = parts.reduce((acc, p) => acc + p.length, 0);
  const merged = new Uint8Array(totalLen);
  let offset = 0;
  for (const p of parts) {
    merged.set(p, offset);
    offset += p.length;
  }
  return toBase64(merged);
}

export function decodeZatcaTlv(b64Payload) {
  const data = fromBase64(b64Payload || '');
  const dec = new TextDecoder('utf-8');
  const fields = {};
  let idx = 0;
  while (idx + 2 <= data.length) {
    const tag = data[idx];
    const len = data[idx + 1];
    idx += 2;
    fields[tag] = dec.decode(data.slice(idx, idx + len));
    idx += len;
  }
  return {
    sellerName: fields[1] || '',
    vatNumber: fields[2] || '',
    timestampIso: fields[3] || '',
    totalWithVat: fields[4] || '',
    vatAmount: fields[5] || '',
  };
}

export function buildInvoiceTimestamp(order, fallbackDate) {
  const raw = order?.created_at || order?.order_timestamp || order?.order_date || fallbackDate;
  if (raw && typeof raw === 'string' && raw.includes('T')) {
    return raw.endsWith('Z') ? raw.slice(0, 19) + 'Z' : raw.slice(0, 19) + 'Z';
  }
  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  const localDate = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  const localTime = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
  const datePart = (raw && String(raw).slice(0, 10)) || localDate;
  return `${datePart}T${localTime}Z`;
}

export function resolveInvoiceTaxSummary(order, itemsTotal, delFee, isPrepaid, brandProfile) {
  const discount = Math.max(0, parseFloat(order?.discount || order?.discount_amount || 0) || 0);
  const explicitTax = Math.max(0, parseFloat(order?.tax ?? order?.tax_amount ?? order?.vat_amount ?? 0) || 0);
  const deliveryAdd = isPrepaid ? delFee : 0;
  const subtotalBeforeTax = Math.max(0, itemsTotal + deliveryAdd - discount);
  const vatEnabled = Boolean(brandProfile?.vatEnabled && brandProfile?.taxNumber);
  const vatAmount = explicitTax;
  const grandTotal = subtotalBeforeTax + vatAmount;
  return {
    subtotalBeforeTax,
    discount,
    vatAmount,
    grandTotal,
    isZatcaActive: vatEnabled,
  };
}
