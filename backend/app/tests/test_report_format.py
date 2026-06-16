"""Tests for customer-ordered report formatting."""

from datetime import datetime
from types import SimpleNamespace

from app.core.report_format import (
    sort_logs_by_customer,
    group_logs_by_customer,
    customer_summary,
    detail_rows_from_logs,
)


def _log(uid, op, step, status="SUCCESS"):
    return SimpleNamespace(
        customer_uid=uid,
        operation=op,
        step_index=step,
        status=status,
        status_code=200,
        response_code=200,
        execution_time_ms=10,
        timestamp=datetime(2026, 1, 1, 12, step or 0),
        error_message=None,
    )


def test_sort_logs_by_customer_then_step():
    logs = [
        _log("1002", "PLAN_RENEW", 2),
        _log("1001", "ONBOARD", 0),
        _log("1001", "PLAN_RENEW", 2),
        _log("1002", "ONBOARD", 0),
        _log("1001", "WALLET_TOPUP", 1),
    ]
    sorted_logs = sort_logs_by_customer(logs)
    uids_ops = [(l.customer_uid, l.operation) for l in sorted_logs]
    assert uids_ops == [
        ("1001", "ONBOARD"),
        ("1001", "WALLET_TOPUP"),
        ("1001", "PLAN_RENEW"),
        ("1002", "ONBOARD"),
        ("1002", "PLAN_RENEW"),
    ]


def test_customer_summary_overall_status():
    logs = [
        _log("1", "ONBOARD", 0, "SUCCESS"),
        _log("1", "PLAN_RENEW", 1, "FAILED"),
        _log("2", "ONBOARD", 0, "SUCCESS"),
    ]
    summary = customer_summary(logs)
    assert summary["1"]["overall_status"] == "FAILED"
    assert summary["2"]["overall_status"] == "SUCCESS"


def test_detail_rows_include_step_number():
    rows = detail_rows_from_logs([_log("99", "ONBOARD", 0)])
    assert rows[0]["Step #"] == 1
    assert rows[0]["Customer UID"] == "99"
