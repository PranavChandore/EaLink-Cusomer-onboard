import asyncio
import sys
import json
from sqlalchemy import select
import uuid
import app.database
from app.models.execution import Execution

async def main():
    if len(sys.argv) < 2:
        print("Usage: python print_execution_workflow.py <execution_id>")
        return
    
    exec_id = uuid.UUID(sys.argv[1])
    async with app.database.AsyncSessionLocal() as session:
        result = await session.execute(
            select(Execution)
            .where(Execution.id == exec_id)
        )
        ex = result.scalar_one_or_none()
        if ex:
            print(f"--- Workflow for {exec_id} ---")
            print(json.dumps(ex.workflow, indent=2))
        else:
            print("Execution not found")

if __name__ == "__main__":
    asyncio.run(main())
