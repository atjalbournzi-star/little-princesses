// biApi.js  Wave BI1 Executive Intelligence API Client (via unified apiFetch)
import { apiFetch } from './apiClient.js';

function withQuery(basePath, params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim());
    }
  });
  const q = qs.toString();
  return q ? `${basePath}?${q}` : basePath;
}

async function parseBiJson(resp, fallbackMsg) {
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok || body?.success === false) {
    throw new Error(body?.error || body?.message || fallbackMsg);
  }
  return body.data;
}

export async function fetchBiExecutiveSummary(params = {}) {
  const resp = await apiFetch(withQuery('/api/v1/bi/executive-summary', params));
  return parseBiJson(resp, 'تعذر تحميل الملخص التنفيذي');
}

export async function fetchBiProfitability(params = {}) {
  const resp = await apiFetch(withQuery('/api/v1/bi/profitability', params));
  return parseBiJson(resp, 'تعذر تحميل تقرير اقتصاديات الوحدة');
}

export async function fetchBiCapacity(horizonDays = 14) {
  const resp = await apiFetch(withQuery('/api/v1/bi/capacity', { horizon_days: horizonDays }));
  return parseBiJson(resp, 'تعذر تحميل رادار طاقة المعمل');
}

export async function calculateBiPromiseDate(payload = {}) {
  const resp = await apiFetch('/api/v1/bi/capacity/promise-date', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseBiJson(resp, 'تعذر حساب موعد التسليم المقترح');
}

export async function fetchBiInventoryForecast(params = {}) {
  const resp = await apiFetch(withQuery('/api/v1/bi/inventory-forecast', params));
  return parseBiJson(resp, 'تعذر تحميل تنبؤات المخزون');
}

export async function fetchBiAnomalies(status = 'OPEN') {
  const resp = await apiFetch(withQuery('/api/v1/bi/anomalies', { status }));
  return parseBiJson(resp, 'تعذر تحميل تنبيهات الشذوذ المالي');
}

export async function triggerBiAnomalyScan(lookbackDays = 30) {
  const resp = await apiFetch('/api/v1/bi/anomalies/scan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ lookback_days: lookbackDays }),
  });
  return parseBiJson(resp, 'تعذر تشغيل فحص الشذوذ المالي');
}

export async function fetchBiExportCsv(section = 'profitability', params = {}) {
  const resp = await apiFetch(withQuery('/api/v1/bi/export.csv', { ...params, section }));
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new Error(body?.error || body?.message || 'تعذر تصدير ملف CSV');
  }
  return resp.text();
}

export function formatBiNum(v) {
  return Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
