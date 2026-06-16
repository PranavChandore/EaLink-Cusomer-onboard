"""
app/routers/data_explorer.py
============================
Multi-table Data Explorer API (FastAPI port).
Allows searching and viewing records in HANA tables via the BSS platform.
Supports single-table search and chain-search by CUST_ID or CON_ID.
"""

import datetime
import logging
from collections import Counter
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.hana_client import _get_connection, HANA_AVAILABLE

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/data-explorer", tags=["Data Explorer"])

SCHEMA = "SAPHANADB"

# ── Exact column order per table ─────────────────────────────────────────────
TABLE_COLUMNS: Dict[str, List[str]] = {
    "ZEL_EVENT_RAW": [
        "MANDT", "EVENT_ID", "EVENT_DATE", "EVENT_TIME", "EVENT_TYPE", "CUST_ID",
        "CUST_PLAN_NAME", "CUST_PLAN_TYPE", "CUST_PLAN_ID", "ZONE_ID", "CONTRACTOR_ID",
        "PAY_MODE", "PAY_TYPE", "AMT", "PLAN_PRICE", "PLAN_START_DATE", "PLAN_END_DATE",
        "WALLET_BALANCE", "WALLET_TYPE", "DISCOUNT_TYPE", "DISCOUNT_AMT", "REMARK",
        "IS_NOTIFICATION", "NOTIFY_SMS", "NOTIFY_EMAIL", "NOTIFY_PUSH", "STATUS",
        "NOTIFICATION_STATUS", "SERIAL_NUM", "CM_INTERNAL_ID", "PLAN_UP_DOWN", "CON_ID",
        "COMMITMENT_VAL", "UPF_INSTALLMENT", "CRNAME", "BUKRS", "LOB", "CURR", "QUANTITY",
        "EL_TRANSACTION_ID", "ZZ_TRANS_ID", "ZZ_TRANS_INFO", "ZZ_TRANS_TS",
        "Z_DURATION_UOM", "Z_DURATION_DUR", "COMMISSION_TYPE",
    ],
    "ZEL_ORDERS": [
        "MANDT", "OBJECT_ID", "REQ_TYPE", "PAYMENT_STATUS", "PROC_STATUS", "ERROR_MSG",
        "CONTRACT_ID", "CREATED_AT_H", "CREATED_BY_H", "HEADER_GUID", "PAYMENT_PIN", "PAYMENT_BP",
        "TOPUP_AMT", "WALLET_ID", "SRCTAID", "PAY_TYPE", "WALLET_BALANCE",
        "VALIDATION_AMT", "PAY_MODE", "ZZ_TRANS_INFO", "ZZ_TRANS_TS",
        "TRANSACTION_USER", "TRANSACTION_ID",
    ],
    "ZEL_CS_MASTER": [
        "MANDT", "VTREF", "PLAN_CODE", "PLAN_START_DT", "PLAN_START_TS", "PLAN_END_DT",
        "PLAN_END_TS", "VARIANT_NAME", "VARIANT_KEY", "PLAN_TYPE", "COMMITMENT_PERIOD",
        "COMMITMENT_VAL", "SB_FLAG", "SB_QTY", "SB_START_TS", "SB_END_TS", "DQ_FLAG",
        "DQ_QTY", "DQ_START_TS", "DQ_END_TS", "GP_FLAG", "GP_QTY", "GP_START_TS",
        "GP_END_TS", "GP_TYPE", "QTY", "STATUS", "LAST_RENEWAL_TIME", "LAST_OPERATION_TIME",
        "BUNDLE_NAME", "AUTO_RENEWAL_FLAG", "PAYMENT_MODE", "ASSIGNMENT_KEY",
        "TECHNICAL_RES_ID", "ITEM_GUID", "HEADER_GUID", "PARENT_GUID", "PROCESS_ID",
        "SOLD_TO_PARTY", "POSTING_DATE", "ZONE_ID", "REVERSAL_FLAG", "REVERSAL_ID",
        "REVERSAL_TYPE", "BP_CHANGE_FLAG", "BP_CHANGE_TO", "GFP_COUNT", "REMARKS",
        "EL_TRANSACTION_ID", "MAINT_COM_COUNT", "QUOTA_TYPE", "QUOTA_QTY", "QUOTA_FLAG",
        "QUOTA_START_TS", "PRICING_STATUS", "SALES_TYPE", "QUANTITY", "TOTAL_AMT",
        "INST_DUE_DATE", "WAL_REFUND_FLAG", "IS_PAUSE", "PAY_MODE_AF", "IS_SUSPEND",
        "LAST_SUSPEND_TS", "NXT_MAIN_COMM_TS", "LAST_MAIN_COMM_TS", "LAST_REACTIVATION_TS",
        "ZZ_DURATION_UOM", "ZZ_DURATION_DUR", "ZZEL_RENEW_FLAG", "ZZ_AAA_RENEW", "PAYMENT_TYPE",
    ],
    "ZEL_CS_OFFERS_MT": [
        "MANDT", "ORDER_ID", "CON_ID", "APPLIED_OFFER_PURCHASE_TYPE", "OFFER_ID", "MATNR",
        "OFFER_APPLIED_START_DATE", "OFFER_APPLIED_END_DATE", "OFFER_DURATION_UOM",
        "OFFER_DURATION_VALUE", "OFFER_CHARACTERISTICS", "OFFER_CHARACTERISTICS_VALUE",
        "REMAINING_MONTH", "ACTUAL_REMAINING_MONTH", "STATUS", "CREATE_TS", "UPDATE_TS", "ERROR_MSG",
    ],
    "ZEL_USERNAME": ["MANDT", "TECH_RES_ID", "CREATE_TS", "EXPIRED_TS"],
    "ZEL_PYMNT": ["MANDT", "DOCUMENT_NO", "INV_NO", "BPCODE", "AMOUNT", "PROCESS", "STATUS"],
    "ZEL_CM_REQ_AUDIT": [
        "MANDT", "WF_START_TS", "WF_INSTANCE_ID", "WF_INSTANCE_NAME", "CONTEXT_ID",
        "HTTP_METHOD", "API_NAME", "CM_IN_1", "CM_IN_2", "CM_IN_3", "REQUEST_TS", "RESPONSE_TS",
        "CM_OUTPUT", "CC_INPUT_1", "CC_INPUT_2", "CC_INPUT_3", "CC_OUT_1", "CC_OUT_2",
        "RFC_IN_1", "RFC_IN_2", "RFC_IN_3", "RFC_OUT_1", "RFC_OUT_2", "CM_ERROR", "CC_ERROR",
        "RFC_ERROR", "BP_ID", "CREATE_DT",
    ],
}

TABLE_CONFIG: Dict[str, Dict] = {
    "ZEL_EVENT_RAW":    {"key_cols": ["MANDT", "EVENT_ID", "EVENT_DATE", "CUST_ID", "CON_ID"], "order": '"EVENT_DATE" DESC, "EVENT_TIME" DESC'},
    "ZEL_ORDERS":       {"key_cols": ["MANDT", "OBJECT_ID", "CONTRACT_ID"],                    "order": '"CREATED_AT_H" DESC'},
    "ZEL_CS_MASTER":    {"key_cols": ["MANDT", "VTREF", "PLAN_CODE", "PLAN_START_DT", "SOLD_TO_PARTY", "STATUS"], "order": '"PLAN_START_DT" DESC'},
    "ZEL_CS_OFFERS_MT": {"key_cols": ["MANDT", "ORDER_ID", "CON_ID"],                          "order": '"CREATE_TS" DESC'},
    "ZEL_USERNAME":     {"key_cols": ["MANDT", "TECH_RES_ID"],                                 "order": '"CREATE_TS" DESC'},
    "ZEL_PYMNT":        {"key_cols": ["MANDT", "DOCUMENT_NO", "BPCODE"],                       "order": '"DOCUMENT_NO" DESC'},
    "ZEL_CM_REQ_AUDIT": {"key_cols": ["MANDT", "WF_INSTANCE_ID", "REQUEST_TS"],               "order": '"REQUEST_TS" DESC'},
}

# Priority column order for search dropdowns
PRIORITY_COLS = ["CUST_ID", "CON_ID", "CONTRACTOR_ID", "CONTRACT_ID", "VTREF",
                 "TECH_RES_ID", "BP_ID", "BPCODE", "STATUS", "OBJECT_ID", "DOCUMENT_NO"]

ALLOWED_TABLES = set(TABLE_COLUMNS.keys())
ALL_TABLES = list(TABLE_COLUMNS.keys())


# ── Schemas ───────────────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    table_name: str = "ZEL_EVENT_RAW"
    column_name: str
    search_term: str
    exact_match: bool = False
    limit: int = 50


class ChainSearchRequest(BaseModel):
    search_by: str = "cust_id"  # "cust_id" or "con_id"
    input_val: str
    cust_id: Optional[str] = None  # legacy alias
    limit: int = 50


# ── Helpers ───────────────────────────────────────────────────────────────────

def sanitize_col(col: str) -> str:
    return "".join(c for c in str(col) if c.isalnum() or c == "_").upper()


def pad_id(term: str, col: str) -> str:
    """Auto-pad numeric input for SAP ID fields."""
    if not term or not str(term).isdigit():
        return term
    col_up = str(col).upper()
    if col_up in ("CUST_ID", "CUSTID"):
        return str(term).strip().zfill(10)
    if col_up in ("CON_ID", "CONTRACT_ID", "VTREF", "CONID", "CONTRACTID"):
        return str(term).strip().zfill(20)
    return term


def build_select(table: str) -> str:
    cols = TABLE_COLUMNS.get(table)
    if not cols:
        return f'SELECT * FROM "{SCHEMA}"."{table}"'
    col_sql = ", ".join(f'"{c}"' for c in cols)
    return f'SELECT {col_sql} FROM "{SCHEMA}"."{table}"'


def rows_to_dicts(rows, table: str) -> List[Dict]:
    """Convert HANA cursor rows to list of dicts, keyed by TABLE_COLUMNS order.
    
    hdbcli cursor.fetchall() returns list of tuples. We map them positionally
    against TABLE_COLUMNS since we SELECT in that exact order.
    """
    if not rows:
        return []
    defined_cols = TABLE_COLUMNS.get(table)
    result = []
    for row in rows:
        processed: Dict = {}
        # hdbcli rows are tuples (most common case)
        if isinstance(row, (list, tuple)):
            if defined_cols:
                for i, c in enumerate(defined_cols):
                    processed[c] = _serialize_val(row[i]) if i < len(row) else None
            else:
                for i, v in enumerate(row):
                    processed[f"col_{i}"] = _serialize_val(v)
        elif hasattr(row, 'items'):
            # dict-like (some DB wrappers)
            for k, v in row.items():
                processed[k.upper()] = _serialize_val(v)
            if defined_cols:
                processed = {c: processed.get(c) for c in defined_cols}
        elif hasattr(row, '__iter__'):
            # Iterable but not list/tuple — try positional
            vals = list(row)
            if defined_cols:
                for i, c in enumerate(defined_cols):
                    processed[c] = _serialize_val(vals[i]) if i < len(vals) else None
            else:
                for i, v in enumerate(vals):
                    processed[f"col_{i}"] = _serialize_val(v)
        else:
            # Fallback: convert to string
            processed["_raw"] = str(row)
        result.append(processed)
    return result


def _serialize_val(v: Any) -> Any:
    """Convert non-JSON-serializable types."""
    if isinstance(v, (bytes, memoryview)):
        try:
            return v.hex().upper() if hasattr(v, 'hex') else bytes(v).hex().upper()
        except Exception:
            return str(v)
    if isinstance(v, (datetime.date, datetime.time, datetime.datetime)):
        return str(v)
    return v


def prioritize_cols(cols: List[str]) -> List[str]:
    priority = [c for c in PRIORITY_COLS if c in cols]
    rest = [c for c in cols if c not in PRIORITY_COLS]
    return priority + rest


def _run_query(sql: str, params: list, env_name: str = "QAS") -> List:
    """Execute a synchronous HANA query and return rows."""
    conn = _get_connection(env_name)
    if conn is None:
        raise RuntimeError("HANA not available (hdbcli not installed or connection failed)")
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        try:
            conn.close()
        except Exception:
            pass


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/tables")
async def get_tables(environment: str = Query("QAS")):
    """Return available tables with column metadata."""
    result = []
    for table in ALL_TABLES:
        cfg = TABLE_CONFIG[table]
        cols = TABLE_COLUMNS[table]
        result.append({
            "table": table,
            "display_name": table.replace("ZEL_", "").replace("_", " ").title(),
            "columns": cols,
            "search_cols": prioritize_cols(cols),
            "key_cols": cfg["key_cols"],
        })
    return {"tables": result, "hana_available": HANA_AVAILABLE}


@router.get("/columns")
async def get_columns(table: str = Query("ZEL_EVENT_RAW")):
    """Return columns for a specific table."""
    table = table.upper()
    if table not in ALLOWED_TABLES:
        raise HTTPException(400, f"Unknown table: {table}")
    cols = TABLE_COLUMNS.get(table, [])
    return {
        "columns": prioritize_cols(cols),
        "key_cols": TABLE_CONFIG[table]["key_cols"],
        "all_columns": cols,
    }


@router.post("/search")
async def search_table(body: SearchRequest, environment: str = Query("QAS")):
    """Search a single HANA table by column value."""
    table = sanitize_col(body.table_name)
    column_name = sanitize_col(body.column_name)
    search_term = body.search_term
    exact_match = body.exact_match
    limit_val = min(body.limit, 2000)

    if table not in ALLOWED_TABLES:
        raise HTTPException(400, f"Unknown table: {table}")
    if not column_name or not search_term:
        raise HTTPException(400, "Missing column_name or search_term")

    if not HANA_AVAILABLE:
        raise HTTPException(503, "HANA not available — hdbcli not installed")

    cfg = TABLE_CONFIG[table]
    select_sql = build_select(table)

    if exact_match:
        search_term = pad_id(search_term, column_name)
        sql = f'{select_sql} WHERE "{column_name}" = ? ORDER BY {cfg["order"]} LIMIT ?'
        params = [search_term, limit_val]
    else:
        sql = f'{select_sql} WHERE "{column_name}" LIKE ? ORDER BY {cfg["order"]} LIMIT ?'
        params = [f"%{search_term}%", limit_val]

    try:
        import asyncio
        rows = await asyncio.to_thread(_run_query, sql, params, environment)
        data = rows_to_dicts(rows, table)
        return {"data": data, "columns": TABLE_COLUMNS.get(table, []), "table": table, "count": len(data)}
    except Exception as e:
        logger.error(f"Search error on {table}: {e}")
        raise HTTPException(500, str(e))


@router.post("/chain-search")
async def chain_search(body: ChainSearchRequest, environment: str = Query("QAS")):
    """
    Chain search across ZEL_EVENT_RAW, ZEL_ORDERS, ZEL_CS_MASTER.
    
    - search_by='cust_id': lookup EVENT_RAW by CUST_ID → resolve CON_ID → query ORDERS + CS_MASTER
    - search_by='con_id': directly query all 3 tables by contract ID
    """
    if not HANA_AVAILABLE:
        raise HTTPException(503, "HANA not available — hdbcli not installed")

    import asyncio

    search_by = str(body.search_by or "cust_id").lower()
    input_val = str(body.input_val or body.cust_id or "").strip()
    limit_val = min(body.limit, 500)

    if not input_val:
        raise HTTPException(400, "Missing input value (input_val)")

    # Pad IDs
    if search_by == "cust_id":
        input_val = pad_id(input_val, "CUST_ID")
    else:
        input_val = pad_id(input_val, "CON_ID")

    er_rows, or_rows, cs_rows = [], [], []
    er_error, or_error, cs_error = None, None, None
    con_id = None
    conflict = False
    all_con_ids: List[str] = []
    majority_pct = None

    if search_by == "con_id":
        con_id = input_val

        try:
            sql = f'{build_select("ZEL_EVENT_RAW")} WHERE "CON_ID" = ? ORDER BY "EVENT_DATE" DESC LIMIT ?'
            rows = await asyncio.to_thread(_run_query, sql, [con_id, limit_val], environment)
            er_rows = rows_to_dicts(rows, "ZEL_EVENT_RAW")
        except Exception as e:
            er_error = str(e)

        try:
            sql = f'{build_select("ZEL_ORDERS")} WHERE "CONTRACT_ID" LIKE ? ORDER BY "CREATED_AT_H" DESC LIMIT ?'
            rows = await asyncio.to_thread(_run_query, sql, [f"%{con_id}", limit_val], environment)
            or_rows = rows_to_dicts(rows, "ZEL_ORDERS")
        except Exception as e:
            or_error = str(e)

        try:
            sql = f'{build_select("ZEL_CS_MASTER")} WHERE "VTREF" LIKE ? ORDER BY "PLAN_START_DT" DESC LIMIT ?'
            rows = await asyncio.to_thread(_run_query, sql, [f"%{con_id}", limit_val], environment)
            cs_rows = rows_to_dicts(rows, "ZEL_CS_MASTER")
        except Exception as e:
            cs_error = str(e)

    else:
        # Search by CUST_ID
        try:
            sql = (f'{build_select("ZEL_EVENT_RAW")} WHERE "CUST_ID" = ? '
                   f'ORDER BY "EVENT_DATE" DESC, "EVENT_TIME" DESC LIMIT ?')
            rows = await asyncio.to_thread(_run_query, sql, [input_val, limit_val], environment)
            er_rows = rows_to_dicts(rows, "ZEL_EVENT_RAW")
        except Exception as e:
            er_error = str(e)
            return {
                "search_by": search_by, "input_val": input_val,
                "con_id": None, "con_id_conflict": False, "all_con_ids": [], "majority_pct": None,
                "event_raw": {"data": [], "columns": TABLE_COLUMNS["ZEL_EVENT_RAW"], "error": str(e)},
                "orders":    {"data": [], "columns": TABLE_COLUMNS["ZEL_ORDERS"], "error": None},
                "cs_master": {"data": [], "columns": TABLE_COLUMNS["ZEL_CS_MASTER"], "error": None},
            }

        # Resolve CON_ID from EVENT_RAW results
        c_ids = [str(r.get("CON_ID", "")).strip() for r in er_rows if r.get("CON_ID")]
        all_con_ids = list(dict.fromkeys(c_ids))  # unique, order-preserved
        conflict = len(all_con_ids) > 1
        if c_ids:
            counter = Counter(c_ids)
            con_id, majority_count = counter.most_common(1)[0]
            majority_pct = round(majority_count / len(c_ids) * 100)

        if con_id:
            try:
                sql = f'{build_select("ZEL_ORDERS")} WHERE "CONTRACT_ID" LIKE ? ORDER BY "CREATED_AT_H" DESC LIMIT ?'
                rows = await asyncio.to_thread(_run_query, sql, [f"%{con_id}", limit_val], environment)
                or_rows = rows_to_dicts(rows, "ZEL_ORDERS")
            except Exception as e:
                or_error = str(e)

            try:
                sql = f'{build_select("ZEL_CS_MASTER")} WHERE "VTREF" LIKE ? ORDER BY "PLAN_START_DT" DESC LIMIT ?'
                rows = await asyncio.to_thread(_run_query, sql, [f"%{con_id}", limit_val], environment)
                cs_rows = rows_to_dicts(rows, "ZEL_CS_MASTER")
            except Exception as e:
                cs_error = str(e)

    return {
        "search_by": search_by,
        "input_val": input_val,
        "con_id": con_id,
        "con_id_conflict": conflict,
        "all_con_ids": all_con_ids,
        "majority_pct": majority_pct,
        "event_raw":  {"data": er_rows, "columns": TABLE_COLUMNS["ZEL_EVENT_RAW"], "error": er_error, "count": len(er_rows)},
        "orders":     {"data": or_rows, "columns": TABLE_COLUMNS["ZEL_ORDERS"],    "error": or_error, "count": len(or_rows)},
        "cs_master":  {"data": cs_rows, "columns": TABLE_COLUMNS["ZEL_CS_MASTER"], "error": cs_error, "count": len(cs_rows)},
    }
