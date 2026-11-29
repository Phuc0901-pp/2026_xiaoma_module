"""Phase 6 FastAPI Gateway, Security Headers, Webhooks & MQTT Endpoint Tests (XM-UT-057 to XM-UT-062)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.fixtures.xiaoma_fixtures import MQTT_VECTORS
from xiaoma_bridge.core.config import BridgeSettings
from xiaoma_bridge.infrastructure.http.circuit_breaker import CircuitBreaker
from xiaoma_bridge.interfaces.api.app import create_app
from xiaoma_bridge.interfaces.api.webhooks import (
    sign_webhook_payload,
    verify_webhook_signature,
)


def test_xm_ut_057_inbound_api_key_guard_constant_time() -> None:
    app = create_app(BridgeSettings(mode="demo", inbound_api_key="correct-key"), enable_background_sync=False)
    with TestClient(app) as client:
        r_missing = client.get("/api/v1/projects")
        assert r_missing.status_code == 401
        assert r_missing.headers["content-type"].startswith("application/problem+json")

        r_bad = client.get("/api/v1/projects", headers={"X-API-Key": "wrong"})
        assert r_bad.status_code == 401

        r_ok = client.get("/api/v1/projects", headers={"X-API-Key": "correct-key"})
        assert r_ok.status_code == 200


def test_xm_ut_058_gateway_rest_contracts_and_mqtt_ingest() -> None:
    app = create_app(BridgeSettings(mode="demo", inbound_api_key="k1"), enable_background_sync=False)
    hdr = {"X-API-Key": "k1"}
    with TestClient(app) as client:
        projs = client.get("/api/v1/projects", headers=hdr).json()["data"]
        pid = projs[0]["id"]

        devs = client.get(f"/api/v1/projects/{pid}/devices", headers=hdr).json()
        assert devs["count"] == 5
        assert devs["active_count"] == 4

        tel = client.get(f"/api/v1/projects/{pid}/telemetry", headers=hdr).json()
        assert tel["count"] == 5

        hist = client.get(f"/api/v1/projects/{pid}/telemetry/history?hours=24", headers=hdr).json()
        assert hist["count"] > 0

        assert client.get(f"/api/v1/projects/{pid}/fields", headers=hdr).status_code == 200
        assert client.get(f"/api/v1/projects/{pid}/assets", headers=hdr).status_code == 200
        assert client.get(f"/api/v1/projects/{pid}/alerts/policies", headers=hdr).status_code == 200
        assert client.get(f"/api/v1/projects/{pid}/alerts/history", headers=hdr).status_code == 200
        assert client.get(f"/api/v1/projects/{pid}/exchange/weather", headers=hdr).status_code == 200
        assert client.get(f"/api/v1/projects/{pid}/forecast", headers=hdr).status_code == 200

        mqtt_res = client.post(
            "/api/v1/mqtt/ingest",
            headers=hdr,
            json={"mac": "868956040789855", "frame_hex": MQTT_VECTORS["air_temp_and_hum"]},
        )
        assert mqtt_res.status_code == 200
        assert mqtt_res.json()["saved_readings"] == 2


def test_xm_ut_059_health_live_and_ready_503_when_cb_open() -> None:
    cb = CircuitBreaker(failure_threshold=1)
    app = create_app(BridgeSettings(mode="demo"), circuit_breaker=cb, enable_background_sync=False)
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        cb.record_failure()
        r_deg = client.get("/health/ready")
        assert r_deg.status_code == 503
        assert r_deg.json()["status"] == "DEGRADED"


def test_xm_ut_060_rfc9457_problem_json_and_security_posture_headers() -> None:
    app = create_app(
        BridgeSettings(mode="demo", inbound_api_key="pk", encryption_key="ek"),
        enable_background_sync=False,
    )
    with TestClient(app) as client:
        bad_path = client.get("/api/v1/projects/..%2Fetc/devices", headers={"X-API-Key": "pk"})
        assert bad_path.status_code in (403, 404)

        ssrf = client.get("/api/v1/projects/bad@host/devices", headers={"X-API-Key": "pk"})
        assert ssrf.status_code == 403
        assert ssrf.headers["content-type"].startswith("application/problem+json")
        body_err = ssrf.json()
        assert {"type", "title", "status", "detail", "correlation_id"} <= set(body_err.keys())

        pos = client.get("/api/v1/security/posture", headers={"X-API-Key": "pk"})
        assert pos.status_code == 200
        assert pos.json()["encryption_at_rest"] is True
        assert pos.json()["tls_strict_host_suffix"] == ".xiaomaiot.com"
        assert pos.json()["read_only_sync"] is True
        assert pos.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
        assert "camera=()" in pos.headers["Permissions-Policy"]


def test_xm_ut_061_outbound_webhook_hmac_sha256_verify() -> None:
    payload = b'{"event":"sync_complete","count":5}'
    sig = sign_webhook_payload(payload, "wh-secret")
    assert sig.startswith("sha256=")
    assert verify_webhook_signature(payload, "wh-secret", sig) is True
    assert verify_webhook_signature(b'{"event":"tampered"}', "wh-secret", sig) is False


def test_xm_ut_062_metrics_and_sync_trigger() -> None:
    app = create_app(BridgeSettings(mode="demo", inbound_api_key="mk"), enable_background_sync=False)
    hdr = {"X-API-Key": "mk"}
    with TestClient(app) as client:
        m1 = client.get("/metrics").json()
        assert m1["sync_count"] == 1
        trig = client.post("/api/v1/sync/trigger", headers=hdr)
        assert trig.status_code == 200
        m2 = client.get("/api/v1/metrics", headers=hdr).json()
        assert m2["sync_count"] == 2
