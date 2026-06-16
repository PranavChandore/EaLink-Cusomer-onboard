import asyncio
import sys
from sqlalchemy import select
import uuid
import app.database
from app.models.execution import Execution, ExecutionLog

async def main():
    if len(sys.argv) < 2:
        print("Usage: python check_exec_error.py <execution_id>")
        return
    exec_id = uuid.UUID(sys.argv[1])
    async with app.database.AsyncSessionLocal() as session:
        ex = (await session.execute(
            select(Execution).where(Execution.id == exec_id)
        )).scalar_one_or_none()
        if ex:
            print(f"Status: {ex.status}")
            print(f"Error Message: {ex.error_message}")
            
            logs = (await session.execute(
                select(ExecutionLog)
                .where(ExecutionLog.execution_id == exec_id)
                .order_by(ExecutionLog.timestamp.desc())
                .limit(5)
            )).scalars().all()
            print("Last 5 logs:")
            for log in logs:
                print(f"[{log.timestamp}] Customer={log.customer_uid} | Op={log.operation} | Status={log.status} | Err={log.error_message}")
        else:
            print("Execution not found")

if __name__ == "__main__":
    asyncio.run(main())
