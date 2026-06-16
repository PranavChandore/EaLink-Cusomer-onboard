import hdbcli.dbapi as dbapi
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckDevCurrency")

from app.config import ENVIRONMENTS

cfg = ENVIRONMENTS['DEV']
logger.info(f"Connecting to DEV HANA: {cfg.hana_address}:{cfg.hana_port} as {cfg.hana_user}")

try:
    conn = dbapi.connect(
        address=cfg.hana_address,
        port=cfg.hana_port,
        user=cfg.hana_user,
        password=cfg.hana_password
    )
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT CURR FROM SAPHANADB.ZEL_EVENT_RAW LIMIT 10")
    rows = cursor.fetchall()
    logger.info(f"Distinct currencies in DEV: {rows}")
    conn.close()
except Exception as e:
    logger.exception(f"Connection failed: {e}")
