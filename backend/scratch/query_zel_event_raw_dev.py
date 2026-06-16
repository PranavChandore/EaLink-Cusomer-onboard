from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    # Query all events in ZEL_EVENT_RAW for customer '0777989256'
    try:
        cursor.execute("SELECT EVENT_TYPE, CUST_ID, CON_ID, EVENT_DATE, EVENT_TIME FROM SAPHANADB.ZEL_EVENT_RAW WHERE CUST_ID = '0777989256'")
        rows = cursor.fetchall()
        logger.info(f"Events for '0777989256': {rows}")
    except Exception as e:
        logger.error(f"Error querying ZEL_EVENT_RAW: {e}")

    # Let's search by contract ID in ZEL_ORDERS to see if there is any row matching 61419, 61420, 61421
    # and what customer ID is stored in that row!
    # Wait, what are the columns in ZEL_ORDERS? We saw PAYMENT_BP, WALLET_ID, etc.
    # Let's select all columns for CONTRACT_ID = '00000000000000061420'
    try:
        cursor.execute("SELECT * FROM SAPHANADB.ZEL_ORDERS WHERE CONTRACT_ID = '00000000000000061420'")
        row = cursor.fetchone()
        logger.info(f"ZEL_ORDERS row for 61420: {row}")
    except Exception as e:
        logger.error(f"Error querying ZEL_ORDERS: {e}")

    conn.close()

if __name__ == "__main__":
    investigate()
