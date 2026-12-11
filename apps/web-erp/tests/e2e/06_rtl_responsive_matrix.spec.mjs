// tests/e2e/06_rtl_responsive_matrix.spec.mjs  Cross-Browser RTL, LTR-Islands & Responsive Audit (<= 220L)
import { test, expect } from '@playwright/test';
import { loginViaUi, attachErrorMonitor } from './helpers.mjs';

const VIEWPORTS = [
  { name: 'desktop', width: 1440, height: 900 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'mobile', width: 390, height: 844 },
];

const AUDIT_ROUTES = ['dashboard', 'customers', 'orders', 'accounts', 'reports'];

test.describe('Wave 15  RTL, Arabic Fonts, LTR Islands & Responsive Matrix', () => {
  test('Key ERP screens maintain RTL integrity, LTR numeric islands, and zero layout overlap across viewports', async ({ page }) => {
    const errs = attachErrorMonitor(page);
    await loginViaUi(page);

    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });

      for (const route of AUDIT_ROUTES) {
        await page.goto(`/${route}`, { waitUntil: 'domcontentloaded' });
        await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });
        await page.waitForTimeout(350);

        const audit = await page.evaluate(async () => {
          await document.fonts.ready;
          const html = document.documentElement;
          const overflowPx = html.scrollWidth - window.innerWidth;

          const ltrNodes = Array.from(document.querySelectorAll('[dir="ltr"]')).filter((el) => {
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
          });
          const brokenLtr = ltrNodes.filter((el) => getComputedStyle(el).direction !== 'ltr').length;

          let headerOverlaps = 0;
          for (const table of document.querySelectorAll('table')) {
            const ths = Array.from(table.querySelectorAll('thead th'))
              .map((th) => th.getBoundingClientRect())
              .filter((r) => r.width > 0 && r.height > 0);
            for (let i = 0; i < ths.length; i += 1) {
              for (let j = i + 1; j < ths.length; j += 1) {
                const a = ths[i];
                const b = ths[j];
                const sameRow = Math.abs(a.top - b.top) < 6;
                const xOverlap = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                if (sameRow && xOverlap > 2) headerOverlaps += 1;
              }
            }
          }

          return {
            dir: html.getAttribute('dir'),
            lang: html.getAttribute('lang') || '',
            overflowPx,
            brokenLtr,
            headerOverlaps,
            fontsLoaded: document.fonts.size,
          };
        });

        expect(audit.dir, `[${vp.name} /${route}] root dir must be rtl`).toBe('rtl');
        expect(audit.lang.startsWith('ar'), `[${vp.name} /${route}] lang must be Arabic`).toBeTruthy();
        expect(audit.brokenLtr, `[${vp.name} /${route}] LTR islands reversed`).toBe(0);
        expect(audit.headerOverlaps, `[${vp.name} /${route}] overlapping table headers`).toBe(0);
        expect(audit.overflowPx, `[${vp.name} /${route}] horizontal overflow (${audit.overflowPx}px)`).toBeLessThanOrEqual(8);
      }
    }

    expect(errs.pageErrors).toEqual([]);
  });
});
