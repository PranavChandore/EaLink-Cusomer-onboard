"""
app/core/execution_engine.py
============================
Workflow execution orchestrator.
Runs workflow steps with configurable concurrency using asyncio semaphores.
Publishes live updates via Redis pub/sub.
"""

import asyncio
import json
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_env_config
from app.core.http_client import APIClient
from app.core.hana_client import get_actual_contract
from app.core.payloads import resolve_payload
from app.core.uid_generator import generate_uid_batch
from app.models.customer import Customer, CustomerStatus, Environment
from app.models.execution import Execution, ExecutionLog, ExecutionStatus
from app.redis_client import redis_publish
from app.core.db_writes import _db_write_lock, commit_with_retry
from app.core.log_buffer import flush_log_buffer, get_log_buffer
import app.database

# Global abort flags: execution_id → True means aborted
_abort_flags: Dict[str, bool] = {}

# Global skip wait flags: execution_id → True means user skipped wait
_skip_wait_flags: Dict[str, bool] = {}

# Per-execution, per-operation completed UIDs to prevent double-processing
_completed_uids: Dict[str, Dict[str, Set[str]]] = {}  # execution_id → op → set of uids

# Per-execution, per-operation in-progress UIDs — prevent concurrent duplicate calls
# A UID is added here before the API call and removed after. Any coroutine that sees
# the UID already here returns immediately (the first caller will write to _completed_uids).
_step_in_progress: Dict[str, Dict[str, Set[str]]] = {}  # execution_id → op → set of uids


INITIAL_PIPELINE_STEP_TYPES = {"ONBOARD", "WALLET_TOPUP", "TOPUP", "PLAN_PURCHASE"}
POST_WAIT_STEP_TYPES = {"PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW"}

# BSS duplicate-request window for renew/change — retry after 2 minutes
RENEW_408_RETRY_WAIT_SECONDS = 120
RENEW_408_MAX_ATTEMPTS = 2
# Topup / purchase — one retry on transient failures (previous steps must have succeeded)
STEP_RETRY_MAX_ATTEMPTS = 2
STEP_RETRY_WAIT_SECONDS = 30

# Maximum concurrent customers for PostgreSQL deployments
MAX_CONCURRENCY_POSTGRES = 200
MAX_CONCURRENCY_SQLITE = 10


def _is_retriable_api_failure(http_code: int | None, resp_code: int | None, err: str | None) -> bool:
    if err and "timeout" in err.lower():
        return True
    if http_code and http_code >= 500:
        return True
    if resp_code in (406, 408, 429, 503):
        return True
    return False


async def _notify_retry(
    execution_id: str,
    step_type: str,
    customer_uid: str,
    attempt: int,
    max_attempts: int,
    wait_seconds: int,
    reason: str,
):
    await _publish_event(execution_id, {
        "type": "step.retry",
        "step_type": step_type,
        "customer_uid": customer_uid,
        "attempt": attempt,
        "max_attempts": max_attempts,
        "wait_seconds": wait_seconds,
        "reason": reason,
    })


class CustomerRecord:
    """In-memory record for a single customer during execution."""

    def __init__(self, uid: str, env: str, execution_id: str, db_id: Optional[str] = None):
        self.uid = uid
        self.env = env
        self.execution_id = execution_id
        self.db_id = db_id

        # Resolved IDs
        self.end_user_id: Optional[str] = None
        self.contract_id: Optional[str] = None  # From onboarding
        self.actual_contract_id: Optional[str] = None  # From HANA

        # Step results
        self.step_results: Dict[str, Any] = {}


def calculate_total_api_calls(workflow_steps: List[dict], customer_count: int) -> int:
    """Count planned per-customer API calls, excluding global WAIT steps."""
    total = sum(
        min(step.get("count") or customer_count, customer_count)
        for step in workflow_steps
        if step.get("type", "").upper() != "WAIT"
    )
    return max(1, total)


async def _publish_event(execution_id: str, event: dict):
    """Publish WebSocket event to Redis channel."""
    try:
        await redis_publish(f"execution:{execution_id}", json.dumps(event))
    except Exception as e:
        logger.warning(f"[WS] Failed to publish event: {e}")


def _post_step_ineligibility_reason(
    customer: CustomerRecord,
    step: dict,
    pipeline_steps: List[Tuple[int, dict]],
) -> Optional[str]:
    """Return skip reason if customer cannot run this post-wait step, else None.
    
    Rules:
    - PLAN_PURCHASE must have succeeded before RENEW/CHANGE (if PLAN_PURCHASE was in pipeline)
    - If use_hana_contract=True, actual_contract_id is required (from HANA)
    - If use_hana_contract=False, either actual_contract_id OR contract_id (BSS) is acceptable
    """
    step_type = step.get("type", "").upper()
    use_hana = step.get("use_hana_contract", True)
    requires_hana = step_type in POST_WAIT_STEP_TYPES and use_hana
    purchase_required = any(
        s.get("type", "").upper() == "PLAN_PURCHASE" for _, s in pipeline_steps
    )

    if purchase_required and customer.step_results.get("PLAN_PURCHASE_STATUS") != "SUCCESS":
        return "PLAN_PURCHASE did not succeed for this customer"

    if step_type in POST_WAIT_STEP_TYPES:
        if requires_hana:
            # Strict: must have HANA-verified actual contract
            if not customer.actual_contract_id:
                # Soft fallback: if we have BSS contract_id, still allow but log warning
                if customer.contract_id:
                    logger.warning(
                        f"[ELIGIBILITY] {customer.uid}: HANA lookup failed but has BSS contract_id — "
                        f"proceeding with BSS contract (use_hana_contract=True but no actual_contract_id)"
                    )
                    return None  # Allow with BSS contract as fallback
                return "No contract available: HANA lookup found no actual_contract_id and no BSS contract_id"
        else:
            # Relaxed: either actual or BSS contract is fine
            if not (customer.actual_contract_id or customer.contract_id):
                return "No contractId available — run ONBOARD or PLAN_PURCHASE first"
    return None


def _analyze_post_step_eligibility(
    customers: List[CustomerRecord],
    step_count: int,
    step: dict,
    pipeline_steps: List[Tuple[int, dict]],
) -> Tuple[List[CustomerRecord], List[Tuple[CustomerRecord, str]]]:
    """Split customers into eligible vs ineligible for a post-wait step."""
    eligible: List[CustomerRecord] = []
    ineligible: List[Tuple[CustomerRecord, str]] = []
    for customer in customers[:step_count]:
        reason = _post_step_ineligibility_reason(customer, step, pipeline_steps)
        if reason:
            ineligible.append((customer, reason))
        else:
            eligible.append(customer)
    return eligible, ineligible


def _filter_post_step_customers(
    customers: List[CustomerRecord],
    step_count: int,
    step: dict,
    pipeline_steps: List[Tuple[int, dict]],
) -> List[CustomerRecord]:
    """Return only customers eligible for a post-wait step (one API call each)."""
    eligible, _ = _analyze_post_step_eligibility(customers, step_count, step, pipeline_steps)
    return eligible


def analyze_workflow_preflight(
    workflow_steps: List[dict],
    customers: List[CustomerRecord],
) -> dict:
    """Dry-run eligibility summary shown before launch."""
    import app.database

    total = len(customers)
    pipeline_steps: List[Tuple[int, dict]] = []
    post_steps: List[Tuple[int, dict]] = []
    split_seen = False
    for idx, step in enumerate(workflow_steps):
        step_type = step.get("type", "").upper()
        if not split_seen and step_type in INITIAL_PIPELINE_STEP_TYPES:
            pipeline_steps.append((idx, step))
            continue
        split_seen = True
        if step_type != "WAIT":
            post_steps.append((idx, step))

    step_summaries = []
    for step_idx, step in post_steps:
        step_type = step.get("type", "").upper()
        step_count = min(step.get("count") or total, total)
        eligible, ineligible = _analyze_post_step_eligibility(
            customers, step_count, step, pipeline_steps
        )
        step_summaries.append({
            "step_index": step_idx,
            "operation": step_type,
            "configured_count": step_count,
            "eligible_count": len(eligible),
            "ineligible_count": len(ineligible),
            "ineligible_reasons": _summarize_reasons(ineligible),
        })

    effective_concurrency = MAX_CONCURRENCY_POSTGRES
    if app.database.USING_SQLITE:
        effective_concurrency = min(MAX_CONCURRENCY_SQLITE, effective_concurrency)

    needs_hana = any(
        s.get("type", "").upper() in POST_WAIT_STEP_TYPES and s.get("use_hana_contract", True)
        for _, s in post_steps
    )
    missing_hana = sum(1 for c in customers if not c.actual_contract_id)

    return {
        "customer_count": total,
        "total_api_calls": calculate_total_api_calls(workflow_steps, total),
        "using_sqlite": app.database.USING_SQLITE,
        "effective_concurrency_cap": effective_concurrency,
        "needs_hana": needs_hana,
        "customers_missing_hana_contract": missing_hana,
        "recommended_wait_seconds": 120 if needs_hana else 0,
        "steps": step_summaries,
        "warnings": _build_preflight_warnings(step_summaries, needs_hana, missing_hana, total),
    }


def _summarize_reasons(ineligible: List[Tuple[CustomerRecord, str]]) -> dict:
    summary: Dict[str, int] = {}
    for _, reason in ineligible:
        summary[reason] = summary.get(reason, 0) + 1
    return summary


def _build_preflight_warnings(
    step_summaries: List[dict],
    needs_hana: bool,
    missing_hana: int,
    total: int,
) -> List[str]:
    warnings: List[str] = []
    for s in step_summaries:
        if s["ineligible_count"] > 0:
            warnings.append(
                f"{s['operation']}: only {s['eligible_count']}/{s['configured_count']} customers eligible"
            )
    if needs_hana and missing_hana > 0:
        warnings.append(f"{missing_hana}/{total} customers missing HANA contract — will be polled at runtime")
    if needs_hana:
        warnings.append("HANA-backed renew/change: 2-minute wait applied on responseCode 408 retries")
    return warnings


async def _save_log(
    execution_id: str,
    customer_uid: str,
    operation: str,
    status: str,
    status_code: Optional[int],
    response_code: Optional[int],
    execution_time_ms: int,
    request_payload: Optional[dict],
    response_payload: Optional[dict],
    error_message: Optional[str],
    step_index: Optional[int] = None,
):
    """Queue a log row for batched persistence."""
    buf = await get_log_buffer(execution_id)
    await buf.append(
        execution_id=execution_id,
        customer_uid=customer_uid,
        operation=operation,
        status=status,
        status_code=status_code,
        response_code=response_code,
        execution_time_ms=execution_time_ms,
        request_payload=request_payload,
        response_payload=response_payload,
        error_message=error_message,
        step_index=step_index,
    )


async def _save_log_safe(*args, **kwargs) -> bool:
    """Save log without failing the API step if DB is temporarily locked."""
    try:
        await _save_log(*args, **kwargs)
        return True
    except Exception as exc:
        logger.error(
            f"[DB] Failed to save log for {kwargs.get('customer_uid', args[1] if len(args) > 1 else '?')}"
            f"/{kwargs.get('operation', args[2] if len(args) > 2 else '?')}: {exc}"
        )
        return False



async def _persist_customer_contract(customer: CustomerRecord) -> None:
    """Save resolved contract IDs mid-run (after HANA lookup)."""
    async with _db_write_lock:
        async with app.database.AsyncSessionLocal() as session:
            from sqlalchemy import select
            result = await session.execute(
                select(Customer).where(
                    Customer.uid == customer.uid,
                    Customer.execution_id == uuid.UUID(customer.execution_id),
                )
            )
            db_cust = result.scalar_one_or_none()
            if db_cust:
                db_cust.contract_id = customer.contract_id
                db_cust.actual_contract_id = customer.actual_contract_id
                await commit_with_retry(session)


async def _update_customer_in_db(customer: CustomerRecord, status: CustomerStatus):
    """Update customer record in DB after execution."""
    async with _db_write_lock:
        async with app.database.AsyncSessionLocal() as session:
            from sqlalchemy import select
            result = await session.execute(
                select(Customer).where(
                    Customer.uid == customer.uid,
                    Customer.execution_id == uuid.UUID(customer.execution_id),
                )
            )
            db_cust = result.scalar_one_or_none()
            if db_cust:
                db_cust.end_user_id = customer.end_user_id
                db_cust.contract_id = customer.contract_id
                db_cust.actual_contract_id = customer.actual_contract_id
                db_cust.status = status
                db_cust.step_results = customer.step_results
                await commit_with_retry(session)


async def _update_execution_stats(execution_id: str, success: int, failed: int, total: int, avg_ms: float):
    """Update execution counters in DB."""
    async with _db_write_lock:
        async with app.database.AsyncSessionLocal() as session:
            from sqlalchemy import select
            result = await session.execute(
                select(Execution).where(Execution.id == uuid.UUID(execution_id))
            )
            ex = result.scalar_one_or_none()
            if ex:
                ex.success_count = success
                ex.failure_count = failed
                ex.pending_count = max(0, total - success - failed)
                ex.avg_response_time_ms = avg_ms
                await commit_with_retry(session)


# ─── Step Executors ────────────────────────────────────────────────────────────

async def _exec_onboard(
    customer: CustomerRecord,
    client: APIClient,
    env_cfg,
    step_config: dict,
    step_index: Optional[int] = None,
) -> bool:
    retries = 5
    status = "FAILED"
    err_msg = None
    resp_code = None
    code = 0
    body = {}
    ms = 0

    while retries > 0:
        payload = resolve_payload(step_config, customer.uid, env_name=customer.env)
        code, body, ms, err = await client.post(env_cfg.onboard_url, payload, tag=f"{customer.uid}:ONBOARD")

        status = "FAILED"
        err_msg = err
        resp_code = None

        if not err and code in (200, 201):
            resp_code = body.get("responseCode")
            if resp_code == 200:
                try:
                    data = body["dataInfo"][0]
                    customer.end_user_id = customer.uid  # Use our UID (not zero-padded accountNumber)
                    customer.contract_id = str(data["contractNumber"])
                    customer.step_results["ONBOARD"] = {
                        "end_user_id": customer.end_user_id,
                        "contract_id": customer.contract_id,
                        "account_number": data.get("accountNumber"),
                    }
                    status = "SUCCESS"
                    break
                except Exception as e:
                    err_msg = f"Parse error: {e}"
                    break
            elif resp_code == 406 and (body.get("errorInfo", {}).get("errorCode") == 1163 or "already created" in str(body.get("errorInfo", {}).get("errorMessage")).lower()):
                from app.core.uid_generator import generate_uid
                from sqlalchemy import update
                old_uid = customer.uid
                customer.uid = generate_uid()
                logger.warning(f"[ONBOARD] UID {old_uid} already exists. Regenerating to {customer.uid} and retrying...")
                
                # Update the database row immediately so that it matches the new UID
                async with _db_write_lock:
                    async with app.database.AsyncSessionLocal() as session:
                        await session.execute(
                            update(Customer)
                            .where(
                                Customer.uid == old_uid,
                                Customer.execution_id == uuid.UUID(customer.execution_id),
                            )
                            .values(uid=customer.uid)
                        )
                        await commit_with_retry(session)
                
                retries -= 1
                continue
            else:
                # Include full response body in error message for debugging
                err_body = body.get("errorInfo", {}) if body else {}
                err_msg = f"responseCode={resp_code}" + (f" | {err_body}" if err_body else "")
                break
        else:
            err_msg = err or f"HTTP {code}"
            if body:
                err_body = body.get("errorInfo", body) if isinstance(body, dict) else str(body)[:300]
                if err_body and err_body != body:
                    err_msg += f" | {err_body}"
            break

    await _save_log_safe(
        customer.execution_id, customer.uid, "ONBOARD", status,
        code, resp_code, ms, payload, body, err_msg,
        step_index=step_index,
    )
    customer.step_results["ONBOARD_STATUS"] = status
    return status == "SUCCESS"


async def _exec_topup(
    customer: CustomerRecord,
    client: APIClient,
    env_cfg,
    step_config: dict,
    step_index: Optional[int] = None,
) -> bool:
    status = "FAILED"
    err_msg = None
    code = 0
    body: dict = {}
    ms = 0
    payload = None

    for attempt in range(STEP_RETRY_MAX_ATTEMPTS):
        payload = resolve_payload(step_config, customer.uid, env_name=customer.env)
        code, body, ms, err = await client.post(env_cfg.topup_url, payload, tag=f"{customer.uid}:TOPUP")
        resp_code = body.get("responseCode") if body else None

        if not err and code in (200, 201):
            if resp_code is None or resp_code == 200:
                status = "SUCCESS"
                err_msg = None
                break
            err_msg = f"responseCode={resp_code}"
        else:
            err_msg = err or f"HTTP {code}"

        if attempt < STEP_RETRY_MAX_ATTEMPTS - 1 and _is_retriable_api_failure(code, resp_code, err):
            wait = RENEW_408_RETRY_WAIT_SECONDS if resp_code == 408 else STEP_RETRY_WAIT_SECONDS
            await _notify_retry(
                customer.execution_id, "WALLET_TOPUP", customer.uid,
                attempt + 2, STEP_RETRY_MAX_ATTEMPTS, wait, err_msg or "",
            )
            await asyncio.sleep(wait)
            continue
        break

    await _save_log_safe(
        customer.execution_id, customer.uid, "WALLET_TOPUP", status,
        code, body.get("responseCode") if body else None, ms, payload, body, err_msg,
        step_index=step_index,
    )
    customer.step_results["TOPUP_STATUS"] = status
    return status == "SUCCESS"


async def _exec_plan_operation(
    customer: CustomerRecord,
    client: APIClient,
    env_cfg,
    operation_type: str,
    step_config: dict,
    step_index: Optional[int] = None,
) -> bool:
    # Get contract ID — for renew/change prefer actual_contract_id (from HANA),
    # but fall back to BSS contract_id if HANA was unavailable
    use_actual = operation_type in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW", "REVERSAL")
    requires_hana_contract = operation_type in POST_WAIT_STEP_TYPES and step_config.get("use_hana_contract", True)
    
    if requires_hana_contract:
        # Prefer HANA actual contract, fall back to BSS contract if HANA failed
        contract_id = customer.actual_contract_id or customer.contract_id
    elif use_actual:
        contract_id = customer.actual_contract_id or customer.contract_id
    else:
        contract_id = customer.contract_id

    if not contract_id:
        message = (
            "No contract available — HANA lookup found nothing and no BSS contract_id exists. Run ONBOARD + PLAN_PURCHASE first."
            if requires_hana_contract
            else "No contractId available — run ONBOARD or PLAN_PURCHASE first"
        )
        await _save_log_safe(
            customer.execution_id, customer.uid, operation_type, "SKIPPED",
            None, None, 0, None, None, message,
            step_index=step_index,
        )
        customer.step_results[f"{operation_type}_STATUS"] = "SKIPPED"
        return False

    # Log which contract source we're using
    if requires_hana_contract and not customer.actual_contract_id and customer.contract_id:
        logger.warning(
            f"[{operation_type}] {customer.uid}: Using BSS contract_id as fallback "
            f"(HANA actual_contract_id unavailable): {contract_id}"
        )

    # Renew/change/purchase may hit responseCode=408; purchase also gets one transient retry.
    is_renewable_op = operation_type in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW")
    is_retryable_op = is_renewable_op or operation_type == "PLAN_PURCHASE"
    max_attempts = RENEW_408_MAX_ATTEMPTS if is_retryable_op else 1

    status = "FAILED"
    err_msg = None
    resp_code = None
    code = 0
    body = {}
    ms = 0

    for attempt in range(max_attempts):
        payload = resolve_payload(step_config, customer.uid, contract_id=contract_id, env_name=customer.env)
        code, body, ms, err = await client.post(env_cfg.plan_url, payload, tag=f"{customer.uid}:{operation_type}")
        resp_code = body.get("responseCode") if body else None

        is_success_resp = not err and code in (200, 201) and resp_code == 200
        is_duplicate_request = (
            not err
            and code in (200, 201)
            and resp_code == 408
            and isinstance(body, dict)
            and body.get("errorInfo", {}).get("errorCode") == 8048
        )

        if is_success_resp or is_duplicate_request:
            if is_success_resp:
                trans_status = (
                    body.get("dataInfo", {}).get("transStatus", "")
                    if isinstance(body.get("dataInfo"), dict)
                    else "Success"
                )
                if str(trans_status).lower() not in ("success", ""):
                    err_msg = f"transStatus={trans_status}"
                    break  # non-retryable failure

            status = "SUCCESS"
            err_msg = None
            customer.step_results[operation_type] = {
                "transaction_id": body.get("responseFields", {}).get("transactionID") if body else None,
                "contract_id": contract_id,
            }
            if is_duplicate_request:
                logger.info(f"[{operation_type}] {customer.uid}: Treating duplicate request (errorCode=8048) as SUCCESS")
            break  # success — stop retrying
        elif is_retryable_op and attempt < max_attempts - 1:
            if resp_code == 408:
                if operation_type in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW"):
                    wait = RENEW_408_RETRY_WAIT_SECONDS
                    reason = "responseCode=408 duplicate window"
                else:
                    wait = STEP_RETRY_WAIT_SECONDS
                    reason = "responseCode=408 duplicate request (non-renew)"
            elif _is_retriable_api_failure(code, resp_code, err):
                wait = STEP_RETRY_WAIT_SECONDS
                reason = err or f"HTTP {code} / responseCode={resp_code}"
            else:
                err_msg = err or f"HTTP {code} / responseCode={resp_code}"
                break
            logger.warning(
                f"[{operation_type}] {customer.uid} retry in {wait}s "
                f"(attempt {attempt + 2}/{max_attempts}): {reason}"
            )
            await _notify_retry(
                customer.execution_id, operation_type, customer.uid,
                attempt + 2, max_attempts, wait, reason,
            )
            await asyncio.sleep(wait)
            continue
        else:
            err_msg = err or f"HTTP {code} / responseCode={resp_code}"
            break

    await _save_log_safe(
        customer.execution_id, customer.uid, operation_type, status,
        code, resp_code, ms, payload, body, err_msg,
        step_index=step_index,
    )

    customer.step_results[f"{operation_type}_STATUS"] = status
    return status == "SUCCESS"


def set_abort_flag(execution_id: str):
    """Signal the workflow to stop processing."""
    _abort_flags[execution_id] = True


def clear_abort_flag(execution_id: str):
    """Clear the abort flag when execution is cleaned up."""
    _abort_flags.pop(execution_id, None)
    _skip_wait_flags.pop(execution_id, None)
    _completed_uids.pop(execution_id, None)    # clean up dedup completed sets
    _step_in_progress.pop(execution_id, None)  # clean up in-progress guards


def is_aborted(execution_id: str) -> bool:
    return _abort_flags.get(execution_id, False)


def set_skip_wait_flag(execution_id: str):
    """Signal the workflow to skip the current wait step."""
    _skip_wait_flags[execution_id] = True


def is_wait_skipped(execution_id: str) -> bool:
    return _skip_wait_flags.get(execution_id, False)


# ─── Main Workflow Runner ──────────────────────────────────────────────────────

async def run_workflow(
    execution_id: str,
    environment: str,
    workflow_steps: List[dict],
    customers: List[CustomerRecord],
    concurrency: int = 200,
    customer_source: Optional[str] = None,
):
    """
    Execute a workflow for all customers.
    Steps are applied sequentially; within each step, customers run concurrently.
    """
    env_cfg = get_env_config(environment)

    if app.database.USING_SQLITE and concurrency > MAX_CONCURRENCY_SQLITE:
        logger.warning(f"[EXEC {execution_id}] SQLite active — capping concurrency {concurrency} → {MAX_CONCURRENCY_SQLITE}")
        concurrency = MAX_CONCURRENCY_SQLITE
    elif concurrency > MAX_CONCURRENCY_POSTGRES:
        logger.warning(f"[EXEC {execution_id}] Capping concurrency {concurrency} → {MAX_CONCURRENCY_POSTGRES}")
        concurrency = MAX_CONCURRENCY_POSTGRES

    semaphore = asyncio.Semaphore(concurrency)
    stats_lock = asyncio.Lock()
    client = APIClient(environment)

    total = len(customers)
    try:
        success_counts: Dict[str, int] = {}
        failure_counts: Dict[str, int] = {}
        all_response_times: List[int] = []
        start_time = time.monotonic()

        # Track cumulative progress metrics across all workflow steps
        # Each step runs for step.count customers (not necessarily all customers)
        total_api_calls = calculate_total_api_calls(workflow_steps, total)
        cumulative_success = 0
        cumulative_failed = 0
        cumulative_completed = 0

        clear_abort_flag(execution_id)  # Ensure clean start (also clears _step_in_progress)
        _completed_uids[execution_id] = {}   # Reset dedup completed tracking
        _step_in_progress[execution_id] = {} # Reset in-progress guard

        # Check if this execution is a retry and query parent execution logs
        parent_execution_id = None
        async with app.database.AsyncSessionLocal() as session:
            from sqlalchemy import select
            from app.models.execution import Execution
            res_ex = await session.execute(
                select(Execution).where(Execution.id == uuid.UUID(execution_id))
            )
            db_ex = res_ex.scalar_one_or_none()
            if db_ex and db_ex.customer_source_config:
                parent_execution_id = db_ex.customer_source_config.get("parent_execution_id")

        parent_success_logs: Dict[str, Dict[str, dict]] = {}
        if parent_execution_id:
            async with app.database.AsyncSessionLocal() as session:
                from app.models.execution import ExecutionLog
                res_logs = await session.execute(
                    select(ExecutionLog).where(
                        ExecutionLog.execution_id == uuid.UUID(parent_execution_id),
                        ExecutionLog.status == "SUCCESS",
                    )
                )
                logs = res_logs.scalars().all()
                for log in logs:
                    parent_success_logs.setdefault(log.customer_uid, {})[log.operation] = {
                        "status_code": log.status_code,
                        "response_code": log.response_code,
                        "execution_time_ms": log.execution_time_ms,
                        "request_payload": log.request_payload,
                        "response_payload": log.response_payload,
                        "error_message": log.error_message,
                    }

        await _publish_event(execution_id, {
            "type": "execution.started",
            "execution_id": execution_id,
            "total": total_api_calls,
            "steps": [s["type"] for s in workflow_steps],
        })

        # OAuth token pre-flight — surface DNS/auth errors before API calls
        from app.core.token_manager import get_token
        try:
            token_t0 = time.monotonic()
            await get_token(environment)
            token_ms = int((time.monotonic() - token_t0) * 1000)
            await _publish_event(execution_id, {
                "type": "auth.token",
                "status": "SUCCESS",
                "environment": environment,
                "message": f"OAuth token ready for {environment}",
                "execution_time_ms": token_ms,
            })
        except Exception as token_err:
            err_msg = str(token_err)
            logger.error(f"[EXEC {execution_id}] OAuth token failed: {err_msg}")
            await _publish_event(execution_id, {
                "type": "auth.token",
                "status": "FAILED",
                "environment": environment,
                "message": err_msg,
                "error": err_msg,
            })
            for c in customers:
                await _save_log_safe(
                    execution_id, c.uid, "AUTH", "FAILED",
                    0, None, 0, None, None,
                    f"OAuth token creation failed: {err_msg}",
                    step_index=-1,
                )
                cumulative_failed += 1
                cumulative_completed += 1
            await _publish_event(execution_id, {
                "type": "execution.completed",
                "execution_id": execution_id,
                "total": len(customers),
                "success": 0,
                "failed": len(customers),
                "avg_ms": 0,
            })
            return 0, len(customers)

        # Initialize success/failed counts per step index
        step_success_counts = {i: 0 for i in range(len(workflow_steps))}
        step_failed_counts = {i: 0 for i in range(len(workflow_steps))}

        # Split steps into pipeline steps, wait step, and post-wait steps
        pipeline_steps: List[Tuple[int, dict]] = []
        wait_step = None
        wait_idx = None
        post_steps: List[Tuple[int, dict]] = []

        split_seen = False
        for idx, step in enumerate(workflow_steps):
            step_type = step.get("type", "").upper()
            if not split_seen and step_type in INITIAL_PIPELINE_STEP_TYPES:
                pipeline_steps.append((idx, step))
                continue
            split_seen = True
            if step_type == "WAIT" and wait_step is None:
                wait_step = step
                wait_idx = idx
            else:
                post_steps.append((idx, step))

        # Check if we need automatic wait because PLAN_PURCHASE was in pipeline_steps and needs_hana is True
        has_purchase = any(s.get("type", "").upper() == "PLAN_PURCHASE" for _, s in pipeline_steps)
        needs_hana = any(
            step.get("type", "").upper() in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW")
            and step.get("use_hana_contract", True)
            for _, step in post_steps
        )
        auto_wait_duration = 0
        if not wait_step and has_purchase and needs_hana:
            auto_wait_duration = 300

        # Phase 1: Pipelined initial steps
        async def run_pipeline_for_customer(c: CustomerRecord, cust_idx: int):
            nonlocal cumulative_success, cumulative_failed, cumulative_completed
            async with semaphore:
                pipeline_failed = False
                for step_idx, step in pipeline_steps:
                    if is_aborted(execution_id):
                        break

                    step_type = step.get("type", "").upper()
                    step_count = min(step.get("count") or total, total)

                    if cust_idx >= step_count:
                        continue

                    # ── Atomic dedup guard ────────────────────────────────────
                    # Check both "already completed" and "currently in-progress"
                    # under stats_lock so no two coroutines can race past this
                    # point for the same (uid, step_type) slot.
                    dedup_key = step_type
                    should_skip = False
                    async with stats_lock:
                        _completed_uids.setdefault(execution_id, {}).setdefault(dedup_key, set())
                        _step_in_progress.setdefault(execution_id, {}).setdefault(dedup_key, set())
                        if (
                            c.uid in _completed_uids[execution_id][dedup_key]
                            or c.uid in _step_in_progress[execution_id][dedup_key]
                        ):
                            should_skip = True
                        else:
                            _step_in_progress[execution_id][dedup_key].add(c.uid)
                    if should_skip:
                        continue
                    # ── End dedup guard ───────────────────────────────────────

                    # Check if this step already succeeded in parent execution
                    log_op = "WALLET_TOPUP" if step_type in ("WALLET_TOPUP", "TOPUP") else step_type
                    prev_success = parent_success_logs.get(c.uid, {}).get(log_op)
                    if prev_success:
                        await _save_log_safe(
                            execution_id, c.uid, log_op, "SUCCESS",
                            prev_success["status_code"], prev_success["response_code"],
                            prev_success["execution_time_ms"], prev_success["request_payload"],
                            prev_success["response_payload"], "Reused success from parent execution",
                            step_index=step_idx,
                        )
                        c.step_results[f"{log_op}_STATUS"] = "SUCCESS"
                        if log_op == "ONBOARD":
                            try:
                                data = prev_success["response_payload"]["dataInfo"][0]
                                c.end_user_id = c.uid
                                c.contract_id = str(data["contractNumber"])
                                c.step_results["ONBOARD"] = {
                                    "end_user_id": c.end_user_id,
                                    "contract_id": c.contract_id,
                                    "account_number": data.get("accountNumber"),
                                }
                            except Exception:
                                pass
                        elif log_op == "PLAN_PURCHASE":
                            c.step_results["PLAN_PURCHASE"] = {
                                "transaction_id": prev_success["response_payload"].get("responseFields", {}).get("transactionID"),
                                "contract_id": c.contract_id,
                            }

                        async with stats_lock:
                            step_success_counts[step_idx] += 1
                            cumulative_success += 1
                            cumulative_completed += 1
                            _step_in_progress.get(execution_id, {}).get(dedup_key, set()).discard(c.uid)
                            _completed_uids.setdefault(execution_id, {}).setdefault(step_type, set()).add(c.uid)
                            step_success = step_success_counts[step_idx]
                            step_failed = step_failed_counts[step_idx]
                            cum_success = cumulative_success
                            cum_failed = cumulative_failed
                            cum_completed = cumulative_completed

                        elapsed_total = time.monotonic() - start_time
                        tpm = (sum(1 for v in all_response_times if v > 0) / max(elapsed_total / 60, 0.001))
                        avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

                        await _publish_event(execution_id, {
                            "type": "step.progress",
                            "step_type": step_type,
                            "step_index": step_idx,
                            "step_success": step_success,
                            "step_failed": step_failed,
                            "step_total": step_count,
                            "completed": cum_completed,
                            "total": total_api_calls,
                            "success": cum_success,
                            "failed": cum_failed,
                            "customer_uid": c.uid,
                            "customer_status": "SUCCESS",
                            "avg_ms": round(avg_ms, 1),
                            "throughput_per_min": round(tpm, 1),
                        })
                        continue

                    if pipeline_failed:
                        # Skipped due to previous step failure in the pipeline
                        await _save_log_safe(
                            execution_id, c.uid, step_type, "SKIPPED",
                            None, None, 0, None, None, "Skipped due to failure in a previous pipeline step",
                            step_index=step_idx,
                        )
                        c.step_results[f"{step_type}_STATUS"] = "SKIPPED"
                        async with stats_lock:
                            step_failed_counts[step_idx] += 1
                            cumulative_failed += 1
                            cumulative_completed += 1
                            step_success = step_success_counts[step_idx]
                            step_failed = step_failed_counts[step_idx]
                            cum_success = cumulative_success
                            cum_failed = cumulative_failed
                            cum_completed = cumulative_completed

                        elapsed_total = time.monotonic() - start_time
                        tpm = (sum(1 for v in all_response_times if v > 0) / max(elapsed_total / 60, 0.001))
                        avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

                        await _publish_event(execution_id, {
                            "type": "step.progress",
                            "step_type": step_type,
                            "step_index": step_idx,
                            "step_success": step_success,
                            "step_failed": step_failed,
                            "step_total": step_count,
                            "completed": cum_completed,
                            "total": total_api_calls,
                            "success": cum_success,
                            "failed": cum_failed,
                            "customer_uid": c.uid,
                            "customer_status": "SKIPPED",
                            "avg_ms": round(avg_ms, 1),
                            "throughput_per_min": round(tpm, 1),
                        })
                        continue

                    t_start = time.monotonic()
                    try:
                        if step_type == "ONBOARD":
                            ok = await _exec_onboard(c, client, env_cfg, step, step_idx)
                        elif step_type in ("WALLET_TOPUP", "TOPUP"):
                            ok = await _exec_topup(c, client, env_cfg, step, step_idx)
                        elif step_type in ("PLAN_PURCHASE", "PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW", "REVERSAL"):
                            ok = await _exec_plan_operation(c, client, env_cfg, step_type, step, step_idx)
                        else:
                            logger.warning(f"Unknown step type: {step_type}")
                            ok = False
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:
                        logger.exception(f"[EXEC] Unhandled error for {c.uid}: {e}")
                        ok = False

                    elapsed = int((time.monotonic() - t_start) * 1000)
                    all_response_times.append(elapsed)

                    step_status = c.step_results.get(f"{step_type}_STATUS", "SUCCESS" if ok else "FAILED")
                    async with stats_lock:
                        # Move UID from in-progress → completed, regardless of outcome
                        _step_in_progress.get(execution_id, {}).get(dedup_key, set()).discard(c.uid)
                        if ok:
                            step_success_counts[step_idx] += 1
                            cumulative_success += 1
                            _completed_uids.setdefault(execution_id, {}).setdefault(step_type, set()).add(c.uid)
                        else:
                            step_failed_counts[step_idx] += 1
                            cumulative_failed += 1
                            if step_status != "SKIPPED":
                                pipeline_failed = True
                        cumulative_completed += 1
                        step_success = step_success_counts[step_idx]
                        step_failed = step_failed_counts[step_idx]
                        cum_success = cumulative_success
                        cum_failed = cumulative_failed
                        cum_completed = cumulative_completed

                    elapsed_total = time.monotonic() - start_time
                    tpm = (sum(1 for v in all_response_times if v > 0) / max(elapsed_total / 60, 0.001))
                    avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

                    await _publish_event(execution_id, {
                        "type": "step.progress",
                        "step_type": step_type,
                        "step_index": step_idx,
                        "step_success": step_success,
                        "step_failed": step_failed,
                        "step_total": step_count,
                        "completed": cum_completed,
                        "total": total_api_calls,
                        "success": cum_success,
                        "failed": cum_failed,
                        "customer_uid": c.uid,
                        "customer_status": step_status if not ok else "SUCCESS",
                        "avg_ms": round(avg_ms, 1),
                        "throughput_per_min": round(tpm, 1),
                    })

        if pipeline_steps:
            for step_idx, step in pipeline_steps:
                step_type = step.get("type", "").upper()
                step_count = min(step.get("count") or total, total)
                await _publish_event(execution_id, {
                    "type": "step.started",
                    "step_index": step_idx,
                    "step_type": step_type,
                    "count": step_count,
                })

            # Run pipeline concurrently across customers
            await asyncio.gather(*[run_pipeline_for_customer(c, i) for i, c in enumerate(customers)])

            for step_idx, step in pipeline_steps:
                step_type = step.get("type", "").upper()
                step_count = min(step.get("count") or total, total)
                success_counts[step_type] = step_success_counts[step_idx]
                failure_counts[step_type] = step_failed_counts[step_idx]

                await _publish_event(execution_id, {
                    "type": "step.completed",
                    "step_type": step_type,
                    "step_index": step_idx,
                    "success": step_success_counts[step_idx],
                    "failed": step_failed_counts[step_idx],
                    "step_total": step_count,
                })

        # Skip WAIT / post-pipeline when every customer failed the first pipeline step
        skip_post_phases = False
        skip_reason = ""
        if pipeline_steps:
            first_idx, first_step = pipeline_steps[0]
            if step_success_counts.get(first_idx, 0) == 0:
                skip_post_phases = True
                first_type = first_step.get("type", "").upper()
                skip_reason = (
                    f"All customers failed at {first_type} — skipping WAIT and remaining steps"
                )
                logger.warning(f"[EXEC {execution_id}] {skip_reason}")
                skipped_types = []
                if wait_step or auto_wait_duration > 0:
                    skipped_types.append("WAIT")
                skipped_types.extend(s.get("type", "").upper() for _, s in post_steps)
                await _publish_event(execution_id, {
                    "type": "phases.skipped",
                    "reason": skip_reason,
                    "skipped_steps": skipped_types,
                })

        # Phase 2: WAIT Step
        if not skip_post_phases and (wait_step or auto_wait_duration > 0) and not is_aborted(execution_id):
            effective_wait_idx = wait_idx if wait_idx is not None else len(pipeline_steps)
            duration = wait_step.get("duration_seconds", 300) if wait_step else auto_wait_duration
            wait_label = "WAIT" if wait_step else "WAIT (Auto-Sync)"
            logger.info(f"[EXEC {execution_id}] {wait_label} {duration}s")

            await _publish_event(execution_id, {
                "type": "step.started",
                "step_index": effective_wait_idx,
                "step_type": "WAIT",
                "count": 0,
            })

            for remaining in range(duration, -1, -1):
                if is_aborted(execution_id):
                    logger.info(f"[EXEC {execution_id}] WAIT interrupted by abort")
                    break
                if is_wait_skipped(execution_id):
                    logger.info(f"[EXEC {execution_id}] WAIT bypassed by user")
                    break
                await _publish_event(execution_id, {
                    "type": "step.waiting",
                    "step_type": "WAIT",
                    "step_index": effective_wait_idx,
                    "duration_seconds": duration,
                    "remaining_seconds": remaining,
                })
                if remaining > 0:
                    await asyncio.sleep(1)

            await _publish_event(execution_id, {
                "type": "step.waiting.done",
                "step_type": "WAIT",
                "step_index": effective_wait_idx,
                "duration_seconds": duration,
            })
            await _publish_event(execution_id, {
                "type": "step.completed",
                "step_type": "WAIT",
                "step_index": effective_wait_idx,
                "success": total,
                "failed": 0,
                "step_total": total,
                "status": "COMPLETED",
            })

        # Phase 3: HANA Polling (if any post-wait step requires it)
        needs_hana = any(
            step.get("type", "").upper() in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW")
            and step.get("use_hana_contract", True)
            for _, step in post_steps
        )

        if not skip_post_phases and needs_hana and not is_aborted(execution_id):
            purchase_was_requested = any(
                step.get("type", "").upper() == "PLAN_PURCHASE"
                for _, step in pipeline_steps
            )
            valid_customers = [
                c for c in customers
                if c.contract_id is not None
                and (not purchase_was_requested or c.step_results.get("PLAN_PURCHASE_STATUS") == "SUCCESS")
            ]
            if valid_customers:
                already_resolved = [c for c in valid_customers if c.actual_contract_id]
                needs_fetch = [c for c in valid_customers if not c.actual_contract_id]
                logger.info(
                    f"[EXEC {execution_id}] HANA: {len(already_resolved)} already resolved, "
                    f"fetching {len(needs_fetch)} missing contract(s) ({environment})"
                )
                await _publish_event(execution_id, {
                    "type": "hana.polling",
                    "count": len(needs_fetch),
                    "already_resolved": len(already_resolved),
                    "environment": environment,
                })
                if needs_fetch:
                    hana_semaphore = asyncio.Semaphore(min(10, concurrency))

                    async def _fetch_hana(customer: CustomerRecord):
                        async with hana_semaphore:
                            return await get_actual_contract(customer.uid, env_name=environment)

                    hana_tasks = [_fetch_hana(c) for c in needs_fetch]
                    hana_results = await asyncio.gather(*hana_tasks, return_exceptions=True)
                    for c, contract in zip(needs_fetch, hana_results):
                        if contract and not isinstance(contract, Exception):
                            c.actual_contract_id = contract
                            logger.debug(f"[HANA:{environment}] {c.uid} → {contract}")
                            await _persist_customer_contract(c)

                resolved_count = sum(1 for c in valid_customers if c.actual_contract_id is not None)
                if resolved_count > 0:
                    logger.info(
                        f"[EXEC {execution_id}] Resolved {resolved_count} contract(s) from HANA. "
                        "Sleeping 45 seconds for CRM database replication..."
                    )
                    replication_duration = 45
                    for remaining in range(replication_duration, -1, -1):
                        if is_aborted(execution_id) or is_wait_skipped(execution_id):
                            break
                        await _publish_event(execution_id, {
                            "type": "step.waiting",
                            "duration_seconds": replication_duration,
                            "remaining_seconds": remaining,
                        })
                        if remaining > 0:
                            await asyncio.sleep(1)

        # Phase 4: Post-wait steps execution
        for step_idx, step in ([] if skip_post_phases else post_steps):
            if is_aborted(execution_id):
                logger.info(f"[EXEC {execution_id}] Aborted before post-wait step {step.get('type')}")
                break

            step_type = step.get("type", "").upper()
            configured_count = step.get("count")
            step_count = min(configured_count or total, total)
            step_customers, ineligible_customers = _analyze_post_step_eligibility(
                customers, step_count, step, pipeline_steps
            )

            logger.info(
                f"[EXEC {execution_id}] Post-wait Step: {step_type} for {len(step_customers)} customers"
                + (f" ({len(ineligible_customers)} ineligible, skipped)" if ineligible_customers else "")
            )

            # Audit trail: log every ineligible customer before the step runs
            for c, reason in ineligible_customers:
                await _save_log_safe(
                    execution_id, c.uid, step_type, "SKIPPED",
                    None, None, 0, None, None, reason,
                    step_index=step_idx,
                )
                c.step_results[f"{step_type}_STATUS"] = "SKIPPED"
                async with stats_lock:
                    step_failed_counts[step_idx] += 1
                    cumulative_failed += 1
                    cumulative_completed += 1

            await _publish_event(execution_id, {
                "type": "step.started",
                "step_index": step_idx,
                "step_type": step_type,
                "count": len(step_customers),
                "skipped_count": len(ineligible_customers),
            })

            if step_type == "WAIT":
                duration = step.get("duration_seconds", 300)
                logger.info(f"[EXEC {execution_id}] WAIT {duration}s")
                for remaining in range(duration, -1, -1):
                    if is_aborted(execution_id):
                        logger.info(f"[EXEC {execution_id}] WAIT interrupted by abort")
                        break
                    if is_wait_skipped(execution_id):
                        logger.info(f"[EXEC {execution_id}] WAIT bypassed by user")
                        break
                    await _publish_event(execution_id, {
                        "type": "step.waiting",
                        "step_type": "WAIT",
                        "step_index": step_idx,
                        "duration_seconds": duration,
                        "remaining_seconds": remaining,
                    })
                    if remaining > 0:
                        await asyncio.sleep(1)
                await _publish_event(execution_id, {
                    "type": "step.waiting.done",
                    "step_type": "WAIT",
                    "step_index": step_idx,
                    "duration_seconds": duration,
                })
                await _publish_event(execution_id, {
                    "type": "step.completed",
                    "step_type": "WAIT",
                    "step_index": step_idx,
                    "success": total,
                    "failed": 0,
                    "step_total": total,
                    "status": "COMPLETED",
                })
                continue

            step_success = 0
            step_failed = 0

            async def run_post_customer_step(c: CustomerRecord):
                nonlocal step_success, step_failed, cumulative_success, cumulative_failed, cumulative_completed
                if is_aborted(execution_id):
                    return

                # ── Atomic dedup guard (post-wait step) ───────────────────────
                dedup_key = step_type
                should_skip_post = False
                async with stats_lock:
                    _completed_uids.setdefault(execution_id, {}).setdefault(dedup_key, set())
                    _step_in_progress.setdefault(execution_id, {}).setdefault(dedup_key, set())
                    if (
                        c.uid in _completed_uids[execution_id][dedup_key]
                        or c.uid in _step_in_progress[execution_id][dedup_key]
                    ):
                        should_skip_post = True
                    else:
                        _step_in_progress[execution_id][dedup_key].add(c.uid)
                if should_skip_post:
                    return
                # ── End dedup guard ───────────────────────────────────────────

                async with semaphore:
                    if is_aborted(execution_id):
                        return

                    # Check if this step already succeeded in parent execution
                    log_op = "WALLET_TOPUP" if step_type in ("WALLET_TOPUP", "TOPUP") else step_type
                    prev_success = parent_success_logs.get(c.uid, {}).get(log_op)
                    if prev_success:
                        await _save_log_safe(
                            execution_id, c.uid, log_op, "SUCCESS",
                            prev_success["status_code"], prev_success["response_code"],
                            prev_success["execution_time_ms"], prev_success["request_payload"],
                            prev_success["response_payload"], "Reused success from parent execution",
                            step_index=step_idx,
                        )
                        c.step_results[f"{log_op}_STATUS"] = "SUCCESS"
                        if log_op == "PLAN_PURCHASE":
                            c.step_results["PLAN_PURCHASE"] = {
                                "transaction_id": prev_success["response_payload"].get("responseFields", {}).get("transactionID"),
                                "contract_id": c.contract_id,
                            }
                        elif log_op in ("PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW"):
                            c.step_results[log_op] = {
                                "transaction_id": prev_success["response_payload"].get("responseFields", {}).get("transactionID"),
                                "contract_id": c.actual_contract_id or c.contract_id,
                            }

                        async with stats_lock:
                            step_success += 1
                            step_success_counts[step_idx] += 1
                            cumulative_success += 1
                            cumulative_completed += 1
                            _step_in_progress.get(execution_id, {}).get(dedup_key, set()).discard(c.uid)
                            _completed_uids.setdefault(execution_id, {}).setdefault(step_type, set()).add(c.uid)
                            step_success_val = step_success_counts[step_idx]
                            step_failed_val = step_failed_counts[step_idx]
                            cum_success = cumulative_success
                            cum_failed = cumulative_failed
                            cum_completed = cumulative_completed

                        elapsed_total = time.monotonic() - start_time
                        tpm = (sum(1 for v in all_response_times if v > 0) / max(elapsed_total / 60, 0.001))
                        avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

                        await _publish_event(execution_id, {
                            "type": "step.progress",
                            "step_type": step_type,
                            "step_index": step_idx,
                            "step_success": step_success_val,
                            "step_failed": step_failed_val,
                            "step_total": len(step_customers),
                            "completed": cum_completed,
                            "total": total_api_calls,
                            "success": cum_success,
                            "failed": cum_failed,
                            "customer_uid": c.uid,
                            "customer_status": "SUCCESS",
                            "avg_ms": round(avg_ms, 1),
                            "throughput_per_min": round(tpm, 1),
                        })
                        return

                    t_start = time.monotonic()
                    try:
                        if step_type in ("PLAN_PURCHASE", "PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW", "REVERSAL"):
                            ok = await _exec_plan_operation(c, client, env_cfg, step_type, step, step_idx)
                        else:
                            logger.warning(f"Unknown post-wait step type: {step_type}")
                            ok = False
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:
                        logger.exception(f"[EXEC] Unhandled error for {c.uid}: {e}")
                        ok = False

                    elapsed = int((time.monotonic() - t_start) * 1000)
                    all_response_times.append(elapsed)

                    step_status = c.step_results.get(f"{step_type}_STATUS", "SUCCESS" if ok else "FAILED")
                    async with stats_lock:
                        # Move UID from in-progress → completed
                        _step_in_progress.get(execution_id, {}).get(dedup_key, set()).discard(c.uid)
                        if ok:
                            step_success += 1
                            step_success_counts[step_idx] += 1
                            cumulative_success += 1
                            _completed_uids.setdefault(execution_id, {}).setdefault(step_type, set()).add(c.uid)
                        else:
                            step_failed += 1
                            step_failed_counts[step_idx] += 1
                            cumulative_failed += 1
                        cumulative_completed += 1
                        step_success_val = step_success_counts[step_idx]
                        step_failed_val = step_failed_counts[step_idx]
                        cum_success = cumulative_success
                        cum_failed = cumulative_failed
                        cum_completed = cumulative_completed

                    elapsed_total = time.monotonic() - start_time
                    tpm = (sum(1 for v in all_response_times if v > 0) / max(elapsed_total / 60, 0.001))
                    avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

                    await _publish_event(execution_id, {
                        "type": "step.progress",
                        "step_type": step_type,
                        "step_index": step_idx,
                        "step_success": step_success_val,
                        "step_failed": step_failed_val,
                        "step_total": len(step_customers),
                        "completed": cum_completed,
                        "total": total_api_calls,
                        "success": cum_success,
                        "failed": cum_failed,
                        "customer_uid": c.uid,
                        "customer_status": step_status if not ok else "SUCCESS",
                        "avg_ms": round(avg_ms, 1),
                        "throughput_per_min": round(tpm, 1),
                    })

            await asyncio.gather(*[run_post_customer_step(c) for c in step_customers])

            success_counts[step_type] = step_success
            failure_counts[step_type] = step_failed

            await _publish_event(execution_id, {
                "type": "step.completed",
                "step_type": step_type,
                "step_index": step_idx,
                "success": step_success,
                "failed": step_failed,
                "step_total": len(step_customers),
            })

            logger.info(f"[EXEC {execution_id}] Step {step_type} done: ✅{step_success} ❌{step_failed} / {len(step_customers)}")

        # Persist all customers
        for c in customers:
            final_status = CustomerStatus.ACTIVE if c.step_results.get("ONBOARD_STATUS") == "SUCCESS" else CustomerStatus.FAILED
            await _update_customer_in_db(c, final_status)

        # Final stats
        total_success = cumulative_success
        total_failed = cumulative_failed
        avg_ms = sum(all_response_times) / max(len(all_response_times), 1)

        final_event_type = "execution.aborted" if is_aborted(execution_id) else "execution.completed"
        clear_abort_flag(execution_id)

        await _publish_event(execution_id, {
            "type": final_event_type,
            "execution_id": execution_id,
            "total": total_api_calls,
            "success": total_success,
            "failed": total_failed,
            "avg_ms": round(avg_ms, 1),
        })

        logger.info(f"[EXEC {execution_id}] ✅ COMPLETED — {total_success} success, {total_failed} failed")
        return total_success, total_failed
    finally:
        await flush_log_buffer(execution_id)
        await client.close()
