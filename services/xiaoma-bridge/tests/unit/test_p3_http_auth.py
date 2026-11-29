"""Phase 3 Resilient HTTP Client & Xiaoma Token Auth Tests (XM-UT-025 to XM-UT-033)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging

import httpx
import pytest
import respx

from tests.fixtures.xiaoma_fixtures import DUMMY_TOKEN_RESPONSE
from xiaoma_bridge.core.exceptions import (
    AuthenticationError,
    CircuitOpenError,
    RateLimitError,
    SecurityViolationError,
    ValidationError,
)
from xiaoma_bridge.core.logging import JsonFormatter
from xiaoma_bridge.infrastructure.auth.token_auth import XiaomaTokenAuthenticator
from xiaoma_bridge.infrastructure.http.circuit_breaker import CircuitBreaker, CircuitState
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.http.rate_limiter import TokenBucketRateLimiter


def test_xm_ut_025_circuit_breaker_fsm() -> None:
    now = [100.0]
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout_sec=10.0, clock=lambda: now[0])
    assert cb.state == CircuitState.CLOSED
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.CLOSED
    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.allow_request() is False

    now[0] += 11.0
    assert cb.state == CircuitState.HALF_OPEN
    assert cb.allow_request() is True
    assert cb.allow_request() is False  # only 1 probe in flight
    cb.record_success()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0


async def test_xm_ut_026_token_bucket_rate_limiter() -> None:
    now = [0.0]
    sleeps: list[float] = []

    async def fake_sleep(dt: float) -> None:
        sleeps.append(dt)
        now[0] += dt

    rl = TokenBucketRateLimiter(rate_per_sec=2.0, burst=2, clock=lambda: now[0], sleeper=fake_sleep)
    assert await rl.acquire() == 0.0
    assert await rl.acquire() == 0.0
    waited = await rl.acquire()
    assert waited >= 0.49
    assert len(sleeps) == 1


@respx.mock
async def test_xm_ut_027_retry_503_429_and_skip_404() -> None:
    route_503 = respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(200, json={"error_code": 0, "msg": "ok", "data": []}),
        ]
    )
    route_404 = respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/missing").mock(
        return_value=httpx.Response(404)
    )

    async def no_sleep(_dt: float) -> None:
        return None

    client = ResilientHttpClient(
        max_retries=3,
        base_backoff_sec=0.0,
        circuit_breaker=CircuitBreaker(failure_threshold=10),
        rate_limiter=TokenBucketRateLimiter(rate_per_sec=100.0, burst=50),
        sleeper=no_sleep,
    )
    try:
        res = await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all")
        assert res["error_code"] == 0
        assert route_503.call_count == 3

        with pytest.raises(ValidationError):
            await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/missing")
        assert route_404.call_count == 1
    finally:
        await client.aclose()


@respx.mock
async def test_xm_ut_028_single_flight_reauth_on_10_concurrent_401s() -> None:
    token_calls = 0

    def token_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        token_calls += 1
        return httpx.Response(200, json={"error_code": 0, "msg": "ok", "data": {"token": f"tok-{token_calls}"}})

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(side_effect=token_handler)

    def data_handler(req: httpx.Request) -> httpx.Response:
        if req.headers.get("token") == "tok-1":
            return httpx.Response(401)
        return httpx.Response(200, json={"error_code": 0, "data": []})

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/monitor/all").mock(side_effect=data_handler)

    auth = XiaomaTokenAuthenticator(appid="dummy-appid", app_key="dummy-key")
    client = ResilientHttpClient(
        auth=auth,
        rate_limiter=TokenBucketRateLimiter(rate_per_sec=500.0, burst=100),
    )
    try:
        await auth.get_auth_headers()  # tok-1
        assert token_calls == 1
        results = await asyncio.gather(
            *[client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/monitor/all") for _ in range(10)]
        )
        assert len(results) == 10
        assert token_calls == 2  # initial + exactly 1 single-flight refresh
    finally:
        await client.aclose()
        await auth.aclose()


@respx.mock
async def test_xm_ut_029_single_flight_reauth_on_business_code_1005() -> None:
    token_calls = 0

    def token_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        token_calls += 1
        return httpx.Response(200, json={"error_code": 0, "msg": "ok", "data": {"token": f"tok-{token_calls}"}})

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(side_effect=token_handler)

    def data_handler(req: httpx.Request) -> httpx.Response:
        if req.headers.get("token") == "tok-1":
            return httpx.Response(200, json={"error_code": 1005, "msg": "token expired"})
        return httpx.Response(200, json={"error_code": 0, "data": [{"ok": True}]})

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(side_effect=data_handler)

    auth = XiaomaTokenAuthenticator(appid="dummy-appid", app_key="dummy-key")
    client = ResilientHttpClient(
        auth=auth,
        rate_limiter=TokenBucketRateLimiter(rate_per_sec=500.0, burst=100),
    )
    try:
        await auth.get_auth_headers()
        res = await asyncio.gather(
            *[client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all") for _ in range(10)]
        )
        assert all(r["error_code"] == 0 for r in res)
        assert token_calls == 2
    finally:
        await client.aclose()
        await auth.aclose()


@respx.mock
async def test_xm_ut_030_retry_on_xiaoma_rate_limit_90003() -> None:
    route = respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/online").mock(
        side_effect=[
            httpx.Response(200, json={"error_code": 90003, "msg": "rate limiter error"}),
            httpx.Response(200, json={"error_code": 0, "data": {"is_online": 1}}),
        ]
    )

    async def no_sleep(_dt: float) -> None:
        return None

    client = ResilientHttpClient(
        max_retries=2,
        base_backoff_sec=0.0,
        rate_limiter=TokenBucketRateLimiter(rate_per_sec=100.0, burst=50),
        sleeper=no_sleep,
    )
    try:
        res = await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/online")
        assert res["data"]["is_online"] == 1
        assert route.call_count == 2

        respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/limited").mock(
            return_value=httpx.Response(200, json={"error_code": 90003, "msg": "rate limit"})
        )
        with pytest.raises(RateLimitError):
            await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/limited")
    finally:
        await client.aclose()


@respx.mock
async def test_xm_ut_031_anti_401_loop_stops_after_one_reauth() -> None:
    tok_route = respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(
        return_value=httpx.Response(200, json=DUMMY_TOKEN_RESPONSE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        return_value=httpx.Response(401)
    )
    auth = XiaomaTokenAuthenticator(appid="dummy-appid", app_key="dummy-key")
    client = ResilientHttpClient(auth=auth)
    try:
        with pytest.raises(AuthenticationError):
            await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all")
        assert tok_route.call_count == 2  # initial get + 1 refresh, no infinite loop
    finally:
        await client.aclose()
        await auth.aclose()


@respx.mock
async def test_xm_ut_032_tls_and_cross_domain_redirect_whitelist() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/redirect").mock(
        return_value=httpx.Response(302, headers={"location": "https://evil.example.com/steal"})
    )
    client = ResilientHttpClient()
    try:
        with pytest.raises(SecurityViolationError):
            await client.request_json("POST", "http://backend-zs.farmapi.xiaomaiot.com/v6/x")
        with pytest.raises(SecurityViolationError):
            await client.request_json("POST", "https://backend-zs.farmapi.xiaomaiot.com/v6/redirect")
    finally:
        await client.aclose()


@respx.mock
async def test_xm_ut_033_proactive_token_refresh_and_error_log_non_leakage(caplog: pytest.LogCaptureFixture) -> None:
    now = [datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)]
    calls = 0

    def tok_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"error_code": 0, "data": {"token": f"secret-tok-{calls}"}})

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(side_effect=tok_handler)
    auth = XiaomaTokenAuthenticator(
        appid="dummy-appid-logtest",
        app_key="dummy-appkey-logtest",
        token_ttl_sec=7200,
        refresh_margin_sec=1800,
        clock=lambda: now[0],
    )
    try:
        h1 = await auth.get_auth_headers()
        assert h1["token"] == "secret-tok-1"
        now[0] += timedelta(minutes=95)  # inside refresh margin
        h2 = await auth.get_auth_headers()
        assert h2["token"] == "secret-tok-2"
        assert calls == 2

        fmt = JsonFormatter()
        rec = logging.LogRecord("xiaoma_bridge.http", logging.ERROR, "c.py", 1, "Failed token=secret-tok-2", (), None)
        rec.app_key = "dummy-appkey-logtest"
        out = fmt.format(rec)
        assert "secret-tok-2" not in out
        assert "dummy-appkey-logtest" not in out
    finally:
        await auth.aclose()
