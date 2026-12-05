// treasuryOpsApi.js  Cheques Lifecycle & Bank Reconciliation API Client

async function reqJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json?.success === false) {
    throw new Error(res.extractedError || json?.error || json?.message || `فشل الطلب (${res.status})`);
  }
  return json;
}

const postJson = (url, payload) => reqJson(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload || {}),
});

export const chequesAPI = {
  list: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    const json = await reqJson(`/api/cheques${qs ? `?${qs}` : ''}`);
    return Array.isArray(json.data) ? json.data : [];
  },
  receive: (payload) => postJson('/api/cheques', payload),
  deposit: (id, payload) => postJson(`/api/cheques/${encodeURIComponent(id)}/deposit`, payload),
  clear: (id, payload) => postJson(`/api/cheques/${encodeURIComponent(id)}/clear`, payload),
  bounce: (id, payload) => postJson(`/api/cheques/${encodeURIComponent(id)}/bounce`, payload),
};

export const bankReconAPI = {
  list: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    const json = await reqJson(`/api/bank-reconciliations${qs ? `?${qs}` : ''}`);
    return Array.isArray(json.data) ? json.data : [];
  },
  importStatement: (payload) => postJson('/api/bank-reconciliations/import', payload),
  reconcile: (id, payload = {}) => postJson(`/api/bank-reconciliations/${encodeURIComponent(id)}/reconcile`, payload),
};

export default { chequesAPI, bankReconAPI };