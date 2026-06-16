const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const SCREENSHOT_DIR = 'C:\\Users\\prana\\.gemini\\antigravity-ide\\brain\\b0e15623-8566-4b0c-adf8-cfc634676d72\\screenshots';
const BASE_URL = 'http://localhost:5173';

async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

(async () => {
  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  // Login
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await sleep(1000);
  await page.fill('input[type="text"]', 'admin');
  await page.fill('input[type="password"]', 'earthlink123');
  await page.click('button[type="submit"]');
  await sleep(2500);

  // Navigate to the execution
  console.log('Opening execution page...');
  await page.goto(`${BASE_URL}/execution/574f784f-bda9-4a10-82a6-bd9f3e69325d`, { waitUntil: 'networkidle' });
  await sleep(5000);

  // Take screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'onboard_test_3_completed.png'), fullPage: true });
  console.log('Saved onboard_test_3_completed.png');

  await browser.close();
})();
