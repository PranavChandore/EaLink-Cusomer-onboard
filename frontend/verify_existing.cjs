const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const SCREENSHOT_DIR = 'C:\\Users\\prana\\.gemini\\antigravity-ide\\brain\\b0e15623-8566-4b0c-adf8-cfc634676d72\\screenshots';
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

  // 3. Select "Existing" Customer Source
  console.log('Selecting "Existing" customer source...');
  await page.locator('text=Existing').first().click();
  await sleep(1000);

  // Set Max Count to 1
  console.log('Setting max count to 1...');
  const maxCountInput = page.locator('label:has-text("Max Count") + div input, input[type="number"]:near(label:has-text("Max Count"))');
  try {
    await page.fill('input[type="number"]', '1');
  } catch (err) {
    await page.fill('input[label="Max Count"]', '1');
  }
  await sleep(1000);

  // 4. Add PLAN_RENEW step
  console.log('Adding "PLAN_RENEW" step...');
  await page.locator('button:has-text("PLAN_RENEW")').click();
  await sleep(1500);

  // Take workflow preview screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'existing_1_workflow_ready.png'), fullPage: true });
  console.log('Saved workflow ready preview.');

  // 5. Launch Execution
  console.log('Launching execution...');
  await page.locator('button:has-text("Launch Execution")').click();

  // Wait for navigation
  console.log('Waiting for execution page...');
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  const execUrl = page.url();
  console.log('Navigated to:', execUrl);

  // Wait for immediate completion (should take less than 6-7 seconds total since there are no waits)
  console.log('Waiting 10 seconds for completion (no delays expected)...');
  await sleep(10000);

  // Take final execution screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'existing_2_completed.png'), fullPage: true });
  console.log('Saved final completed execution.');

  await browser.close();
  console.log('Existing customer run verification script finished!');
})();
