from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    # 1. Distinct Event Types
    try:
        cursor.execute("SELECT DISTINCT EVENT_TYPE FROM SAPHANADB.ZEL_EVENT_RAW")
        rows = cursor.fetchall()
        logger.info(f"Distinct EVENT_TYPEs in DEV: {[r[0] for r in rows]}")
    except Exception as e:
        logger.error(f"Error querying distinct EVENT_TYPEs: {e}")

    # 2. Get some recent rows
    try:
        cursor.execute("SELECT EVENT_TYPE, CUST_ID, CON_ID, EVENT_DATE, EVENT_TIME FROM SAPHANADB.ZEL_EVENT_RAW ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT 10")
        rows = cursor.fetchall()
        logger.info("Recent 10 rows in ZEL_EVENT_RAW (DEV):")
        for r in rows:
            logger.info(f"EVENT_TYPE={r[0]}, CUST_ID={r[1]}, CON_ID={r[2]}, DATE={r[3]}, TIME={r[4]}")
    except Exception as e:
        logger.error(f"Error querying recent rows: {e}")

    # 3. Check if there are any events for the customer ID (e.g. without padding, or just check CUST_ID values)
    # Let's check a few customer IDs to see how they look in DEV HANA
    try:
        cursor.execute("SELECT CUST_ID, COUNT(*) FROM SAPHANADB.ZEL_EVENT_RAW GROUP BY CUST_ID LIMIT 10")
        rows = cursor.fetchall()
        logger.info("Sample CUST_ID counts:")
        for r in rows:
            logger.info(f"CUST_ID={r[0]}, count={r[1]}")
    except Exception as e:
        logger.error(f"Error querying CUST_ID counts: {e}")

    # 4. Check ZEL_ORDERS table
    try:
        cursor.execute("SELECT * FROM SAPHANADB.ZEL_ORDERS LIMIT 5")
        rows = cursor.fetchall()
        logger.info(f"Sample ZEL_ORDERS rows: {rows}")
    except Exception as e:
        logger.error(f"Error querying ZEL_ORDERS: {e}")

    conn.close()

if __name__ == "__main__":
    investigate()
