import asyncio
import sys
import time
from pathlib import Path
import httpx

BASE = "http://localhost:8000/api"

async def run_env_test(client, env_name: str, count: int, headers: dict):
    payload = {
        "name": f"{env_name} Test: {count} customers onboard to renew",
        "environment": env_name,
        "concurrency": 3,
        "customer_source": {"source": "new", "count": count},
        "workflow": {
            "steps": [
                {"id": "step1", "type": "ONBOARD", "count": count},
                {"id": "step2", "type": "WALLET_TOPUP", "count": count, "amount": 60000},
                {"id": "step3", "type": "PLAN_PURCHASE", "count": count},
                {"id": "step4", "type": "WAIT", "duration_seconds": 60, "count": 0},
                {"id": "step5", "type": "PLAN_RENEW", "count": count, "use_hana_contract": True},
            ],
        },
    }

    print(f"\n[{env_name}] Creating execution ({count} customers)...")
    try:
        r = await client.post(f"{BASE}/executions", headers=headers, json=payload)
        r.raise_for_status()
    except Exception as e:
        print(f"[{env_name}] Failed to start execution: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        return None

    ex = r.json()
    ex_id = ex["id"]
    print(f"[{env_name}] Execution ID: {ex_id}")
    return ex_id

async def monitor_execution(client, env_name: str, ex_id: str, headers: dict):
    if not ex_id:
        return False

    print(f"[{env_name}] Monitoring execution {ex_id}...")
    last_status = None
    start_time = time.time()
    
    # We will poll for up to 10 minutes
    timeout = 600
    while time.time() - start_time < timeout:
        try:
            sr = await client.get(f"{BASE}/executions/{ex_id}", headers=headers)
            sr.raise_for_status()
            data = sr.json()
            status = data["status"]
            
            if status != last_status:
                print(
                    f"  [{env_name} - {time.strftime('%H:%M:%S')}] status={status} "
                    f"success={data.get('success_count', 0)} failed={data.get('failure_count', 0)} "
                    f"pending={data.get('pending_count', 0)}"
                )
                last_status = status
            
            if status in ("COMPLETED", "FAILED", "ABORTED"):
                break
        except Exception as e:
            print(f"[{env_name}] Error polling status: {e}")
            
        await asyncio.sleep(5)

    # Get final reports
    try:
        preview = await client.get(f"{BASE}/reports/{ex_id}/preview", headers=headers)
        preview.raise_for_status()
        report = preview.json()
        
        print("\n" + "=" * 80)
        print(f"[{env_name}] FINAL STATUS: {report['status']}")
        print("=" * 80)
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
        print(f"\n[{env_name}] " + ("ALL STEPS PASSED" if ok else "SOME STEPS FAILED"))
        return ok
    except Exception as e:
        print(f"[{env_name}] Failed to get final report: {e}")
        return False

async def main():
    async with httpx.AsyncClient(timeout=120.0, verify=False) as client:
        # Check backend health
        try:
            health = await client.get("http://localhost:8000/health")
            if health.status_code != 200 or health.json().get("status") != "ok":
                print("Backend is not healthy or running on port 8000. Please start the backend.")
                return 1
        except Exception as e:
            print(f"Could not connect to backend on port 8000. Is it running? Error: {e}")
            return 1

        print("Logging in...")
        login = await client.post(f"{BASE}/auth/login", json={
            "username": "admin",
            "password": "earthlink123",
        })
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Start both DEV and QAS executions
        dev_ex_id = await run_env_test(client, "DEV", 3, headers)
        qas_ex_id = await run_env_test(client, "QAS", 3, headers)

        # Monitor both concurrently
        tasks = []
        if dev_ex_id:
            tasks.append(monitor_execution(client, "DEV", dev_ex_id, headers))
        if qas_ex_id:
            tasks.append(monitor_execution(client, "QAS", qas_ex_id, headers))

        results = await asyncio.gather(*tasks)
        if all(results):
            print("\nBoth DEV and QAS runs completed successfully!")
            return 0
        else:
            print("\nOne or both runs had failures.")
            return 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
