import asyncio
import sys
from loguru import logger
from app.core.hana_client import _query_actual_contract_sync, _get_connection

def test_hana():
    logger.info("Testing DEV HANA connection...")
    try:
        conn = _get_connection("DEV")
        if conn is None:
            logger.error("Connection returned None (HANA_AVAILABLE is False?)")
            return
        logger.info("Successfully connected to DEV HANA!")
        conn.close()
    except Exception as e:
        logger.exception(f"Failed to connect to DEV HANA: {e}")

    logger.info("Testing QAS HANA connection...")
    try:
        conn = _get_connection("QAS")
        if conn is None:
            logger.error("Connection returned None")
            return
        logger.info("Successfully connected to QAS HANA!")
        conn.close()
    except Exception as e:
        logger.exception(f"Failed to connect to QAS HANA: {e}")

    logger.info("Testing query on DEV for uid 739033919...")
    res_dev = _query_actual_contract_sync("739033919", "DEV")
    logger.info(f"DEV result: {res_dev}")

    logger.info("Testing query on QAS for uid 716554918...")
    res_qas = _query_actual_contract_sync("716554918", "QAS")
    logger.info(f"QAS result: {res_qas}")

if __name__ == "__main__":
    test_hana()
