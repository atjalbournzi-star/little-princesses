// eco1Api.js  Unified API Client for ECO1B (Shipping/COD/Portal), ECO1A (ZATCA Onboarding/KSA Pricing) & ZATCA Phase 2
import { apiFetch } from './apiClient.js';
export { formatBiNum as formatEcoNum } from './biApi.js';
export function getActiveStoredUser(u) {
  if (u) return u;
  try { return JSON.parse(localStorage.getItem('erp_active_user') || 'null'); } catch { return null; }
}

export async function ecoReq(path, { method = 'GET', body, query, fallback = 'تعذر تنفيذ الطلب' } = {}) {
  let url = path;
  if (query && typeof query === 'object') {
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== '') qs.set(k, String(v).trim());
    });
    const q = qs.toString();
    if (q) url = `${path}?${q}`;
  }
  const init = { method };
  if (body !== undefined) {
    init.headers = { 'Content-Type': 'application/json' };
    init.body = JSON.stringify(body);
  }
  const resp = await apiFetch(url, init);
  const parsed = await resp.json().catch(() => ({}));
  if (!resp.ok || parsed?.success === false) {
    throw new Error(parsed?.error || parsed?.message || fallback);
  }
  return parsed?.data !== undefined ? parsed.data : parsed;
}

// --- ECO1B: Shipping, COD & Customer Tracking Portal ---
export const fetchShippingCarriers = () => ecoReq('/api/shipping/carriers', { fallback: 'تعذر جلب شركات الشحن' });
export const saveShippingCarrier = (payload) => ecoReq('/api/shipping/carriers', { method: 'POST', body: payload, fallback: 'تعذر حفظ شركة الشحن' });
export const fetchShipments = (query = {}) => ecoReq('/api/shipping/shipments', { query, fallback: 'تعذر جلب الشحنات' });
export const createShipmentOrder = (payload) => ecoReq('/api/shipping/shipments', { method: 'POST', body: payload, fallback: 'تعذر إنشاء الشحنة' });
export const fetchCodBatches = () => ecoReq('/api/shipping/cod-batches', { fallback: 'تعذر جلب دفعات تسوية COD' });
export const settleCodBatch = (payload) => ecoReq('/api/shipping/cod-batches/settle', { method: 'POST', body: payload, fallback: 'تعذر تسوية دفعة COD' });
export const issueOrderTrackingToken = (orderId, ttlDays = 30) =>
  ecoReq('/api/portal/tokens', { method: 'POST', body: { order_id: orderId, ttl_days: ttlDays }, fallback: 'تعذر إصدار رابط التتبّع' });
export const revokeOrderTrackingTokens = (orderId) =>
  ecoReq(`/api/portal/tokens/${encodeURIComponent(orderId)}/revoke`, { method: 'POST', fallback: 'تعذر إلغاء روابط التتبّع' });

// --- ECO1A: KSA Cross-Border Pricing Lists ---
export const fetchPriceLists = (marketCode = '') =>
  ecoReq('/api/pricing/lists', { query: marketCode ? { market_code: marketCode } : {}, fallback: 'تعذر جلب قوائم الأسعار' });
export const savePriceList = (payload) => ecoReq('/api/pricing/lists', { method: 'POST', body: payload, fallback: 'تعذر حفظ قائمة الأسعار' });
export const savePriceListItem = (priceListId, payload) =>
  ecoReq(`/api/pricing/lists/${priceListId}/items`, { method: 'POST', body: payload, fallback: 'تعذر حفظ تسعيرة الصنف' });
export const fetchKsaCatalog = (code) =>
  ecoReq(`/api/pricing/catalog/${encodeURIComponent(code)}`, { fallback: 'تعذر جلب كتالوج القائمة' });

// --- ECO1A + Phase 2: ZATCA Onboarding & UBL/PIH Chain ---
export const fetchZatcaOnboardingStatus = (environment = '') =>
  ecoReq('/api/zatca/onboarding/status', { query: environment ? { environment } : {}, fallback: 'تعذر جلب حالة تهيئة ZATCA' });
export const generateZatcaCsr = (payload) => ecoReq('/api/zatca/onboarding/csr', { method: 'POST', body: payload, fallback: 'تعذر توليد شهادة CSR' });
export const enrollZatcaCcsid = (payload) => ecoReq('/api/zatca/onboarding/ccsid', { method: 'POST', body: payload, fallback: 'تعذر تسجيل CCSID' });
export const promoteZatcaPcsid = (payload) => ecoReq('/api/zatca/onboarding/pcsid', { method: 'POST', body: payload, fallback: 'تعذر الترقية إلى PCSID' });
export const fetchZatcaGatewayLogs = (limit = 50) =>
  ecoReq('/api/zatca/gateway/logs', { query: { limit }, fallback: 'تعذر جلب سجلات بوابة ZATCA' });
export const fetchZatcaPhase2Invoices = (query = {}) =>
  ecoReq('/api/zatca/phase2/invoices', { query, fallback: 'تعذر جلب فواتير ZATCA المرحلة الثانية' });
export const fetchZatcaPhase2InvoiceDetail = (ref) =>
  ecoReq(`/api/zatca/phase2/invoices/${encodeURIComponent(ref)}`, { fallback: 'تعذر جلب تفاصيل الفاتورة الضريبية' });
export const issueZatcaPhase2 = (payload) =>
  ecoReq('/api/zatca/phase2/issue', { method: 'POST', body: payload, fallback: 'تعذر إصدار فاتورة ZATCA' });
export const verifyZatcaPhase2Chain = () =>
  ecoReq('/api/zatca/phase2/chain/verify', { fallback: 'تعذر فحص سلامة سلسلة ZATCA' });
export const retryPendingZatca = (limit = 20) =>
  ecoReq('/api/zatca/phase2/retry-pending', { method: 'POST', body: { limit }, fallback: 'تعذر إعادة إرسال الفواتير المعلقة' });
