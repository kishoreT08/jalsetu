import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

async function openRoleSwitcherAndLogin(page, roleButtonPattern) {
  await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Panchayat Officer|Block Officer|District Officer|State Admin|Super Admin|System Admin/i }).click();
  await expect(page.getByText('1-Click Role Switcher')).toBeVisible({ timeout: 10000 });
  await page.locator('.animate-fade-in').getByRole('button', { name: roleButtonPattern }).click();
}

test.describe('Phase M4 Settings, Plugin Languages & Official PAI Export E2E', () => {
  test('1. Dropping a new language JSON file (Malayalam) adds it to Navbar switcher with zero code changes', async ({ page }) => {
    const mlPath = path.resolve(process.cwd(), 'src', 'i18n', 'locales', 'ml.json');
    const mlPlugin = {
      _meta: {
        code: 'ml',
        label: 'മലയാളം',
        nativeName: 'മലയാളം (Malayalam)',
        isMachineTranslated: true,
        needsReview: true,
      },
      translation: {
        appName: 'ജൽസേതു',
        tagline: 'ജലസമൃദ്ധ പഞ്ചായത്ത് പോർട്ടൽ',
      },
    };

    fs.writeFileSync(mlPath, JSON.stringify(mlPlugin, null, 2), 'utf8');
    try {
      // Allow Vite glob / HMR to pick up ml.json
      await page.waitForTimeout(800);
      await page.goto('/');

      const mlBtn = page.getByTestId('lang-btn-ml');
      await expect(mlBtn).toBeVisible({ timeout: 10000 });
      await expect(mlBtn).toContainText('മലയാളം');

      // Switch to Malayalam -> verify Malayalam brand + English fallback works seamlessly
      await mlBtn.click();
      await expect(page.locator('header').getByText('ജൽസേതു')).toBeVisible();
      // Fallback key from en.json when not defined in partial ml.json
      await expect(page.getByText(/Scorecard & 10 Indicators/i).first()).toBeVisible();
    } finally {
      if (fs.existsSync(mlPath)) fs.unlinkSync(mlPath);
      await page.waitForTimeout(500);
    }
  });

  test('2. Panchayat Officer edits GP settings with versioning, exports PAI & inspects Integration Stubs', async ({ page }) => {
    await page.goto('/');
    await openRoleSwitcherAndLogin(page, /Panchayat Officer/i);

    await page.getByRole('button', { name: /Settings & PAI Export/i }).click();
    await expect(page.getByTestId('settings-admin-view')).toBeVisible({ timeout: 10000 });

    // Edit Karasangal GP domestic tariff -> save new version with reason
    await page.getByTestId('setting-domestic-tariff').fill('75');
    await page.getByTestId('setting-change-reason').fill('E2E GP tariff adjustment check');
    await page.getByTestId('save-settings-btn').click();
    await expect(page.getByText(/Saved GP Settings v/i)).toBeVisible({ timeout: 10000 });

    // Check Version History shows new entry & Audit note
    await page.getByTestId('settings-tab-history').click();
    await expect(page.getByTestId('settings-history-list')).toContainText('E2E GP tariff adjustment check');

    // Check PAI Export Tab shows column mapping & verification disclaimer
    await page.getByTestId('settings-tab-pai').click();
    await expect(page.getByTestId('pai-export-excel-btn')).toBeVisible();
    await expect(page.getByTestId('pai-export-csv-btn')).toBeVisible();
    await expect(page.getByText(/To be verified against the official PAI portal/i).first()).toBeVisible();

    // Check Integration Stubs tab shows is_live: false stub mode
    await page.getByTestId('settings-tab-stubs').click();
    await expect(page.getByTestId('settings-stubs-panel')).toContainText(/STUB ONLY/i);
  });
});
