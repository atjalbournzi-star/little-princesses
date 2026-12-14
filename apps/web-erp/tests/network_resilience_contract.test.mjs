import test from 'node:test';
import assert from 'node:assert/strict';

function createStorage() {
  const store = Object.create(null);
  const api = {
    getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
    setItem: (k, v) => { store[String(k)] = String(v); },
    removeItem: (k) => { delete store[String(k)]; },
    clear: () => { for (const k of Object.keys(store)) delete store[k]; },
    key: (i) => Object.keys(store)[i] ?? null,
    get length() { return Object.keys(store).length; },
  };
  return new Proxy(api, {
    ownKeys: () => Object.keys(store),
    getOwnPropertyDescriptor: (_t, prop) => (
      Object.prototype.hasOwnProperty.call(store, prop)
        ? { enumerable: true, configurable: true, value: store[prop] }
        : undefined
    ),
  });
}

const dispatched = [];
globalThis.localStorage = createStorage();
globalThis.sessionStorage = createStorage();
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
};
globalThis.window = {
  fetch: async () => new Response(JSON.stringify({ ok: true }), { status: 200 }),
  dispatchEvent: (ev) => { dispatched.push(ev); return true; },
  crypto: globalThis.crypto,
};

const { fetchWithTimeout, LP_TIMEOUT_MSG, LP_OFFLINE_MSG, LP_READ_TIMEOUT_MSG, LP_READ_OFFLINE_MSG } = await import('../src/services/api/networkResilience.js');
const { installApiFetchInterceptor, formatApiError } = await import('../src/services/api/apiCore.js');

test('Silent background polling suppresses lp:networkError toast and uses read messages', async () => {
  dispatched.length = 0;
  const hangingFetch = (_url, opts) => new Promise((_resolve, reject) => {
    opts.signal.addEventListener('abort', () => {
      const e = new Error('aborted');
      e.name = 'AbortError';
      reject(e);
    }, { once: true });
  });
  await assert.rejects(
    () => fetchWithTimeout(hangingFetch, '/api/v1/sync/status', { method: 'GET', skipDedup: true, silent: true, timeoutMs: 25 }),
    (err) => err.isTimeout === true && err.silent === true && err.userMessage === LP_READ_TIMEOUT_MSG
  );
  assert.equal(dispatched.filter((e) => e.type === 'lp:networkError').length, 0);
});

test('Timeout aborts cleanly with Arabic LP_TIMEOUT_MSG and no hang', async () => {
  const hangingFetch = (_url, opts) => new Promise((_resolve, reject) => {
    opts.signal.addEventListener('abort', () => {
      const e = new Error('aborted');
      e.name = 'AbortError';
      reject(e);
    }, { once: true });
  });
  await assert.rejects(
    () => fetchWithTimeout(hangingFetch, '/api/v1/orders', { method: 'POST', timeoutMs: 25 }),
    (err) => err.isTimeout === true && err.userMessage === LP_TIMEOUT_MSG && err.isNetworkError === true
  );
});

test('Network failure uses LP_READ_OFFLINE_MSG for GET and LP_OFFLINE_MSG for mutations', async () => {
  const brokenFetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(
    () => fetchWithTimeout(brokenFetch, '/api/v1/orders', { method: 'GET', skipDedup: true }),
    (err) => err.isNetworkError === true && err.isTimeout === false && err.userMessage === LP_READ_OFFLINE_MSG
  );
  await assert.rejects(
    () => fetchWithTimeout(brokenFetch, '/api/v1/orders', { method: 'POST', body: '{}' }),
    (err) => err.isNetworkError === true && err.isTimeout === false && err.userMessage === LP_OFFLINE_MSG
  );
});

test('apiCore interceptor handles 503/429, blocks duplicate financial POST, and protects login 401', async () => {
  let activeResolve = null;
  let calls = 0;
  let lastHeaders = null;
  globalThis.window.__fetch_tenant_intercepted = false;
  globalThis.window.fetch = (url, opts) => {
    calls += 1;
    lastHeaders = opts.headers;
    if (String(url).includes('/api/v1/vouchers')) {
      return new Promise((resolve) => {
        activeResolve = () => resolve(new Response(JSON.stringify({ success: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
      });
    }
    if (String(url).includes('/api/v1/fault-503')) {
      return Promise.resolve(new Response('Service Unavailable', { status: 503 }));
    }
    if (String(url).includes('/api/v1/fault-429')) {
      return Promise.resolve(new Response('Too Many Requests', { status: 429 }));
    }
    if (String(url).includes('/api/v1/auth/login')) {
      return Promise.resolve(new Response(JSON.stringify({ success: false, error: 'كلمة المرور غير صحيحة' }), { status: 401, headers: { 'Content-Type': 'application/json' } }));
    }
    return Promise.resolve(new Response(JSON.stringify({ success: false }), { status: 401, headers: { 'Content-Type': 'application/json' } }));
  };

  installApiFetchInterceptor();
  localStorage.setItem('erp_auth_token', 'tok-123');
  localStorage.setItem('lp_active_tenant_id', 'TENANT-01');

  // 1. Concurrent identical financial POST -> second blocked with 409 + auto Idempotency-Key injected
  const body = JSON.stringify({ amount: '100.00', account_id: '101' });
  const p1 = window.fetch('/api/v1/vouchers', { method: 'POST', body });
  const r2 = await window.fetch('/api/v1/vouchers', { method: 'POST', body });
  assert.equal(r2.status, 409);
  const b2 = await r2.json();
  assert.equal(b2.is_in_flight_blocked, true);
  assert.equal(calls, 1);
  assert.ok(lastHeaders['Idempotency-Key'], 'Idempotency-Key must be injected automatically');
  activeResolve();
  const r1 = await p1;
  assert.equal(r1.status, 200);

  // 2. 503 & 429 produce clean Arabic errors via formatApiError
  const r503 = await window.fetch('/api/v1/fault-503');
  assert.equal(r503.status, 503);
  assert.match(formatApiError({ status: 503 }), /الخدمة غير متاحة/);
  const r429 = await window.fetch('/api/v1/fault-429');
  assert.equal(r429.status, 429);
  assert.match(formatApiError({ status: 429 }), /تجاوز حد الطلبات/);

  // 3. 401 on /api/v1/auth/login MUST NOT wipe session; 401 on protected endpoint MUST wipe session
  const rLogin401 = await window.fetch('/api/v1/auth/login', { method: 'POST', body: '{}' });
  assert.equal(rLogin401.status, 401);
  assert.equal(localStorage.getItem('erp_auth_token'), 'tok-123');

  dispatched.length = 0;
  const rProtected401 = await window.fetch('/api/v1/orders', { method: 'GET' });
  assert.equal(rProtected401.status, 401);
  assert.equal(localStorage.getItem('erp_auth_token'), null);
  assert.ok(dispatched.some((e) => e.type === 'erp:unauthorized'));
});
