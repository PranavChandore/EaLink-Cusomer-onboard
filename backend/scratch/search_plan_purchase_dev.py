from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    # 1. Check QAS recent rows
    conn_qas = _get_connection("QAS")
    if conn_qas:
        cursor = conn_qas.cursor()
        try:
            cursor.execute("SELECT EVENT_TYPE, CUST_ID, CON_ID, EVENT_DATE, EVENT_TIME FROM SAPHANADB.ZEL_EVENT_RAW ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT 15")
            rows = cursor.fetchall()
            logger.info("Recent 15 rows in ZEL_EVENT_RAW (QAS):")
            for r in rows:
                logger.info(f"EVENT_TYPE={r[0]}, CUST_ID={r[1]}, CON_ID={r[2]}, DATE={r[3]}, TIME={r[4]}")
        except Exception as e:
            logger.error(f"Error querying QAS: {e}")
        conn_qas.close()

    # 2. Check if DEV has any PLAN_PURCHASE events at all
    conn_dev = _get_connection("DEV")
    if conn_dev:
        cursor = conn_dev.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM SAPHANADB.ZEL_EVENT_RAW WHERE EVENT_TYPE='PLAN_PURCHASE'")
            count = cursor.fetchone()[0]
            logger.info(f"Number of PLAN_PURCHASE events in DEV HANA: {count}")
            
            if count > 0:
                cursor.execute("SELECT EVENT_TYPE, CUST_ID, CON_ID, EVENT_DATE, EVENT_TIME FROM SAPHANADB.ZEL_EVENT_RAW WHERE EVENT_TYPE='PLAN_PURCHASE' ORDER BY EVENT_DATE DESC, EVENT_TIME DESC LIMIT 5")
                rows = cursor.fetchall()
                logger.info("Recent 5 PLAN_PURCHASE rows in DEV HANA:")
                for r in rows:
                    logger.info(f"EVENT_TYPE={r[0]}, CUST_ID={r[1]}, CON_ID={r[2]}, DATE={r[3]}, TIME={r[4]}")
        except Exception as e:
            logger.error(f"Error querying PLAN_PURCHASE in DEV: {e}")
        conn_dev.close()

if __name__ == "__main__":
    investigate()
