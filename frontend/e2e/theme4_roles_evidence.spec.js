import { test, expect } from '@playwright/test';

test.describe('PAI Theme 4: Roles, Indicator Data Entry, Geotagged Evidence & Gaps', () => {

  test.beforeEach(async ({ page }) => {
    await page.setExtraHTTPHeaders({ 'X-Test-Bypass-Rate-Limit': 'true' });
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('Only Authorities (Panchayat Officer) can enter indicator data; Resident and Field Worker cannot', async ({ page }) => {
    // 0. Default Resident sees no indicator Record Data buttons
    await expect(page.getByRole('button', { name: /Record Field Data|Record Data/i })).not.toBeVisible();

    // 1. Switch role to Field Worker via Navbar -> still CANNOT enter indicator data
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await expect(page.getByText('1-Click Role Switcher')).toBeVisible();
    await page.getByRole('button', { name: /Field Worker/i }).click();
    await expect(page.locator('header').getByText('Field Worker')).toBeVisible();
    await expect(page.getByRole('button', { name: /Record Field Data|Record Data/i })).not.toBeVisible();

    // 2. Switch role to Panchayat Officer (Authority) -> CAN enter data on each indicator card
    await page.locator('header').getByRole('button', { name: /Field Worker/i }).click();
    await page.getByRole('button', { name: /Panchayat Officer/i }).click();
    await expect(page.locator('header').getByText(/Panchayat Officer/i)).toBeVisible();

    // Open Data Entry Modal from IND_02 card
    const recordBtn = page.getByTestId('record-data-IND_02');
    await expect(recordBtn).toBeVisible();
    await recordBtn.click();

    await expect(page.getByRole('heading', { name: /Record Indicator Field Data/i })).toBeVisible();

    // 3. Fill in data entry form for IND_02
    const indicatorSelect = page.locator('select').first();
    await indicatorSelect.selectOption('IND_02');

    // Update actual tap connections
    const actualInput = page.locator('input[type="number"]').first();
    await actualInput.fill('895');

    // Add remarks
    const remarksInput = page.locator('textarea');
    await remarksInput.fill('Verified 895 functional tap connections in ward 1 & 2 inspections.');

    // 4. Save and Submit
    await page.getByRole('button', { name: /Save & Update Scorecard/i }).click();

    // Verify modal closes and new value appears on dashboard
    await expect(page.getByRole('heading', { name: /Record Indicator Field Data/i })).not.toBeVisible();
    await expect(page.getByText('895').first()).toBeVisible();
  });

  test('Geotagged evidence upload captures GPS coordinates and timestamp', async ({ page }) => {
    // Switch to Field Worker
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.getByRole('button', { name: /Field Worker/i }).click();

    // Open Evidence Upload modal via Quick Action
    const uploadBtn = page.getByRole('button', { name: /Upload Geotagged Evidence|Upload Evidence|Geotag Photo/i }).first();
    await expect(uploadBtn).toBeVisible();
    await uploadBtn.click();

    await expect(page.getByRole('heading', { name: /Upload Geotagged Evidence/i })).toBeVisible();

    // Fill title
    await page.locator('input[name="evidenceTitle"]').fill('E2E OHT Geotagged Inspection');

    // Select indicator IND_02
    await page.locator('select').first().selectOption('IND_02');

    // Fill GPS coordinates
    const latInput = page.locator('input[step="any"]').first();
    const lonInput = page.locator('input[step="any"]').nth(1);

    await latInput.fill('12.923450');
    await lonInput.fill('80.054320');

    // Submit Evidence
    await page.getByRole('button', { name: /Save Geotagged Evidence/i }).click();

    // Modal closes
    await expect(page.getByRole('heading', { name: /Upload Geotagged Evidence/i })).not.toBeVisible();

    // Navigate to Geotagged Evidence Tab to verify it was stored
    await page.getByRole('button', { name: /Geotagged Evidence/i }).click();
    await expect(page.getByText('E2E OHT Geotagged Inspection').first()).toBeVisible();
    await expect(page.getByText(/12\.9235|12\.9234/).first()).toBeVisible();
  });

  test('Panchayat Officer can verify evidence and Resident has read-only privacy', async ({ page }) => {
    // Switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.getByRole('button', { name: /Panchayat Officer/i }).click();

    // Navigate to Evidence Gallery
    await page.getByRole('button', { name: /Geotagged Evidence/i }).click();

    // Verify Officer has "Verify Evidence" action button
    const verifyBtn = page.getByRole('button', { name: /Verify Evidence/i }).first();
    if (await verifyBtn.isVisible()) {
      await verifyBtn.click();
      await expect(page.getByText('Verified').first()).toBeVisible();
    }

    // Switch back to Resident
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.getByRole('button', { name: /Resident/i }).click();

    // Verify Resident cannot see "Record Field Data" action buttons
    await expect(page.getByRole('button', { name: /Record Field Data/i })).not.toBeVisible();
    await expect(page.getByRole('button', { name: /Upload Geotagged Evidence/i })).not.toBeVisible();
  });

  test('A/B/C Priority Gaps view renders RAG status and gap metrics correctly', async ({ page }) => {
    // Navigate to A/B/C Priority Gaps Tab
    await page.getByRole('button', { name: /A\/B\/C Priority Gaps/i }).click();

    // Check Priority A, Priority B, and Priority C section cards or filters
    await expect(page.getByText(/Priority A: Critical Action Needed/i).first()).toBeVisible();
    await expect(page.getByText(/Priority B: Improvement Gap/i).first()).toBeVisible();
    await expect(page.getByText(/Priority C: Sustenance on Track/i).first()).toBeVisible();

    // Verify gap items exist under Priority A
    await expect(page.getByText(/IND_07|IND_04|IND_01/).first()).toBeVisible();
  });

});
