from app.core.hana_client import _get_connection
from loguru import logger

def investigate():
    conn = _get_connection("DEV")
    if not conn:
        logger.error("Could not connect to DEV HANA")
        return

    cursor = conn.cursor()

    try:
        # Get column names in order
        cursor.execute("SELECT COLUMN_NAME FROM SYS.TABLE_COLUMNS WHERE SCHEMA_NAME = 'SAPHANADB' AND TABLE_NAME = 'ZEL_ORDERS' ORDER BY POSITION")
        cols = [r[0] for r in cursor.fetchall()]
        
        cursor.execute("SELECT * FROM SAPHANADB.ZEL_ORDERS WHERE CONTRACT_ID = '00000000000000061420'")
        row = cursor.fetchone()
        
        logger.info("Row values mapped to column names:")
        for col_name, val in zip(cols, row):
            logger.info(f"  {col_name} = {val} ({type(val).__name__})")
            
    except Exception as e:
        logger.error(f"Error: {e}")

    conn.close()

if __name__ == "__main__":
    investigate()
