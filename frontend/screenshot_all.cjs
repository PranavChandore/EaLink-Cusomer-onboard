const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const SCREENSHOT_DIR = 'C:\\Users\\prana\\.gemini\\antigravity-ide\\brain\\f8fabdbb-0f7e-40f3-a427-f41a26ffae8b\\screenshots';
const BASE_URL = 'http://localhost:5173';

async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

(async () => {
  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  // ── 1. Login Page ──────────────────────────────────────────
  console.log('Shooting Login page...');
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await sleep(1500);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '1_login.png'), fullPage: true });
  console.log('Done: 1_login.png');

  // ── 2. Perform login ────────────────────────────────────────
  console.log('Logging in...');
  try {
    await page.fill('input[type="text"]', 'admin');
  } catch {
    await page.fill('input:first-of-type', 'admin');
  }
  await page.fill('input[type="password"]', 'earthlink123');
  await page.click('button[type="submit"]');
  await sleep(3000);
  console.log('URL after login:', page.url());

  // ── 3. Dashboard ────────────────────────────────────────────
  console.log('Shooting Dashboard...');
  await page.goto(`${BASE_URL}/dashboard`, { waitUntil: 'networkidle' });
  await sleep(2500);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '2_dashboard.png'), fullPage: true });
  console.log('Done: 2_dashboard.png');

  // ── 4. Workflow Builder ─────────────────────────────────────
  console.log('Shooting Workflow Builder...');
  await page.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2500);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '3_workflow.png'), fullPage: true });
  console.log('Done: 3_workflow.png');

  // ── 5. Customer Inventory ───────────────────────────────────
  console.log('Shooting Customers...');
  await page.goto(`${BASE_URL}/customers`, { waitUntil: 'networkidle' });
  await sleep(3000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '4_customers.png'), fullPage: true });
  console.log('Done: 4_customers.png');

  // ── 6. Reports ──────────────────────────────────────────────
  console.log('Shooting Reports...');
  await page.goto(`${BASE_URL}/reports`, { waitUntil: 'networkidle' });
  await sleep(2500);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '5_reports.png'), fullPage: true });
  console.log('Done: 5_reports.png');

  // ── 7. AI Command ───────────────────────────────────────────
  console.log('Shooting AI Command...');
  await page.goto(`${BASE_URL}/ai`, { waitUntil: 'networkidle' });
  await sleep(2000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '6_ai_command.png'), fullPage: true });
  console.log('Done: 6_ai_command.png');

  // ── 8. Bad route test (executions plural - should redirect) ───────────────────
  console.log('Testing broken /executions/ route (plural)...');
  await page.goto(`${BASE_URL}/executions/fake-id`, { waitUntil: 'networkidle' });
  await sleep(2000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '7_bad_route_test.png'), fullPage: true });
  console.log('URL at bad route:', page.url());
  console.log('Done: 7_bad_route_test.png');

  // ── 9. Correct execution route (singular) ──────────────────────────────
  console.log('Testing correct /execution/ route (singular)...');
  await page.goto(`${BASE_URL}/execution/fake-id`, { waitUntil: 'networkidle' });
  await sleep(2000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '8_execution_page.png'), fullPage: true });
  console.log('Done: 8_execution_page.png');

  await browser.close();
  console.log('\nALL SCREENSHOTS COMPLETE!');
  console.log('Saved to:', SCREENSHOT_DIR);
})();
