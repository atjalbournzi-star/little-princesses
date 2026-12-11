// tests/e2e/04_print_pdf_excel.spec.mjs  Programmatic PDF & Excel Export Integrity Audit (<= 220L)
import fs from 'node:fs';
import { test, expect } from '@playwright/test';
import { loginViaUi, apiJson, attachErrorMonitor } from './helpers.mjs';

function extractNumericTokens(text) {
  return (String(text || '').match(/-?\d[\d,]*(?:\.\d+)?/g) || [])
    .map((s) => Number(s.replace(/,/g, '')))
    .filter((n) => Number.isFinite(n));
}

test.describe('Wave 15  Print CSS, Arabic PDF Generation & Excel Export Audit', () => {
  test('Excel (.xls) export has UTF-8 BOM, valid Arabic text, XSS escaping, and matches screen totals (0.0 diff)', async ({ page }) => {
    const errs = attachErrorMonitor(page);
    await loginViaUi(page);

    const localToday = await page.evaluate(() => {
      const d = new Date();
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    });

    const tag = `EXP-${Date.now()}`;
    const custName = `عميلة تقرير التصدير ${tag}`;
    const cRes = await apiJson(page, '/api/crm/customers', {
      method: 'POST',
      body: JSON.stringify({ name: custName, phone: `77${String(Date.now()).slice(-7)}` }),
    });
    expect(cRes.ok, `Customer seed failed: ${JSON.stringify(cRes.data)}`).toBeTruthy();
    const custId = cRes.data?.data?.id || cRes.data?.data?.customer_id || cRes.data?.id || '';

    const oRes = await apiJson(page, '/api/sales/orders', {
      method: 'POST',
      body: JSON.stringify({
        customer_id: custId,
        customer_name: custName,
        product_name: `فستان تصدير ${tag}`,
        qty: 1,
        total: 42000,
        total_amount: 42000,
        paid: 42000,
        paid_amount: 42000,
        payment_method: 'نقد (كاش)',
        order_date: localToday,
        delivery_date: localToday,
      }),
    });
    expect(oRes.ok, `Order seed failed: ${JSON.stringify(oRes.data)}`).toBeTruthy();

    await page.goto('/reports', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });

    const tbRespPromise = page.waitForResponse(
      (r) => r.url().includes('/api/reports/trial-balance') && r.status() === 200,
      { timeout: 25_000 },
    );
    const tbBtn = page.getByRole('button', { name: /ميزان المراجعة/ }).first();
    await tbBtn.waitFor({ state: 'visible', timeout: 15_000 });
    await tbBtn.click();
    await tbRespPromise;

    let screenNums = [];
    await expect.poll(async () => {
      const txt = await page.locator('main').innerText();
      screenNums = extractNumericTokens(txt);
      return screenNums.some((n) => n >= 42000);
    }, { timeout: 15_000, message: 'Trial balance table did not render >= 42000' }).toBeTruthy();

    const dlPromise = page.waitForEvent('download', { timeout: 20_000 });
    await page.locator('button[title="تصدير التقرير إلى Excel"]').click();
    const download = await dlPromise;
    expect(download.suggestedFilename()).toMatch(/\.xls$/i);

    const filePath = await download.path();
    expect(filePath).toBeTruthy();
    const rawBuf = fs.readFileSync(filePath);
    expect(rawBuf[0]).toBe(0xef);
    expect(rawBuf[1]).toBe(0xbb);
    expect(rawBuf[2]).toBe(0xbf);

    const htmlStr = rawBuf.toString('utf8');
    expect(htmlStr).toContain('dir="rtl"');
    expect(htmlStr).toContain('ميزان المراجعة');
    expect(htmlStr).not.toContain('<script');

    const trMatches = [...htmlStr.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/gi)];
    expect(trMatches.length).toBeGreaterThanOrEqual(3);
    const totalRowHtml = trMatches[trMatches.length - 1][1];
    const tdNums = [...totalRowHtml.matchAll(/<td[^>]*>([\s\S]*?)<\/td>/gi)]
      .map((m) => Number(m[1].replace(/<[^>]+>/g, '').replace(/,/g, '').trim()))
      .filter((n) => Number.isFinite(n));
    expect(tdNums.length).toBeGreaterThanOrEqual(4);
    const grandDebit = tdNums[1];
    const grandCredit = tdNums[2];
    expect(grandDebit).toBeGreaterThanOrEqual(42000);
    expect(Math.abs(grandDebit - grandCredit)).toBeLessThan(0.01);
    expect(screenNums.some((n) => Math.abs(n - grandDebit) < 0.01)).toBeTruthy();

    await page.emulateMedia({ media: 'print' });
    const printAudit = await page.evaluate(async () => {
      await document.fonts.ready;
      const hiddenControls = Array.from(document.querySelectorAll('.print-hidden, aside, nav'))
        .filter((el) => getComputedStyle(el).display !== 'none').length;
      const firstRow = document.querySelector('table tr');
      const rowStyle = firstRow ? getComputedStyle(firstRow) : null;
      const breakInside = rowStyle ? (rowStyle.breakInside || rowStyle.pageBreakInside || '') : '';
      return {
        hiddenControls,
        hasTable: Boolean(document.querySelector('table')),
        breakInside,
        fontsCount: document.fonts.size,
      };
    });
    expect(printAudit.hasTable).toBeTruthy();
    expect(printAudit.hiddenControls).toBe(0);
    expect(printAudit.breakInside).toContain('avoid');
    expect(printAudit.fontsCount).toBeGreaterThan(0);

    const pdfBuf = await page.pdf({ format: 'A4', printBackground: true });
    expect(pdfBuf.subarray(0, 5).toString('ascii')).toBe('%PDF-');
    expect(pdfBuf.length).toBeGreaterThan(5_000);
    await page.emulateMedia({ media: 'screen' });

    expect(errs.pageErrors).toEqual([]);
    expect(errs.serverErrors).toEqual([]);
  });
});
