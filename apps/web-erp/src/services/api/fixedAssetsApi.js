// fixedAssetsApi.js  IAS 16 Fixed Assets, Journal Reversal & Year-End Closing API

async function postJson(url, payload) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json?.success === false) {
    throw new Error(res.extractedError || json?.error || json?.message || `فشل الطلب (${res.status})`);
  }
  return json;
}

export const fixedAssetsAPI = {
  list: async (status = '') => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : '';
    const res = await fetch(`/api/fixed-assets${qs}`);
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      throw new Error(res.extractedError || json?.error || json?.message || 'تعذر جلب سجل الأصول الثابتة');
    }
    return Array.isArray(json.data) ? json.data : [];
  },
  acquire: async (payload) => postJson('/api/fixed-assets', payload),
  depreciate: async (payload) => postJson('/api/fixed-assets/depreciate', payload),
  dispose: async (assetId, payload) => postJson(`/api/fixed-assets/${encodeURIComponent(assetId)}/dispose`, payload),
};

export async function reverseJournalEntryAPI(payload) {
  return postJson('/api/journal/reverse', payload);
}

export async function closeFiscalYearAPI(payload) {
  return postJson('/api/accounting/periods/close-year', payload);
}

export default fixedAssetsAPI;
