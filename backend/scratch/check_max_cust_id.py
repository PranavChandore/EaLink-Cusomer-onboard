import hdbcli.dbapi as dbapi
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckMaxCustID")

from app.config import ENVIRONMENTS

cfg = ENVIRONMENTS['DEV']

try:
    conn = dbapi.connect(
        address=cfg.hana_address,
        port=cfg.hana_port,
        user=cfg.hana_user,
        password=cfg.hana_password
    )
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(TO_INT(CUST_ID)) FROM SAPHANADB.ZEL_EVENT_RAW WHERE CUST_ID IS NOT NULL AND CUST_ID != '' AND UPPER(CUST_ID) NOT LIKE '%[A-Z]%'")
    rows = cursor.fetchall()
    logger.info(f"Max CUST_ID as INT in DEV: {rows}")
    conn.close()
except Exception as e:
    logger.exception(f"Connection failed: {e}")
