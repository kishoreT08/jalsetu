import { test, expect } from '@playwright/test';

async function openRoleSwitcherAndLogin(page, roleButtonPattern) {
  await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Panchayat Officer|Block Officer|District Officer|State Admin|Super Admin|System Admin/i }).click();
  await expect(page.getByText('1-Click Role Switcher')).toBeVisible({ timeout: 10000 });
  await page.locator('.animate-fade-in').getByRole('button', { name: roleButtonPattern }).click();
}

test.describe('Phase M3 Self-Service GP Onboarding, Approval & Bulk Import E2E', () => {
  test('Full lifecycle: Register GP -> Pending Gate -> Block Approval -> CSV Error Catch -> Clean Import -> Rollback', async ({ page }) => {
    await page.goto('/');

    // 1. Open GP Registration Modal from Navbar
    await page.getByTestId('navbar-register-gp-btn').click();
    const modal = page.getByTestId('gp-registration-modal');
    await expect(modal).toBeVisible();

    // Select Padappai (LGD 224157, Kundrathur Block) from LGD Catalog
    await page.getByTestId('reg-lgd-search').fill('Padappai');
    await page.getByTestId('lgd-option-224157').click();
    await page.getByTestId('reg-next-step1').click();

    // Fill officer details + Verify OTP stub
    await page.getByTestId('reg-officer-name').fill('T. Rajesh');
    await page.getByTestId('reg-officer-email').fill('rajesh.pdp@tn.gov.in');
    await page.getByTestId('reg-username').fill('officer_pdp_e2e');
    await page.getByTestId('reg-password').fill('password123');
    await page.getByTestId('reg-phone-input').fill('9840665544');
    await page.getByTestId('reg-send-otp-btn').click();

    const otpHint = await page.getByTestId('reg-dev-otp').textContent();
    await page.getByTestId('reg-otp-input').fill(otpHint.trim());
    await page.getByTestId('reg-verify-otp-btn').click();
    await expect(page.getByTestId('reg-phone-verified')).toBeVisible();
    await page.getByTestId('reg-next-step2').click();

    // Accept Privacy Notice and Submit Registration
    await page.getByTestId('reg-privacy-checkbox').check();
    await page.getByTestId('reg-submit-btn').click();

    // Pending Approval Lockout screen appears — production features are blocked
    await expect(page.getByTestId('pending-gp-banner')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('pending-gp-banner').getByText('Padappai Gram Panchayat')).toBeVisible();

    // 2. Block Officer approves Padappai GP from Oversight Console
    await openRoleSwitcherAndLogin(page, /Block Officer/i);
    await expect(page.getByTestId('rollup-approvals-panel')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('reg-request-224157')).toBeVisible();
    await page.getByTestId('approve-gp-224157').click();
    await expect(page.getByTestId('reg-request-224157')).toContainText(/approved/i);

    // 3. Log in as the newly approved Padappai GP officer via JWT Credentials tab
    await page.locator('header').getByRole('button', { name: /Block Officer/i }).click();
    await page.getByRole('button', { name: /Credentials Login/i }).click();
    await page.locator('input[placeholder*="worker_karasangal"]').fill('officer_pdp_e2e');
    await page.locator('input[type="password"]').fill('password123');
    await page.getByRole('button', { name: /Sign In with JWT/i }).click();

    // Open Onboarding & Import tab
    await page.getByRole('button', { name: /Onboarding & Import/i }).click();
    await expect(page.getByTestId('onboarding-wizard-view')).toBeVisible({ timeout: 10000 });

    // Upload CSV with 1 deliberate error -> preview shows Line 2 error & blocks Commit
    const errCsv =
      'external_key,house_id,ward_no,resident_name,has_tap_connection,tap_functional,daily_supply_hours\n' +
      'EXT-PDP-1,PDP-W01-H001,1,தமிழ் குமார்,true,true,30\n';
    await page.getByTestId('import-file-input').setInputFiles({
      name: 'bad_hh.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(errCsv, 'utf-8'),
    });
    await page.getByTestId('import-preview-btn').click();
    await expect(page.getByTestId('import-errors-panel')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('import-errors-panel')).toContainText('Line 2');
    await expect(page.getByTestId('import-commit-btn')).toHaveCount(0);

    // Fix CSV with valid Tamil + Hindi rows -> Preview passes -> Commit
    const okCsv =
      'external_key,house_id,ward_no,resident_name,has_tap_connection,tap_functional,daily_supply_hours\n' +
      'EXT-PDP-1,PDP-W01-H001,1,தமிழ் குமார்,true,true,2.5\n' +
      'EXT-PDP-2,PDP-W02-H001,2,रमेश कुमार,true,true,3.0\n';
    await page.getByTestId('import-file-input').setInputFiles({
      name: 'ok_hh.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(okCsv, 'utf-8'),
    });
    await page.getByTestId('import-preview-btn').click();
    await expect(page.getByTestId('import-commit-btn')).toBeVisible({ timeout: 10000 });
    await page.getByTestId('import-commit-btn').click();
    await expect(page.getByText(/Committed batch/i)).toBeVisible({ timeout: 10000 });

    // Rollback the committed batch cleanly
    const rollbackBtn = page.getByRole('button', { name: /Rollback Whole Batch/i }).first();
    await expect(rollbackBtn).toBeVisible();
    await rollbackBtn.click();
    await expect(page.getByText(/rolled back cleanly/i)).toBeVisible({ timeout: 10000 });
  });
});
