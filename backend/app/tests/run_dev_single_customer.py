"""
Live DEV test: 1 customer ONBOARD → WALLET_TOPUP → PLAN_PURCHASE → WAIT → PLAN_RENEW

Usage (backend running on :8000):
    python app/tests/run_dev_single_customer.py
"""

import asyncio
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

BASE = "http://localhost:8000/api"
WAIT_SECONDS = 120  # HANA sync before renew


async def main():
    async with httpx.AsyncClient(timeout=120.0, verify=False) as client:
        login = await client.post(f"{BASE}/auth/login", json={
            "username": "admin",
            "password": "earthlink123",
        })
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        payload = {
            "name": "DEV Test: 1 customer onboard → renew",
            "environment": "DEV",
            "concurrency": 5,
            "customer_source": {"source": "new", "count": 1},
            "workflow": {
                "steps": [
                    {"id": "step1", "type": "ONBOARD", "count": 1},
                    {"id": "step2", "type": "WALLET_TOPUP", "count": 1, "amount": 60000},
                    {"id": "step3", "type": "PLAN_PURCHASE", "count": 1},
                    {"id": "step4", "type": "WAIT", "duration_seconds": WAIT_SECONDS, "count": 0},
                    {"id": "step5", "type": "PLAN_RENEW", "count": 1, "use_hana_contract": True},
                ],
            },
        }

        print("Creating execution (DEV, 1 customer, full pipeline)...")
        r = await client.post(f"{BASE}/executions", headers=headers, json=payload)
        r.raise_for_status()
        ex = r.json()
        ex_id = ex["id"]
        print(f"Execution ID: {ex_id}")
        print(f"Waiting up to {WAIT_SECONDS + 180}s for pipeline + HANA + renew...\n")

        deadline = time.time() + WAIT_SECONDS + 300
        last_status = None
        while time.time() < deadline:
            sr = await client.get(f"{BASE}/executions/{ex_id}", headers=headers)
            sr.raise_for_status()
            data = sr.json()
            status = data["status"]
            if status != last_status:
                print(
                    f"  [{time.strftime('%H:%M:%S')}] status={status} "
                    f"success={data.get('success_count', 0)} failed={data.get('failure_count', 0)}"
                )
                last_status = status
            if status in ("COMPLETED", "FAILED", "ABORTED"):
                break
            await asyncio.sleep(5)

        preview = await client.get(f"{BASE}/reports/{ex_id}/preview", headers=headers)
        preview.raise_for_status()
        report = preview.json()

        print("\n" + "=" * 60)
        print(f"FINAL: {report['status']} | env={report['environment']}")
        print("=" * 60)
        for group in report.get("groups", []):
            uid = group["customer_uid"]
            print(f"\nCustomer {uid} — {group['summary']['overall_status']}")
            for log in group.get("logs", []):
                err = f" | {log['error_message']}" if log.get("error_message") else ""
                print(
                    f"  {log.get('step_name', log['operation']):30} "
                    f"{log['status']:8} HTTP {log.get('status_code')}{err}"
                )

        ok = report["status"] == "COMPLETED" and all(
            g["summary"]["overall_status"] == "SUCCESS" for g in report.get("groups", [])
        )
        print("\n" + ("ALL STEPS PASSED" if ok else "SOME STEPS FAILED — see above"))
        return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
