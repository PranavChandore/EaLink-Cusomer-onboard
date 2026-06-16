"""
ARQ worker — processes execution jobs from Redis queue.
Run standalone: arq app.jobs.worker.WorkerSettings
Also started embedded in FastAPI lifespan when Redis is available.
"""

from arq.connections import RedisSettings

from app.config import settings


async def run_execution_job(
    ctx,
    execution_id: str,
    environment: str,
    workflow_steps: list,
    concurrency: int,
    customer_source: dict,
):
  """ARQ job: run a full workflow execution."""
  from app.routers.executions import _run_execution_background

  await _run_execution_background(
    execution_id=execution_id,
    environment=environment,
    workflow_steps=workflow_steps,
    concurrency=concurrency,
    customer_source=customer_source,
  )


class WorkerSettings:
  functions = [run_execution_job]
  redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
  max_jobs = 3
  job_timeout = 86400  # 24h for large bulk runs
  keep_result = 3600
