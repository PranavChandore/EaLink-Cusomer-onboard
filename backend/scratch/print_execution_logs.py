import asyncio
import sys
import json
from sqlalchemy import select
import uuid
import app.database
from app.models.execution import ExecutionLog

async def main():
    if len(sys.argv) < 2:
        print("Usage: python print_execution_logs.py <execution_id>")
        return
    
    exec_id = uuid.UUID(sys.argv[1])
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionLog)
            .where(ExecutionLog.execution_id == exec_id)
            .order_by(ExecutionLog.timestamp.asc())
        )
        logs = result.scalars().all()
        print(f"--- Logs for {exec_id} ({len(logs)} total) ---")
        for log in logs:
            print(f"[{log.timestamp}] Customer={log.customer_uid} | Op={log.operation} | Status={log.status} | HTTP={log.status_code} | RespCode={log.response_code} | ExecutionTime={log.execution_time_ms}ms | Err={log.error_message}")
            print("  Request payload:")
            print(f"    {json.dumps(log.request_payload)}")
            print("  Response payload:")
            print(f"    {json.dumps(log.response_payload)}")

if __name__ == "__main__":
    asyncio.run(main())
