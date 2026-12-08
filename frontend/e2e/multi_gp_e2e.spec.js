import { test, expect } from '@playwright/test';

test.describe('Phase M1 Multi-GP Routing, Switcher & Isolation E2E', () => {
  test.beforeEach(async ({ page }) => {
    await page.setExtraHTTPHeaders({ 'X-Test-Bypass-Rate-Limit': 'true' });
  });

  test('Public GP route /gp/224151 shows Adappapattu sample data without Karasangal leakage', async ({ page }) => {
    await page.goto('/gp/224151');
    await page.waitForLoadState('networkidle');

    await expect(page.getByText(/Adappapattu Gram Panchayat/i).first()).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('Public Panchayat Portal • /gp/224151')).toBeVisible();

    // Masked households tab
    await page.getByRole('button', { name: /Masked Households/i }).click();
    await expect(page.getByText('ADP-W01-H001')).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('KAR-W01-H001')).toHaveCount(0);
  });

  test('Multi-GP Inspector can switch between Karasangal and Adappapattu cleanly', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    // Open LoginModal -> Manual sign in as inspector_kundrathur
    await page.getByRole('button', { name: /Resident|officer|worker|admin/i }).first().click();
    const credsBtn = page.getByRole('button', { name: /Sign in with Credentials|Credentials/i });
    if (await credsBtn.isVisible()) {
      await credsBtn.click();
    }
    await page.getByPlaceholder(/worker_karasangal/i).fill('inspector_kundrathur');
    await page.getByPlaceholder('••••••••').fill('password123');
    await page.getByRole('button', { name: /Sign In with JWT/i }).click();
    await page.waitForLoadState('networkidle');

    // Switch GP via top Navbar dropdown to ADP (gp_id = 2)
    const switcher = page.getByTestId('gp-switcher');
    await expect(switcher).toBeVisible({ timeout: 10000 });
    await switcher.selectOption({ label: 'ADP — Adappapattu (Sample Data)' });
    await page.waitForLoadState('networkidle');

    await expect(page.getByText(/Adappapattu Gram Panchayat/i).first()).toBeVisible({ timeout: 10000 });

    // Check Households tab shows ADP-W01-H001 and zero KAR-W01-H001
    await page.getByRole('button', { name: /Households Directory/i }).click();
    await expect(page.locator('table').getByText('ADP-W01-H001')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('table').getByText('KAR-W01-H001')).toHaveCount(0);
  });
});
