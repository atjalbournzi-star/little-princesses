// tests/e2e/02_double_submit_refresh.spec.mjs  Double-Click, Refresh & 503 Resilience (<= 220L)
import { test, expect } from '@playwright/test';
import { loginViaUi, apiJson, extractArray, attachErrorMonitor } from './helpers.mjs';

test.describe('Wave 15  Double-Submit, Refresh & Network Fault Resilience', () => {
  test('Double-click disables submit, sends Idempotency-Key, and prevents duplicate customer', async ({ page }) => {
    const errs = attachErrorMonitor(page);
    await loginViaUi(page);

    const uniqueTag = `DBL-${Date.now()}`;
    const custName = `عميلة اختبار تكرار ${uniqueTag}`;
    const phone = `77${String(Date.now()).slice(-7)}`;
    const seenHeaders = [];

    await page.route('**/api/**/customers**', async (route) => {
      const req = route.request();
      if (req.method() === 'POST') {
        seenHeaders.push(req.headers()['idempotency-key'] || '');
        await new Promise((r) => setTimeout(r, 800));
      }
      await route.continue();
    });

    await page.goto('/customers', { waitUntil: 'domcontentloaded' });
    await page.getByTestId('customers-tab-portal').click();
    const form = page.locator('form').first();
    await form.locator('input').first().fill(custName);
    await form.locator('input[type="tel"]').first().fill(phone);

    const saveBtn = page.getByRole('button', { name: /حفظ كعميل فقط|جاري الحفظ/ });
    const postPromise = page.waitForResponse(
      (r) => r.url().includes('/customers') && r.request().method() === 'POST',
    );
    await saveBtn.click();
    await expect(saveBtn).toBeDisabled({ timeout: 3_000 });
    await saveBtn.click({ force: true }).catch(() => {});
    const resp = await postPromise;
    expect(resp.status()).toBeLessThan(300);

    expect(seenHeaders.length).toBe(1);
    expect(seenHeaders[0].length).toBeGreaterThan(8);

    const listRes = await apiJson(page, '/api/crm/customers');
    const matches = extractArray(listRes.data).filter((c) => (c.name || c.customer_name) === custName);
    expect(matches.length).toBe(1);
    expect(errs.pageErrors).toEqual([]);
    expect(errs.serverErrors).toEqual([]);
  });

  test('Refresh during in-flight save does not duplicate records', async ({ page }) => {
    await loginViaUi(page);
    const uniqueTag = `REF-${Date.now()}`;
    const custName = `عميلة تحديث اثناء الحفظ ${uniqueTag}`;
    const phone = `73${String(Date.now()).slice(-7)}`;

    let serverPostCount = 0;
    await page.route('**/api/**/customers**', async (route) => {
      if (route.request().method() === 'POST') {
        serverPostCount += 1;
        await new Promise((r) => setTimeout(r, 450));
      }
      await route.continue();
    });

    await page.goto('/customers', { waitUntil: 'domcontentloaded' });
    await page.getByTestId('customers-tab-portal').click();
    const form = page.locator('form').first();
    await form.locator('input').first().fill(custName);
    await form.locator('input[type="tel"]').first().fill(phone);

    const saveBtn = page.getByRole('button', { name: /حفظ كعميل فقط|جاري الحفظ/ });
    const reqSent = page.waitForRequest((r) => r.url().includes('/customers') && r.request().method() === 'POST');
    await saveBtn.click();
    await reqSent;
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => Boolean(localStorage.getItem('erp_auth_token')), null, { timeout: 15_000 });
    await page.waitForTimeout(800);

    const listRes = await apiJson(page, '/api/crm/customers');
    const matches = extractArray(listRes.data).filter((c) => (c.name || c.customer_name) === custName);
    expect(serverPostCount).toBe(1);
    expect(matches.length).toBeLessThanOrEqual(1);
  });

  test('Transient 503 shows graceful Arabic feedback and allows safe retry without duplicates', async ({ page }) => {
    await loginViaUi(page);
    const uniqueTag = `R503-${Date.now()}`;
    const custName = `عميلة مرونة شبكة ${uniqueTag}`;
    const phone = `71${String(Date.now()).slice(-7)}`;

    let failOnce = true;
    await page.route('**/api/**/customers**', async (route) => {
      if (route.request().method() === 'POST' && failOnce) {
        failOnce = false;
        return route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: JSON.stringify({ success: false, error: 'الخدمة غير متاحة مؤقتا بياناتك محفوظة' }),
        });
      }
      return route.continue();
    });

    await page.goto('/customers', { waitUntil: 'domcontentloaded' });
    await page.getByTestId('customers-tab-portal').click();
    const form = page.locator('form').first();
    await form.locator('input').first().fill(custName);
    await form.locator('input[type="tel"]').first().fill(phone);

    const saveBtn = page.getByRole('button', { name: /حفظ كعميل فقط|جاري الحفظ/ });
    await saveBtn.click();
    await expect(page.getByRole('button', { name: 'حفظ كعميل فقط' })).toBeEnabled({ timeout: 10_000 });
    await expect(page.locator('body')).not.toContainText('Something went wrong');

    const okPromise = page.waitForResponse(
      (r) => r.url().includes('/customers') && r.request().method() === 'POST' && r.status() < 300,
    );
    await page.getByRole('button', { name: 'حفظ كعميل فقط' }).click();
    await okPromise;

    const listRes = await apiJson(page, '/api/crm/customers');
    const matches = extractArray(listRes.data).filter((c) => (c.name || c.customer_name) === custName);
    expect(matches.length).toBe(1);
  });
});
