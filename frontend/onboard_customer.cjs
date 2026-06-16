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
  console.log('Logged in. Current URL:', page.url());

  // 2. Navigate to Workflow Builder
  console.log('Navigating to Workflow Builder...');
  await page.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2000);

  // 3. Set Customer Count to 1
  console.log('Setting customer count to 1...');
  const countInput = page.locator('label:has-text("Number of Customers to Create") + div input, input[type="number"]:near(label:has-text("Number of Customers to Create"))');
  // fallback selectors if label selector is tricky
  try {
    await page.fill('input[type="number"]', '1');
  } catch (err) {
    console.log('Fallback fill for number input...');
    await page.fill('input[min="1"][max="5000"]', '1');
  }
  await sleep(1000);

  // 4. Click the ONBOARD button
  console.log('Adding "ONBOARD" step...');
  const onboardButton = page.locator('button:has-text("ONBOARD")');
  await onboardButton.click();
  await sleep(1500);

  // Take workflow preview screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'onboard_test_1_workflow_ready.png'), fullPage: true });
  console.log('Saved workflow build preview.');

  // 5. Click "Launch Execution"
  console.log('Launching execution...');
  const launchButton = page.locator('button:has-text("Launch Execution")');
  await launchButton.click();
  
  // Wait for navigation
  console.log('Waiting for navigation to execution page...');
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  console.log('Navigated to execution page:', page.url());

  // Wait for onboarding to complete (usually takes a few seconds)
  console.log('Waiting for onboarding execution to run...');
  await sleep(8000);

  // Take execution page screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'onboard_test_2_execution_page.png'), fullPage: true });
  console.log('Saved onboarding execution results.');

  await browser.close();
  console.log('Onboarding test script run completed successfully!');
})();
