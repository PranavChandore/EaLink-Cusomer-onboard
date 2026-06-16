import asyncio
import logging
from sqlalchemy import select

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckLogs")

import app.database
from app.models.execution import ExecutionLog

import uuid
async def main():
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID('63268ff6-c368-4de3-9d3d-cc31edd83b80'))
        )
        logs = result.scalars().all()
        logger.info(f"Found {len(logs)} logs:")
        for log in logs:
            logger.info(f"Log: customer={log.customer_uid}, operation={log.operation}, status={log.status}, code={log.status_code}, error={log.error_message}, resp={log.response_payload}")

if __name__ == "__main__":
    asyncio.run(main())
