import { test, expect } from '@playwright/test';

async function openRoleSwitcherAndLogin(page, roleButtonPattern) {
  await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Panchayat Officer|Block Officer|District Officer|State Admin|Super Admin|System Admin/i }).click();
  await expect(page.getByText('1-Click Role Switcher')).toBeVisible({ timeout: 10000 });
  await page.locator('.animate-fade-in').getByRole('button', { name: roleButtonPattern }).click();
}

test.describe('Phase M5 End-to-End Multi-GP Onboarding, CSV Import, AI Update & Roll-Up Acceptance', () => {
  test('New GP registers -> Block Officer approves -> CSV import -> AI Confirm indicator update -> Roll-Up reflects score', async ({ page }) => {
    await page.setExtraHTTPHeaders({ 'X-Test-Bypass-Rate-Limit': 'true' });
    await page.goto('/');

    // Ensure English UI for predictable selectors
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) await enBtn.click();

    // 1. Register Salamangalam GP (LGD 224161, Kundrathur Block)
    await page.getByTestId('navbar-register-gp-btn').click();
    await expect(page.getByTestId('gp-registration-modal')).toBeVisible();
    await page.getByTestId('reg-lgd-search').fill('Salamangalam');
    await page.getByTestId('lgd-option-224161').click();
    await page.getByTestId('reg-next-step1').click();

    await page.getByTestId('reg-officer-name').fill('R. Meenakshi');
    await page.getByTestId('reg-officer-email').fill('meenakshi.slm@tn.gov.in');
    await page.getByTestId('reg-username').fill('officer_slm_m5');
    await page.getByTestId('reg-password').fill('password123');
    await page.getByTestId('reg-phone-input').fill('9840771122');
    await page.getByTestId('reg-send-otp-btn').click();

    const otpCode = await page.getByTestId('reg-dev-otp').textContent();
    await page.getByTestId('reg-otp-input').fill(otpCode.trim());
    await page.getByTestId('reg-verify-otp-btn').click();
    await expect(page.getByTestId('reg-phone-verified')).toBeVisible();
    await page.getByTestId('reg-next-step2').click();

    await page.getByTestId('reg-privacy-checkbox').check();
    await page.getByTestId('reg-submit-btn').click();

    await expect(page.getByTestId('pending-gp-banner')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('pending-gp-banner')).toContainText('Salamangalam');

    // 2. Block Officer approves Salamangalam GP in Roll-Up Dashboard
    await openRoleSwitcherAndLogin(page, /Block Officer/i);
    await expect(page.getByTestId('rollup-approvals-panel')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('reg-request-224161')).toBeVisible();
    await page.getByTestId('approve-gp-224161').click();
    await expect(page.getByTestId('reg-request-224161')).toContainText(/approved/i);

    // Confirm Salamangalam appears on Roll-Up table initially with "No data"
    await page.getByTestId('rollup-search-input').fill('Salamangalam');
    await expect(page.getByText('Salamangalam Gram Panchayat').first()).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('No data').first()).toBeVisible();

    // 3. Log in as new Salamangalam Officer via JWT Credentials tab
    await page.locator('header').getByRole('button', { name: /Block Officer/i }).click();
    await page.getByRole('button', { name: /Credentials Login/i }).click();
    await page.locator('input[placeholder*="worker_karasangal"]').fill('officer_slm_m5');
    await page.locator('input[type="password"]').fill('password123');
    await page.getByRole('button', { name: /Sign In with JWT/i }).click();
    await expect(page.locator('header').getByText('Salamangalam Gram Panchayat').first()).toBeVisible({ timeout: 10000 });

    // 4. Import households CSV cleanly (with Tamil UTF-8 citizen name)
    await page.getByRole('button', { name: /Onboarding & Import/i }).click();
    await expect(page.getByTestId('onboarding-wizard-view')).toBeVisible({ timeout: 10000 });

    const hhCsv =
      'external_key,house_id,ward_no,resident_name,has_tap_connection,tap_functional,daily_supply_hours\n' +
      'EXT-SLM-1,SLM-W01-H001,1,தமிழ் செல்வி,true,true,3.0\n' +
      'EXT-SLM-2,SLM-W01-H002,1,கார்த்திக் ராஜ்,true,true,2.5\n';
    await page.getByTestId('import-file-input').setInputFiles({
      name: 'salamangalam_hh.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(hhCsv, 'utf-8'),
    });
    await page.getByTestId('import-preview-btn').click();
    await expect(page.getByTestId('import-commit-btn')).toBeVisible({ timeout: 10000 });
    await page.getByTestId('import-commit-btn').click();
    await expect(page.getByText(/Committed batch/i)).toBeVisible({ timeout: 10000 });

    // 5. Officer updates IND_03 via AI Assistant using Confirm Card -> Apply
    await page.getByTestId('ai-assistant-fab').click();
    const panel = page.getByTestId('ai-assistant-panel');
    await expect(panel).toBeVisible();

    await panel.getByTestId('ai-chat-input').fill('Update IND_03 numerator to 8 denominator to 8');
    await panel.getByTestId('ai-send-btn').click();

    const confirmCard = panel.locator('[data-testid^="confirm-card-"]').first();
    await expect(confirmCard).toBeVisible({ timeout: 15000 });
    await expect(confirmCard).toContainText('IND_03');

    await confirmCard.locator('[data-testid^="apply-action-"]').click();
    await expect(confirmCard.getByText(/Saved & logged to Audit Trail/i)).toBeVisible({ timeout: 10000 });
    await page.getByTestId('ai-close-btn').click();

    // 6. Switch back to Block Officer -> verify updated score appears cleanly in Roll-Up Dashboard!
    await openRoleSwitcherAndLogin(page, /Block Officer/i);
    await expect(page.getByTestId('rollup-search-input')).toBeVisible({ timeout: 10000 });
    await page.getByTestId('rollup-search-input').fill('Salamangalam');
    const row = page.locator('tr', { hasText: 'Salamangalam' }).first();
    await expect(row).toBeVisible({ timeout: 10000 });
    await expect(row).not.toContainText('No data');
    await expect(row).toContainText('100.0');
  });
});
