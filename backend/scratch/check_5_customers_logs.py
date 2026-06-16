import asyncio
import logging
from sqlalchemy import select
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Check5Logs")

import app.database
from app.models.execution import ExecutionLog

async def main():
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == uuid.UUID('1fb8ab04-d8ce-402d-b7c2-5030d54345f0'))
        )
        logs = result.scalars().all()
        logger.info(f"Found {len(logs)} logs:")
        
        # Group by operation to see counts
        ops = {}
        for log in logs:
            ops.setdefault(log.operation, []).append((log.customer_uid, log.status, log.error_message))
            
        for op, items in ops.items():
            success = sum(1 for i in items if i[1] == 'SUCCESS')
            failed = sum(1 for i in items if i[1] == 'FAILED')
            skipped = sum(1 for i in items if i[1] == 'SKIPPED')
            logger.info(f"Operation {op}: {success} success, {failed} failed, {skipped} skipped")
            
        logger.info("Detailed logs:")
        for log in logs:
             logger.info(f"  - customer={log.customer_uid}, operation={log.operation}, status={log.status}, code={log.status_code}, error={log.error_message}")

if __name__ == "__main__":
    asyncio.run(main())
