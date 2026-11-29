"""Phase 1 Core Security, Config & Logging Tests (XM-UT-001 to XM-UT-006)."""

from __future__ import annotations

import asyncio
import json
import logging

import pytest

from xiaoma_bridge.core.config import BridgeSettings
from xiaoma_bridge.core.exceptions import (
    AuthenticationError,
    RateLimitError,
    SchemaDriftError,
    SecurityViolationError,
    UpstreamTransientError,
)
from xiaoma_bridge.core.logging import (
    REDACTED,
    JsonFormatter,
    get_or_create_correlation_id,
)


def test_xm_ut_001_https_and_xiaoma_host_whitelist() -> None:
    with pytest.raises(Exception):
        BridgeSettings(base_url="http://backend-zs.farmapi.xiaomaiot.com")
    with pytest.raises(Exception):
        BridgeSettings(base_url="https://evil.example.com")

    cfg = BridgeSettings(base_url="https://backend-zs.farmapi.xiaomaiot.com/")
    assert cfg.base_url == "https://backend-zs.farmapi.xiaomaiot.com"


def test_xm_ut_002_secret_str_isolation_in_repr_and_str() -> None:
    cfg = BridgeSettings(
        mode="live",
        appid="dummy-appid-99999",
        app_key="dummy-appkey-secret-888",
        encryption_key="super-secret-enc-key",
        inbound_api_key="super-secret-inbound",
        webhook_secret="super-secret-webhook",
    )
    rendered = f"{cfg!r} {cfg!s}"
    for secret in (
        "dummy-appid-99999",
        "dummy-appkey-secret-888",
        "super-secret-enc-key",
        "super-secret-inbound",
        "super-secret-webhook",
    ):
        assert secret not in rendered


def test_xm_ut_003_json_log_secret_redaction() -> None:
    fmt = JsonFormatter()
    rec = logging.LogRecord(
        name="xiaoma_bridge.test",
        level=logging.INFO,
        pathname="x.py",
        lineno=1,
        msg="Auth header Bearer mySecretJwt123 and token=abcSecret99",
        args=(),
        exc_info=None,
    )
    rec.payload = {
        "appid": "secret-appid",
        "appKey": "secret-appkey",
        "nested": {"password": "pw1", "token": "tok1", "safe": "ok"},
    }
    parsed = json.loads(fmt.format(rec))
    assert "mySecretJwt123" not in parsed["message"]
    assert "abcSecret99" not in parsed["message"]
    assert parsed["extra"]["payload"]["appid"] == REDACTED
    assert parsed["extra"]["payload"]["appKey"] == REDACTED
    assert parsed["extra"]["payload"]["nested"]["password"] == REDACTED
    assert parsed["extra"]["payload"]["nested"]["token"] == REDACTED
    assert parsed["extra"]["payload"]["nested"]["safe"] == "ok"


async def test_xm_ut_004_correlation_id_context_isolation() -> None:
    async def worker(tag: str) -> str:
        cid = get_or_create_correlation_id(f"cid-{tag}")
        await asyncio.sleep(0.01)
        return get_or_create_correlation_id() if cid else ""

    results = await asyncio.gather(worker("a"), worker("b"), worker("c"))
    assert results == ["cid-a", "cid-b", "cid-c"]
    auto_cid = get_or_create_correlation_id(None)
    assert len(auto_cid) >= 16


def test_xm_ut_005_domain_error_taxonomy_and_details_redaction() -> None:
    err1 = AuthenticationError("bad token", details={"token": "secret123", "endpoint": "/v6/x"})
    assert err1.http_status_hint == 401
    assert err1.retryable is False
    assert err1.details["token"] == REDACTED
    assert err1.details["endpoint"] == "/v6/x"

    err2 = RateLimitError("90003", retry_after=12.0)
    assert err2.http_status_hint == 429
    assert err2.retryable is True
    assert err2.retry_after == 12.0

    assert UpstreamTransientError("t").retryable is True
    assert SchemaDriftError("s").http_status_hint == 502
    assert SecurityViolationError("v").http_status_hint == 403


def test_xm_ut_006_read_only_default_and_mode_validation() -> None:
    cfg = BridgeSettings()
    assert cfg.mode == "demo"
    assert cfg.read_only_mode is True
    with pytest.raises(Exception):
        BridgeSettings(mode="live")  # missing appid/app_key
