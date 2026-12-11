// tests/e2e/05_modules_smoke_rbac.spec.mjs  Full 18-Module Smoke + Real UI RBAC Guard (<= 220L)
import { test, expect } from '@playwright/test';
import { loginViaUi, loadE2eContext, attachErrorMonitor } from './helpers.mjs';

const ALL_MODULE_ROUTES = [
  'dashboard', 'customers', 'products', 'orders',
  'factory', 'measurement', 'feedback',
  'inventory', 'purchases',
  'accounts', 'vouchers', 'expenses', 'treasury_ops', 'fixed_assets', 'reports',
  'hr', 'marketing', 'settings',
];

test.describe('Wave 15  Full ERP Module Smoke & UI RBAC Enforcement', () => {
  test('Admin loads all 18 ERP modules cleanly with zero crashes or 5xx API failures', async ({ page }) => {
    const errs = attachErrorMonitor(page);
    await loginViaUi(page);

    for (const tab of ALL_MODULE_ROUTES) {
      await page.goto(`/${tab}`, { waitUntil: 'domcontentloaded' });
      const main = page.locator('main').first();
      await expect(main, `Missing <main> on /${tab}`).toBeVisible({ timeout: 20_000 });
      await page.waitForTimeout(300);
      const bodyText = await main.innerText();
      expect(bodyText.trim().length, `Blank screen on /${tab}`).toBeGreaterThan(10);
      expect(bodyText, `ErrorBoundary triggered on /${tab}`).not.toContain('حدث خطأ غير متوقع في هذه الوحدة');
    }

    expect(errs.pageErrors, `Uncaught page errors: ${errs.pageErrors.join(' | ')}`).toEqual([]);
    expect(errs.serverErrors, `5xx API errors: ${errs.serverErrors.join(' | ')}`).toEqual([]);
  });

  test('Restricted tailor role is blocked from finance/HR/settings tabs in UI', async ({ page }) => {
    const ctx = loadE2eContext();
    await loginViaUi(page, ctx.restricted);

    for (const forbidden of ['accounts', 'settings', 'hr']) {
      await page.goto(`/${forbidden}`, { waitUntil: 'domcontentloaded' });
      await page.waitForTimeout(600);
      const currentPath = new URL(page.url()).pathname;
      const bodyText = await page.locator('body').innerText();
      const blockedByRedirect = !currentPath.endsWith(`/${forbidden}`);
      const blockedByGuard = bodyText.includes('لا تملك الصلاحية');
      expect(
        blockedByRedirect || blockedByGuard,
        `Tailor unexpectedly accessed /${forbidden} (url=${currentPath})`,
      ).toBeTruthy();
    }

    await page.goto('/factory', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });
  });
});
