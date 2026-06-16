import hdbcli.dbapi as dbapi
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckCustIDRange")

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
    cursor.execute("SELECT DISTINCT SUBSTRING(CUST_ID, 1, 1), SUBSTRING(CUST_ID, 1, 3), COUNT(*) FROM SAPHANADB.ZEL_EVENT_RAW GROUP BY SUBSTRING(CUST_ID, 1, 1), SUBSTRING(CUST_ID, 1, 3) LIMIT 20")
    rows = cursor.fetchall()
    logger.info(f"Unique CUST_ID prefixes: {rows}")
    conn.close()
except Exception as e:
    logger.exception(f"Connection failed: {e}")
