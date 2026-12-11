// tests/e2e/01_critical_flow.spec.mjs  Full E2E Smoke Flow across ERP Lifecycle (<= 220L)
import { test, expect } from '@playwright/test';
import {
  loginViaUi, createCustomerViaUi, openOrderFormModal,
  apiJson, extractArray, attachErrorMonitor,
} from './helpers.mjs';

test.describe('Wave 15  Full ERP Critical User Journey', () => {
  test('Login -> Customer -> Product -> Order/Invoice -> Receipt Collection -> Print -> Financial Report', async ({ page }) => {
    const errs = attachErrorMonitor(page);
    await loginViaUi(page);

    const tag = `E2E-${Date.now()}`;
    const custName = `أميرة الرحلة الكاملة ${tag}`;
    const phone = `77${String(Date.now()).slice(-7)}`;
    const prodName = `فستان ملكي ${tag}`;

    await createCustomerViaUi(page, { name: custName, phone });

    await page.goto('/products', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'موديل جديد' }).click();
    const prodForm = page.locator('form').first();
    await prodForm.waitFor({ state: 'visible', timeout: 15_000 });
    await prodForm.locator('input[type="text"]').first().fill(prodName);

    const pricingTabBtn = page.getByRole('button', { name: /التسعير|الأسعار/ }).first();
    if (await pricingTabBtn.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await pricingTabBtn.click();
      const priceInputs = prodForm.locator('input[type="number"]');
      const cnt = await priceInputs.count();
      for (let i = 0; i < Math.min(cnt, 4); i += 1) {
        await priceInputs.nth(i).fill('50000');
      }
    }

    const saveProdResp = page.waitForResponse(
      (r) => r.url().includes('/products') && r.request().method() === 'POST',
      { timeout: 20_000 },
    );
    await prodForm.locator('button[type="submit"]').click();
    const prodRes = await saveProdResp;
    expect(prodRes.status()).toBeLessThan(300);

    const orderForm = await openOrderFormModal(page);
    const custSel = orderForm.locator('select', { has: page.locator('option', { hasText: '-- اختر العميل --' }) });
    const prodSel = orderForm.locator('select', { has: page.locator('option', { hasText: '-- اختر الصنف / الموديل --' }) });
    await expect(custSel.locator(`option[value="${custName}"]`)).toBeAttached({ timeout: 15_000 });
    await expect(prodSel.locator(`option[value="${prodName}"]`)).toBeAttached({ timeout: 15_000 });
    await custSel.selectOption({ value: custName });
    await prodSel.selectOption({ value: prodName });
    await orderForm.locator('label:has-text("الإجمالي الكلي") + input').fill('50000');
    await orderForm.locator('label:has-text("المدفوع / العربون") + input').fill('20000');

    const saveOrderResp = page.waitForResponse(
      (r) => r.url().includes('/orders') && r.request().method() === 'POST',
      { timeout: 20_000 },
    );
    await orderForm.getByRole('button', { name: 'اعتماد وحفظ الطلب' }).click();
    const orderRes = await saveOrderResp;
    expect(orderRes.status()).toBeLessThan(300);
    const ordJson = await orderRes.json();
    const orderNo = ordJson?.data?.order_no || ordJson?.order?.order_no || ordJson?.order_no || '';
    expect(orderNo.length).toBeGreaterThan(3);

    await page.goto('/vouchers', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: /سند قبض/ }).first().click();
    const vchForm = page.locator('form', { hasText: 'توزيع دفعات الصناديق والبنوك' }).first();
    await vchForm.waitFor({ state: 'visible', timeout: 15_000 });
    await vchForm.locator('input[list="receipt-parties"]').fill(custName);
    await vchForm.locator('input[placeholder="0.00"]').first().fill('30000');

    const saveVchResp = page.waitForResponse(
      (r) => r.url().includes('voucher') && r.request().method() === 'POST',
      { timeout: 20_000 },
    );
    await vchForm.getByRole('button', { name: 'اعتماد سند القبض' }).click();
    const vchRes = await saveVchResp;
    expect(vchRes.status()).toBeLessThan(300);

    await page.goto('/orders', { waitUntil: 'domcontentloaded' });
    await page.getByTestId('orders-tab-registry').click();
    const orderRow = page.locator('tr', { hasText: custName }).first();
    await expect(orderRow).toBeVisible({ timeout: 20_000 });
    await orderRow.locator('button[title="طباعة الفاتورة الحرارية 80mm"]').click();
    await expect(page.getByText('محرك ومركز الطباعة الموحد')).toBeVisible({ timeout: 15_000 });
    await expect(page.locator('body')).toContainText(custName);
    await expect(page.locator('body')).toContainText(orderNo);

    await page.goto('/reports', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });
    const tbWait = page.waitForResponse(
      (r) => r.url().includes('/api/reports/trial-balance') && r.status() === 200,
      { timeout: 20_000 },
    );
    await page.getByRole('button', { name: /ميزان المراجعة/ }).first().click();
    await tbWait;
    await expect(page.locator('main')).toContainText(/50,000|20,000|30,000|100,000|40,000|60,000/, { timeout: 15_000 });

    const jRes = await apiJson(page, '/api/journal');
    const jRows = extractArray(jRes.data);
    expect(jRows.length).toBeGreaterThan(0);

    expect(errs.pageErrors).toEqual([]);
    expect(errs.serverErrors).toEqual([]);
  });
});
