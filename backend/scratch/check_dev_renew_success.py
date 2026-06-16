import asyncio
from sqlalchemy import select, and_
import app.database
from app.models.execution import ExecutionLog, Execution

async def main():
    async with app.database.AsyncSessionLocal() as session:
        # Find all completed or running executions in DEV environment
        res_ex = await session.execute(
            select(Execution).where(Execution.environment == "DEV")
        )
        exs = res_ex.scalars().all()
        ex_ids = [ex.id for ex in exs]
        
        # Check logs for these execution IDs
        if ex_ids:
            res_logs = await session.execute(
                select(ExecutionLog)
                .where(
                    ExecutionLog.execution_id.in_(ex_ids),
                    ExecutionLog.operation.in_(["PLAN_PURCHASE", "PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW"])
                )
            )
            logs = res_logs.scalars().all()
            print(f"Found {len(logs)} logs for DEV plan operations:")
            for log in logs:
                print(f"Exec={log.execution_id} | Customer={log.customer_uid} | Op={log.operation} | Status={log.status} | Code={log.status_code} | RespCode={log.response_code} | Err={log.error_message}")
        else:
            print("No DEV executions found")

if __name__ == "__main__":
    asyncio.run(main())
