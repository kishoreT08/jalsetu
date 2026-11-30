import { test, expect } from '@playwright/test';

test.describe('Multilingual Complaints & Voice Grievance Box', () => {
  test('should support multilingual UI, Tanglish classification, auto-routing and read aloud', async ({ page }) => {
    // 1. Visit App
    await page.goto('http://127.0.0.1:5173/');
    await expect(page).toHaveTitle(/JalSetu/i);

    // 2. Navigate to Grievances & Leaks tab
    const grievanceTab = page.getByRole('button', { name: /Grievances/i });
    await expect(grievanceTab).toBeVisible();
    await grievanceTab.click();

    // 3. Verify Complaint Box is visible
    await expect(page.getByText('Report Water Issue / Grievance Box')).toBeVisible();

    // 4. Test Language Switching to Tamil and verify translated strings
    const tamilBtn = page.getByRole('button', { name: 'தமிழ்', exact: true });
    await tamilBtn.click();
    await expect(page.getByText('குடிநீர் பிரச்சினை / புகார் பெட்டி')).toBeVisible();

    // Switch to Hindi and verify translated strings
    const hindiBtn = page.getByRole('button', { name: 'हिन्दी', exact: true });
    await hindiBtn.click();
    await expect(page.getByText('पेयजल समस्या / शिकायत पेटी')).toBeVisible();

    // Switch back to English
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    await enBtn.click();
    await expect(page.getByText('Report Water Issue / Grievance Box')).toBeVisible();

    // 5. Test Tanglish sample chip preset
    const tanglishLeakChip = page.getByRole('button', { name: /Tanglish: Leak/i });
    await expect(tanglishLeakChip).toBeVisible();
    await tanglishLeakChip.click();

    // Verify textarea contains Tanglish text
    const descTextarea = page.locator('textarea');
    await expect(descTextarea).toHaveValue(/main road pipe udanjuduchu fulla leak/i);

    // Verify live auto-classification badge detects LEAKAGE, IND_02, and routes to S. Selvam
    await expect(page.getByText('Auto-Detected Category:')).toBeVisible();
    await expect(page.locator('strong:has-text("LEAKAGE")').first()).toBeVisible();
    await expect(page.getByText('IND_02').first()).toBeVisible();
    await expect(page.getByText('S. Selvam (Pipeline Fitter & Pump Operator)').first()).toBeVisible();

    // 6. Fill House ID and submit
    const houseInput = page.locator('input[value="KAR-W01-H001"]');
    await houseInput.fill('KAR-W03-H088');

    const submitBtn = page.getByRole('button', { name: /Submit Grievance/i });
    await submitBtn.click();

    // 7. Verify Grievance Registered Successfully banner with ticket number and auto-routing
    await expect(page.getByText('Grievance Registered Successfully!')).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('KAR-W03-H088').first()).toBeVisible();

    // 8. Test Category Filter
    const categoryFilter = page.locator('select').filter({ hasText: /All Categories/i });
    await categoryFilter.selectOption('leakage');
    await expect(page.locator('text=KAR-W03-H088').first()).toBeVisible();

    // 9. Test Read Aloud header button click without throwing error
    const readAloudBtn = page.getByRole('button', { name: /Read Aloud/i }).first();
    await expect(readAloudBtn).toBeVisible();
    await readAloudBtn.click();
  });
});
