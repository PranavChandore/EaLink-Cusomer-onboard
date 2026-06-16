import asyncio
import logging
from sqlalchemy import select
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckQasLogs")

import app.database
from app.models.execution import ExecutionLog

async def main():
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID('f249985b-1b5d-4dcc-ac91-5ebf2a808f72'))
        )
        logs = result.scalars().all()
        for log in logs:
            logger.info(f"Log: customer={log.customer_uid}, operation={log.operation}, status={log.status}, code={log.status_code}, error={log.error_message}, resp={log.response_payload}")

if __name__ == "__main__":
    asyncio.run(main())
