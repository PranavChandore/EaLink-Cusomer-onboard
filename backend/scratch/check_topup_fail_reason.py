import asyncio
import logging
from sqlalchemy import select
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckTopupFailReason")

import app.database
from app.models.execution import ExecutionLog

async def check_execution(exec_id: str, label: str):
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID(exec_id), ExecutionLog.operation == 'WALLET_TOPUP')
        )
        logs = result.scalars().all()
        logger.info(f"[{label}] WALLET_TOPUP logs:")
        for log in logs:
            logger.info(f"  - customer={log.customer_uid}, status={log.status}, code={log.status_code}, error={log.error_message}, resp={log.response_payload}")

async def main():
    await check_execution('28e32cbf-9baa-4941-b912-0fad23b4322c', 'DEV')
    await check_execution('f0e76b3a-4e70-4cb1-92e1-ce81e5bb91a9', 'QAS')

if __name__ == "__main__":
    asyncio.run(main())
