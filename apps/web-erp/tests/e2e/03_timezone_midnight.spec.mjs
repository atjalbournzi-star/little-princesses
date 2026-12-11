// tests/e2e/03_timezone_midnight.spec.mjs  00:30 (+03:00) vs 21:30 UTC Edge Case (<= 220L)
import { test, expect } from '@playwright/test';
import { loginViaUi, apiJson, extractArray, openOrderFormModal } from './helpers.mjs';

test.use({ timezoneId: 'Asia/Riyadh' });

test.describe('Wave 15  Timezone Midnight Boundary (+03:00 vs UTC)', () => {
  test('Invoice created at 00:30 (+03:00 / 21:30 prev UTC day) records user local date everywhere', async ({ page }) => {
    await page.clock.install({ time: new Date('2026-06-15T00:30:00+03:00') });
    await loginViaUi(page);

    const clockCheck = await page.evaluate(() => ({
      utcDate: new Date().toISOString().slice(0, 10),
      localDate: `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, '0')}-${String(new Date().getDate()).padStart(2, '0')}`,
      offsetMinutes: new Date().getTimezoneOffset(),
    }));
    expect(clockCheck.utcDate).toBe('2026-06-14');
    expect(clockCheck.localDate).toBe('2026-06-15');
    expect(clockCheck.offsetMinutes).toBe(-180);

    const tag = `TZ-${Date.now()}`;
    const custName = `عميلة منتصف الليل ${tag}`;
    const prodName = `فستان توقيت ${tag}`;
    const cRes = await apiJson(page, '/api/crm/customers', {
      method: 'POST',
      body: JSON.stringify({ name: custName, phone: `77${String(Date.now()).slice(-7)}` }),
    });
    expect(cRes.ok, `Customer seed failed: ${JSON.stringify(cRes.data)}`).toBeTruthy();

    const pRes = await apiJson(page, '/api/products', {
      method: 'POST',
      body: JSON.stringify({ name: prodName, sell_price: 25000, category: 'فساتين', target_segment: 'GIRLS_DRESS' }),
    });
    expect(pRes.ok, `Product seed failed: ${JSON.stringify(pRes.data)}`).toBeTruthy();

    const form = await openOrderFormModal(page);
    const orderDateVal = await form.locator('input[type="date"]').nth(0).inputValue();
    expect(orderDateVal, 'OrderFormModal defaulted to UTC previous day instead of user local date').toBe('2026-06-15');

    const custSel = form.locator('select', { has: page.locator('option', { hasText: '-- اختر العميل --' }) });
    const prodSel = form.locator('select', { has: page.locator('option', { hasText: '-- اختر الصنف / الموديل --' }) });
    await expect(custSel.locator(`option[value="${custName}"]`)).toBeAttached({ timeout: 15_000 });
    await expect(prodSel.locator(`option[value="${prodName}"]`)).toBeAttached({ timeout: 15_000 });
    await custSel.selectOption({ value: custName });
    await prodSel.selectOption({ value: prodName });

    await form.locator('label:has-text("الإجمالي الكلي") + input').fill('25000');
    await form.locator('label:has-text("المدفوع / العربون") + input').fill('10000');

    const postOrder = page.waitForResponse(
      (r) => r.url().includes('/orders') && r.request().method() === 'POST',
      { timeout: 20_000 },
    );
    await form.getByRole('button', { name: 'اعتماد وحفظ الطلب' }).click();
    const orderResp = await postOrder;
    const orderRaw = await orderResp.text();
    expect(orderResp.status(), orderRaw).toBeLessThan(300);
    const saved = JSON.parse(orderRaw);
    const ord = saved?.data || saved?.order || saved;
    expect(String(ord?.order_date || '').slice(0, 10)).toBe('2026-06-15');

    const ordList = await apiJson(page, '/api/sales/orders');
    const foundOrd = extractArray(ordList.data).find((o) => (o.order_no || o.id) === (ord.order_no || ord.id));
    expect(String(foundOrd?.order_date || '').slice(0, 10)).toBe('2026-06-15');

    const jList = await apiJson(page, '/api/journal');
    const relatedJournal = extractArray(jList.data).filter(
      (j) => String(j.ref_id || j.notes || '').includes(ord.order_no || '') || String(j.date || j.entry_date || '').startsWith('2026-06-15'),
    );
    expect(relatedJournal.length).toBeGreaterThan(0);
    for (const je of relatedJournal) {
      expect(String(je.date || je.entry_date || '').slice(0, 10)).not.toBe('2026-06-14');
    }
  });
});
