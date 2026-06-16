"""
app/core/http_client.py
=======================
Async HTTP client using httpx with automatic token injection
and 401-triggered token refresh. Reuses one AsyncClient per instance.
"""

import time
import httpx
from typing import Any, Optional, Tuple
from loguru import logger
from app.core.token_manager import get_token, invalidate_token


class APIClient:
    """
    Async API client for EarthLink API calls.
    Handles: Bearer token injection, 401 retry, timing, SSL skip.
  One httpx.AsyncClient is reused for the lifetime of this instance.
    """

    def __init__(self, env_name: str, timeout: float = 60.0):
        self.env_name = env_name
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(verify=False, timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _get_headers(self, force_refresh: bool = False) -> dict:
        token = await get_token(self.env_name, force_refresh=force_refresh)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def post(
        self, url: str, payload: dict, tag: str = ""
    ) -> Tuple[int, dict, int, Optional[str]]:
        """
        POST request.
        Returns: (http_status, response_body, elapsed_ms, error_message)
        """
        start = time.monotonic()
        try:
            client = await self._get_client()
            headers = await self._get_headers()
            resp = await client.post(url, json=payload, headers=headers)

            if resp.status_code == 401:
                logger.warning(f"[{tag}] 401 received — refreshing token and retrying")
                await invalidate_token(self.env_name)
                headers = await self._get_headers(force_refresh=True)
                resp = await client.post(url, json=payload, headers=headers)

            elapsed = int((time.monotonic() - start) * 1000)

            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}

            return resp.status_code, body, elapsed, None

        except httpx.TimeoutException as e:
            elapsed = int((time.monotonic() - start) * 1000)
            logger.error(f"[{tag}] Timeout after {elapsed}ms: {e}")
            return 0, {}, elapsed, f"Timeout: {e}"

        except Exception as e:
            elapsed = int((time.monotonic() - start) * 1000)
            logger.error(f"[{tag}] Request error: {e}")
            return 0, {}, elapsed, str(e)
