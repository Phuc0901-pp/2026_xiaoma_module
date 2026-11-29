"""Xiaoma v6 Token Authenticator (`POST /v6/access_token/get`) with Single-Flight Re-Auth & Proactive Refresh."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
from typing import Callable
from urllib.parse import urlparse

import httpx

from xiaoma_bridge.core.exceptions import AuthenticationError, SecurityViolationError

logger = logging.getLogger("xiaoma_bridge.auth")


class XiaomaTokenAuthenticator:
    """Manages 7-day Xiaoma v6 API tokens with single-flight refresh lock."""

    def __init__(
        self,
        *,
        base_url: str = "https://backend-zs.farmapi.xiaomaiot.com",
        allowed_host_suffix: str = ".xiaomaiot.com",
        appid: str,
        app_key: str,
        token_ttl_sec: int = 604800,
        refresh_margin_sec: int = 3600,
        timeout_sec: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        parsed = urlparse(base_url.strip())
        if parsed.scheme.lower() != "https":
            raise SecurityViolationError("Auth base_url must use https://")
        host = (parsed.hostname or "").lower()
        suffix = allowed_host_suffix.lower().lstrip("*")
        if suffix and not (host == suffix.lstrip(".") or host.endswith(suffix)):
            raise SecurityViolationError(f"Auth host {host!r} outside allowed suffix")

        self.base_url = base_url.rstrip("/")
        self._appid = appid
        self._app_key = app_key
        self._token_ttl_sec = token_ttl_sec
        self._refresh_margin_sec = refresh_margin_sec
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = asyncio.Lock()
        self._generation = 0
        self._token: str = ""
        self._expires_at_utc: datetime | None = None
        self._client = httpx.AsyncClient(
            verify=True,
            follow_redirects=False,
            timeout=timeout_sec,
            transport=transport,
        )

    @property
    def generation(self) -> int:
        return self._generation

    @property
    def expires_at_utc(self) -> datetime | None:
        return self._expires_at_utc

    def _needs_refresh(self) -> bool:
        if not self._token:
            return True
        if self._expires_at_utc is None:
            return False
        remaining = (self._expires_at_utc - self._clock()).total_seconds()
        return remaining <= float(self._refresh_margin_sec)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_auth_headers(self) -> dict[str, str]:
        if self._needs_refresh():
            await self.refresh_session(self._generation)
        return {"token": self._token} if self._token else {}

    async def refresh_session(self, failed_generation: int) -> None:
        async with self._lock:
            if self._generation != failed_generation and not self._needs_refresh():
                return
            await self._fetch_token()

    async def _fetch_token(self) -> None:
        if not self._appid.strip() or not self._app_key.strip():
            raise AuthenticationError("Xiaoma appid and app_key are required")

        url = f"{self.base_url}/v6/access_token/get"
        try:
            resp = await self._client.post(
                url,
                json={"appid": self._appid, "key": self._app_key},
                headers={"Content-Type": "application/json", "Accept": "application/json"},
            )
        except httpx.HTTPError as exc:
            raise AuthenticationError(
                f"Xiaoma token request transport failure: {type(exc).__name__}"
            ) from exc

        if resp.status_code != 200:
            raise AuthenticationError(
                f"Xiaoma token endpoint returned HTTP {resp.status_code}"
            )

        try:
            body = resp.json()
        except ValueError as exc:
            raise AuthenticationError("Xiaoma token endpoint returned invalid JSON") from exc

        err_code = body.get("error_code", -1)
        if int(err_code) != 0:
            msg = str(body.get("msg", "authentication failed"))
            raise AuthenticationError(
                f"Xiaoma token rejected (error_code={err_code}): {msg}"
            )

        data = body.get("data") or {}
        token = str(data.get("token", "")).strip()
        if not token:
            raise AuthenticationError("Xiaoma token response missing data.token")

        self._token = token
        self._expires_at_utc = self._clock() + timedelta(seconds=self._token_ttl_sec)
        self._generation += 1
        logger.info(
            "Xiaoma v6 token refreshed",
            extra={"generation": self._generation, "expires_at_utc": self._expires_at_utc.isoformat()},
        )
