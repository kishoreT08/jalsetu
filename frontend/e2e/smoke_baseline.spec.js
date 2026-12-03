import { test, expect } from '@playwright/test';

test.describe('Phase M0 Baseline Smoke Test (Core Screens)', () => {
  test.beforeEach(async ({ page }) => {
    await page.setExtraHTTPHeaders({ 'X-Test-Bypass-Rate-Limit': 'true' });
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) await enBtn.click();
    await page.waitForLoadState('networkidle');
  });

  test('Main screens load live Karasangal GP data (Scorecard, Households, Assets Map, Tasks)', async ({ page }) => {
    // 1. Scorecard
    await expect(page).toHaveTitle(/JalSetu/i);
    await expect(page.getByText('Karasangal Gram Panchayat').first()).toBeVisible();
    await expect(page.getByText(/IND_01|1\. MGNREGS/i).first()).toBeVisible();
    await expect(page.getByText(/IND_10|10\. Active VWSC/i).first()).toBeVisible();

    // 2. Households Directory
    await page.getByRole('button', { name: /Households Directory/i }).click();
    await expect(page.locator('table').getByText('KAR-W01-H001')).toBeVisible({ timeout: 10000 });

    // 3. Water Assets Map
    await page.getByRole('button', { name: /Water Assets Map/i }).click();
    await expect(page.locator('.leaflet-container')).toBeVisible({ timeout: 10000 });

    // 4. Remedial Tasks
    await page.getByRole('button', { name: /Remedial Tasks/i }).click();
    await expect(page.getByText(/Remedial Tasks/i).first()).toBeVisible({ timeout: 10000 });
    await expect(page.locator('span, h3, h4, p').filter({ hasText: /IND_0\d/ }).first()).toBeVisible({ timeout: 10000 });
  });
});
