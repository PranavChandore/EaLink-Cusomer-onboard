"""
app/redis_client.py
===================
Redis client with in-memory fallback for development.

When Redis is unavailable (no Docker/Redis server), automatically
switches to a simple in-memory dict so the backend can still run.
Token caching and pub/sub work in a degraded-but-functional mode.
"""

import os
import json
import asyncio
from typing import Optional
from loguru import logger

_redis_url = os.getenv("REDIS_URL", "redis://localhost:6380/0")
_redis_client = None
_using_mock = False


class _MockRedis:
    """In-memory Redis mock for local dev without a Redis server."""

    def __init__(self):
        self._data: dict = {}
        self._ttl: dict = {}
        self._pubsub_channels: dict = {}
        logger.warning("[Redis] Using in-memory mock — pub/sub limited, no persistence")

    async def get(self, key: str) -> Optional[bytes]:
        return self._data.get(key)

    async def set(self, key: str, value, ex: Optional[int] = None):
        self._data[key] = value if isinstance(value, bytes) else str(value).encode()
        if ex:
            self._ttl[key] = ex

    async def setex(self, key: str, seconds: int, value):
        await self.set(key, value, ex=seconds)

    async def delete(self, *keys):
        for k in keys:
            self._data.pop(k, None)

    async def exists(self, key: str) -> int:
        return 1 if key in self._data else 0

    async def publish(self, channel: str, message):
        # In mock mode, broadcast to any waiting async generators
        listeners = self._pubsub_channels.get(channel, [])
        for q in listeners:
            await q.put({"type": "message", "data": message.encode() if isinstance(message, str) else message})

    def pubsub(self):
        return _MockPubSub(self)

    async def ping(self):
        return True


class _MockPubSub:
    def __init__(self, redis: _MockRedis):
        self._redis = redis
        self._channels: list = []
        self._queue: asyncio.Queue = asyncio.Queue()

    async def subscribe(self, *channels):
        for ch in channels:
            self._channels.append(ch)
            self._redis._pubsub_channels.setdefault(ch, []).append(self._queue)

    async def unsubscribe(self, *channels):
        for ch in channels:
            listeners = self._redis._pubsub_channels.get(ch, [])
            if self._queue in listeners:
                listeners.remove(self._queue)

    async def listen(self):
        while True:
            try:
                msg = await asyncio.wait_for(self._queue.get(), timeout=30)
                yield msg
            except asyncio.TimeoutError:
                yield {"type": "keepalive"}


def is_redis_mock() -> bool:
    return _using_mock


async def get_redis():
    """Return the Redis client (real or mock)."""
    global _redis_client, _using_mock

    if _redis_client is not None:
        return _redis_client

    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(_redis_url, decode_responses=False)
        await client.ping()
        _redis_client = client
        logger.info(f"[Redis] ✅ Connected to {_redis_url}")
    except Exception as e:
        logger.warning(f"[Redis] Unavailable ({e}) — using in-memory mock")
        _using_mock = True
        _redis_client = _MockRedis()

    return _redis_client


async def publish_event(execution_id: str, event: dict):
    """Publish an execution event to Redis (or mock) pub/sub."""
    r = await get_redis()
    await r.publish(f"execution:{execution_id}", json.dumps(event))


# ─── Simple key/value helpers (used by token_manager) ─────────────────────────

async def redis_get(key: str) -> str | None:
    """Get a string value from Redis. Returns None if missing."""
    r = await get_redis()
    val = await r.get(key)
    if val is None:
        return None
    return val.decode("utf-8") if isinstance(val, bytes) else str(val)


async def redis_set(key: str, value: str, ttl: int = 3600):
    """Set a string value in Redis with TTL in seconds."""
    r = await get_redis()
    await r.setex(key, ttl, value.encode("utf-8") if isinstance(value, str) else value)


async def redis_delete(key: str):
    """Delete a key from Redis."""
    r = await get_redis()
    await r.delete(key)


async def redis_publish(channel: str, message: str):
    """Publish a raw string message to a Redis channel."""
    r = await get_redis()
    await r.publish(channel, message.encode("utf-8") if isinstance(message, str) else message)

