"""
app/core/hana_client.py
=======================
SAP HANA client via hdbcli.
Queries actual_contract_id from ZEL_EVENT_RAW after PLAN_PURCHASE.

Environment-aware: DEV and QAS have separate HANA databases.

  DEV  → 10.4.4.125 : 30041  (S4DREAD  / P@ssw0rd#1)
  QAS  → 10.4.14.4  : 30515  (S4QREAD  / P@ssw0rd)

Falls back gracefully if hdbcli is not installed (mock mode).
"""

import asyncio
from typing import Optional
from loguru import logger


HANA_AVAILABLE = False
try:
    from hdbcli import dbapi
    HANA_AVAILABLE = True
    logger.info("[HANA] hdbcli loaded — HANA integration active")
except ImportError:
    logger.warning("[HANA] hdbcli not installed — HANA queries will return None (mock mode)")


def _get_connection(env_name: str):
    """
    Create a synchronous HANA connection for the given environment.
    Reads credentials from the per-environment EnvConfig.
    """
    if not HANA_AVAILABLE:
        return None

    from app.config import get_env_config
    cfg = get_env_config(env_name)

    logger.debug(
        f"[HANA] Connecting to {cfg.hana_address}:{cfg.hana_port} "
        f"as {cfg.hana_user} (env={env_name})"
    )

    conn = dbapi.connect(
        address=cfg.hana_address,
        port=cfg.hana_port,
        user=cfg.hana_user,
        password=cfg.hana_password,
    )
    return conn


def _query_actual_contract_sync(uid: str, env_name: str, limit: int = 1) -> Optional[str]:
    """
    Synchronous HANA query for actual contract ID after PLAN_PURCHASE.
    Pads uid to 10 digits as required by CUST_ID format in ZEL_EVENT_RAW.

    Strategy:
      1. Try exact match: CUST_ID = '0001234567'
      2. Fall back to LIKE: CUST_ID LIKE '%0001234567' (handles leading-zero variants)

    Example query (QAS):
      SELECT CON_ID FROM SAPHANADB.ZEL_EVENT_RAW
      WHERE EVENT_TYPE='PLAN_PURCHASE' AND CUST_ID = '0001234567'
      ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT 1
    """
    from app.config import get_env_config
    cfg = get_env_config(env_name)

    padded = str(uid).zfill(10)

    # Try exact match first (more reliable)
    query_exact = (
        f"SELECT CON_ID FROM {cfg.hana_schema}.ZEL_EVENT_RAW "
        f"WHERE EVENT_TYPE='PLAN_PURCHASE' AND CUST_ID = '{padded}' "
        f"ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT {limit}"
    )
    # Fallback: LIKE match (catches any leading-zero format variations)
    query_like = (
        f"SELECT CON_ID FROM {cfg.hana_schema}.ZEL_EVENT_RAW "
        f"WHERE EVENT_TYPE='PLAN_PURCHASE' AND CUST_ID LIKE '%{padded}' "
        f"ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT {limit}"
    )
    logger.debug(f"[HANA:{env_name}] Querying for uid={uid} (padded={padded})")

    conn = _get_connection(env_name)
    if conn is None:
        return None

    try:
        cursor = conn.cursor()

        # Try exact match
        cursor.execute(query_exact)
        rows = cursor.fetchall()

        # Fall back to LIKE if exact match returned nothing
        if not rows:
            logger.debug(f"[HANA:{env_name}] Exact match returned no rows, trying LIKE for uid={uid}")
            cursor.execute(query_like)
            rows = cursor.fetchall()

        # Fall back to ZEL_ORDERS if ZEL_EVENT_RAW yielded no matches
        if not rows:
            logger.debug(f"[HANA:{env_name}] ZEL_EVENT_RAW returned no rows, trying ZEL_ORDERS for uid={uid}")
            query_orders = (
                f"SELECT CONTRACT_ID FROM {cfg.hana_schema}.ZEL_ORDERS "
                f"WHERE REQ_TYPE='PLAN_PURCHASE' AND PAYMENT_BP = '{padded}' AND PROC_STATUS = 'CO' "
                f"ORDER BY CREATED_AT_H DESC LIMIT {limit}"
            )
            cursor.execute(query_orders)
            rows = cursor.fetchall()

            if not rows:
                query_orders_like = (
                    f"SELECT CONTRACT_ID FROM {cfg.hana_schema}.ZEL_ORDERS "
                    f"WHERE REQ_TYPE='PLAN_PURCHASE' AND PAYMENT_BP LIKE '%{padded}' AND PROC_STATUS = 'CO' "
                    f"ORDER BY CREATED_AT_H DESC LIMIT {limit}"
                )
                cursor.execute(query_orders_like)
                rows = cursor.fetchall()

        if rows:
            con_id = str(rows[0][0]).strip()
            logger.info(f"[HANA:{env_name}] ✅ CON_ID={con_id} for uid={uid}")
            return con_id
        else:
            logger.warning(f"[HANA:{env_name}] No CON_ID found for uid={uid} (padded={padded})")
            return None
    except Exception as e:
        logger.error(f"[HANA:{env_name}] Query error for uid={uid}: {e}")
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass


async def get_actual_contract(
    uid: str,
    env_name: str = "QAS",
    max_retries: int = 6,
    retry_interval: int = 30,
) -> Optional[str]:
    """
    Async wrapper — polls HANA until actual_contract_id appears.
    Retries every retry_interval seconds, up to max_retries times.

    Called after PLAN_PURCHASE step (actual contract takes time to generate in SAP).
    """
    if not HANA_AVAILABLE:
        logger.debug(f"[HANA:{env_name}] HANA client mock/unavailable, skipping polling for uid={uid}")
        return None

    if env_name.upper() == "DEV":
        logger.info(f"[HANA:{env_name}] Reducing max_retries to 1 for DEV environment")
        max_retries = 1

    for attempt in range(1, max_retries + 1):
        logger.debug(f"[HANA:{env_name}] Polling attempt {attempt}/{max_retries} for uid={uid}")
        result = await asyncio.to_thread(_query_actual_contract_sync, uid, env_name)
        if result:
            return result
        if attempt < max_retries:
            logger.info(
                f"[HANA:{env_name}] Contract not ready for uid={uid}, "
                f"retrying in {retry_interval}s (attempt {attempt}/{max_retries})"
            )
            await asyncio.sleep(retry_interval)

    logger.error(f"[HANA:{env_name}] ❌ Could not fetch actual_contract_id for uid={uid} after {max_retries} attempts")
    return None



async def get_actual_contracts_batch(
    uids: list[str],
    env_name: str = "QAS",
    max_retries: int = 6,
    retry_interval: int = 30,
) -> dict[str, Optional[str]]:
    """
    Fetch actual contracts for a batch of UIDs concurrently.
    Returns dict: {uid -> contract_id or None}
    """
    tasks = [
        get_actual_contract(uid, env_name, max_retries, retry_interval)
        for uid in uids
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return {
        uid: (r if not isinstance(r, Exception) else None)
        for uid, r in zip(uids, results)
    }
