from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    # Query recent 10 rows in ZEL_ORDERS to see the values and CONTRACT_ID formats
    try:
        cursor.execute("SELECT CONTRACT_ID, OBJECT_ID, REQ_TYPE, PROC_STATUS FROM SAPHANADB.ZEL_ORDERS ORDER BY CREATED_AT_H DESC LIMIT 10")
        rows = cursor.fetchall()
        logger.info("Recent 10 rows in ZEL_ORDERS (DEV):")
        for r in rows:
            logger.info(f"  CONTRACT_ID={r[0]}, OBJECT_ID={r[1]}, REQ_TYPE={r[2]}, PROC_STATUS={r[3]}")
    except Exception as e:
        logger.error(f"Error querying ZEL_ORDERS: {e}")

    # Let's search ZEL_ORDERS for contract ending in 61417 or 61418
    try:
        cursor.execute("SELECT CONTRACT_ID, OBJECT_ID, REQ_TYPE, PROC_STATUS FROM SAPHANADB.ZEL_ORDERS WHERE CONTRACT_ID LIKE '%61417' OR CONTRACT_ID LIKE '%61418'")
        rows = cursor.fetchall()
        logger.info(f"Like match rows in ZEL_ORDERS (DEV): {rows}")
    except Exception as e:
        logger.error(f"Error querying like matches: {e}")

    conn.close()

if __name__ == "__main__":
    investigate()
