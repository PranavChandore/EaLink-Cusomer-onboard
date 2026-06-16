"""
Batched execution log writer — flushes many log rows in a single DB transaction.
"""

import asyncio
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import app.database
from app.core.db_writes import _db_write_lock, commit_with_retry
from app.models.execution import ExecutionLog

_BUFFERS: Dict[str, "ExecutionLogBuffer"] = {}
_BUFFER_LOCK = asyncio.Lock()

FLUSH_SIZE = 50
FLUSH_INTERVAL_SECONDS = 0.5


class ExecutionLogBuffer:
  def __init__(self, execution_id: str):
    self.execution_id = execution_id
    self._pending: List[Dict[str, Any]] = []
    self._lock = asyncio.Lock()
    self._flush_task: Optional[asyncio.Task] = None

  async def append(self, **fields) -> None:
    async with self._lock:
      self._pending.append(fields)
      if len(self._pending) >= FLUSH_SIZE:
        await self._flush_locked()
      elif self._flush_task is None or self._flush_task.done():
        self._flush_task = asyncio.create_task(self._delayed_flush())

  async def _delayed_flush(self) -> None:
    await asyncio.sleep(FLUSH_INTERVAL_SECONDS)
    async with self._lock:
      await self._flush_locked()

  async def flush(self) -> None:
    async with self._lock:
      await self._flush_locked()

  async def _flush_locked(self) -> None:
    if not self._pending:
      return
    batch = self._pending[:]
    self._pending.clear()

    async with _db_write_lock:
      async with app.database.AsyncSessionLocal() as session:
        for row in batch:
          session.add(ExecutionLog(
            execution_id=uuid.UUID(row["execution_id"]),
            customer_uid=row["customer_uid"],
            operation=row["operation"],
            status=row["status"],
            status_code=row.get("status_code"),
            response_code=row.get("response_code"),
            execution_time_ms=row.get("execution_time_ms", 0),
            request_payload=row.get("request_payload"),
            response_payload=row.get("response_payload"),
            error_message=row.get("error_message"),
            step_index=row.get("step_index"),
            timestamp=row.get("timestamp") or datetime.utcnow(),
          ))
        await commit_with_retry(session)


async def get_log_buffer(execution_id: str) -> ExecutionLogBuffer:
  async with _BUFFER_LOCK:
    if execution_id not in _BUFFERS:
      _BUFFERS[execution_id] = ExecutionLogBuffer(execution_id)
    return _BUFFERS[execution_id]


async def flush_log_buffer(execution_id: str) -> None:
  async with _BUFFER_LOCK:
    buf = _BUFFERS.pop(execution_id, None)
  if buf:
    await buf.flush()


async def discard_log_buffer(execution_id: str) -> None:
  async with _BUFFER_LOCK:
    _BUFFERS.pop(execution_id, None)
