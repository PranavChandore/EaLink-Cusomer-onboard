import asyncio
import logging
from sqlalchemy import select
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckTopupFail")

import app.database
from app.models.execution import ExecutionLog

async def main():
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID('6072d77d-4f2f-4eb1-9a56-a038398bfc53'))
        )
        logs = result.scalars().all()
        logger.info(f"Found {len(logs)} logs:")
        for log in logs:
             logger.info(f"Log: customer={log.customer_uid}, operation={log.operation}, status={log.status}, code={log.status_code}, error={log.error_message}, resp={log.response_payload}")

if __name__ == "__main__":
    asyncio.run(main())
