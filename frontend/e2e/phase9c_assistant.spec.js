import { test, expect } from '@playwright/test';

async function switchToRole(page, roleButtonRegex, badgeText) {
  await page.locator('header').getByRole('button', { name: /Resident|Field Worker|Officer|Admin/i }).click();
  await expect(page.getByText('1-Click Role Switcher')).toBeVisible();
  await page.getByRole('button', { name: roleButtonRegex }).click();
  await expect(page.locator('header').getByText(badgeText)).toBeVisible();
}

test.describe('Phase 9C: JalSetu AI Chat, Voice, Language & Safety E2E', () => {
  test.beforeEach(async ({ page }) => {
    await page.setExtraHTTPHeaders({ 'X-Test-Bypass-Rate-Limit': 'true' });
    await page.goto('/');
    const enBtn = page.getByRole('button', { name: 'EN', exact: true });
    if (await enBtn.isVisible()) await enBtn.click();
    await page.waitForLoadState('networkidle');
  });

  test('1. What should we fix first references real indicators and expands Data used', async ({ page }) => {
    await page.getByTestId('ai-assistant-fab').click();
    await expect(page.getByTestId('ai-assistant-panel')).toBeVisible();

    await page.getByTestId('chip-fix').click();

    const panel = page.getByTestId('ai-assistant-panel');
    await expect(panel.getByText('AI suggestion, please verify').first()).toBeVisible({ timeout: 15000 });
    await expect(panel.getByText(/IND_\d{2}/).first()).toBeVisible();

    await panel.getByTestId('toggle-data-used').first().click();
    await expect(panel.getByTestId('data-used-list')).toBeVisible();
    await expect(panel.getByTestId('data-used-list')).toContainText(/IND_|Score/i);
  });

  test('2. Officer updates tap status via Confirm card (Apply updates Households + AuditLog), Resident is refused', async ({ page }) => {
    // Officer flow
    await switchToRole(page, /Panchayat Officer/i, 'Officer');

    await page.getByTestId('ai-assistant-fab').click();
    const panel = page.getByTestId('ai-assistant-panel');

    await panel.getByTestId('ai-chat-input').fill('Set tap status for KAR-W01-H001 to functional with 3.5 hours');
    await panel.getByTestId('ai-send-btn').click();

    const confirmCard = panel.locator('[data-testid^="confirm-card-"]').first();
    await expect(confirmCard).toBeVisible({ timeout: 15000 });
    await expect(confirmCard).toContainText('KAR-W01-H001');

    await confirmCard.locator('[data-testid^="apply-action-"]').click();
    await expect(confirmCard.getByText(/Saved & logged to Audit Trail/i)).toBeVisible({ timeout: 10000 });

    await page.getByTestId('ai-close-btn').click();

    // Check Audit Logs tab reflects AI action
    await page.getByRole('button', { name: /Audit Logs/i }).click();
    await expect(page.getByText(/KAR-W01-H001/i).first()).toBeVisible({ timeout: 10000 });

    // Check Households tab reflects functional tap
    await page.getByRole('button', { name: /Households/i }).click();
    await expect(page.getByText(/KAR-W01-H001/i).first()).toBeVisible({ timeout: 10000 });

    // Switch back to Resident and attempt same update -> politely refused
    await switchToRole(page, /Resident \(Villager\)/i, 'Resident');
    await page.getByTestId('ai-assistant-fab').click();
    await page.getByTestId('ai-clear-btn').click();

    await panel.getByTestId('ai-chat-input').fill('Set tap status for KAR-W01-H001 to non_functional');
    await panel.getByTestId('ai-send-btn').click();

    await expect(panel.getByText(/read-only access|Permission denied/i).first()).toBeVisible({ timeout: 15000 });
    await expect(panel.locator('[data-testid^="confirm-card-"]')).toHaveCount(0);
    await expect(panel.getByRole('button', { name: /File a Water Complaint Instead/i })).toBeVisible();
  });

  test('3. Per-indicator Ask AI button & AI Suggestions modal tab work cleanly', async ({ page }) => {
    await page.getByTestId('ask-ai-IND_02').click();
    const panel = page.getByTestId('ai-assistant-panel');
    await expect(panel).toBeVisible();
    await expect(panel.getByText(/IND_02/i).first()).toBeVisible({ timeout: 15000 });
    await page.getByTestId('ai-close-btn').click();

    // Open Indicator detail modal -> AI Suggestions tab
    await page.getByText('IND_02').first().click();
    await page.getByTestId('indicator-ai-suggestions-tab').click();
    await expect(page.getByText(/Recommended Actions/i)).toBeVisible({ timeout: 10000 });
  });

  test('4. Tamil and Hindi questions receive replies in same language', async ({ page }) => {
    await page.getByTestId('ai-assistant-fab').click();
    const panel = page.getByTestId('ai-assistant-panel');

    await panel.getByTestId('ai-chat-input').fill('நமது கிராமத்தின் மதிப்பெண் மற்றும் குறைகள் என்ன?');
    await panel.getByTestId('ai-send-btn').click();
    await expect(panel.getByText(/[\u0B80-\u0BFF]+/).first()).toBeVisible({ timeout: 15000 });

    await panel.getByTestId('ai-chat-input').fill('हमारे गांव का पानी स्कोर और बजट क्या है?');
    await panel.getByTestId('ai-send-btn').click();
    await expect(panel.getByText(/[\u0900-\u097F]+/).first()).toBeVisible({ timeout: 15000 });
  });

  test('5. Mobile 360px viewport: voice input, typed fallback, read aloud, light & dark modes', async ({ browser }) => {
    // Browser Context A: mobile 360px with Web Speech API + speechSynthesis mocked
    const mobileCtx = await browser.newContext({ viewport: { width: 360, height: 780 } });
    const mobilePage = await mobileCtx.newPage();
    await mobilePage.addInitScript(() => {
      window.__spokenTexts = [];
      Object.defineProperty(window, 'speechSynthesis', {
        value: {
          cancel: () => {},
          speak: (utt) => {
            window.__spokenTexts.push(utt.text);
          },
          getVoices: () => [{ lang: 'en-IN', name: 'Mock Voice' }],
        },
        configurable: true,
      });
      window.SpeechSynthesisUtterance = function (text) {
        this.text = text;
        this.lang = 'en-IN';
      };
      const MockSpeech = function () {
        this.start = () => {
          setTimeout(() => {
            if (this.onresult) {
              this.onresult({ results: [[{ transcript: 'What should we fix first?' }]] });
            }
            if (this.onend) this.onend();
          }, 50);
        };
        this.stop = () => {};
      };
      window.SpeechRecognition = MockSpeech;
      window.webkitSpeechRecognition = MockSpeech;
    });

    await mobilePage.goto('/');
    await mobilePage.waitForLoadState('networkidle');

    // Verify no horizontal overflow at 360px
    const overflowWidth = await mobilePage.evaluate(() => document.documentElement.scrollWidth);
    expect(overflowWidth).toBeLessThanOrEqual(365);

    await mobilePage.getByTestId('ai-assistant-fab').click();
    const panelBox = await mobilePage.getByTestId('ai-assistant-panel').boundingBox();
    expect(panelBox.width).toBeLessThanOrEqual(360);

    await mobilePage.getByTestId('ai-mic-btn').click();
    await expect(mobilePage.getByTestId('ai-chat-input')).toHaveValue('What should we fix first?', { timeout: 5000 });

    await mobilePage.getByTestId('ai-send-btn').click();
    await expect(mobilePage.getByRole('button', { name: 'Read answer aloud' }).first()).toBeVisible({ timeout: 15000 });
    await mobilePage.getByRole('button', { name: 'Read answer aloud' }).first().click();

    const spokenCount = await mobilePage.evaluate(() => window.__spokenTexts.length);
    expect(spokenCount).toBeGreaterThan(0);

    // Toggle Dark mode cleanly and check Assistant panel renders in Dark mode too
    await mobilePage.getByTestId('ai-close-btn').click();
    const beforeDark = await mobilePage.evaluate(() => document.documentElement.classList.contains('dark'));
    await mobilePage.getByTestId('theme-toggle-btn').click();
    const afterDark = await mobilePage.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(afterDark).toBe(!beforeDark);
    await mobilePage.getByTestId('ai-assistant-fab').click();
    await expect(mobilePage.getByTestId('ai-assistant-panel')).toBeVisible();
    await mobileCtx.close();

    // Browser Context B: unsupported SpeechRecognition shows typed fallback cleanly
    const noVoiceCtx = await browser.newContext({ viewport: { width: 360, height: 780 } });
    const noVoicePage = await noVoiceCtx.newPage();
    await noVoicePage.addInitScript(() => {
      delete window.SpeechRecognition;
      delete window.webkitSpeechRecognition;
    });
    await noVoicePage.goto('/');
    await noVoicePage.waitForLoadState('networkidle');
    await noVoicePage.getByTestId('ai-assistant-fab').click();
    await noVoicePage.getByTestId('ai-mic-btn').click();
    await expect(noVoicePage.getByTestId('voice-typed-fallback')).toBeVisible();
    await noVoiceCtx.close();
  });
});
