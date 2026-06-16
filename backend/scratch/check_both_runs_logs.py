import asyncio
import logging
from sqlalchemy import select
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CheckBothRuns")

import app.database
from app.models.execution import ExecutionLog

async def check_execution(exec_id: str, label: str):
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID(exec_id))
        )
        logs = result.scalars().all()
        logger.info(f"[{label}] Found {len(logs)} logs:")
        
        # Group by operation to see counts
        ops = {}
        for log in logs:
            ops.setdefault(log.operation, []).append((log.customer_uid, log.status, log.error_message))
            
        for op, items in ops.items():
            success = sum(1 for i in items if i[1] == 'SUCCESS')
            failed = sum(1 for i in items if i[1] == 'FAILED')
            skipped = sum(1 for i in items if i[1] == 'SKIPPED')
            logger.info(f"  - {op}: {success} success, {failed} failed, {skipped} skipped")

async def main():
    await check_execution('816f1059-8334-44f1-a611-1bc65af656c2', 'DEV')
    await check_execution('f249985b-1b5d-4dcc-ac91-5ebf2a808f72', 'QAS')

if __name__ == "__main__":
    asyncio.run(main())
