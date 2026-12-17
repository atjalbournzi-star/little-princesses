// opsUxApi.js  Server-Side Pagination, Print Payloads, Atelier SLA & WhatsApp Notifications API
import { apiFetch } from './apiClient.js';

const buildQuery = (params = {}) => {
  const qs = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') qs.set(k, String(v).trim());
  });
  const str = qs.toString();
  return str ? `?${str}` : '';
};

const readJson = async (resp, fallbackMsg) => {
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok || data?.success === false) {
    throw new Error(data?.error || data?.message || `${fallbackMsg} (${resp.status})`);
  }
  return data;
};

const fetchPaginated = async (path, params = {}) => {
  const resp = await apiFetch(`${path}${buildQuery({ paginated: 1, ...params })}`);
  return readJson(resp, 'تعذر تحميل القائمة المرقّمة');
};

export const opsUxAPI = {
  getOrdersPage: (params) => fetchPaginated('/api/sales/orders', params),
  getPurchasesPage: (params) => fetchPaginated('/api/purchases', params),
  getInventoryPage: (params) => fetchPaginated('/api/inventory', params),
  getJournalPage: (params) => fetchPaginated('/api/accounting/journal', params),
  getCustomersPage: (params) => fetchPaginated('/api/customers', params),
  getPrintPayload: async (templateType, entityId) => {
    const resp = await apiFetch(`/api/ops/print-payload/${encodeURIComponent(templateType)}/${encodeURIComponent(entityId)}`);
    return readJson(resp, 'تعذر تحميل بيانات قالب الطباعة');
  },
  getAtelierSlaSummary: async (limit = 30) => {
    const resp = await apiFetch('/api/ops/atelier/sla-summary' + buildQuery({ limit }));
    return readJson(resp, 'تعذر تحميل ملخص مواعيد المعمل');
  },
  getNotificationTemplates: async () => {
    const resp = await apiFetch('/api/ops/notifications/templates');
    return readJson(resp, 'تعذر تحميل قوالب إشعارات واتساب');
  },
  saveNotificationTemplate: async (payload) => {
    const resp = await apiFetch('/api/ops/notifications/templates', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {}),
    });
    return readJson(resp, 'تعذر حفظ قالب الإشعار');
  },
  dispatchStageNotification: async (payload) => {
    const resp = await apiFetch('/api/ops/notifications/dispatch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {}),
    });
    return readJson(resp, 'تعذر إرسال إشعار واتساب');
  },
  getNotificationLogs: async (orderId = '', limit = 50) => {
    const resp = await apiFetch('/api/ops/notifications/logs' + buildQuery({ order_id: orderId, limit }));
    return readJson(resp, 'تعذر تحميل سجل الإشعارات');
  },
};

export default opsUxAPI;
