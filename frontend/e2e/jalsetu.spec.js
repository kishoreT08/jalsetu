import { test, expect } from '@playwright/test';

test.describe('JalSetu PAI Theme 4 Platform', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
  });

  test('Loads homepage with Karasangal GP pilot metadata and PAI Theme 4 scorecard', async ({ page }) => {
    await page.goto('/');

    // Check title & branding
    await expect(page).toHaveTitle(/JalSetu/i);
    await expect(page.getByText('Karasangal Gram Panchayat').first()).toBeVisible();
    await expect(page.getByText('PAI Theme 4', { exact: true })).toBeVisible();

    // Check indicators render
    await expect(page.getByText('1. MGNREGS NRM Spend %').first()).toBeVisible();
    await expect(page.getByText('2. Households with Tap Water %').first()).toBeVisible();
    await expect(page.getByText('3. Public Buildings with Rainwater Harvesting %').first()).toBeVisible();
    await expect(page.getByText('4. Water Bodies Desilted / Repaired %').first()).toBeVisible();
    await expect(page.getByText('5. 100% FTK Testing of Drinking Water Sources').first()).toBeVisible();
  });

  test('Multi-lingual translation switches to Tamil and Hindi seamlessly', async ({ page }) => {
    await page.goto('/');

    // Switch to Tamil
    await page.click('button:has-text("தமிழ்")');
    await expect(page.locator('header').getByText('ஜல்சேது')).toBeVisible();
    await expect(page.getByText('PAI தீம் 4: நீர் போதுமான கிராம ஊராட்சி (LSDG)')).toBeVisible();

    // Switch to Hindi
    await page.click('button:has-text("हिन्दी")');
    await expect(page.locator('header').getByText('जलसेतु')).toBeVisible();
    await expect(page.getByText('PAI थीम 4: जल पर्याप्त पंचायत (LSDG)')).toBeVisible();

    // Switch back to English
    await page.getByRole('button', { name: 'EN', exact: true }).click();
    await expect(page.locator('header').getByText('JalSetu')).toBeVisible();
  });

  test('Transparency & Citizen Privacy Masking rule works as specified', async ({ page }) => {
    await page.goto('/');

    // Navigate to Households tab
    await page.click('button:has-text("Households Directory")');

    // In Resident (public) view, privacy shield must be active and names masked with asterisk
    await expect(page.getByText('Public Transparency Privacy Shield')).toBeVisible();
    await expect(page.getByText('Names Masked')).toBeVisible();
    await expect(page.locator('table').getByText('KAR-W01-H001')).toBeVisible();
    await expect(page.locator('table').getByText('M*****n')).toBeVisible();

    // Now switch role to Panchayat Officer via navbar switcher
    await page.click('header button:has-text("Resident")');
    await page.click('button:has-text("Panchayat Officer")');

    // Verify unmasked view for officer
    await expect(page.getByText('Panchayat Officer Access Mode')).toBeVisible();
    await expect(page.getByText('Names Unmasked')).toBeVisible();
    await expect(page.locator('table').getByText('K. Murugan')).toBeVisible();
  });

  test('Interactive Water Asset Map tab displays Leaflet container', async ({ page }) => {
    await page.goto('/');
    await page.click('button:has-text("Water Assets Map")');

    await expect(page.getByText('Karasangal Village Water Asset Map')).toBeVisible();
    await expect(page.locator('.leaflet-container')).toBeVisible();
  });

  test('Citizen Grievance Submission generates tracking ticket', async ({ page }) => {
    await page.goto('/');
    await page.click('button:has-text("Grievances & Leaks")');

    await expect(page.getByRole('heading', { name: 'Report Water Issue / Grievance' })).toBeVisible();
    
    // Select tap leak
    await page.click('button:has-text("Tap / Pipeline Leak")');
    
    // Fill description
    await page.fill('textarea', 'E2E automated test: leaking tap pipe near village road.');
    
    // Submit grievance
    await page.click('button:has-text("Submit Grievance")');

    // Verify confirmation and ticket number
    await expect(page.getByText('Grievance Registered Successfully!')).toBeVisible();
    await expect(page.locator('strong.underline')).toContainText('GRV-');
  });

});
