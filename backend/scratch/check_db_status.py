import asyncio
from sqlalchemy import select
import app.database
from app.models.execution import Execution, ExecutionLog
from app.models.customer import Customer

async def main():
    async with app.database.AsyncSessionLocal() as session:
        # Check executions
        r_ex = await session.execute(select(Execution).order_by(Execution.created_at.desc()).limit(5))
        exs = r_ex.scalars().all()
        print("--- Executions ---")
        for ex in exs:
            print(f"ID: {ex.id} | Name: {ex.name} | Env: {ex.environment} | Status: {ex.status} | Success: {ex.success_count} | Failure: {ex.failure_count} | Pending: {ex.pending_count}")
            
        # Check logs count per execution
        for ex in exs:
            r_logs = await session.execute(select(ExecutionLog).where(ExecutionLog.execution_id == ex.id))
            logs = r_logs.scalars().all()
            print(f"Execution {ex.id} has {len(logs)} logs")
            if logs:
                print("  Operations status:")
                ops = {}
                for log in logs:
                    ops[log.operation] = ops.get(log.operation, 0) + 1
                for op, count in ops.items():
                    print(f"    {op}: {count}")

if __name__ == "__main__":
    asyncio.run(main())
