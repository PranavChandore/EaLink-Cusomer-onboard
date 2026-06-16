from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    # Query by CON_ID to see all events written for these contract IDs in DEV HANA
    contract_ids = ["00000000000000061416", "00000000000000061417", "00000000000000061418"]
    for cid in contract_ids:
        try:
            cursor.execute(
                f"SELECT EVENT_TYPE, CUST_ID, CON_ID, EVENT_DATE, EVENT_TIME FROM SAPHANADB.ZEL_EVENT_RAW WHERE CON_ID = '{cid}'"
            )
            rows = cursor.fetchall()
            logger.info(f"Events for CON_ID {cid}:")
            for r in rows:
                logger.info(f"  EVENT_TYPE={r[0]}, CUST_ID={r[1]}, CON_ID={r[2]}, DATE={r[3]}, TIME={r[4]}")
        except Exception as e:
            logger.error(f"Error querying CON_ID {cid}: {e}")

    # Let's also query ZEL_ORDERS to see what orders exist for these contract IDs
    for cid in contract_ids:
        try:
            cursor.execute(
                f"SELECT ORDER_ID, STATUS, ORDER_TYPE, CONTRACT_ID FROM SAPHANADB.ZEL_ORDERS WHERE CONTRACT_ID = '{cid}'"
            )
            rows = cursor.fetchall()
            logger.info(f"Orders for CONTRACT_ID {cid}:")
            for r in rows:
                logger.info(f"  ORDER_ID={r[0]}, STATUS={r[1]}, ORDER_TYPE={r[2]}, CONTRACT_ID={r[3]}")
        except Exception as e:
            logger.error(f"Error querying orders for CONTRACT_ID {cid}: {e}")

    conn.close()

if __name__ == "__main__":
    investigate()
