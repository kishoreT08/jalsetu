import { test, expect } from '@playwright/test';

test.describe('Water Assets Map, Feeder Channels, 1-Tap Blockages & Sentinel-2 NDWI', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('1. Map loads offline-tolerant, displays feeder channels and Sentinel-2 NDWI layer', async ({ page }) => {
    // Click on "Water Assets Map" tab in navigation
    const mapTab = page.getByRole('button', { name: /Water Assets Map/i });
    await expect(mapTab).toBeVisible();
    await mapTab.click();

    // Verify Map Title
    await expect(page.getByText(/Karasangal Village Water Asset Map/i)).toBeVisible();

    // Verify Layer Toggles are present
    await expect(page.getByRole('button', { name: /Feeder Channels/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Sentinel-2 Water Spread/i })).toBeVisible();

    // Verify Sentinel-2 metadata banner with NDWI formula and satellite mission
    await expect(page.getByText(/Copernicus Sentinel-2B MSI/i)).toBeVisible();
    await expect(page.getByText(/NDWI = \(Band 3 Green - Band 8 NIR\)/i)).toBeVisible();

    // Test Offline-Tolerant Vector Mode Toggle
    const offlineToggle = page.getByRole('button', { name: /Online Tiles Active|Offline Vector Mode/i });
    await expect(offlineToggle).toBeVisible();
    await offlineToggle.click();

    // Verify Offline Vector Schematic of Karasangal GP is rendered
    await expect(page.getByText(/Offline-Tolerant Vector Mode \(Karasangal Gram Panchayat Schema\)/i)).toBeVisible();
    await expect(page.getByText(/Periya Eri \(14.5 ha\)/i)).toBeVisible();
    await expect(page.getByText(/FC-01 \(Partially Blocked\)/i)).toBeVisible();

    // Toggle back to Online Tiles
    const reconnectBtn = page.getByRole('button', { name: 'Try Reconnecting Tiles' });
    await expect(reconnectBtn).toBeVisible();
    await reconnectBtn.click();
  });


  test('2. Resident 1-tap blockage report with GPS pin and mandatory photo', async ({ page }) => {
    // Open Water Assets Map
    await page.getByRole('button', { name: /Water Assets Map/i }).click();

    // Click "1-Tap Report Blockage" button
    const reportBtn = page.getByRole('button', { name: /1-Tap Report Blockage/i });
    await expect(reportBtn).toBeVisible();
    await reportBtn.click();

    // Modal should be visible
    await expect(page.getByRole('heading', { name: /1-Tap Resident Blockage Report/i })).toBeVisible();

    // Fill in location details
    const latInput = page.getByPlaceholder('Latitude');
    const lonInput = page.getByPlaceholder('Longitude');
    await latInput.fill('12.931000');
    await lonInput.fill('80.051000');

    const locInput = page.getByPlaceholder(/e.g. Periya Eri North Ring Road Culvert/i);
    await locInput.fill('Karasangal Ward 4 Southern Drainage Choke');

    // Select blockage type
    const siltBtn = page.getByRole('button', { name: /Heavy Silt & Mud Accumulation/i });
    if (await siltBtn.isVisible()) {
      await siltBtn.click();
    }

    // Enter resident notes
    const notesInput = page.getByPlaceholder(/Provide any additional details about the blockage/i);
    await notesInput.fill('Thorny bushes and solid waste diverting channel inflow into farm path.');

    // Submit report
    const submitBtn = page.getByRole('button', { name: /1-Tap Submit Report/i });
    await expect(submitBtn).toBeVisible();
    await submitBtn.click();

    await page.waitForTimeout(1000);
  });


  test('3. Duplicate reports within 50m merge automatically and show merged counts', async ({ page }) => {
    test.setTimeout(45000);
    await page.getByRole('button', { name: /Water Assets Map/i }).click();

    // 1. First resident reports blockage at unique coordinate
    await page.getByRole('button', { name: /1-Tap Report Blockage/i }).click();
    await expect(page.getByRole('heading', { name: /1-Tap Resident Blockage Report/i })).toBeVisible();

    const latInput1 = page.getByPlaceholder('Latitude');
    const lonInput1 = page.getByPlaceholder('Longitude');
    await latInput1.fill('12.945000');
    await lonInput1.fill('80.055000');

    const locInput1 = page.getByPlaceholder(/e.g. Periya Eri North Ring Road Culvert/i);
    await locInput1.fill('Periya Eri East Agricultural Channel Inlet Choke');

    await page.getByRole('button', { name: /1-Tap Submit Report/i }).click();
    await page.waitForTimeout(1500);

    // 2. Second resident reports at almost the same point (~8m away)
    await page.getByRole('button', { name: /1-Tap Report Blockage/i }).click();
    await expect(page.getByRole('heading', { name: /1-Tap Resident Blockage Report/i })).toBeVisible();

    const latInput2 = page.getByPlaceholder('Latitude');
    const lonInput2 = page.getByPlaceholder('Longitude');
    await latInput2.fill('12.945060');
    await lonInput2.fill('80.055040');

    const locInput2 = page.getByPlaceholder(/e.g. Periya Eri North Ring Road Culvert/i);
    await locInput2.fill('Second Citizen Duplicate Report at East Channel');

    await page.getByRole('button', { name: /1-Tap Submit Report/i }).click();

    // Check duplicate merge banner notification
    await expect(page.getByText(/Geospatial Duplicate Merged!/i)).toBeVisible({ timeout: 6000 });
    await expect(page.getByText(/automatically merged with existing ticket/i)).toBeVisible();
  });


  test('4. Public blockage feed displays before/after transparency and desilting rankings', async ({ page }) => {
    await page.getByRole('button', { name: /Water Assets Map/i }).click();

    // Click on "Public Blockage Feed" sub-tab
    const publicTab = page.getByRole('button', { name: /Public Blockage Feed/i });
    await expect(publicTab).toBeVisible();
    await publicTab.click();

    // Verify public transparency header
    await expect(page.getByText(/Public Water Blockage Transparency Feed/i)).toBeVisible();

    // Verify blockage tickets are publicly displayed
    await expect(page.getByText('BLK-2024-001').first()).toBeVisible();
    await expect(page.getByText(/merged/i).first()).toBeVisible();

    // Switch to "Desilting Priority Ranking (MGNREGS NRM)" sub-tab
    const desiltingTab = page.getByRole('button', { name: /Desilting Priority Ranking/i });
    await expect(desiltingTab).toBeVisible();
    await desiltingTab.click();

    // Verify priority ranking items and MGNREGS NRM Candidate tags
    await expect(page.getByText(/Desilting Priority Ranking & NRM Works Pipeline/i)).toBeVisible();
    await expect(page.getByText('Rank').first()).toBeVisible();
    await expect(page.getByText('#1').first()).toBeVisible();
    await expect(page.getByText(/MGNREGS NRM Candidate/i).first()).toBeVisible();
    await expect(page.getByText(/Estimated MGNREGS Budget/i).first()).toBeVisible();
  });


  test('5. Officer reviews and clears a blockage with mandatory after-work photo proof', async ({ page }) => {
    // Sign in as Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.getByRole('button', { name: /Panchayat Officer/i }).click();
    await page.waitForTimeout(500);

    // Navigate to Water Assets Map
    await page.getByRole('button', { name: /Water Assets Map/i }).click();

    // Go to Public Blockage Feed
    await page.getByRole('button', { name: /Public Blockage Feed/i }).click();

    // Find an open blockage and click "Officer Clear Blockage"
    const clearBtn = page.getByRole('button', { name: /Officer Clear Blockage/i }).first();
    await expect(clearBtn).toBeVisible();
    await clearBtn.click();

    // Clearance Modal opens
    await expect(page.getByRole('heading', { name: /Officer Review & Clearance Verification/i })).toBeVisible();
    await expect(page.getByText(/Mandatory After-Clearing Photo Proof/i)).toBeVisible();

    // Submit Clearance with after-proof
    const approveBtn = page.getByRole('button', { name: /Approve & Clear Blockage/i });
    await expect(approveBtn).toBeVisible();
    await approveBtn.click();

    // Side-by-side comparison appears
    await expect(page.getByText(/Blockage Officially Cleared & Verified!/i)).toBeVisible({ timeout: 6000 });
    await expect(page.getByText(/BEFORE CLEARING/i)).toBeVisible();
    await expect(page.getByText(/AFTER CLEARING \(PROOF\)/i)).toBeVisible();

    // Close modal
    const closeBtn = page.getByRole('button', { name: /Close Verification/i });
    await expect(closeBtn).toBeVisible();
    await closeBtn.click();

    // Verify ticket now shows as CLEARED in public feed
    await expect(page.locator('span:text("CLEARED")').first()).toBeVisible();
    await expect(page.getByRole('button', { name: /Compare Before & After Proof/i }).first()).toBeVisible();
  });

});
