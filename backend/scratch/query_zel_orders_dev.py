from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    # 1. Query columns of ZEL_ORDERS from metadata
    try:
        cursor.execute("SELECT COLUMN_NAME, DATA_TYPE_NAME FROM SYS.TABLE_COLUMNS WHERE SCHEMA_NAME = 'SAPHANADB' AND TABLE_NAME = 'ZEL_ORDERS'")
        cols = cursor.fetchall()
        logger.info("ZEL_ORDERS columns:")
        for col in cols:
            logger.info(f"  {col[0]}: {col[1]}")
    except Exception as e:
        logger.error(f"Error querying ZEL_ORDERS metadata: {e}")

    # 2. Query some recent ZEL_ORDERS where CONTRACT_ID is not empty/null
    try:
        cursor.execute("SELECT * FROM SAPHANADB.ZEL_ORDERS WHERE CONTRACT_ID IN ('00000000000000061416', '00000000000000061417', '00000000000000061418')")
        rows = cursor.fetchall()
        logger.info(f"Found {len(rows)} matching rows in ZEL_ORDERS:")
        for r in rows:
            logger.info(f"  Row: {r}")
    except Exception as e:
        logger.error(f"Error querying ZEL_ORDERS data: {e}")

    # 3. Query all rows in ZEL_ORDERS for customer 777989256
    try:
        # Since we don't know the exact column name for customer ID, we'll check columns first
        pass
    except Exception as e:
        pass

    conn.close()

if __name__ == "__main__":
    investigate()
