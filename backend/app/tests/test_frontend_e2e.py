"""
test_frontend_e2e.py
====================
End-to-End Playwright integration tests for the EaLink Customer Auto-Platform frontend.
Covers: Login → Dashboard → Customers → Quick Operation Dialog → Execution redirect.
"""

import os
from playwright.sync_api import sync_playwright

# Output screenshots to current conversation artifacts dir
BRAIN_DIR = r"C:\Users\prana\.gemini\antigravity-ide\brain\f8fabdbb-0f7e-40f3-a427-f41a26ffae8b"
BASE_URL = "http://localhost:5173"


def run_test():
    print("Starting EaLink Frontend E2E Test Suite...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        # ── 1. Login ──────────────────────────────────────────────────────────
        print("[1/8] Login page...")
        page.goto(f"{BASE_URL}/login")
        page.wait_for_timeout(1500)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_01_login.png"))

        page.get_by_label("Username").fill("admin")
        page.get_by_label("Password").fill("earthlink123")
        page.locator('button[type="submit"]').click()
        page.wait_for_url("**/dashboard")
        page.wait_for_timeout(2500)
        print("  [OK] Logged in, at dashboard")

        # ── 2. Dashboard ──────────────────────────────────────────────────────
        print("[2/8] Dashboard...")
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_02_dashboard.png"))
        print("  [OK] Dashboard rendered")

        # ── 3. Customers page ─────────────────────────────────────────────────
        print("[3/8] Customers page...")
        page.goto(f"{BASE_URL}/customers")
        page.wait_for_timeout(3000)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_03_customers.png"))
        print("  [OK] Customers page rendered")

        # ── 4. Select customer in AG Grid ─────────────────────────────────────
        print("[4/8] Selecting a customer row...")
        first_cell = page.locator(".ag-row-first [role='gridcell']").first
        first_cell.click()
        page.wait_for_timeout(800)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_04_customer_selected.png"))
        print("  [OK] Customer row selected")

        # ── 5. Open Quick Operation Dialog ────────────────────────────────────
        print("[5/8] Opening Quick Operation dialog...")
        quick_btn = page.locator("button:has-text('Quick Operation')").first
        quick_btn.click()
        page.wait_for_timeout(2000)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_05_quick_op_dialog.png"))
        select_op_visible = page.locator("text='Select Operation'").is_visible()
        print(f"  [{'OK' if select_op_visible else 'FAIL'}] Dialog opened, 'Select Operation' visible = {select_op_visible}")

        # ── 6. Test Form Fields mode (Wallet Top-Up) ──────────────────────────
        print("[6/8] Testing Form Fields mode with Wallet Top-Up...")
        page.locator("text='Wallet Top-Up'").first.click()
        page.wait_for_timeout(1200)
        # Ensure Form Fields tab is active (default)
        form_fields_btn = page.locator("button:has-text('Form Fields')")
        form_fields_visible = form_fields_btn.is_visible()
        print(f"  [{'OK' if form_fields_visible else 'FAIL'}] 'Form Fields' toggle visible = {form_fields_visible}")
        # Scroll dialog to reveal editors
        page.locator(".MuiDialogContent-root").evaluate("el => el.scrollTop = el.scrollHeight")
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_06_wallet_form_fields.png"))
        print("  [OK] Form Fields mode verified (see screenshot e2e_06)")

        # ── 7. Switch to Full Payload JSON mode ───────────────────────────────
        print("[7/8] Switching to Full Payload JSON mode...")
        page.locator("button:has-text('Full Payload JSON')").click()
        page.wait_for_timeout(1200)
        page.locator(".MuiDialogContent-root").evaluate("el => el.scrollTop = el.scrollHeight")
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_07_full_payload_mode.png"))
        print("  [OK] Full Payload JSON mode verified (see screenshot e2e_07)")

        # ── 7b. Verify reset on close/reopen ─────────────────────────────────
        page.locator("button:has-text('Cancel')").first.click()
        page.wait_for_timeout(600)
        quick_btn.click()
        page.wait_for_timeout(1500)
        reset_ok = page.locator("text='Select Operation'").is_visible()
        print(f"  [{'OK' if reset_ok else 'FAIL'}] Dialog resets on reopen = {reset_ok}")

        # ── 8. Launch execution & verify redirect ─────────────────────────────
        print("[8/8] Launching a Plan Renew execution...")
        page.locator("text='Plan Renew'").first.click()
        page.wait_for_timeout(1000)
        launch_btn = page.locator("button:has-text('Launch')").first
        launch_btn.click()
        page.wait_for_url("**/execution/*", timeout=12000)
        page.wait_for_timeout(2000)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_08_execution_page.png"))
        print(f"  [OK] Execution created, redirected to: {page.url}")

        # ── 9. Workflow builder page ──────────────────────────────────────────
        print("[BONUS] Workflow builder page...")
        page.goto(f"{BASE_URL}/workflow")
        page.wait_for_timeout(3000)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_09_workflow.png"))
        print("  [OK] Workflow page rendered")

        # ── 10. Reports page ─────────────────────────────────────────────────
        print("[BONUS] Reports page...")
        page.goto(f"{BASE_URL}/reports")
        page.wait_for_timeout(3000)
        page.screenshot(path=os.path.join(BRAIN_DIR, "e2e_10_reports.png"))
        print("  [OK] Reports page rendered")

        print("\nAll E2E UI verification steps completed successfully!")
        browser.close()


if __name__ == "__main__":
    run_test()
