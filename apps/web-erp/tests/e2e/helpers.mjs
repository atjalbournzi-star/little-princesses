// tests/e2e/helpers.mjs  Shared Playwright E2E Auth, API, Tenant & Modal Helpers (<= 220L)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect } from '@playwright/test';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CTX_PATH = path.join(__dirname, '.e2e_ctx.json');

export function loadE2eContext() {
  if (fs.existsSync(CTX_PATH)) {
    return JSON.parse(fs.readFileSync(CTX_PATH, 'utf8'));
  }
  return {
    tenant_id: process.env.E2E_TENANT_ID || 'TENANT-E2E-UI',
    slug: process.env.E2E_TENANT_SLUG || 'e2e-ui-atelier',
    admin: {
      username: process.env.E2E_ADMIN_USER || 'e2e_admin',
      password: process.env.E2E_ADMIN_PASS || 'E2ePlaywright#2026',
    },
    restricted: {
      username: process.env.E2E_RESTRICTED_USER || 'e2e_tailor',
      password: process.env.E2E_RESTRICTED_PASS || 'E2eTailor#2026',
      role: 'tailor',
    },
  };
}

export function attachErrorMonitor(page) {
  const errors = { pageErrors: [], consoleErrors: [], serverErrors: [] };
  page.on('pageerror', (err) => errors.pageErrors.push(String(err?.message || err)));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const txt = msg.text();
      if (!txt.includes('favicon.ico')) errors.consoleErrors.push(txt);
    }
  });
  page.on('response', (res) => {
    if (res.status() >= 500 && res.url().includes('/api/')) {
      errors.serverErrors.push(`${res.status()} ${res.url()}`);
    }
  });
  return errors;
}

export async function loginViaUi(page, creds = null) {
  const ctx = loadE2eContext();
  const user = creds || ctx.admin;
  await page.goto(`/?tenant=${encodeURIComponent(ctx.slug)}`, { waitUntil: 'domcontentloaded' });
  const slugInput = page.locator('input[name="erp_tenant_slug_field"]');
  await slugInput.waitFor({ state: 'visible', timeout: 25_000 });
  await slugInput.fill(ctx.slug);
  await page.locator('input[name="erp_username_field"]').fill(user.username);
  await page.locator('input[type="password"]').fill(user.password);
  const loginResPromise = page.waitForResponse(
    (r) => r.url().includes('/login') && r.request().method() === 'POST',
    { timeout: 25_000 },
  );
  await page.locator('button[type="submit"]').click();
  const loginRes = await loginResPromise;
  expect(loginRes.status(), `Login failed with ${loginRes.status()}`).toBe(200);
  await expect(slugInput).toBeHidden({ timeout: 20_000 });
  await page.waitForFunction(() => Boolean(localStorage.getItem('erp_auth_token')), null, { timeout: 15_000 });
  return ctx;
}

export async function apiJson(page, apiPath, options = {}) {
  return page.evaluate(
    async ({ p, opts }) => {
      const token = localStorage.getItem('erp_auth_token') || '';
      const tid = localStorage.getItem('lp_active_tenant_id') || 'TENANT-E2E-UI';
      const headers = {
        'Content-Type': 'application/json',
        'X-Tenant-ID': tid,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(opts.headers || {}),
      };
      const res = await fetch(p, { ...opts, headers });
      const data = await res.json().catch(() => ({}));
      return { status: res.status, ok: res.ok, data };
    },
    { p: apiPath, opts: options },
  );
}

export async function createCustomerViaUi(page, { name, phone }) {
  await page.goto('/customers', { waitUntil: 'domcontentloaded' });
  const portalBtn = page.getByTestId('customers-tab-portal');
  await portalBtn.waitFor({ state: 'visible', timeout: 20_000 });
  await portalBtn.click();
  const form = page.locator('form').first();
  await form.waitFor({ state: 'visible', timeout: 15_000 });
  await form.locator('input').first().fill(name);
  await form.locator('input[type="tel"]').first().fill(phone);
  const saveBtn = page.getByRole('button', { name: 'حفظ كعميل فقط' });
  const respPromise = page.waitForResponse(
    (r) => r.url().includes('/api/') && r.url().includes('customer') && r.request().method() === 'POST',
    { timeout: 20_000 },
  );
  await saveBtn.click();
  const resp = await respPromise;
  expect(resp.status()).toBeLessThan(300);
  return resp.json().catch(() => ({}));
}

export async function openOrderFormModal(page) {
  await page.goto('/orders', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });
  const quickBtn = page.getByTestId('topbar-quick-add-order');
  if (await quickBtn.isVisible({ timeout: 5_000 }).catch(() => false)) {
    await quickBtn.click();
  }
  const orderForm = page.locator('form', { hasText: 'تاريخ الفاتورة / الحجز' }).first();
  if (!(await orderForm.isVisible({ timeout: 3_000 }).catch(() => false))) {
    const newBtn = page.getByRole('button', { name: /أمر بيع|طلب جديد|إصدار/ }).first();
    await newBtn.click();
  }
  await orderForm.waitFor({ state: 'visible', timeout: 15_000 });
  return orderForm;
}

export function extractArray(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.data)) return payload.data;
  if (Array.isArray(payload?.items)) return payload.items;
  if (Array.isArray(payload?.customers)) return payload.customers;
  if (Array.isArray(payload?.orders)) return payload.orders;
  if (Array.isArray(payload?.products)) return payload.products;
  return [];
}
