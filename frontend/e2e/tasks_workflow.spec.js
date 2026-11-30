import { test, expect } from '@playwright/test';

test.describe('Remedial Tasks & Proof Verification Workflow (PAI Theme 4 LSDG)', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) {
      await enBtn.click();
    }
    await page.waitForLoadState('networkidle');
  });

  test('Remedial Tasks view displays KPI summary cards, filter tabs, and indicator dropdown', async ({ page }) => {
    // Navigate to Remedial Tasks tab
    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    // Verify Title and Subtitle
    await expect(page.getByText('Remedial Tasks & Field Proof Verification')).toBeVisible();
    await expect(page.getByText(/When an indicator gap exists, Officers assign tasks with deadlines/i)).toBeVisible();

    // Verify Metrics Counters
    await expect(page.getByText('Total Tasks', { exact: true })).toBeVisible();
    await expect(page.getByText('Pending Review', { exact: true })).toBeVisible();
    await expect(page.getByText('Completed', { exact: true })).toBeVisible();

    // Verify Filter Tabs
    await expect(page.getByRole('button', { name: /All Tasks/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Pending Review/i })).toBeVisible();

    // Verify Indicator Filter Dropdown
    const indSelect = page.locator('select').first();
    await expect(indSelect).toBeVisible();
  });

  test('Full Create Task, Assign, Submit Proof, Reject, Resubmit, Approve, and Audit Trail Flow', async ({ page }) => {
    test.setTimeout(60000);
    const taskTitle = `Desilt Karasangal Sivan Pond E2E ${Date.now()}`;

    // -------------------------------------------------------------
    // Step 1: Officer creates a task from Tasks View
    // -------------------------------------------------------------
    // Switch to Panchayat Officer
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    // Navigate to Remedial Tasks
    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    // Click "Create Remedial Task"
    await page.getByRole('button', { name: /Create Remedial Task/i }).first().click();

    // Verify Modal
    await expect(page.getByText('Create & Assign Remedial Task')).toBeVisible();

    // Select indicator IND_04 (Water Bodies Desilted)
    await page.locator('form select').first().selectOption('IND_04');

    // Fill title
    const titleInput = page.getByPlaceholder(/e.g. Desilt inlet channel/i);
    await titleInput.fill(taskTitle);

    // Fill description
    const descInput = page.getByPlaceholder(/Detailed instructions/i);
    await descInput.fill('Deep silt removal and bund masonry repair at Karasangal Sivan temple pond.');

    // Set Priority to Urgent
    await page.locator('form select').nth(2).selectOption('urgent');

    // Submit Task
    await page.locator('form').getByRole('button', { name: /Assign Task & Notify/i }).click();

    // Wait for modal to close and task card to appear
    await expect(page.getByText(taskTitle).first()).toBeVisible({ timeout: 6000 });
    await expect(page.getByText('Assigned').first()).toBeVisible();

    // -------------------------------------------------------------
    // Step 2: Switch to Field Worker, view notification, submit after-work proof
    // -------------------------------------------------------------
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Field Worker/i }).click();

    // Navigate to Remedial Tasks
    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    // Find the task card with data-testid
    const taskCard = page.locator('[data-testid="task-card"]').filter({ hasText: taskTitle });
    await expect(taskCard).toBeVisible();

    // Click "Submit After-Work Proof"
    const submitProofBtn = taskCard.locator('[data-testid="submit-proof-btn"]');
    await submitProofBtn.click();

    // Verify Submit Proof Modal
    await expect(page.getByRole('heading', { name: 'Submit After-Work Proof' })).toBeVisible();
    await expect(page.getByText(/Mandatory geotagged photo & GPS for Panchayat Officer approval/i)).toBeVisible();

    // Fill Remarks
    const remarksInput = page.getByPlaceholder(/Desilting of Karasangal pond completed/i);
    await remarksInput.fill('Completed deep silt extraction over 1.2 acres and rebuilt stone riprap bunds.');

    // Click "Detect GPS"
    await page.getByRole('button', { name: /Detect GPS/i }).click();

    // Submit Proof
    await page.locator('form').getByRole('button', { name: /Submit Geotagged Proof/i }).click();

    // Modal closes and task status transitions to Pending Approval (submitted_for_review)
    await expect(page.getByText('Pending Approval').first()).toBeVisible({ timeout: 6000 });

    // -------------------------------------------------------------
    // Step 3: Officer Reviews proof and REJECTS with mandatory reason
    // -------------------------------------------------------------
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    // Find the task card with Pending Approval
    const reviewCard = page.locator('[data-testid="task-card"]').filter({ hasText: taskTitle });
    await expect(reviewCard.locator('[data-testid="review-task-btn"]')).toBeVisible();
    await reviewCard.locator('[data-testid="review-task-btn"]').click();

    // Verify Review Modal
    await expect(page.getByRole('heading', { name: 'Officer Task Review & Verification' })).toBeVisible();
    await expect(page.getByText(/Submitted After-Work Evidence/i)).toBeVisible();

    // Switch to "Reject & Return to Assignee"
    await page.getByRole('button', { name: /Reject & Return to Assignee/i }).click();

    // Fill rejection reason
    const rejectionReasonInput = page.getByPlaceholder(/Silt removal depth is insufficient/i);
    await rejectionReasonInput.fill('Bund masonry on east side requires additional compaction and mortar grouting before signoff.');

    // Confirm Rejection
    await page.getByRole('button', { name: /Confirm Rejection/i }).click();

    // Verify task status updated to "Rework / Rejected"
    await expect(page.getByText('Rework / Rejected').first()).toBeVisible({ timeout: 6000 });
    await expect(page.getByText('Returned by Officer for Rework:').first()).toBeVisible();

    // -------------------------------------------------------------
    // Step 4: Field Worker views rejection and resubmits proof
    // -------------------------------------------------------------
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Field Worker/i }).click();

    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    // Task card shows "Resubmit Rectified Proof"
    const reworkCard = page.locator('[data-testid="task-card"]').filter({ hasText: taskTitle });
    await reworkCard.locator('[data-testid="submit-proof-btn"]').click();

    // Fill rectified proof remarks
    await page.getByPlaceholder(/Desilting of Karasangal pond completed/i).fill('East bund stone masonry grouted with cement mortar and compacted. Verification photos attached.');
    await page.locator('form').getByRole('button', { name: /Submit Geotagged Proof/i }).click();

    // Task returns to "Pending Approval"
    await expect(page.getByText('Pending Approval').first()).toBeVisible({ timeout: 6000 });

    // -------------------------------------------------------------
    // Step 5: Officer approves task and closes it
    // -------------------------------------------------------------
    await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
    await page.locator('.animate-fade-in').getByRole('button', { name: /Panchayat Officer/i }).click();

    await page.getByRole('button', { name: /Remedial Tasks/i, exact: true }).click();

    const approveCard = page.locator('[data-testid="task-card"]').filter({ hasText: taskTitle });
    await approveCard.locator('[data-testid="review-task-btn"]').click();

    // Verify "Approve & Close Task" is active
    await page.getByRole('button', { name: /Approve & Close Task/i }).click();
    const officerNotes = page.getByPlaceholder(/Work verified on site by Panchayat Officer/i);
    await officerNotes.fill('On-site inspection completed. East bund masonry well-grouted and water capacity restored.');

    await page.getByRole('button', { name: /Confirm Approval & Close/i }).click();

    // Verify Task is marked Completed & Verified
    await expect(page.getByText('Completed & Verified').first()).toBeVisible({ timeout: 6000 });
    await expect(page.getByText(/Verified & Closed by Officer:/i).first()).toBeVisible();

    // -------------------------------------------------------------
    // Step 6: Verify Audit Log captures all state transitions
    // -------------------------------------------------------------
    await page.getByRole('button', { name: /Audit Logs/i, exact: true }).click();

    // Verify audit logs show the task events
    await expect(page.getByText(/CREATE_TASK/i).first()).toBeVisible();
    await expect(page.getByText(/SUBMIT_TASK_PROOF/i).first()).toBeVisible();
    await expect(page.getByText(/REJECT_TASK/i).first()).toBeVisible();
    await expect(page.getByText(/APPROVE_TASK/i).first()).toBeVisible();
  });

});
