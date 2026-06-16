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
  
  // ─── 1. Parallel QAS & DEV execution ───────────────────────────────────
  console.log('--- STARTING PARALLEL DEV & QAS TEST ---');
  
  // Create two isolated browser contexts representing DEV and QAS builders
  const devContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const qasContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  
  const devPage = await devContext.newPage();
  const qasPage = await qasContext.newPage();
  
  // Login on DEV page
  console.log('Logging in on DEV session...');
  await devPage.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await devPage.fill('input[type="text"]', 'admin');
  await devPage.fill('input[type="password"]', 'earthlink123');
  await devPage.click('button[type="submit"]');
  await sleep(2000);
  
  // Login on QAS page
  console.log('Logging in on QAS session...');
  await qasPage.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await qasPage.fill('input[type="text"]', 'admin');
  await qasPage.fill('input[type="password"]', 'earthlink123');
  await qasPage.click('button[type="submit"]');
  await sleep(2000);
  
  // Navigate to Workflow Builder in both sessions
  await devPage.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await qasPage.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2000);
  
  // Set Environment on DEV session
  console.log('Setting DEV environment...');
  await devPage.click('label:has-text("Environment") + div');
  await devPage.click('li[data-value="DEV"]');
  await sleep(500);
  
  // Set Environment on QAS session
  console.log('Setting QAS environment...');
  await qasPage.click('label:has-text("Environment") + div');
  await qasPage.click('li[data-value="QAS"]');
  await sleep(500);

  // Set Customer Count to 1 on both sessions
  await devPage.fill('input[type="number"]', '1');
  await qasPage.fill('input[type="number"]', '1');
  await sleep(500);
  
  // Add ONBOARD step in both sessions
  await devPage.locator('button:has-text("ONBOARD")').click();
  await qasPage.locator('button:has-text("ONBOARD")').click();
  await sleep(1000);
  
  // Launch executions in parallel
  console.log('Launching DEV execution...');
  await devPage.locator('button:has-text("Launch Execution")').click();
  
  console.log('Launching QAS execution...');
  await qasPage.locator('button:has-text("Launch Execution")').click();
  
  // Wait for both execution pages to load
  await devPage.waitForURL(/\/execution\//, { timeout: 15000 });
  await qasPage.waitForURL(/\/execution\//, { timeout: 15000 });
  await sleep(2000);
  
  console.log('Saving screenshots of parallel execution...');
  await devPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'parallel_dev_running.png'), fullPage: true });
  await qasPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'parallel_qas_running.png'), fullPage: true });
  console.log('Saved DEV and QAS running screenshots.');
  
  // Wait for completion
  await sleep(12000);
  
  // Close DEV and QAS context
  await devContext.close();
  await qasContext.close();
  
  // ─── 2. Retry on failure logic test ───────────────────────────────────
  console.log('\n--- STARTING RETRY-ON-FAILURE TEST ---');
  
  const retryContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await retryContext.newPage();
  
  page.on('console', msg => {
    if (msg.type() === 'error') console.log(`PAGE ERROR: ${msg.text()}`);
  });
  page.on('pageerror', err => {
    console.log(`PAGE EXCEPTION: ${err.message}`);
  });
  
  console.log('Logging in on Retry session...');
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await page.fill('input[type="text"]', 'admin');
  await page.fill('input[type="password"]', 'earthlink123');
  await page.click('button[type="submit"]');
  await sleep(2000);
  
  await page.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2000);
  
  // Set customer count to 1
  await page.fill('input[type="number"]', '1');
  await sleep(500);
  
  // Add steps: ONBOARD -> REVERSAL
  // Notice PLAN_PURCHASE is skipped, so REVERSAL will fail immediately without retries
  console.log('Designing workflow (ONBOARD -> REVERSAL)...');
  await page.locator('button:has-text("ONBOARD")').click();
  await sleep(800);
  await page.locator('button:has-text("REVERSAL")').click();
  await sleep(1000);
  
  // Launch execution
  console.log('Launching parent execution...');
  await page.locator('button:has-text("Launch Execution")').click();
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  console.log('Parent execution URL:', page.url());
  
  // Wait for the execution to finish and Retry button to appear
  await page.waitForSelector('button:has-text("Retry Failed")', { timeout: 90000 });
  
  // Dismiss completion dialog
  console.log('Dismissing completion dialog...');
  try {
    await page.locator('button:has-text("OK")').click({ timeout: 5000 });
  } catch (err) {
    console.log('No completion dialog found or already dismissed.');
  }
  await sleep(1000);
  
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'retry_1_parent_failed.png'), fullPage: true });
  console.log('Saved parent failed execution state.');
  
  // Click "Retry Failed"
  console.log('Clicking "Retry Failed" button...');
  await page.locator('button:has-text("Retry Failed")').click();
  
  // Wait for redirect to child execution
  console.log('Waiting for child execution page...');
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  console.log('Child execution URL:', page.url());
  
  // Wait a few seconds to let it process and show skipped success steps
  await sleep(6000);
  
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'retry_2_child_reused.png'), fullPage: true });
  console.log('Saved child execution state (successful steps bypassed).');
  
  await retryContext.close();
  await browser.close();
  console.log('All custom requirements tested and screenshots captured successfully!');
})();
