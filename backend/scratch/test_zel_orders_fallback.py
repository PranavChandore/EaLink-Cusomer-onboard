from app.core.hana_client import _get_connection
from loguru import logger

def test_fallback():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()
    padded = "0749213454"
    query = (
        f"SELECT CONTRACT_ID FROM SAPHANADB.ZEL_ORDERS "
        f"WHERE REQ_TYPE='PLAN_PURCHASE' AND PAYMENT_BP = '{padded}' AND PROC_STATUS = 'CO' "
        f"ORDER BY CREATED_AT_H DESC LIMIT 1"
    )
    
    try:
        cursor.execute(query)
        rows = cursor.fetchall()
        if rows:
            con_id = str(rows[0][0]).strip()
            logger.info(f"Fallback SUCCESS: CON_ID = {con_id}")
        else:
            logger.warning("Fallback returned no rows")
    except Exception as e:
        logger.error(f"Fallback query error: {e}")

    conn.close()

if __name__ == "__main__":
    test_fallback()
