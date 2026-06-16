"""
app/routers/executions.py
=========================
Execution management API — create, monitor, abort executions.
"""

import asyncio
import uuid
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
import app.database
from app.models.customer import Customer, CustomerStatus
from app.models.execution import Execution, ExecutionLog, ExecutionStatus
from app.schemas.execution import (
    ExecutionCreate,
    ExecutionResponse,
    ExecutionLogResponse,
    ExecutionPreflightRequest,
    ExecutionRetryRequest,
)
from app.core.uid_generator import generate_uid_batch
from app.core.execution_engine import (
    CustomerRecord,
    calculate_total_api_calls,
    run_workflow,
    set_abort_flag,
    is_aborted,
    analyze_workflow_preflight,
    set_skip_wait_flag,
)
from app.jobs import queue as job_queue

router = APIRouter(prefix="/api/executions", tags=["Executions"])


async def _prepare_customers(
    execution_id: str,
    environment: str,
    customer_source: dict,
    db: AsyncSession,
) -> List[CustomerRecord]:
    """Prepare customer records based on source configuration."""
    source = customer_source.get("source", "new")
    records: List[CustomerRecord] = []

    if source == "new":
        count = customer_source.get("count", 10)
        uids = generate_uid_batch(count)
        for uid in uids:
            c = Customer(
                uid=uid,
                environment=environment.upper(),
                status=CustomerStatus.PENDING,
                execution_id=uuid.UUID(execution_id),
            )
            db.add(c)
            records.append(CustomerRecord(uid=uid, env=environment, execution_id=execution_id))
        await db.commit()

    elif source in ("existing", "previous"):
        filters = [Customer.environment == environment.upper()]
        if source == "previous" and customer_source.get("execution_id"):
            filters.append(Customer.execution_id == uuid.UUID(customer_source["execution_id"]))
            # Default: only ACTIVE customers from prior run (skip obvious failures)
            if not customer_source.get("filter_status"):
                filters.append(Customer.status == CustomerStatus.ACTIVE)
        elif customer_source.get("filter_status"):
            filters.append(Customer.status == customer_source["filter_status"].upper())
        elif source == "existing" and not customer_source.get("filter_status"):
            filters.append(Customer.status == CustomerStatus.ACTIVE)

        limit = customer_source.get("count", 100)
        result = await db.execute(
            select(Customer).where(and_(*filters))
            .order_by(Customer.created_at.desc())
            .limit(limit)
        )
        customers = result.scalars().all()
        for c in customers:
            new_c = Customer(
                uid=c.uid,
                environment=environment.upper(),
                status=CustomerStatus.PENDING,
                execution_id=uuid.UUID(execution_id),
                end_user_id=c.end_user_id or c.uid,
                contract_id=c.contract_id,
                actual_contract_id=c.actual_contract_id,
            )
            db.add(new_c)
            rec = CustomerRecord(uid=c.uid, env=environment, execution_id=execution_id)
            rec.end_user_id = new_c.end_user_id
            rec.contract_id = new_c.contract_id
            rec.actual_contract_id = new_c.actual_contract_id
            records.append(rec)
        await db.commit()

    elif source in ("selected", "upload"):
        uids: List[str] = customer_source.get("uids", [])
        if not uids:
            return []
        result = await db.execute(
            select(Customer).where(Customer.uid.in_(uids))
            .order_by(Customer.created_at.desc())
        )
        db_customers = {c.uid: c for c in result.scalars().all()}
        for uid in uids:
            c = db_customers.get(uid)
            new_c = Customer(
                uid=uid,
                environment=environment.upper(),
                status=CustomerStatus.PENDING,
                execution_id=uuid.UUID(execution_id),
                end_user_id=(c.end_user_id or uid) if c else uid,
                contract_id=c.contract_id if c else None,
                actual_contract_id=c.actual_contract_id if c else None,
            )
            db.add(new_c)
            rec = CustomerRecord(uid=uid, env=environment, execution_id=execution_id)
            rec.end_user_id = new_c.end_user_id
            rec.contract_id = new_c.contract_id
            rec.actual_contract_id = new_c.actual_contract_id
            records.append(rec)
        await db.commit()

    return records


async def _preview_customers(
    environment: str,
    customer_source: dict,
    db: AsyncSession,
) -> List[CustomerRecord]:
    """Load customer records for preflight without creating DB rows."""
    source = customer_source.get("source", "new")
    records: List[CustomerRecord] = []

    if source == "new":
        count = customer_source.get("count", 10)
        for i in range(count):
            records.append(CustomerRecord(uid=f"new-{i + 1}", env=environment, execution_id="preview"))

    elif source in ("existing", "previous"):
        filters = [Customer.environment == environment.upper()]
        if source == "previous" and customer_source.get("execution_id"):
            filters.append(Customer.execution_id == uuid.UUID(customer_source["execution_id"]))
            if not customer_source.get("filter_status"):
                filters.append(Customer.status == CustomerStatus.ACTIVE)
        elif customer_source.get("filter_status"):
            filters.append(Customer.status == customer_source["filter_status"].upper())
        elif source == "existing":
            filters.append(Customer.status == CustomerStatus.ACTIVE)

        limit = customer_source.get("count", 100)
        result = await db.execute(
            select(Customer).where(and_(*filters))
            .order_by(Customer.created_at.desc())
            .limit(limit)
        )
        for c in result.scalars().all():
            rec = CustomerRecord(uid=c.uid, env=environment, execution_id="preview")
            rec.end_user_id = c.end_user_id or c.uid
            rec.contract_id = c.contract_id
            rec.actual_contract_id = c.actual_contract_id
            rec.step_results = c.step_results or {}
            if rec.step_results.get("PLAN_PURCHASE_STATUS") == "SUCCESS":
                pass
            elif c.status == CustomerStatus.ACTIVE and c.contract_id:
                rec.step_results.setdefault("PLAN_PURCHASE_STATUS", "SUCCESS")
            records.append(rec)

    elif source in ("selected", "upload"):
        uids: List[str] = customer_source.get("uids", [])
        if not uids:
            return []
        result = await db.execute(select(Customer).where(Customer.uid.in_(uids)))
        db_customers = {c.uid: c for c in result.scalars().all()}
        for uid in uids:
            c = db_customers.get(uid)
            rec = CustomerRecord(uid=uid, env=environment, execution_id="preview")
            if c:
                rec.end_user_id = c.end_user_id or uid
                rec.contract_id = c.contract_id
                rec.actual_contract_id = c.actual_contract_id
                rec.step_results = c.step_results or {}
            records.append(rec)

    return records


async def _run_execution_background(
    execution_id: str,
    environment: str,
    workflow_steps: list,
    concurrency: int,
    customer_source: dict,
):
    """Background task: prepare customers → run workflow → update DB."""
    customers: List[CustomerRecord] = []

    # Phase 1: Mark RUNNING and prepare customers
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(Execution).where(Execution.id == uuid.UUID(execution_id))
        )
        ex = result.scalar_one_or_none()
        if not ex:
            return

        ex.status = ExecutionStatus.RUNNING
        ex.started_at = datetime.utcnow()
        await session.commit()

        # Prepare (creates Customer rows for 'new' source)
        customers = await _prepare_customers(execution_id, environment, customer_source, session)
        if not customers:
            ex.status = ExecutionStatus.FAILED
            ex.error_message = "No customers to process"
            await session.commit()
            return

        # Calculate total API calls (excluding WAIT steps)
        total_api_calls = calculate_total_api_calls(workflow_steps, len(customers))
        ex.total_requests = total_api_calls
        ex.pending_count = total_api_calls
        await session.commit()


    # Phase 2: Run workflow
    try:
        success, failed = await run_workflow(
            execution_id=execution_id,
            environment=environment,
            workflow_steps=workflow_steps,
            customers=customers,
            concurrency=concurrency,
            customer_source=customer_source.get("source", "new"),
        )

        async with app.database.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Execution).where(Execution.id == uuid.UUID(execution_id))
            )
            ex = result.scalar_one_or_none()
            if ex:
                log_success = (await session.execute(
                    select(func.count()).select_from(ExecutionLog)
                    .where(ExecutionLog.execution_id == ex.id, ExecutionLog.status == "SUCCESS")
                )).scalar() or 0
                log_failed = (await session.execute(
                    select(func.count()).select_from(ExecutionLog)
                    .where(
                        ExecutionLog.execution_id == ex.id,
                        ExecutionLog.status.in_(["FAILED", "SKIPPED"]),
                    )
                )).scalar() or 0
                avg_ms = (await session.execute(
                    select(func.avg(ExecutionLog.execution_time_ms))
                    .where(ExecutionLog.execution_id == ex.id)
                )).scalar() or 0.0

                if is_aborted(execution_id):
                    ex.status = ExecutionStatus.ABORTED
                else:
                    ex.status = ExecutionStatus.COMPLETED
                ex.completed_at = datetime.utcnow()
                ex.success_count = log_success or success
                ex.failure_count = log_failed or failed
                ex.pending_count = max(0, ex.total_requests - ex.success_count - ex.failure_count)
                ex.avg_response_time_ms = float(avg_ms)
                await session.commit()

    except asyncio.CancelledError:
        async with app.database.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Execution).where(Execution.id == uuid.UUID(execution_id))
            )
            ex = result.scalar_one_or_none()
            if ex and ex.status == ExecutionStatus.RUNNING:
                ex.status = ExecutionStatus.ABORTED
                ex.completed_at = datetime.utcnow()
                await session.commit()

    except Exception as e:
        async with app.database.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Execution).where(Execution.id == uuid.UUID(execution_id))
            )
            ex = result.scalar_one_or_none()
            if ex:
                ex.status = ExecutionStatus.FAILED
                ex.error_message = str(e)[:500]
                ex.completed_at = datetime.utcnow()
                await session.commit()


@router.post("", response_model=ExecutionResponse)
async def create_execution(
    body: ExecutionCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Create and launch a new execution."""
    from app.config import ENVIRONMENTS
    if body.environment.upper() not in ENVIRONMENTS:
        raise HTTPException(400, f"Unknown environment: {body.environment}")

    env_cfg = ENVIRONMENTS[body.environment.upper()]
    if not env_cfg.enabled:
        raise HTTPException(403, f"Environment {body.environment} is disabled (safety lock)")

    execution = Execution(
        name=body.name,
        environment=body.environment.upper(),
        status=ExecutionStatus.PENDING,
        workflow=body.workflow.model_dump(),
        concurrency=body.concurrency,
        customer_source=body.customer_source.source,
        customer_source_config=body.customer_source.model_dump(),
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    execution_id = str(execution.id)
    workflow_steps = [s.model_dump() for s in body.workflow.steps]

    customer_source_dict = body.customer_source.model_dump()
    queued = await job_queue.enqueue_execution(
        execution_id=execution_id,
        environment=body.environment.upper(),
        workflow_steps=workflow_steps,
        concurrency=body.concurrency,
        customer_source=customer_source_dict,
    )
    if not queued:
        task = asyncio.create_task(
            _run_execution_background(
                execution_id=execution_id,
                environment=body.environment.upper(),
                workflow_steps=workflow_steps,
                concurrency=body.concurrency,
                customer_source=customer_source_dict,
            )
        )
        job_queue.register_task(execution_id, task)

    return ExecutionResponse.model_validate(execution)


@router.get("", response_model=dict)
async def list_executions(
    limit: int = Query(20, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    environment: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if status:
        filters.append(Execution.status == status.upper())
    if environment:
        filters.append(Execution.environment == environment.upper())

    total = (await db.execute(
        select(func.count()).select_from(Execution).where(and_(*filters))
    )).scalar()

    result = await db.execute(
        select(Execution).where(and_(*filters))
        .order_by(Execution.created_at.desc())
        .offset(offset).limit(limit)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "items": [ExecutionResponse.model_validate(ex).model_dump() for ex in items],
    }


@router.post("/preflight")
async def preflight_execution(body: ExecutionPreflightRequest, db: AsyncSession = Depends(get_db)):
    """Dry-run eligibility check before launching a workflow."""
    from app.config import ENVIRONMENTS
    if body.environment.upper() not in ENVIRONMENTS:
        raise HTTPException(400, f"Unknown environment: {body.environment}")

    customers = await _preview_customers(
        body.environment.upper(),
        body.customer_source.model_dump(),
        db,
    )
    if not customers:
        raise HTTPException(400, "No customers match the selected source")

    workflow_steps = [s.model_dump() for s in body.workflow.steps]
    report = analyze_workflow_preflight(workflow_steps, customers)
    report["concurrency_requested"] = body.concurrency
    if app.database.USING_SQLITE and body.concurrency > 10:
        report["warnings"].append(
            f"SQLite mode: concurrency will be capped from {body.concurrency} to 10"
        )
    return report


@router.post("/{execution_id}/retry", response_model=ExecutionResponse)
async def retry_failed_execution(
    execution_id: str,
    body: ExecutionRetryRequest,
    db: AsyncSession = Depends(get_db),
):
    """Re-run failed/skipped customers from a completed execution."""
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    result = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(404, "Execution not found")
    if parent.status not in (ExecutionStatus.COMPLETED, ExecutionStatus.ABORTED, ExecutionStatus.FAILED):
        raise HTTPException(400, "Can only retry finished executions")

    statuses = [s.upper() for s in body.statuses]
    log_filters = [
        ExecutionLog.execution_id == parent.id,
        ExecutionLog.status.in_(statuses),
    ]
    if body.operations:
        log_filters.append(ExecutionLog.operation.in_([op.upper() for op in body.operations]))

    log_result = await db.execute(
        select(ExecutionLog.customer_uid)
        .where(and_(*log_filters))
        .distinct()
    )
    uids = [row[0] for row in log_result.all()]
    if not uids:
        raise HTTPException(400, "No failed or skipped customers to retry")

    child = Execution(
        name=f"{parent.name} (retry)",
        environment=parent.environment,
        status=ExecutionStatus.PENDING,
        workflow=parent.workflow,
        concurrency=parent.concurrency,
        customer_source="selected",
        customer_source_config={
            "source": "selected",
            "uids": uids,
            "parent_execution_id": str(parent.id),
        },
    )
    db.add(child)
    await db.commit()
    await db.refresh(child)

    child_id = str(child.id)
    workflow_steps = parent.workflow.get("steps", [])
    # Include parent_execution_id so the engine can load parent success logs
    # and skip re-executing steps that already succeeded in the parent run
    cs = {"source": "selected", "uids": uids, "parent_execution_id": str(parent.id)}
    queued = await job_queue.enqueue_execution(
        execution_id=child_id,
        environment=parent.environment,
        workflow_steps=workflow_steps,
        concurrency=parent.concurrency,
        customer_source=cs,
    )
    if not queued:
        task = asyncio.create_task(
            _run_execution_background(
                execution_id=child_id,
                environment=parent.environment,
                workflow_steps=workflow_steps,
                concurrency=parent.concurrency,
                customer_source=cs,
            )
        )
        job_queue.register_task(child_id, task)
    return ExecutionResponse.model_validate(child)


@router.get("/stats")
async def execution_stats(db: AsyncSession = Depends(get_db)):
    total = (await db.execute(select(func.count()).select_from(Execution))).scalar()
    running = (await db.execute(
        select(func.count()).select_from(Execution).where(Execution.status == ExecutionStatus.RUNNING)
    )).scalar()
    completed = (await db.execute(
        select(func.count()).select_from(Execution).where(Execution.status == ExecutionStatus.COMPLETED)
    )).scalar()
    failed = (await db.execute(
        select(func.count()).select_from(Execution).where(Execution.status == ExecutionStatus.FAILED)
    )).scalar()
    return {"total": total, "running": running, "completed": completed, "failed": failed}


@router.get("/{execution_id}", response_model=ExecutionResponse)
async def get_execution(execution_id: str, db: AsyncSession = Depends(get_db)):
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    result = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")

    # If running, calculate real-time stats from the logs in the database
    if ex.status == "RUNNING":
        success_count = (await db.execute(
            select(func.count()).select_from(ExecutionLog)
            .where(ExecutionLog.execution_id == ex.id, ExecutionLog.status == "SUCCESS")
        )).scalar() or 0
        failure_count = (await db.execute(
            select(func.count()).select_from(ExecutionLog)
            .where(ExecutionLog.execution_id == ex.id, ExecutionLog.status.in_(["FAILED", "SKIPPED"]))
        )).scalar() or 0
        
        avg_ms = (await db.execute(
            select(func.avg(ExecutionLog.execution_time_ms))
            .where(ExecutionLog.execution_id == ex.id)
        )).scalar() or 0.0

        return ExecutionResponse(
            id=ex.id,
            name=ex.name,
            environment=ex.environment,
            status=ex.status,
            total_requests=ex.total_requests,
            success_count=success_count,
            failure_count=failure_count,
            pending_count=max(0, ex.total_requests - success_count - failure_count),
            avg_response_time_ms=float(avg_ms),
            throughput_per_min=ex.throughput_per_min,
            started_at=ex.started_at,
            completed_at=ex.completed_at,
            created_at=ex.created_at,
            error_message=ex.error_message,
            workflow=ex.workflow,
        )

    return ExecutionResponse.model_validate(ex)



@router.post("/{execution_id}/abort")
async def abort_execution(execution_id: str, db: AsyncSession = Depends(get_db)):
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    # Signal ALL concurrent coroutines first (checked inside run_customer_step)
    set_abort_flag(execution_id)

    task = job_queue.cancel_task(execution_id)
    if task:
        task.cancel()

    result = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    ex = result.scalar_one_or_none()
    if ex and ex.status == ExecutionStatus.RUNNING:
        ex.status = ExecutionStatus.ABORTED
        ex.completed_at = datetime.utcnow()
        await db.commit()
    return {"status": "aborted"}


@router.get("/{execution_id}/step-stats")
async def get_execution_step_stats(execution_id: str, db: AsyncSession = Depends(get_db)):
    """
    Returns per-operation success/failed/total counts from execution_logs.
    Lets the UI show which API step succeeded or failed independently.
    """
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    # Verify execution exists
    ex_res = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    if not ex_res.scalar_one_or_none():
        raise HTTPException(404, "Execution not found")
    from sqlalchemy import case
    result = await db.execute(
        select(
            ExecutionLog.step_index,
            ExecutionLog.operation,
            func.count().label("total"),
            func.sum(case((ExecutionLog.status == "SUCCESS", 1), else_=0)).label("success"),
            func.sum(case((ExecutionLog.status == "FAILED", 1), else_=0)).label("failed"),
            func.sum(case((ExecutionLog.status == "SKIPPED", 1), else_=0)).label("skipped"),
        )
        .where(ExecutionLog.execution_id == ex_uuid)
        .group_by(ExecutionLog.step_index, ExecutionLog.operation)
        .order_by(ExecutionLog.step_index, ExecutionLog.operation)
    )
    rows = result.all()
    return {
        "items": [
            {
                "step_index": r.step_index,
                "operation": r.operation,
                "total": r.total,
                "success": r.success or 0,
                "failed": r.failed or 0,
                "skipped": r.skipped or 0,
            }
            for r in rows
        ]
    }


@router.get("/{execution_id}/logs", response_model=dict)
async def get_execution_logs(
    execution_id: str,
    operation: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    order: str = Query("customer", pattern="^(customer|time)$"),
    limit: int = Query(200, le=2000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    # Verify execution exists
    ex_res = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    if not ex_res.scalar_one_or_none():
        raise HTTPException(404, "Execution not found")
    filters = [ExecutionLog.execution_id == ex_uuid]
    if operation:
        filters.append(ExecutionLog.operation == operation.upper())
    if status:
        filters.append(ExecutionLog.status == status.upper())

    total = (await db.execute(
        select(func.count()).select_from(ExecutionLog).where(and_(*filters))
    )).scalar()

    if order == "time":
        order_by = [ExecutionLog.timestamp.desc()]
    else:
        order_by = [
            ExecutionLog.customer_uid.asc(),
            ExecutionLog.step_index.asc().nulls_last(),
            ExecutionLog.timestamp.asc(),
        ]

    result = await db.execute(
        select(ExecutionLog).where(and_(*filters))
        .order_by(*order_by)
        .offset(offset).limit(limit)
    )
    logs = result.scalars().all()

    return {
        "total": total,
        "order": order,
        "items": [ExecutionLogResponse.model_validate(l).model_dump() for l in logs],
    }


@router.post("/{execution_id}/skip-wait")
async def skip_execution_wait(execution_id: str, db: AsyncSession = Depends(get_db)):
    """Signal the engine to bypass the current wait step or CRM sync cooldown."""
    try:
        ex_uuid = uuid.UUID(execution_id)
    except ValueError:
        raise HTTPException(404, "Execution not found")
    # Verify execution exists
    ex_res = await db.execute(select(Execution).where(Execution.id == ex_uuid))
    if not ex_res.scalar_one_or_none():
        raise HTTPException(404, "Execution not found")
    set_skip_wait_flag(execution_id)
    return {"status": "wait_skipped"}
