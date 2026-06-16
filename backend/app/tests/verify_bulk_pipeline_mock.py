"""
Run a mocked bulk workflow and verify per-customer pipelining.

Usage from backend/:
    python app/tests/verify_bulk_pipeline_mock.py
"""

import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.execution_engine as engine


async def main():
    execution_id = str(uuid.uuid4())
    customers = [
        engine.CustomerRecord(uid=f"MOCK{i:03d}", env="QAS", execution_id=execution_id)
        for i in range(1, 5)
    ]
    steps = [
        {"id": "step1", "type": "ONBOARD", "count": 4},
        {"id": "step2", "type": "WALLET_TOPUP", "count": 4, "amount": 500000},
        {"id": "step3", "type": "PLAN_PURCHASE", "count": 4},
        {"id": "step4", "type": "WAIT", "duration_seconds": 1},
        {"id": "step5", "type": "PLAN_RENEW", "count": 4},
    ]

    events = []
    logs = []

    async def fake_publish(_execution_id, event):
        events.append(event)

    async def fake_save_log(
        _execution_id,
        customer_uid,
        operation,
        status,
        *_args,
        **_kwargs,
    ):
        logs.append((customer_uid, operation, status))
        return True

    async def fake_update_customer(_customer, _status):
        return None

    async def fake_onboard(customer, _client, _env_cfg, _step_config, _step_index=None):
        await asyncio.sleep(0.01)
        customer.contract_id = f"CON-{customer.uid}"
        customer.step_results["ONBOARD_STATUS"] = "SUCCESS"
        await fake_save_log(execution_id, customer.uid, "ONBOARD", "SUCCESS")
        return True

    async def fake_topup(customer, _client, _env_cfg, _step_config, _step_index=None):
        await asyncio.sleep(0.01)
        customer.step_results["TOPUP_STATUS"] = "SUCCESS"
        await fake_save_log(execution_id, customer.uid, "WALLET_TOPUP", "SUCCESS")
        return True

    async def fake_plan(customer, _client, _env_cfg, operation_type, _step_config, _step_index=None):
        await asyncio.sleep(0.01)
        customer.step_results[f"{operation_type}_STATUS"] = "SUCCESS"
        await fake_save_log(execution_id, customer.uid, operation_type, "SUCCESS")
        return True

    async def fake_hana(uid, env_name="QAS"):
        await asyncio.sleep(0.01)
        return f"ACT-{uid}-{env_name}"

    async def fake_flush(_execution_id):
        return None

    async def fake_persist(_customer):
        return None

    engine._publish_event = fake_publish
    engine._save_log = fake_save_log
    engine._save_log_safe = fake_save_log
    engine.flush_log_buffer = fake_flush
    engine._update_customer_in_db = fake_update_customer
    engine._exec_onboard = fake_onboard
    engine._exec_topup = fake_topup
    engine._exec_plan_operation = fake_plan
    engine.get_actual_contract = fake_hana
    engine._persist_customer_contract = fake_persist

    success, failed = await engine.run_workflow(
        execution_id=execution_id,
        environment="QAS",
        workflow_steps=steps,
        customers=customers,
        concurrency=2,
        customer_source="existing",
    )

    progress = [
        (event.get("customer_uid"), event.get("step_type"))
        for event in events
        if event.get("type") == "step.progress"
    ]

    for customer in customers:
        customer_steps = [step for uid, step in progress if uid == customer.uid]
        expected_prefix = ["ONBOARD", "WALLET_TOPUP", "PLAN_PURCHASE"]
        if customer_steps[:3] != expected_prefix:
            raise AssertionError(f"{customer.uid} was not pipelined: {customer_steps}")

    if not any(event.get("type") == "step.waiting" for event in events):
        raise AssertionError("WAIT phase did not run")

    if success != 16 or failed != 0:
        raise AssertionError(f"Unexpected result: success={success}, failed={failed}")

    print("Mock bulk pipeline verification passed")
    print(f"Progress events: {len(progress)}")
    print(f"Logs captured: {len(logs)}")


if __name__ == "__main__":
    asyncio.run(main())
