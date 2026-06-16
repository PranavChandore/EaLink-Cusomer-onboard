const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const SCREENSHOT_DIR = 'C:\\Users\\prana\\.gemini\\antigravity-ide\\brain\\7f5fc6c3-7d31-444f-bc2e-3bea8c92ffa3\\screenshots';
const BASE_URL = 'http://localhost:5173';

async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

async function runEnvTest(browser, envName) {
  console.log(`\n=================== RUNNING ${envName} FULL JOURNEY TEST ===================`);
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  // 1. Login
  console.log(`[${envName}] Logging in...`);
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await sleep(1000);
  await page.fill('input[type="text"]', 'admin');
  await page.fill('input[type="password"]', 'earthlink123');
  await page.click('button[type="submit"]');
  await sleep(2000);

  // 2. Go to Workflow Builder
  console.log(`[${envName}] Navigating to Workflow Builder...`);
  await page.goto(`${BASE_URL}/workflow`, { waitUntil: 'networkidle' });
  await sleep(2000);

  // 3. Select Environment
  console.log(`[${envName}] Selecting environment...`);
  await page.click('label:has-text("Environment") + div');
  await page.click(`li[data-value="${envName}"]`);
  await sleep(1000);

  // 4. Set Customer Count to 5
  console.log(`[${envName}] Setting customer count to 5...`);
  await page.fill('input[type="number"]', '5');
  await sleep(500);

  // 5. Add steps: ONBOARD -> WALLET_TOPUP -> PLAN_PURCHASE -> WAIT -> PLAN_RENEW
  console.log(`[${envName}] Adding "ONBOARD" step...`);
  await page.locator('button:has-text("ONBOARD")').click();
  await sleep(800);

  console.log(`[${envName}] Adding "WALLET_TOPUP" step...`);
  await page.locator('button:has-text("WALLET_TOPUP")').click();
  await sleep(800);

  console.log(`[${envName}] Adding "PLAN_PURCHASE" step...`);
  await page.locator('button:has-text("PLAN_PURCHASE")').click();
  await sleep(800);

  console.log(`[${envName}] Adding "WAIT" step...`);
  await page.locator('button:has-text("WAIT")').click();
  await sleep(800);

  console.log(`[${envName}] Adding "PLAN_RENEW" step...`);
  await page.locator('button:has-text("PLAN_RENEW")').click();
  await sleep(1200);

  // Take workflow design screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `full_journey_${envName}_design.png`), fullPage: true });

  // 6. Launch execution
  console.log(`[${envName}] Launching execution...`);
  await page.locator('button:has-text("Launch Execution")').click();
  await page.waitForURL(/\/execution\//, { timeout: 15000 });
  const execUrl = page.url();
  const execId = execUrl.split('/').pop();
  console.log(`[${envName}] Execution URL: ${execUrl} (ID: ${execId})`);

  // 7. Wait for initial pipeline steps to complete (approx 15-20s)
  console.log(`[${envName}] Waiting for ONBOARD -> WALLET_TOPUP -> PLAN_PURCHASE to finish...`);
  await sleep(20000);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `full_journey_${envName}_running.png`), fullPage: true });

  // 8. Skip wait step
  console.log(`[${envName}] Skipping wait step via API...`);
  await page.evaluate(async (id) => {
    const token = localStorage.getItem('el_token');
    await fetch(`/api/executions/${id}/skip-wait`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}` }
    });
  }, execId);

  // 9. Poll execution status until it is COMPLETED, FAILED, or ABORTED
  console.log(`[${envName}] Polling execution status until finished...`);
  let status = 'PENDING';
  let attempts = 0;
  while (status === 'PENDING' || status === 'RUNNING') {
    await sleep(5000);
    const response = await page.evaluate(async (id) => {
      const token = localStorage.getItem('el_token');
      const res = await fetch(`/api/executions/${id}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      return await res.json();
    }, execId);
    status = response.status;
    console.log(`[${envName}] Status: ${status}`);
    attempts++;
    if (attempts > 120) { // 10 minutes timeout
      console.log(`[${envName}] Timeout waiting for execution to finish.`);
      break;
    }
  }

  // Sleep another 2 seconds to make sure UI is fully updated with final state
  await sleep(2000);

  // Take final completed screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `full_journey_${envName}_completed.png`), fullPage: true });
  console.log(`[${envName}] Saved final execution screenshot.`);

  await context.close();
  return execId;
}

(async () => {
  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

  console.log('Launching browser...');
  const browser = await chromium.launch({ headless: true });

  try {
    const devId = await runEnvTest(browser, 'DEV');
    const qasId = await runEnvTest(browser, 'QAS');

    console.log('\n=================== ALL TESTS COMPLETED ===================');
    console.log(`DEV Execution ID: ${devId}`);
    console.log(`QAS Execution ID: ${qasId}`);
  } catch (err) {
    console.error('Test execution failed:', err);
  } finally {
    await browser.close();
  }
})();
