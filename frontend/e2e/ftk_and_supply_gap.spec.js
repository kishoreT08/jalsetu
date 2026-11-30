import { test, expect } from '@playwright/test';

test.describe('FTK 100% Progress Bar, Unsafe Alerts, Reminders & Daily Supply Coverage Gap', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('1. 100% FTK Testing Progress Bar, source testing status and scheduled reminders', async ({ page }) => {
    // 1. Switch role to Field Worker via Navbar
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await expect(page.getByText('1-Click Role Switcher')).toBeVisible();
    await page.getByRole('button', { name: /Field Worker/i }).click();
    await expect(page.locator('header').getByText('Field Worker')).toBeVisible({ timeout: 15000 });
    await page.waitForTimeout(500);

    // 2. Navigate to FTK Quality Testing tab
    const testingTab = page.getByRole('button', { name: /FTK Quality Testing/i });
    await expect(testingTab).toBeVisible();
    await testingTab.click();

    // 3. Verify 100% Progress Bar section
    await expect(page.getByText(/100% Drinking Water Source Testing Progress/i)).toBeVisible();
    await expect(page.getByText(/Target: 100% of Functional Sources/i)).toBeVisible();
    await expect(page.getByText('Safe Sources', { exact: true })).toBeVisible();
    await expect(page.getByText('Needs Chlorination', { exact: true })).toBeVisible();

    // 4. Verify drinking water sources status table
    await expect(page.getByText(/Drinking Water Sources \(OHTs, Borewells, Wells\)/i)).toBeVisible();
    await expect(page.getByText(/WS-KAR-OHT-01/i).first()).toBeVisible();

    // 5. Test Scheduled Reminder dispatch
    const remindButton = page.getByRole('button', { name: 'Remind', exact: true }).first();
    await expect(remindButton).toBeVisible();
    await remindButton.click();
    await expect(page.getByText(/Scheduled FTK reminder dispatched/i)).toBeVisible();

    // 6. Check Testing Reminders Log sub-tab
    const remindersLogTab = page.getByRole('button', { name: /Testing Reminders Log/i });
    await expect(remindersLogTab).toBeVisible();
    await remindersLogTab.click();
    await expect(page.getByText(/Scheduled FTK Testing Reminders Dispatched/i)).toBeVisible();
    await expect(page.getByText(/DISPATCHED/i).first()).toBeVisible();
  });


  test('2. Unsafe FTK reading triggers immediate Water Quality Alert and Officer Resolution', async ({ page }) => {
    // 1. Switch to Officer Role via Navbar
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await expect(page.getByText('1-Click Role Switcher')).toBeVisible();
    await page.getByRole('button', { name: /Panchayat Officer/i }).click();
    await expect(page.locator('header').getByText('Panchayat Officer')).toBeVisible({ timeout: 15000 });
    await page.waitForTimeout(500);

    // 2. Open FTK Quality Testing
    await page.getByRole('button', { name: /FTK Quality Testing/i }).click();

    // 3. Click "+ Log New FTK Test Result"
    await page.getByRole('button', { name: /\+ Log New FTK Test Result/i }).click();

    // 4. Check Coliform Bacteria checkbox to trigger contamination alert
    const coliformCheckbox = page.getByRole('checkbox', { name: /H2S Strip \/ Coliform Bacteria Detected/i });
    await expect(coliformCheckbox).toBeVisible();
    await coliformCheckbox.check();

    // Verify live safety status changes to Critical Alert
    await expect(page.getByText(/CRITICAL ALERT: Coliform Bacteria Contamination Detected/i)).toBeVisible();

    // 5. Submit the test
    const submitBtn = page.getByRole('button', { name: /Save FTK Test & Update Indicator 5/i });
    await submitBtn.click();

    // Verify alert notification
    await expect(page.getByText(/Unsafe reading logged! Automatic Water Quality Alert triggered/i)).toBeVisible();

    // 6. Verify URGENT WATER QUALITY ALERT banner is displayed
    await expect(page.getByText(/URGENT WATER QUALITY ALERT/i)).toBeVisible();
    await expect(page.getByText(/Microbial Coliform Contamination|Coliform Contamination/i).first()).toBeVisible();

    // 7. Officer resolves the alert
    const resolveBtn = page.getByRole('button', { name: /Resolve Alert & Log Remedial Action/i }).first();
    await expect(resolveBtn).toBeVisible();
    await resolveBtn.click({ force: true });

    // Modal pops up
    await expect(page.getByText(/Officer Sign-Off: Resolve Water Quality Alert/i)).toBeVisible();
    const notesInput = page.getByPlaceholder(/Record chlorine levels re-tested/i);
    await notesInput.fill('Emergency bleaching powder super-chlorination executed. 0.4 ppm free chlorine verified across tail ends.');

    await page.getByRole('button', { name: /Confirm Resolution/i }).click();
    await page.waitForTimeout(1000);
  });


  test('3. Resident 1-tap supply verification ("Did water come today?") and coverage gap view', async ({ page }) => {
    // 1. Navigate to "Daily Supply & Coverage Gap" tab
    const supplyTab = page.getByRole('button', { name: /Daily Supply & Coverage Gap|Supply & Coverage Gap/i });
    await expect(supplyTab).toBeVisible();
    await supplyTab.click();

    // 2. Verify Ground Truth Coverage Gap Dashboard is loaded
    await expect(page.getByText('Official Tap Connections', { exact: true })).toBeVisible();
    await expect(page.getByText(/Today's Verified Supply/i)).toBeVisible();
    await expect(page.getByText(/Reliability Gap \(Deficit\)/i)).toBeVisible();

    // 3. Test 1-Tap Positive Verification: "Yes, Got Water!"
    const houseInput = page.getByPlaceholder(/e.g. KAR-W01-H001/i);
    await houseInput.fill('KAR-W01-H001');

    const yesBtn = page.getByRole('button', { name: /Yes, Got Water!/i });
    await expect(yesBtn).toBeVisible();
    await yesBtn.click();

    // Verify positive confirmation badge
    await expect(page.getByText(/Supply verified for KAR-W01-H001! Water received/i)).toBeVisible();

    // 4. Test 1-Tap Negative Verification: "No Water Today"
    await houseInput.fill('KAR-W04-H040');
    const noBtn = page.getByRole('button', { name: /No Water Today/i });
    await expect(noBtn).toBeVisible();
    await noBtn.click();

    // Verify deficit logged message
    await expect(page.getByText(/Deficit logged for KAR-W04-H040/i)).toBeVisible();

    // 5. Test WhatsApp Supply Verification Inbound Stub
    await expect(page.getByText(/WhatsApp Supply Verification Stub/i)).toBeVisible();
    
    // Click quick preset template button
    const presetBtn = page.getByRole('button', { name: 'YES KAR-W01-H001 2.5hrs' });
    await presetBtn.click();

    // Click "Send Stub"
    const sendStubBtn = page.getByRole('button', { name: /Send Stub/i });
    await sendStubBtn.click();

    // Verify WhatsApp Bot Auto-Reply preview is displayed
    await expect(page.getByText(/Bot Auto-Reply Dispatched/i)).toBeVisible();
    await expect(page.getByText(/PROCESSED/i)).toBeVisible();
    await expect(page.getByText(/JalSetu WhatsApp Bot - Karasangal GP/i)).toBeVisible();
    await expect(page.getByText(/Water Received ✅/i)).toBeVisible();

    // 6. Verify Ward-by-Ward Reliability Breakdown table
    await expect(page.getByText(/Ward-by-Ward Reliability & Coverage Gap/i)).toBeVisible();
    await expect(page.getByText('Ward 1', { exact: true })).toBeVisible();
    await expect(page.getByText('Ward 4', { exact: true })).toBeVisible();

    // 7. Verify Flagged Dry Households Attention List
    await expect(page.getByText(/Flagged Dry Households Attention List/i)).toBeVisible();
    await expect(page.getByText(/Pending Valve Check/i).first()).toBeVisible();
  });

});
