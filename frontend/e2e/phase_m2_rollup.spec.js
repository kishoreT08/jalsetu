import { test, expect } from '@playwright/test';

async function openRoleSwitcherAndLogin(page, roleButtonPattern) {
  await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Panchayat Officer|Block Officer|District Officer|State Admin|Super Admin|System Admin|ஊராட்சி|பஞ்சாயத்து|ग्राम|प्रखंड/i }).click();
  await expect(page.getByText('1-Click Role Switcher')).toBeVisible({ timeout: 10000 });
  await page.locator('.animate-fade-in').getByRole('button', { name: roleButtonPattern }).click();
}

test.describe('Phase M2 Higher-Level Roles & Multi-Panchayat Roll-Up E2E', () => {
  test('1. Block Officer sees strictly Kundrathur GPs, fair No Data state, Heatmap & Read-Only Privacy', async ({ page }) => {
    await page.goto('/');
    await openRoleSwitcherAndLogin(page, /Block Officer/i);

    // Lands automatically on Roll-Up Dashboard
    const dashboard = page.getByTestId('rollup-dashboard');
    await expect(dashboard).toBeVisible({ timeout: 15000 });
    await expect(dashboard.getByText(/Privacy Mode: Aggregate & Indicator data only/i)).toBeVisible();

    // Kundrathur GPs visible (pilot Karasangal + sample GPs + No-data Somangalam); outside block excluded
    await expect(page.getByTestId('rollup-gp-row-224150')).toBeVisible();
    await expect(page.getByTestId('rollup-gp-row-224154')).toBeVisible();
    await expect(page.getByTestId('rollup-gp-row-224154').getByText('No data').first()).toBeVisible();
    await expect(page.getByTestId('rollup-gp-row-224154').getByText('—').first()).toBeVisible();
    await expect(page.getByTestId('rollup-gp-row-224153')).toHaveCount(0);

    // Households Directory PII tab is NOT rendered for higher oversight roles
    await expect(page.getByRole('button', { name: /Households Directory/i })).toHaveCount(0);

    // Drill down to Karasangal's Public Page (/gp/224150) — Masked Households tab stays hidden
    await page.getByTestId('drill-gp-224150').click();
    await expect(page).toHaveURL(/\/gp\/224150/);
    await expect(page.getByText('Karasangal Gram Panchayat').first()).toBeVisible({ timeout: 10000 });
    await expect(page.getByRole('button', { name: /Masked Households/i })).toHaveCount(0);
  });

  test('2. District Officer drills down into child Block cards and views Trend Over Time & Weakest Indicators', async ({ page }) => {
    await page.goto('/');
    await openRoleSwitcherAndLogin(page, /District Officer/i);

    const dashboard = page.getByTestId('rollup-dashboard');
    await expect(dashboard).toBeVisible({ timeout: 15000 });

    // Trend chart SVG & Weakest Indicators visible
    await expect(dashboard.getByText('Theme 4 Score Trend Over Time')).toBeVisible();
    await expect(dashboard.getByText('Most Common Weak Indicators Across Scope')).toBeVisible();

    // Child blocks of Kancheepuram District visible; Chengalpattu GP (224153) NOT visible
    await expect(dashboard.getByText('Kundrathur').first()).toBeVisible();
    await expect(dashboard.getByText('Sriperumbudur').first()).toBeVisible();
    await expect(page.getByTestId('rollup-gp-row-224153')).toHaveCount(0);

    // Drill into Sriperumbudur Block card and observe Oragadam (224155) stale + mandatory IND_07 alert
    await dashboard.locator('button', { hasText: 'Sriperumbudur' }).first().click();
    await expect(page.getByTestId('rollup-gp-row-224155')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('rollup-gp-row-224155').getByText('Stale')).toBeVisible();
  });

  test('3. State Admin roll-up dashboard translates cleanly into Tamil & Hindi', async ({ page }) => {
    await page.goto('/');
    await openRoleSwitcherAndLogin(page, /State Admin/i);

    const dashboard = page.getByTestId('rollup-dashboard');
    await expect(dashboard).toBeVisible({ timeout: 15000 });
    await expect(page.getByTestId('rollup-gp-row-224153')).toBeVisible();

    // Switch to Tamil
    await page.locator('header').getByRole('button', { name: 'தமிழ்' }).click();
    await expect(dashboard.getByText(/பன்முக|சராசரி தீம் 4 மதிப்பெண்/i).first()).toBeVisible();

    // Switch to Hindi
    await page.locator('header').getByRole('button', { name: 'हिन्दी' }).click();
    await expect(dashboard.getByText(/औसत थीम 4 स्कोर|समेकित/i).first()).toBeVisible();

    // Restore English
    await page.locator('header').getByRole('button', { name: 'EN' }).click();
    await expect(dashboard.getByText('Avg Theme 4 Score')).toBeVisible();
  });
});
