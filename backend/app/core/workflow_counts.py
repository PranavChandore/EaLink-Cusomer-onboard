"""
Customer pool and per-step count resolution.

Users can phrase counts in many ways — this module keeps customer_source.count
and per-step counts consistent for create/fetch vs per-operation limits.
"""

from __future__ import annotations

from typing import Any

WAIT_TYPE = "WAIT"
OPERATIONAL_TYPES = frozenset({
    "ONBOARD", "WALLET_TOPUP", "PLAN_PURCHASE", "PLAN_RENEW",
    "PLAN_CHANGE", "PLAN_C_RENEW", "REVERSAL",
})


def _step_type(step: dict) -> str:
    return (step.get("type") or "").upper()


def operational_steps(steps: list[dict]) -> list[dict]:
    return [s for s in steps if _step_type(s) != WAIT_TYPE]


def resolve_customer_pool_count(source: str, steps: list[dict], *, fallback: int = 10) -> int:
    """
    How many customer records to create (new) or fetch (existing/upload).

    - new + ONBOARD: ONBOARD count (UIDs created)
    - new without ONBOARD: max operational step count
    - existing/upload/previous: max operational step count (pool must cover largest step)
    """
    ops = operational_steps(steps)
    counts = [int(s["count"]) for s in ops if s.get("count") is not None]
    max_count = max(counts) if counts else fallback

    if source == "new":
        onboard = next((s for s in ops if _step_type(s) == "ONBOARD"), None)
        if onboard is not None and onboard.get("count") is not None:
            return int(onboard["count"])
    return max_count


def build_count_summary(source: str, steps: list[dict], pool: int) -> dict[str, Any]:
    per_step: dict[str, int] = {}
    for s in steps:
        t = _step_type(s)
        if t == WAIT_TYPE:
            continue
        if s.get("count") is not None:
            per_step[t] = int(s["count"])

    differing = {k: v for k, v in per_step.items() if v != pool}
    if source == "new":
        reason = f"Create {pool} new customer record(s) for this run"
    elif source in ("upload", "selected"):
        reason = f"Use uploaded/selected customer list ({pool} UID(s))"
    else:
        reason = f"Pull up to {pool} customer(s) from inventory"

    if differing:
        parts = ", ".join(f"{k}={v}" for k, v in differing.items())
        reason += f". Per-step limits (first N in pool): {parts}"

    return {
        "pool_count": pool,
        "source": source,
        "per_step": per_step,
        "has_per_step_limits": bool(differing),
        "reason": reason,
    }


def normalize_workflow(workflow: dict, *, fallback_count: int = 10) -> dict:
    """
    Align customer_source.count with step counts and attach count_summary for UI.
    Safe to call on AI-parsed or manually built workflows.
    """
    wf = dict(workflow)
    inner = dict(wf.get("workflow") or {})
    steps = list(inner.get("steps") or [])
    cs = dict(wf.get("customer_source") or {"source": "new", "count": fallback_count})
    source = cs.get("source", "new")

    if source in ("upload", "selected") and cs.get("uids"):
        pool = len(cs["uids"])
    else:
        pool = resolve_customer_pool_count(source, steps, fallback=fallback_count)
        # Existing/previous: text may mention a larger pool than one step (e.g. "300 customers, renew 200")
        if source not in ("new", "upload", "selected") and fallback_count > pool:
            pool = fallback_count
        if cs.get("count") and int(cs["count"]) > pool:
            pool = int(cs["count"])

    cs["count"] = pool
    wf["customer_source"] = cs
    wf["workflow"] = {**inner, "steps": steps}
    wf["count_summary"] = build_count_summary(source, steps, pool)
    return wf
