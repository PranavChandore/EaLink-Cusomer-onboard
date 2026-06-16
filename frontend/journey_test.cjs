const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const SCREENSHOT_DIR = 'C:\\Users\\prana\\.gemini\\antigravity-ide\\brain\\7f5fc6c3-7d31-444f-bc2e-3bea8c92ffa3\\screenshots';
const BASE_URL = 'http://localhost:5173';

async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

(async () => {
  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

  console.log('Launching browser...');
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  // 1. Login
  console.log('Logging in...');
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await sleep(1000);
  await page.fill('input[type="text"]', 'admin');
  await page.fill('input[type="password"]', 'earthlink123');
  await page.click('button[type="submit"]');
  await sleep(3000);

  // 2. Go to Workflow
  console.log('Navigating to Workflow Builder...');
  await page.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2000);

  // 3. Set Customer Count to 1
  console.log('Setting customer count to 1...');
  try {
    await page.fill('input[type="number"]', '1');
  } catch (err) {
    await page.fill('input[min="1"][max="5000"]', '1');
  }
  await sleep(1000);

  // 4. Add steps in order: ONBOARD -> WALLET_TOPUP -> PLAN_PURCHASE -> PLAN_RENEW
  console.log('Adding "ONBOARD" step...');
  await page.locator('button:has-text("ONBOARD")').click();
  await sleep(1000);

  console.log('Adding "WALLET_TOPUP" step...');
  await page.locator('button:has-text("WALLET_TOPUP")').click();
  await sleep(1000);

  console.log('Adding "PLAN_PURCHASE" step...');
  await page.locator('button:has-text("PLAN_PURCHASE")').click();
  await sleep(1000);

  console.log('Adding "PLAN_RENEW" step...');
  await page.locator('button:has-text("PLAN_RENEW")').click();
  await sleep(1500);

  // Take workflow preview screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'journey_1_workflow_ready.png'), fullPage: true });
  console.log('Saved workflow design.');

  // 5. Launch Execution
  console.log('Launching execution...');
  await page.locator('button:has-text("Launch Execution")').click();

  // Wait for navigation
  console.log('Waiting for execution page...');
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  const execUrl = page.url();
  console.log('Navigated to:', execUrl);

  // Take initial execution screenshot
  await sleep(2000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'journey_2_running.png'), fullPage: true });
  console.log('Saved running execution screenshot.');

  // 6. Wait for all 4 steps to complete
  console.log('Waiting for the full journey to complete (may take up to 20-30 seconds)...');
  await sleep(20000);

  // Take final execution screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'journey_3_completed.png'), fullPage: true });
  console.log('Saved completed execution screenshot.');

  await browser.close();
  console.log('Full journey automation test complete!');
})();
