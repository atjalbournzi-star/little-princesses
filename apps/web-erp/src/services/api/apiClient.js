// apiClient.js  Unified HTTP Transport Client inside services/api/ (SSOT Network Boundary)

export function apiFetch(url, options) {
  return options === undefined ? fetch(url) : fetch(url, options);
}

export async function apiGetJson(url, options = {}) {
  const res = await fetch(url, options);
  return res.json();
}

export async function apiPostJson(url, payload, options = {}) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    body: JSON.stringify(payload ?? {}),
    ...options,
  });
  return res.json();
}

export async function apiSendJson(url, method, payload, options = {}) {
  const res = await fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    body: JSON.stringify(payload ?? {}),
    ...options,
  });
  return res.json();
}

export default { apiFetch, apiGetJson, apiPostJson, apiSendJson };
