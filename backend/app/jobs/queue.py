"""
Enqueue execution jobs via ARQ (Redis). Falls back to in-process asyncio when Redis mock is used.
"""

import asyncio
from typing import Optional

from loguru import logger

_arq_pool = None


async def get_arq_pool():
  global _arq_pool
  if _arq_pool is not None:
    return _arq_pool

  from app.redis_client import is_redis_mock
  if is_redis_mock():
    return None

  try:
    from arq import create_pool
    from app.jobs.worker import WorkerSettings
    _arq_pool = await create_pool(WorkerSettings.redis_settings)
    logger.info("[Queue] ARQ pool connected")
    return _arq_pool
  except Exception as exc:
    logger.warning(f"[Queue] ARQ unavailable ({exc}) — using in-process tasks")
    return None


async def enqueue_execution(
    execution_id: str,
    environment: str,
    workflow_steps: list,
    concurrency: int,
    customer_source: dict,
) -> bool:
  """
  Enqueue execution job. Returns True if queued via ARQ, False if caller should use asyncio.
  """
  pool = await get_arq_pool()
  if pool is None:
    return False

  await pool.enqueue_job(
    "run_execution_job",
    execution_id,
    environment,
    workflow_steps,
    concurrency,
    customer_source,
  )
  logger.info(f"[Queue] Enqueued execution {execution_id}")
  return True


_running_tasks: dict[str, asyncio.Task] = {}


def register_task(execution_id: str, task: asyncio.Task) -> None:
  _running_tasks[execution_id] = task
  task.add_done_callback(lambda t: _running_tasks.pop(execution_id, None))


def cancel_task(execution_id: str) -> Optional[asyncio.Task]:
  return _running_tasks.pop(execution_id, None)
