// syncApi.js  Wave 19A/19B Local-First Outbox & Cloud-to-Local Safe Inbox Client
import { apiFetch } from './apiClient.js';

async function reqSync(url, options = {}) {
  const res = await apiFetch(url, options);
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json?.success === false) {
    const err = new Error(res.extractedError || json?.error || json?.message || `خطأ في المزامنة (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return json;
}

const postSync = (url, payload = {}) => reqSync(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload || {}),
  timeoutMs: 25000,
});

export const syncAPI = {
  async getStatus() {
    const res = await apiFetch('/api/v1/sync/status', { skipDedup: true, silent: true, timeoutMs: 25000 });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      const err = new Error(res.extractedError || json?.error || `تعذر قراءة حالة المزامنة (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return json.data || json;
  },

  async getOutbox(params = {}) {
    const qs = new URLSearchParams();
    if (params.status) qs.set('status', params.status);
    if (params.limit) qs.set('limit', String(params.limit));
    const q = qs.toString();
    const json = await reqSync(`/api/v1/sync/outbox${q ? `?${q}` : ''}`, { skipDedup: true });
    return Array.isArray(json.events || json.data) ? (json.events || json.data) : [];
  },

  triggerSync: (batchSize = 25) => postSync('/api/v1/sync/trigger', { batch_size: batchSize }),

  retryFailed: () => postSync('/api/v1/sync/retry-failed', {}),

  async getInbox(params = {}) {
    const qs = new URLSearchParams();
    if (params.status && params.status !== 'ALL') qs.set('status', params.status);
    if (params.record_type && params.record_type !== 'ALL') qs.set('record_type', params.record_type);
    if (params.limit) qs.set('limit', String(params.limit));
    const q = qs.toString();
    const json = await reqSync(`/api/v1/sync/inbox${q ? `?${q}` : ''}`, { skipDedup: true });
    return Array.isArray(json.items || json.data) ? (json.items || json.data) : [];
  },

  pullInbox: (batchSize = 25) => postSync('/api/v1/sync/pull', { batch_size: batchSize }),

  approveInboxItem: (inboxId, payload = {}) =>
    postSync(`/api/v1/sync/inbox/${encodeURIComponent(inboxId)}/approve`, payload),

  rejectInboxItem: (inboxId, payload = {}) =>
    postSync(`/api/v1/sync/inbox/${encodeURIComponent(inboxId)}/reject`, payload),
};

export default syncAPI;