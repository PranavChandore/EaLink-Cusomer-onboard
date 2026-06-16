"""
app/routers/reports.py
======================
Execution report export: Excel, CSV, PDF — ordered by customer.
"""

import io
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from app.models.execution import Execution, ExecutionLog
from app.core.report_format import (
    sort_logs_by_customer,
    group_logs_by_customer,
    customer_summary,
    detail_rows_from_logs,
    grouped_detail_rows,
    uid_sort_key,
    step_display_name,
)

router = APIRouter(prefix="/api/reports", tags=["Reports"])

DETAIL_COLUMNS = [
    "Step #", "Step Name", "Customer UID", "Operation", "Status",
    "HTTP Status", "Response Code", "Time (ms)", "Timestamp", "Full Error",
]


async def _get_logs(execution_id: str, db: AsyncSession) -> list:
    result = await db.execute(
        select(ExecutionLog)
        .where(ExecutionLog.execution_id == uuid.UUID(execution_id))
    )
    logs = result.scalars().all()
    return sort_logs_by_customer(logs)


@router.get("/{execution_id}/preview")
async def preview_report(execution_id: str, db: AsyncSession = Depends(get_db)):
    """JSON preview grouped by customer (for UI)."""
    result = await db.execute(select(Execution).where(Execution.id == uuid.UUID(execution_id)))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")

    logs = await _get_logs(execution_id, db)
    groups = []
    summaries = customer_summary(logs)
    for uid, cust_logs in group_logs_by_customer(logs):
        groups.append({
            "customer_uid": uid,
            "summary": summaries[uid],
            "logs": [
                {
                    "id": str(l.id),
                    "step_index": l.step_index,
                    "step_name": step_display_name(l.operation, l.step_index),
                    "operation": l.operation,
                    "status": l.status,
                    "status_code": l.status_code,
                    "response_code": l.response_code,
                    "execution_time_ms": l.execution_time_ms,
                    "timestamp": l.timestamp.isoformat() if l.timestamp else None,
                    "error_message": l.error_message,
                    "request_payload": l.request_payload,
                    "response_payload": l.response_payload,
                }
                for l in cust_logs
            ],
        })

    return {
        "execution_id": str(ex.id),
        "name": ex.name,
        "environment": ex.environment,
        "status": ex.status,
        "customer_count": len(groups),
        "groups": groups,
    }


@router.get("/{execution_id}/export")
async def export_report(
    execution_id: str,
    format: str = Query("excel", pattern="^(excel|csv|pdf)$"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Execution).where(Execution.id == uuid.UUID(execution_id)))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")

    logs = await _get_logs(execution_id, db)

    if format == "csv":
        return _export_csv(logs, execution_id)
    elif format == "pdf":
        return _export_pdf(logs, ex)
    else:
        return _export_excel(logs, ex)


def _export_csv(logs: list, execution_id: str) -> StreamingResponse:
    import csv as csv_lib

    output = io.StringIO()
    writer = csv_lib.writer(output)

    writer.writerow(["# Customer Summary"])
    writer.writerow(["Customer UID", "Overall Status", "Total", "Success", "Failed", "Skipped"])
    summaries = customer_summary(logs)
    for uid in sorted(summaries.keys(), key=uid_sort_key):
        s = summaries[uid]
        writer.writerow([uid, s["overall_status"], s["total"], s["success"], s["failed"], s["skipped"]])

    writer.writerow([])
    writer.writerow(["# Details by Customer"])
    writer.writerow(DETAIL_COLUMNS)

    for uid, cust_logs in group_logs_by_customer(logs):
        writer.writerow([f"--- Customer {uid} ---"])
        for row in detail_rows_from_logs(cust_logs):
            writer.writerow([row.get(c, "") for c in DETAIL_COLUMNS])
        writer.writerow([])

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="execution_{execution_id[:8]}_by_customer.csv"'},
    )


def _export_excel(logs: list, ex: Execution) -> StreamingResponse:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    wb = openpyxl.Workbook()

    header_fill = PatternFill("solid", fgColor="1E3A5F")
    header_font = Font(bold=True, color="FFFFFF")
    customer_fill = PatternFill("solid", fgColor="E8F4FD")
    customer_font = Font(bold=True, color="1E3A5F")
    thin_border = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    # ── Sheet 1: Customer Summary ─────────────────────────────────────────────
    ws_summary = wb.active
    ws_summary.title = "By Customer"

    summary_headers = ["Customer UID", "Overall Status", "Total Ops", "Success", "Failed", "Skipped", "Operations"]
    for col, h in enumerate(summary_headers, 1):
        cell = ws_summary.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    summaries = customer_summary(logs)
    for row_idx, uid in enumerate(sorted(summaries.keys(), key=uid_sort_key), 2):
        s = summaries[uid]
        values = [
            uid, s["overall_status"], s["total"], s["success"],
            s["failed"], s["skipped"], " → ".join(s["operations"]),
        ]
        for col, val in enumerate(values, 1):
            cell = ws_summary.cell(row=row_idx, column=col, value=val)
            cell.border = thin_border
            if col == 2:
                color = {"SUCCESS": "00D68F", "FAILED": "FF4D6D", "PARTIAL": "FFAA00", "SKIPPED": "7A8BA8"}
                cell.font = Font(bold=True, color=color.get(s["overall_status"], "000000"))

    for col in ws_summary.columns:
        ws_summary.column_dimensions[col[0].column_letter].width = 16
    ws_summary.column_dimensions["G"].width = 40

    # ── Sheet 2: Detail logs grouped by customer ─────────────────────────────
    ws_detail = wb.create_sheet("Step Details")
    for col, h in enumerate(DETAIL_COLUMNS, 1):
        cell = ws_detail.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    row_idx = 2
    grouped_rows = grouped_detail_rows(logs)
    for row in grouped_rows:
        row_type = row.get("_row_type", "detail")
        if row_type == "spacer":
            row_idx += 1
            continue
        if row_type == "customer_header":
            ws_detail.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=len(DETAIL_COLUMNS))
            cell = ws_detail.cell(row=row_idx, column=1, value=f"Customer {row['Customer UID']}  |  {row['Error']}")
            cell.fill = customer_fill
            cell.font = customer_font
            row_idx += 1
            continue
        for col, key in enumerate(DETAIL_COLUMNS, 1):
            cell = ws_detail.cell(row=row_idx, column=col, value=row.get(key, ""))
            cell.border = thin_border
        row_idx += 1

    for col in ws_detail.columns:
        ws_detail.column_dimensions[col[0].column_letter].width = 14
    ws_detail.column_dimensions["J"].width = 60

    # ── Sheet 3: Execution metadata ───────────────────────────────────────────
    ws_meta = wb.create_sheet("Execution Info")
    meta = [
        ("Execution ID", str(ex.id)),
        ("Name", ex.name),
        ("Environment", ex.environment),
        ("Status", ex.status),
        ("Total API Calls", ex.total_requests),
        ("Success", ex.success_count),
        ("Failed", ex.failure_count),
        ("Customers", len(summaries)),
    ]
    for i, (k, v) in enumerate(meta, 1):
        ws_meta.cell(row=i, column=1, value=k).font = Font(bold=True)
        ws_meta.cell(row=i, column=2, value=v)
    ws_meta.column_dimensions["A"].width = 18
    ws_meta.column_dimensions["B"].width = 40

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="execution_{str(ex.id)[:8]}_by_customer.xlsx"'},
    )


def _export_pdf(logs: list, ex: Execution) -> StreamingResponse:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4))
    styles = getSampleStyleSheet()
    customer_style = ParagraphStyle(
        "CustomerHeader",
        parent=styles["Heading3"],
        textColor=colors.HexColor("#1E3A5F"),
        spaceAfter=6,
        spaceBefore=12,
    )
    elements = []

    elements.append(Paragraph("EarthLink Automation Platform — Execution Report", styles["Title"]))
    elements.append(Paragraph(
        f"{ex.name} | {ex.environment} | {ex.status} | "
        f"Total: {ex.total_requests} | Success: {ex.success_count} | Failed: {ex.failure_count}",
        styles["Normal"],
    ))
    elements.append(Spacer(1, 16))

    summaries = customer_summary(logs)
    summary_data = [["Customer UID", "Status", "Total", "Success", "Failed", "Skipped"]]
    for uid in sorted(summaries.keys(), key=uid_sort_key):
        s = summaries[uid]
        summary_data.append([uid, s["overall_status"], s["total"], s["success"], s["failed"], s["skipped"]])

    summary_table = Table(summary_data, repeatRows=1)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
    ]))
    elements.append(Paragraph("Customer Summary", styles["Heading2"]))
    elements.append(summary_table)
    elements.append(PageBreak())

    elements.append(Paragraph("Details by Customer", styles["Heading2"]))
    elements.append(Spacer(1, 8))

    for uid, cust_logs in group_logs_by_customer(logs):
        s = summaries[uid]
        elements.append(Paragraph(
            f"Customer {uid} — {s['overall_status']} "
            f"(✅ {s['success']}  ❌ {s['failed']}  ⏭ {s['skipped']})",
            customer_style,
        ))
        detail_data = [DETAIL_COLUMNS] + [
            [str(row.get(c, "")) for c in DETAIL_COLUMNS]
            for row in detail_rows_from_logs(cust_logs)
        ]
        if len(detail_data) > 1:
            t = Table(detail_data, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4A5568")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAFA")]),
            ]))
            elements.append(t)
        elements.append(Spacer(1, 10))

    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="execution_{str(ex.id)[:8]}_by_customer.pdf"'},
    )
