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
  await page.goto(`${BASE_URL}/execution/b0a906f5-6a5c-424a-af38-d080b1acef42`, { waitUntil: 'networkidle' });
  
  // Wait for 35 seconds (the wait step was 45s, some has already elapsed)
  console.log('Waiting for replication delay to finish...');
  await sleep(35000);

  // Take screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'journey_4_all_completed.png'), fullPage: true });
  console.log('Saved journey_4_all_completed.png');

  await browser.close();
})();
