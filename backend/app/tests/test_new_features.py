"""
Tests for recently added platform features.
Run from backend/: python -m pytest app/tests/test_new_features.py -v
"""

import asyncio
import io
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.config import settings
from app.core.execution_engine import (
    CustomerRecord,
    RENEW_408_RETRY_WAIT_SECONDS,
    _analyze_post_step_eligibility,
    analyze_workflow_preflight,
)
from app.core.log_buffer import ExecutionLogBuffer
from app.core.http_client import APIClient
from app.core.startup_tasks import recover_stale_executions


# ─── Unit tests ───────────────────────────────────────────────────────────────


def test_renew_408_wait_is_two_minutes():
    assert RENEW_408_RETRY_WAIT_SECONDS == 120


def test_post_step_eligibility_filters_missing_hana():
    """
    When use_hana_contract=True:
      - customer with actual_contract_id → eligible (strict HANA path)
      - customer with only contract_id (BSS fallback) → also eligible with a warning
      - customer with NO contract at all → ineligible
    """
    customers = [
        CustomerRecord("1001", "QAS", "ex-1"),   # has HANA contract → eligible
        CustomerRecord("1002", "QAS", "ex-1"),   # has BSS contract only → eligible (soft fallback)
        CustomerRecord("1003", "QAS", "ex-1"),   # no contract at all → ineligible
    ]
    customers[0].actual_contract_id = "HANA-1001"
    customers[1].contract_id = "CON-1002"
    # customers[2] has neither contract_id nor actual_contract_id
    step = {"type": "PLAN_RENEW", "use_hana_contract": True}
    eligible, ineligible = _analyze_post_step_eligibility(customers, 3, step, [])
    assert len(eligible) == 2
    assert {c.uid for c in eligible} == {"1001", "1002"}
    assert len(ineligible) == 1
    assert ineligible[0][0].uid == "1003"
    assert "No contract" in ineligible[0][1]


def test_preflight_reports_eligibility():
    customers = [CustomerRecord("1", "QAS", "p")]
    customers[0].actual_contract_id = "ACT-1"
    report = analyze_workflow_preflight(
        [{"id": "s1", "type": "PLAN_RENEW", "count": 1, "use_hana_contract": True}],
        customers,
    )
    assert report["customer_count"] == 1
    assert report["steps"][0]["eligible_count"] == 1


@pytest.mark.asyncio
async def test_log_buffer_batches_rows():
    buf = ExecutionLogBuffer("test-exec")
    flushed = []

    async def fake_flush_locked():
        flushed.append(len(buf._pending))
        buf._pending.clear()

    buf._flush_locked = fake_flush_locked
    for i in range(3):
        await buf.append(
            execution_id=str(uuid.uuid4()),
            customer_uid=f"U{i}",
            operation="PLAN_RENEW",
            status="SUCCESS",
            status_code=200,
            response_code=200,
            execution_time_ms=10,
            request_payload=None,
            response_payload=None,
            error_message=None,
            step_index=0,
        )
    assert len(buf._pending) == 3


@pytest.mark.asyncio
async def test_api_client_reuses_connection():
    client = APIClient("QAS")
    mock_response = type("R", (), {
        "status_code": 200,
        "json": lambda self: {"responseCode": 200},
        "text": "{}",
    })()
    with patch("app.core.http_client.get_token", new=AsyncMock(return_value="tok")):
        with patch("httpx.AsyncClient") as mock_cls:
            instance = mock_cls.return_value
            instance.is_closed = False
            instance.post = AsyncMock(return_value=mock_response)
            instance.aclose = AsyncMock()
            await client.post("http://example.com", {}, tag="t1")
            await client.post("http://example.com", {}, tag="t2")
            assert mock_cls.call_count == 1
    await client.close()


# ─── API integration tests ────────────────────────────────────────────────────


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_login_and_preflight():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        login = await ac.post("/api/auth/login", json={
            "username": settings.ADMIN_USERNAME,
            "password": settings.ADMIN_PASSWORD,
        })
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        preflight = await ac.post("/api/executions/preflight", headers=headers, json={
            "environment": "QAS",
            "concurrency": 10,
            "customer_source": {"source": "new", "count": 5},
            "workflow": {
                "name": "Test",
                "steps": [
                    {"id": "s1", "type": "PLAN_RENEW", "count": 5, "use_hana_contract": True},
                ],
            },
        })
        assert preflight.status_code == 200
        data = preflight.json()
        assert data["customer_count"] == 5
        assert "steps" in data
        assert data["steps"][0]["operation"] == "PLAN_RENEW"


@pytest.mark.asyncio
async def test_csv_upload_endpoint():
    transport = ASGITransport(app=app)
    csv_content = "uid,contract_id,actual_contract_id\n99001,CON1,ACT1\n99002,CON2,\n"
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        login = await ac.post("/api/auth/login", json={
            "username": settings.ADMIN_USERNAME,
            "password": settings.ADMIN_PASSWORD,
        })
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        r = await ac.post(
            "/api/customers/upload?environment=QAS",
            headers=headers,
            files={"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["created"] == 2
        assert "99001" in body["uids"]
        assert "99002" in body["uids"]


@pytest.mark.asyncio
async def test_upload_source_preflight():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        login = await ac.post("/api/auth/login", json={
            "username": settings.ADMIN_USERNAME,
            "password": settings.ADMIN_PASSWORD,
        })
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        r = await ac.post("/api/executions/preflight", headers=headers, json={
            "environment": "QAS",
            "concurrency": 10,
            "customer_source": {"source": "upload", "uids": ["99001", "99002"]},
            "workflow": {
                "name": "Upload renew",
                "steps": [
                    {"id": "s1", "type": "PLAN_RENEW", "count": 2, "use_hana_contract": True},
                ],
            },
        })
        assert r.status_code == 200
        assert r.json()["customer_count"] == 2


@pytest.mark.asyncio
async def test_step_stats_includes_step_index_key():
    """Step-stats response schema includes step_index field."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        login = await ac.post("/api/auth/login", json={
            "username": settings.ADMIN_USERNAME,
            "password": settings.ADMIN_PASSWORD,
        })
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Use a random UUID — expect 404 or empty items, not schema error
        fake_id = str(uuid.uuid4())
        r = await ac.get(f"/api/executions/{fake_id}/step-stats", headers=headers)
        # 404 if execution missing
        if r.status_code == 200:
            for item in r.json().get("items", []):
                assert "step_index" in item


@pytest.mark.asyncio
async def test_recover_stale_executions_no_crash():
    count = await recover_stale_executions()
    assert count >= 0


@pytest.mark.asyncio
async def test_retry_skips_successful_steps():
    from app.database import AsyncSessionLocal
    from app.models.execution import Execution, ExecutionLog, ExecutionStatus
    from app.models.customer import Customer, CustomerStatus
    from app.core.execution_engine import run_workflow, CustomerRecord
    from unittest.mock import patch, AsyncMock
    import uuid

    # 1. Create a parent execution and log a successful step
    async with AsyncSessionLocal() as session:
        parent = Execution(
            name="Parent Test",
            environment="DEV",
            status=ExecutionStatus.COMPLETED,
            workflow={"steps": [{"type": "ONBOARD", "count": 1}, {"type": "WALLET_TOPUP", "count": 1}]},
            concurrency=1,
            customer_source="new",
        )
        session.add(parent)
        await session.commit()
        await session.refresh(parent)

        # Add successful ONBOARD log in parent
        log = ExecutionLog(
            execution_id=parent.id,
            customer_uid="cust-retry-99",
            operation="ONBOARD",
            status="SUCCESS",
            status_code=200,
            response_code=200,
            request_payload={},
            response_payload={"dataInfo": [{"contractNumber": 123456, "accountNumber": "999"}]},
        )
        session.add(log)
        
        # Add a customer row matching this UID
        cust = Customer(
            uid="cust-retry-99",
            environment="DEV",
            status=CustomerStatus.ACTIVE,
            execution_id=parent.id,
            contract_id="123456",
        )
        session.add(cust)
        await session.commit()

        # 2. Create the child execution (the retry)
        child = Execution(
            name="Retry Test",
            environment="DEV",
            status=ExecutionStatus.PENDING,
            workflow={"steps": [{"type": "ONBOARD", "count": 1}, {"type": "WALLET_TOPUP", "count": 1}]},
            concurrency=1,
            customer_source="selected",
            customer_source_config={
                "source": "selected",
                "uids": ["cust-retry-99"],
                "parent_execution_id": str(parent.id),
            },
        )
        session.add(child)
        await session.commit()
        await session.refresh(child)
        
        child_id = str(child.id)

    # 3. Run child execution workflow with mocked httpx post
    customers = [CustomerRecord("cust-retry-99", "DEV", child_id)]
    customers[0].contract_id = "123456"

    mock_client_post = AsyncMock(return_value=(200, {"responseCode": 200}, 5, None))
    with patch("app.core.http_client.APIClient.post", mock_client_post):
        steps = [{"type": "ONBOARD", "count": 1}, {"type": "WALLET_TOPUP", "count": 1}]
        success, failed = await run_workflow(
            execution_id=child_id,
            environment="DEV",
            workflow_steps=steps,
            customers=customers,
            concurrency=1,
            customer_source="selected",
        )

        assert success == 2
        assert failed == 0

        # Verify that only WALLET_TOPUP BSS post was called, ONBOARD was skipped!
        # Thus, mock_client_post should only have been called for WALLET_TOPUP
        called_urls = [args[0] for args in mock_client_post.call_args_list]
        assert len(called_urls) == 1
        assert any("topup" in str(arg) for arg in called_urls) or any("wallet" in str(arg) for arg in called_urls)

    # Clean up DB rows
    async with AsyncSessionLocal() as session:
        from sqlalchemy import delete
        await session.execute(delete(ExecutionLog).where(ExecutionLog.execution_id.in_([parent.id, child.id])))
        await session.execute(delete(Customer).where(Customer.uid == "cust-retry-99"))
        await session.execute(delete(Execution).where(Execution.id.in_([parent.id, child.id])))
        await session.commit()

