"""
Report formatting helpers — group and order execution logs by customer.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Optional

STEP_NAMES: dict[str, str] = {
    "AUTH": "OAuth Token",
    "ONBOARD": "Customer Onboard",
    "WALLET_TOPUP": "Wallet Top-Up",
    "PLAN_PURCHASE": "Plan Purchase",
    "PLAN_RENEW": "Plan Renew",
    "PLAN_CHANGE": "Plan Change",
    "PLAN_C_RENEW": "Plan C-Renew",
    "REVERSAL": "Reversal",
    "WAIT": "Wait / Sync",
}


def step_display_name(operation: str, step_index: Optional[int] = None) -> str:
    """Human-readable step label for reports."""
    label = STEP_NAMES.get(operation or "", operation or "Unknown")
    if step_index is not None and step_index >= 0:
        return f"Step {step_index + 1}: {label}"
    if operation == "AUTH":
        return label
    return label


def uid_sort_key(uid: str) -> tuple:
    """Numeric UIDs sort numerically; others alphabetically."""
    try:
        return (0, int(uid))
    except (TypeError, ValueError):
        return (1, str(uid))


def log_sort_key(log) -> tuple:
    step = log.step_index if log.step_index is not None else 9999
    ts = log.timestamp or log.created_at if hasattr(log, "created_at") else None
    return (uid_sort_key(log.customer_uid), step, ts or "")


def sort_logs_by_customer(logs: list) -> list:
    """Customer first, then workflow step, then timestamp."""
    return sorted(logs, key=log_sort_key)


def group_logs_by_customer(logs: list) -> list[tuple[str, list]]:
    """Return [(customer_uid, [logs...]), ...] in customer order."""
    buckets: dict[str, list] = defaultdict(list)
    for log in logs:
        buckets[log.customer_uid].append(log)

    ordered_uids = sorted(buckets.keys(), key=uid_sort_key)
    return [(uid, sort_logs_by_customer(buckets[uid])) for uid in ordered_uids]


def customer_summary(logs: list) -> dict[str, dict[str, Any]]:
    """Per-customer success/failed/skipped counts and overall status."""
    grouped = group_logs_by_customer(logs)
    out: dict[str, dict[str, Any]] = {}
    for uid, cust_logs in grouped:
        success = sum(1 for l in cust_logs if l.status == "SUCCESS")
        failed = sum(1 for l in cust_logs if l.status == "FAILED")
        skipped = sum(1 for l in cust_logs if l.status == "SKIPPED")
        if failed > 0:
            overall = "FAILED"
        elif skipped > 0 and success == 0:
            overall = "SKIPPED"
        elif skipped > 0:
            overall = "PARTIAL"
        else:
            overall = "SUCCESS"
        errors = [
            f"{step_display_name(l.operation, l.step_index)}: {l.error_message}"
            for l in cust_logs
            if l.error_message and l.status in ("FAILED", "SKIPPED")
        ]
        out[uid] = {
            "customer_uid": uid,
            "total": len(cust_logs),
            "success": success,
            "failed": failed,
            "skipped": skipped,
            "overall_status": overall,
            "operations": [l.operation for l in cust_logs],
            "step_names": [step_display_name(l.operation, l.step_index) for l in cust_logs],
            "errors": errors,
            "first_error": errors[0] if errors else "",
        }
    return out


def log_to_row(log, *, include_step: bool = True) -> dict[str, Any]:
    step_name = step_display_name(log.operation, log.step_index)
    row = {
        "Customer UID": log.customer_uid,
        "Step Name": step_name,
        "Operation": log.operation,
        "Status": log.status,
        "HTTP Status": log.status_code,
        "Response Code": log.response_code,
        "Time (ms)": log.execution_time_ms,
        "Timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S") if log.timestamp else "",
        "Full Error": log.error_message or "",
    }
    if include_step:
        row = {
            "Step #": (log.step_index + 1) if log.step_index is not None and log.step_index >= 0 else "",
            **row,
        }
    return row


def detail_rows_from_logs(logs: list) -> list[dict[str, Any]]:
    """Flat detail rows ordered by customer → step → time."""
    return [log_to_row(l) for l in sort_logs_by_customer(logs)]


def grouped_detail_rows(logs: list) -> list[dict[str, Any]]:
    """
    Rows for export with customer header lines between groups.
    Header rows use key '_row_type' = 'customer_header' | 'detail' | 'spacer'.
    """
    rows: list[dict[str, Any]] = []
    for uid, cust_logs in group_logs_by_customer(logs):
        summary = customer_summary(cust_logs)[uid]
        rows.append({
            "_row_type": "customer_header",
            "Customer UID": uid,
            "Step #": "",
            "Step Name": summary["overall_status"],
            "Operation": f"— {summary['total']} ops",
            "Status": summary["overall_status"],
            "HTTP Status": "",
            "Response Code": "",
            "Time (ms)": "",
            "Timestamp": "",
            "Full Error": (
                f"✅ {summary['success']}  ❌ {summary['failed']}  ⏭ {summary['skipped']}"
                + (f"  |  {summary['first_error']}" if summary["first_error"] else "")
            ),
        })
        for log in cust_logs:
            row = log_to_row(log)
            row["_row_type"] = "detail"
            rows.append(row)
        rows.append({"_row_type": "spacer"})
    return rows
