"""
app/core/token_manager.py
=========================
OAuth token manager with Redis caching.
- Generates token once per environment
- Caches in Redis with TTL matching expires_in
- Auto-refreshes only on HTTP 401 or cache miss
"""

import httpx
import json
from datetime import datetime
from loguru import logger
from app.config import EnvConfig, get_env_config
from app.redis_client import redis_get, redis_set, redis_delete


def _token_key(env_name: str) -> str:
    return f"oauth_token:{env_name.upper()}"


async def get_token(env_name: str, force_refresh: bool = False) -> str:
    """
    Get Bearer token for the given environment.
    Fetches from Redis cache first; generates new if missing or force_refresh.
    """
    key = _token_key(env_name)

    if not force_refresh:
        cached = await redis_get(key)
        if cached:
            logger.debug(f"[TOKEN] Cache HIT for {env_name}")
            return cached

    logger.info(f"[TOKEN] Generating new token for {env_name}")
    cfg = get_env_config(env_name)
    token, expires_in = await _fetch_token(cfg)

    # Cache with slightly shorter TTL (subtract 60s as safety margin)
    ttl = max(expires_in - 60, 300)
    await redis_set(key, token, ttl=ttl)
    logger.info(f"[TOKEN] Token cached for {env_name}, TTL={ttl}s")
    return token


async def invalidate_token(env_name: str):
    """Force token refresh on next request (called on 401)."""
    key = _token_key(env_name)
    await redis_delete(key)
    logger.warning(f"[TOKEN] Token invalidated for {env_name} (will refresh on next call)")


async def _fetch_token(cfg: EnvConfig) -> tuple[str, int]:
    """POST to OAuth endpoint and return (access_token, expires_in)."""
    data = {
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "grant_type": cfg.grant_type,
        "client_name": cfg.client_name,
    }
    async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
        resp = await client.post(
            cfg.oauth_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        body = resp.json()
        access_token = body["access_token"]
        expires_in = int(body.get("expires_in", 86400))
        return access_token, expires_in
