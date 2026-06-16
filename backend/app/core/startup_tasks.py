"""
Startup maintenance: schema migrations, stale execution recovery.
"""

import uuid
from datetime import datetime

from loguru import logger
from sqlalchemy import inspect, text

import app.database
from app.models.execution import Execution, ExecutionStatus


async def run_schema_migrations() -> None:
  """Lightweight migrations for columns added after initial deploy."""

  async with app.database.engine.begin() as conn:
    def migrate(sync_conn):
      inspector = inspect(sync_conn)
      if not inspector.has_table("execution_logs"):
        return
      columns = {c["name"] for c in inspector.get_columns("execution_logs")}
      if "step_index" not in columns:
        sync_conn.execute(text("ALTER TABLE execution_logs ADD COLUMN step_index INTEGER"))
        logger.info("[DB] Added execution_logs.step_index column")

    await conn.run_sync(migrate)


async def recover_stale_executions() -> int:
  """Mark RUNNING executions as FAILED after server restart."""
  from sqlalchemy import select

  async with app.database.AsyncSessionLocal() as session:
    result = await session.execute(
      select(Execution).where(Execution.status == ExecutionStatus.RUNNING)
    )
    stale = result.scalars().all()
    if not stale:
      return 0

    now = datetime.utcnow()
    for ex in stale:
      ex.status = ExecutionStatus.FAILED
      ex.error_message = "Interrupted by server restart — use Retry Failed to continue"
      ex.completed_at = now
      logger.warning(f"[Startup] Recovered stale RUNNING execution {ex.id}")

    await session.commit()
    return len(stale)
