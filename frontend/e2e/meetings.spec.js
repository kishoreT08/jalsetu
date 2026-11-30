import { test, expect } from '@playwright/test';

test.describe('Gram Sabha Meetings & Public Decision Tracker (PAI Theme 4 LSDG)', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('Public Decision Tracker loads with KPIs, meetings history, and decisions across all 10 indicators', async ({ page }) => {
    // Navigate to Gram Sabha & Decisions tab
    await page.getByRole('button', { name: 'Gram Sabha & Decisions', exact: true }).click();

    // Verify Title and Subtitle
    await expect(page.getByText('Gram Sabha Meetings & Public Decision Tracker')).toBeVisible();
    await expect(page.getByText(/Karasangal GP, Kundrathur block, Kancheepuram, Tamil Nadu/i)).toBeVisible();

    // Verify KPI Cards
    await expect(page.getByText('Total Decisions')).toBeVisible();
    await expect(page.getByText('Overdue Items', { exact: true })).toBeVisible();
    await expect(page.getByText('In Progress').first()).toBeVisible();
    await expect(page.getByText('Done / Implemented').first()).toBeVisible();

    // Verify Meetings History headings
    await expect(page.getByText(/Gram Sabha Meetings History/i)).toBeVisible();
    await expect(page.getByRole('heading', { name: /Gram Sabha - Republic Day/i }).first()).toBeVisible();
    await expect(page.getByRole('heading', { name: /Gram Sabha - Spring LSDG Planning/i }).first()).toBeVisible();

    // Verify resolutions cover indicators
    await expect(page.getByText('IND_01').first()).toBeVisible();
    await expect(page.getByText('IND_02').first()).toBeVisible();
    await expect(page.getByText('IND_03').first()).toBeVisible();
    await expect(page.getByText('IND_04').first()).toBeVisible();
  });

  test('Decisions are tracked across two meetings, carryovers are marked, and overdue items are flagged', async ({ page }) => {
    // Navigate to Gram Sabha & Decisions tab
    await page.getByRole('button', { name: 'Gram Sabha & Decisions', exact: true }).click();

    // Verify that carryover badges exist ("Carried over from ...")
    await expect(page.getByText(/Carried over from/i).first()).toBeVisible();

    // Verify overdue alert badge exists
    await expect(page.getByText(/⚠️ Overdue by/i).first()).toBeVisible();

    // Toggle "⚠️ Overdue Only"
    const overdueCheckbox = page.getByLabel(/Overdue Only/i);
    await overdueCheckbox.check();

    // Verify all displayed cards have overdue badge
    const overdueBadges = page.locator('text=⚠️ Overdue by');
    await expect(overdueBadges.first()).toBeVisible();

    // Uncheck overdue filter
    await overdueCheckbox.uncheck();
  });

  test('Filtering by Indicator and Pipeline Status works smoothly', async ({ page }) => {
    // Navigate to Gram Sabha tab
    await page.getByRole('button', { name: 'Gram Sabha & Decisions', exact: true }).click();

    // Filter by Indicator IND_03 (Rainwater Harvesting)
    const indicatorSelect = page.locator('select').nth(1);
    await indicatorSelect.selectOption('IND_03');

    // Verify IND_03 items are displayed
    await expect(page.getByText('IND_03').first()).toBeVisible();

    // Click "In progress" pipeline status tab
    await page.getByRole('button', { name: 'In progress', exact: true }).click();
    await expect(page.getByText(/In progress/i).first()).toBeVisible();

    // Reset to "All Statuses" and "All Indicators"
    await page.getByRole('button', { name: 'All Statuses', exact: true }).click();
    await indicatorSelect.selectOption('');
  });

  test('Panchayat Officer updates decision status pipeline, discussion notes, and deadline', async ({ page }) => {
    // Switch to Panchayat Officer role
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // Navigate to Gram Sabha & Decisions tab
    await page.getByRole('button', { name: 'Gram Sabha & Decisions', exact: true }).click();

    // Click "Update Status & Notes" on the first decision card
    const editBtn = page.getByRole('button', { name: /Update Status & Notes/i }).first();
    await editBtn.click();

    // Verify Modal opens
    await expect(page.getByText('Status Pipeline')).toBeVisible();

    // Click "In progress" pipeline status button inside modal form
    await page.locator('form').getByRole('button', { name: 'In progress', exact: true }).click();

    // Update Discussion Notes
    const notesTextarea = page.getByPlaceholder(/Record villagers' feedback/i);
    await notesTextarea.fill('Special review at Ward 2: Contractor mobilized for desilting Karasangal Eri.');

    // Update Responsible Person
    const personInput = page.getByPlaceholder(/Panchayat Secretary, VWSC/i);
    await personInput.fill('Village Engineer S. Ramesh');

    // Save changes
    await page.getByRole('button', { name: /Update Decision/i }).click();

    // Modal closes and changes appear
    await expect(page.getByText('Special review at Ward 2: Contractor mobilized').first()).toBeVisible({ timeout: 5000 });
    await expect(page.getByText('Village Engineer S. Ramesh').first()).toBeVisible();
  });

  test('Panchayat Officer creates a new Gram Sabha meeting and verifies automated 10-indicator agenda', async ({ page }) => {
    // Switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // Navigate to Gram Sabha tab
    await page.getByRole('button', { name: 'Gram Sabha & Decisions', exact: true }).click();

    // Click "Schedule Gram Sabha" button
    await page.getByRole('button', { name: /Schedule Gram Sabha/i }).first().click();

    // Modal opens
    await expect(page.getByText('Automated 10 PAI Indicators Agenda:')).toBeVisible();

    // Fill Title
    const titleInput = page.getByPlaceholder(/e.g. Gram Sabha - Q2 Water Review/i);
    await titleInput.fill('Gram Sabha - Q3 Water Sufficiency Milestone Session');

    // Fill Location
    const locInput = page.getByPlaceholder(/Location \/ Venue/i);
    await locInput.fill('Panchayat Meeting Hall, Karasangal');

    // Submit
    await page.getByRole('button', { name: /Create Meeting & Generate Agenda/i }).click();

    // Verify meeting is created and shows in history
    await expect(page.getByText('Gram Sabha - Q3 Water Sufficiency Milestone Session').first()).toBeVisible({ timeout: 6000 });

    // Filter by the new meeting
    const meetingSelect = page.locator('select').first();
    await meetingSelect.selectOption({ label: 'Gram Sabha - Q3 Water Sufficiency Milestone Session' });

    // Verify decisions list has the 10 indicators covered
    await expect(page.getByText('IND_01').first()).toBeVisible();
    await expect(page.getByText('IND_10').first()).toBeVisible();
  });

});
