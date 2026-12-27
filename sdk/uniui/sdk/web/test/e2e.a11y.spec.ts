import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const VIEWPORTS = [
  { name: 'mobile', width: 360, height: 800 },
  { name: 'desktop', width: 1440, height: 900 },
] as const;

for (const vp of VIEWPORTS) {
  test.describe(`Preview E2E & Accessibility (${vp.name} ${vp.width}x${vp.height})`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } });

    test('passes WCAG 2.0/2.1 A/AA, zero horizontal overflow, valid interactive bounds, and zero pageerror', async ({
      page,
    }) => {
      const pageErrors: Error[] = [];
      page.on('pageerror', (err) => {
        pageErrors.push(err);
      });

      await page.goto('http://127.0.0.1:4173/', { waitUntil: 'networkidle' });

      // 1. Axe-core WCAG 2.0/2.1 A & AA audit
      const accessibilityScanResults = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
        .analyze();

      expect(
        accessibilityScanResults.violations,
        `Axe violations on ${vp.name}: ${JSON.stringify(accessibilityScanResults.violations, null, 2)}`,
      ).toHaveLength(0);

      // 2. Zero horizontal overflow
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));
      expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.innerWidth);

      // 3. Interactive elements bounding box check
      const interactiveLocator = page.locator(
        'button, a[href], input, select, textarea, [role="button"], [tabindex]:not([tabindex="-1"])',
      );
      const count = await interactiveLocator.count();
      expect(count).toBeGreaterThan(0);

      for (let i = 0; i < count; i++) {
        const el = interactiveLocator.nth(i);
        if (await el.isVisible()) {
          const box = await el.boundingBox();
          expect(box, `Visible interactive element #${i} should have a bounding box`).not.toBeNull();
          if (box) {
            expect(box.width, `Interactive element #${i} width`).toBeGreaterThan(0);
            expect(box.height, `Interactive element #${i} height`).toBeGreaterThan(0);
            expect(box.x, `Interactive element #${i} x >= 0`).toBeGreaterThanOrEqual(-1);
            expect(
              box.x + box.width,
              `Interactive element #${i} right edge within viewport`,
            ).toBeLessThanOrEqual(vp.width + 1);
          }
        }
      }

      // 4. Zero uncaught pageerror
      expect(pageErrors).toHaveLength(0);
    });
  });
}
