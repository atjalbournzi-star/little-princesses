// portalTrackApi.js  Public Zero-Leak Customer Order Tracking API (via unified apiFetch)
import { apiFetch } from './apiClient.js';

export async function fetchPublicOrderTracking(token) {
  const clean = String(token || '').trim();
  if (!clean) throw new Error('رابط التتبع غير صالح');
  const resp = await apiFetch(`/api/public/track/${encodeURIComponent(clean)}`);
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok || body?.success === false) {
    throw new Error(body?.error || body?.message || 'تعذر العثور على الطلب أو انتهت صلاحية الرابط');
  }
  return body.data;
}
