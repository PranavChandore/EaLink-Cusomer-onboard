"""Shared async DB write helpers (lock + retry)."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

_db_write_lock = asyncio.Lock()


async def commit_with_retry(session: AsyncSession, max_attempts: int = 6) -> None:
  from sqlalchemy.exc import OperationalError

  for attempt in range(max_attempts):
    try:
      await session.commit()
      return
    except OperationalError as exc:
      await session.rollback()
      if "locked" in str(exc).lower() and attempt < max_attempts - 1:
        await asyncio.sleep(0.05 * (2 ** attempt))
        continue
      raise
