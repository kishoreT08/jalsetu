import { test, expect } from '@playwright/test';

test.describe('Household Water Charge Billing & Revenue Management', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('Billing dashboard loads with KPIs, ward breakdown, and monthly trends', async ({ page }) => {
    // Navigate to Billing tab
    await page.getByRole('button', { name: /Water Charges & Revenue|Billing/i }).first().click();

    // Verify Dashboard Banner and KPIs
    await expect(page.getByText('Household Water Charges & Revenue Management')).toBeVisible();
    await expect(page.getByText(/Billed vs Collected/i).first()).toBeVisible();
    await expect(page.getByText(/Recovery Against Annual Supply Cost/i).first()).toBeVisible();
    await expect(page.getByText(/Total Outstanding Arrears/i).first()).toBeVisible();

    // Verify Ward Breakdown table
    await expect(page.getByText('Ward-wise Collection Breakdown')).toBeVisible();
    await expect(page.getByText('Ward 1').first()).toBeVisible();

    // Verify Defaulters Table
    await expect(page.getByText('Outstanding Balance & Defaulters List')).toBeVisible();
    await expect(page.getByText('KAR-W01-H001').first()).toBeVisible();
  });

  test('Citizen Privacy Shield masks resident names for public and unmasks for Panchayat Officer', async ({ page }) => {
    // Switch to Resident role
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Resident \(Villager\)|Resident/i }).click();

    // Navigate to Billing tab
    await page.getByRole('button', { name: /Water Charges & Revenue|Billing/i }).first().click();

    // In Resident mode, privacy badge says "Names Masked"
    await expect(page.getByText('Names Masked')).toBeVisible();
    // Resident name in table has mask asterisk or 🔒 indicator
    await expect(page.getByText('🔒').first()).toBeVisible();

    // Now switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // In Officer mode, privacy badge says "Names Visible"
    await expect(page.getByText('Names Visible')).toBeVisible();
    await expect(page.getByText('Panchayat Officer Revenue Console')).toBeVisible();
  });

  test('Panchayat Officer executes monthly bill run for Karasangal GP', async ({ page }) => {
    // Switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // Go to Billing
    await page.getByRole('button', { name: /Water Charges & Revenue|Billing/i }).first().click();

    // Open Bill Run Modal
    const billRunBtn = page.getByRole('button', { name: /Run Monthly Bills/i });
    await expect(billRunBtn).toBeVisible();
    await billRunBtn.click();

    // Expect modal header
    await expect(page.getByRole('heading', { name: /Run Monthly Bills/i })).toBeVisible();

    // Submit bill run
    await page.getByRole('button', { name: /Execute Monthly Bill Run/i }).click();

    // Verify result summary banner
    await expect(page.getByText(/Bill Run Successful/i)).toBeVisible();
    await expect(page.getByText(/bills/i).first()).toBeVisible();

    // Close modal
    await page.getByRole('button', { name: /Close/i }).click();
  });

  test('Collects partial water payment and verifies printable official receipt', async ({ page }) => {
    // Switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // Go to Billing
    await page.getByRole('button', { name: /Water Charges & Revenue|Billing/i }).first().click();

    // Click "Collect" on the first defaulter row
    const collectBtn = page.getByRole('button', { name: 'Collect' }).first();
    await expect(collectBtn).toBeVisible();
    await collectBtn.click();

    // Modal opens
    await expect(page.getByRole('heading', { name: /Record Payment/i })).toBeVisible();

    // Set payment amount to partial amount 30
    const amountInput = page.locator('input[type="number"][step="0.01"]');
    await amountInput.fill('30');

    // Select UPI payment mode
    await page.getByRole('button', { name: /UPI/i }).click();
    
    // Enter UPI reference
    const upiInput = page.locator('input[placeholder*="UPI/"]');
    await upiInput.fill('UPI/TEST99887766');

    // Submit payment
    await page.getByRole('button', { name: /Submit & Generate Receipt/i }).click();

    // Verify official receipt modal appears
    await expect(page.getByText(/JalSetu Receipt/i)).toBeVisible();
    await expect(page.getByText(/Village Water & Sanitation Committee \(VWSC\)/i)).toBeVisible();
    await expect(page.getByText(/Karasangal Gram Panchayat/i).first()).toBeVisible();
    await expect(page.locator('#printable-receipt').getByText('₹30.00')).toBeVisible();
    await expect(page.getByText('UPI/TEST99887766')).toBeVisible();
    await expect(page.getByRole('button', { name: /Print Receipt/i })).toBeVisible();

    // Close receipt modal
    await page.getByRole('button', { name: /Close/i }).click();
  });

  test('Dispatches automated SMS and WhatsApp reminders with language selector', async ({ page }) => {
    // Switch to Field Worker or Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Field Worker/i }).click();

    // Go to Billing
    await page.getByRole('button', { name: /Water Charges & Revenue|Billing/i }).first().click();

    // Open Send Reminders
    await page.getByRole('button', { name: /Send Reminders/i }).click();

    // Expect modal
    await expect(page.getByRole('heading', { name: /Send Reminders/i })).toBeVisible();

    // Test language switch to Tamil
    await page.getByRole('button', { name: /தமிழ் \(Tamil\)/i }).click();
    await expect(page.getByText(/கரசாங்கால்/i).first()).toBeVisible();

    // Test language switch to English
    await page.getByRole('button', { name: 'English' }).click();
    await expect(page.getByText(/Karasangal/i).first()).toBeVisible();

    // Send reminders
    await page.getByRole('button', { name: /Send Overdue Reminders/i }).click();

    // Expect confirmation
    await expect(page.getByText(/Reminders Dispatched Successfully/i)).toBeVisible();
    await expect(page.getByText(/mock/i).first()).toBeVisible();
  });

});
