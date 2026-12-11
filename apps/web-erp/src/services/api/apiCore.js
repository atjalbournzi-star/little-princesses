// apiCore.js — Gateway URL routing, Multi-Tenancy Context, JWT, Idempotency-Key & Fetch Interceptor

import { BrandService } from '../brandService.js';
import { LP_OFFLINE_MSG, LP_TIMEOUT_MSG, fetchWithTimeout } from './networkResilience.js';

const _ENV = (typeof import.meta !== 'undefined' && import.meta.env) ? import.meta.env : {};
export const API_GATEWAY_URL = (_ENV.VITE_API_GATEWAY_URL || '').replace(/\/+$/, '');
export const STUDIO_API_URL = (_ENV.VITE_STUDIO_API_URL || '').replace(/\/+$/, '');
export const MARKETING_API_URL = (_ENV.VITE_MARKETING_API_URL || '').replace(/\/+$/, '');

export function resolveApiUrl(url) {
  const s = String(url || '');
  if (s.startsWith('/api/v1/studio') || s.startsWith('/api/measurements/studio')) {
    const base = STUDIO_API_URL || API_GATEWAY_URL;
    return base ? `${base}${s}` : s;
  }
  if (
    s.startsWith('/api/v1/marketing') ||
    s.startsWith('/api/v1/social') ||
    s.startsWith('/api/marketing') ||
    s.startsWith('/api/social')
  ) {
    const base = MARKETING_API_URL || API_GATEWAY_URL;
    return base ? `${base}${s}` : s;
  }
  if (!API_GATEWAY_URL) return s;
  if (s.startsWith('/api/') || s === '/api' || s === '/save') {
    return `${API_GATEWAY_URL}${s}`;
  }
  return s;
}

export function getActiveTenantId() {
  try { return localStorage.getItem('lp_active_tenant_id') || 'TENANT-01'; } catch (e) { return 'TENANT-01'; }
}

export function getActiveTenantInfo() {
  try {
    const t = localStorage.getItem('lp_active_tenant_info');
    if (t) {
      const p = JSON.parse(t);
      if (p && p.name && !p.name.includes('Little Princesses') && !p.name.includes('الأميرات')) return p;
    }
  } catch (e) {}
  const b = BrandService.getProfile();
  return { id: 'TENANT-01', name: (b ? b.shortName || b.name : 'ERP Master'), plan: 'Enterprise', currency: 'YER' };
}

export function setActiveTenant(tenant) {
  if (!tenant) return;
  const tid = typeof tenant === 'string' ? tenant : (tenant.id || 'TENANT-01');
  localStorage.setItem('lp_active_tenant_id', tid);
  if (typeof tenant === 'object') localStorage.setItem('lp_active_tenant_info', JSON.stringify(tenant));
  window.dispatchEvent(new CustomEvent('lp_tenant_changed', { detail: { tenantId: tid, tenant } }));
}
const _PRESERVE_PREF_KEYS = new Set([
  'lp_theme', 'theme', 'lp_nav_mode', 'erp_sidebar_collapsed',
  'RESET_V1', 'lp_zero_state_purged_v1', 'lp_last_tenant_slug',
]);

export function clearTenantAndSessionCache() {
  try {
    Object.keys(localStorage).forEach((k) => { if (!_PRESERVE_PREF_KEYS.has(k)) localStorage.removeItem(k); });
    sessionStorage.clear();
    if (typeof window !== 'undefined') {
      window.currentUser = null;
      window.activeUser = null;
      window.dispatchEvent(new CustomEvent('lp:sessionCleared'));
    }
  } catch (e) {}
}


export function generateUUIDv7() {
  try {
    const ts = Date.now().toString(16).padStart(12, '0');
    const rb = Array.from(window.crypto.getRandomValues(new Uint8Array(10))).map((b) => b.toString(16).padStart(2, '0')).join('');
    return `${ts.slice(0, 8)}-${ts.slice(8, 12)}-7${rb.slice(1, 4)}-${((parseInt(rb.slice(4, 6), 16) & 0x3f) | 0x80).toString(16)}${rb.slice(6, 8)}-${rb.slice(8, 20)}`;
  } catch (e) {
    return `v7-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
  }
}

export function generateIdempotencyKey() {
  try {
    if (typeof window !== 'undefined' && window.crypto?.randomUUID) return window.crypto.randomUUID();
  } catch (e) {}
  return generateUUIDv7();
}

export function escapeHtml(val) {
  return String(val ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function getDefaultArabicError(status) {
  if (status === 401) return 'انتهت الجلسة أو غير مصرح، يرجى تسجيل الدخول';
  if (status === 423) return 'الفترة المحاسبية مغلقة ولا يمكن الترحيل فيها 🔒';
  if (status === 409) return 'العملية قيد المعالجة حالياً أو حدث تعارض في البيانات';
  if (status === 403) return 'عفواً، ليس لديك الصلاحية لتنفيذ هذه العملية السيادية';
  if (status === 422) return 'خطأ في صحة وتوازن البيانات المحاسبية أو المخزنية';
  if (status === 429) return 'تم تجاوز حد الطلبات المسموح مؤقتا يرجى الانتظار قليلا ثم إعادة المحاولة';
  if ([502, 503, 504].includes(status)) return 'الخدمة غير متاحة مؤقتا بياناتك محفوظة  يرجى إعادة المحاولة بعد قليل';
  return `حدث خطأ في النظام (${status})`;
}

export function formatApiError(err) {
  if (!err) return 'حدث خطأ غير متوقع';
  if (typeof err === 'string') return err;
  if (err.userMessage) return err.userMessage;
  if (err.isTimeout) return LP_TIMEOUT_MSG;
  if (err.isNetworkError) return LP_OFFLINE_MSG;
  if (err.message && /[\u0600-\u06FF]/.test(err.message)) return err.message;
  if (err.error && /[\u0600-\u06FF]/.test(err.error)) return err.error;
  if (err.status) return getDefaultArabicError(err.status);
  return err.message || err.error || 'حدث خطأ في النظام';
}

const _inFlightLocks = new Set();

export function installApiFetchInterceptor() {
  if (typeof window === 'undefined' || window.__fetch_tenant_intercepted) return;
  window.__fetch_tenant_intercepted = true;
  const origFetch = window.fetch.bind(window);

  window.fetch = function (url, options = {}) {
    const targetUrl = resolveApiUrl(url);
    const opts = { ...(options || {}) };
    opts.headers = opts.headers || {};
    const tid = getActiveTenantId();
    if (typeof opts.headers.set === 'function') opts.headers.set('X-Tenant-ID', tid);
    else opts.headers['X-Tenant-ID'] = tid;

    const method = (opts.method || 'GET').toUpperCase();
    const isMutation = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method);
    let lockKey = null;

    if (isMutation) {
      const hasKey = typeof opts.headers.get === 'function' ? opts.headers.get('Idempotency-Key') : (opts.headers['Idempotency-Key'] || opts.headers['idempotency-key']);
      if (!hasKey) {
        const key = generateIdempotencyKey();
        if (typeof opts.headers.set === 'function') opts.headers.set('Idempotency-Key', key);
        else opts.headers['Idempotency-Key'] = key;
      }
      const rawBody = typeof opts.body === 'string' ? opts.body : JSON.stringify(opts.body || '');
      lockKey = `${method}:${String(targetUrl).split('?')[0]}:${rawBody}`;
      if (_inFlightLocks.has(lockKey)) {
        const blocked = { success: false, error: 'الطلب قيد المعالجة حالياً، يرجى الانتظار لتفادي التكرار', message: 'الطلب قيد المعالجة حالياً، يرجى الانتظار لتفادي التكرار', status: 409, is_in_flight_blocked: true };
        return Promise.resolve(new Response(JSON.stringify(blocked), { status: 409, statusText: 'Conflict', headers: { 'Content-Type': 'application/json' } }));
      }
      _inFlightLocks.add(lockKey);
    }

    const token = localStorage.getItem('erp_auth_token') || localStorage.getItem('lp_erp_token') || localStorage.getItem('erp_token');
    if (token) {
      if (typeof opts.headers.set === 'function') opts.headers.set('Authorization', `Bearer ${token}`);
      else opts.headers['Authorization'] = `Bearer ${token}`;
    }

    const reqPromise = fetchWithTimeout(origFetch, targetUrl, opts).then(async (res) => {
      const reqUrl = String(targetUrl || '');
      if (res.status === 401 && !reqUrl.includes('/api/auth/login') && !reqUrl.includes('/api/v1/auth/login') && !reqUrl.includes('/api/v1/identity/login') && !reqUrl.includes('/api/login')) {
        try {
          clearTenantAndSessionCache();
        } catch (e) {}
        window.dispatchEvent(new CustomEvent('erp:unauthorized', { detail: { url: reqUrl } }));
      }
      if (!res.ok && [400, 401, 403, 409, 422, 423, 429, 500, 502, 503, 504].includes(res.status)) {
        try {
          const errData = await res.clone().json();
          res.extractedError = errData.error || errData.message || getDefaultArabicError(res.status);
        } catch (e) {}
      }
      return res;
    });

    return lockKey ? reqPromise.finally(() => _inFlightLocks.delete(lockKey)) : reqPromise;
  };
}

export async function previewNextSequenceNumber(k) {
  try {
    const res = await fetch(`/api/sequences/preview?key=${encodeURIComponent(k)}`).then((r) => r.json());
    if (res?.success && (res.sequence_number || res.next_number || res.preview)) return res.sequence_number || res.next_number || res.preview;
  } catch (e) {}
  return null;
}

export async function getNextSequenceNumber(k) {
  try {
    const res = await fetch(`/api/sequences/next?key=${encodeURIComponent(k)}`).then((r) => r.json());
    if (res?.success && (res.sequence_number || res.next_number)) return res.sequence_number || res.next_number;
  } catch (e) {}
  return null;
}

export const ApiCore = {
  API_GATEWAY_URL, resolveApiUrl, getActiveTenantId, getActiveTenantInfo, setActiveTenant, clearTenantAndSessionCache,
  generateUUIDv7, generateIdempotencyKey, escapeHtml, formatApiError,
  previewNextSequenceNumber, getNextSequenceNumber,
};
export default ApiCore;
