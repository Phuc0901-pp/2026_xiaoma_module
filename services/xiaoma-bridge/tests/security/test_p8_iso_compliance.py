"""Phase 6 ISO Compliance Tests (XM-UT-063 to XM-UT-068): E2E, Zero-Secret, Scope, SLA, OpenAPI, Matrix."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time

import httpx
import respx

from tests.fixtures.xiaoma_fixtures import (
    DEVICE_CHUNK_ALL_FIXTURE,
    DUMMY_TOKEN_RESPONSE,
    END_DATA_ONE_SOIL,
    END_DATA_ONE_WEATHER,
    MONITOR_ALL_FIXTURE,
    SPECIAL_INSECT_KILL_FIXTURE,
    SPECIAL_SPORE_FIXTURE,
)
from xiaoma_bridge.application.live_provider import LiveXiaomaProvider
from xiaoma_bridge.application.sync_service import IncrementalSyncOrchestrator, SseEventHub
from xiaoma_bridge.core.config import BridgeSettings
from xiaoma_bridge.domain.models import Device
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.storage.state_store import SqliteStateStore
from xiaoma_bridge.infrastructure.xiaoma.telemetry_client import XiaomaTelemetryClient
from xiaoma_bridge.interfaces.api.app import create_app


@respx.mock
async def test_xm_ut_063_full_e2e_mocked_xiaoma_v6_pipeline() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(
        return_value=httpx.Response(200, json=DUMMY_TOKEN_RESPONSE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        return_value=httpx.Response(200, json=DEVICE_CHUNK_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/monitor/all").mock(
        return_value=httpx.Response(200, json=MONITOR_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/all").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": []})
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/insect_detection_all").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": []})
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/insect_kill_all").mock(
        return_value=httpx.Response(200, json=SPECIAL_INSECT_KILL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/spore_all").mock(
        return_value=httpx.Response(200, json=SPECIAL_SPORE_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/online").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": {"is_online": 1, "online_time": "2026-11-26 16:00:00"}})
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/interval_one").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": []})
    )

    def end_data_handler(req: httpx.Request) -> httpx.Response:
        if b"868956049101847" in req.content:
            return httpx.Response(200, json=END_DATA_ONE_SOIL)
        return httpx.Response(200, json=END_DATA_ONE_WEATHER)

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/end_data/one").mock(
        side_effect=end_data_handler
    )

    cfg = BridgeSettings(mode="live", appid="dummy-appid", app_key="dummy-appkey")
    lp = LiveXiaomaProvider(cfg)
    store = SqliteStateStore(":memory:")
    orch = IncrementalSyncOrchestrator(provider=lp, state_store=store, event_hub=SseEventHub())
    try:
        summary = await orch.sync_all()
        assert summary["projects"] == 1
        assert summary["new_readings"] > 0
        devs = orch.get_devices("xiaoma-cloud-workspace")
        assert len(devs) == 6
    finally:
        store.close()
        await lp.aclose()


def test_xm_ut_064_static_secret_scan_zero_real_credentials() -> None:
    platform_root = Path(__file__).resolve().parents[4]
    gitignore_path = platform_root / ".gitignore"
    assert gitignore_path.exists(), ".gitignore must exist to protect local init.js"
    assert "init.js" in gitignore_path.read_text(encoding="utf-8"), "init.js must be gitignored"
    assert (platform_root / "init.example.js").exists(), "init.example.js template must exist"

    static_dir = platform_root / "services" / "erp-platform" / "internal" / "api" / "static"
    assert not any(p.name == "init.js" for p in static_dir.rglob("*")), "init.js must NEVER live inside embedded static/"

    local_init_path = (platform_root / "init.js").resolve()
    forbidden_tokens = [
        "15610227" + "907407613",
        "7go4ebD" + "Ezl6Pnti",
        "hoinv" + "@tanbaocorp.vn",
        "TanBao" + "@123",
    ]
    for path in platform_root.rglob("*"):
        if not path.is_file() or any(p in path.parts for p in (".venv", "__pycache__", ".gocache", ".gopath", ".git")):
            continue
        if path.resolve() == local_init_path:
            continue
        if path.suffix.lower() in {".py", ".go", ".html", ".js", ".css", ".md", ".yml", ".yaml", ".env", ".example", ".json"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            for forbidden in forbidden_tokens:
                assert forbidden not in text, f"Forbidden credential string found in {path}"


def test_xm_ut_065_single_module_scope_zero_axistech_domain_leaks() -> None:
    platform_root = Path(__file__).resolve().parents[4]
    forbidden = "axis" + "stream.co"
    for folder in ("services", "db"):
        for path in (platform_root / folder).rglob("*"):
            if not path.is_file() or any(p in path.parts for p in (".venv", "__pycache__", ".gocache", ".gopath")):
                continue
            if path.suffix.lower() in {".py", ".go", ".html", ".js", ".css", ".sql"}:
                lower = path.read_text(encoding="utf-8", errors="ignore").lower()
                assert forbidden not in lower, f"Removed AxisTech upstream reference found in {path}"


def test_xm_ut_066_performance_15000_xiaoma_readings_within_sla() -> None:
    tel = XiaomaTelemetryClient(ResilientHttpClient())
    dev = Device(
        id="868956040789855",
        name="Perf Weather",
        external_id="868956040789855",
        source_code="weather_station",
    )
    sample_rows = [
        {"mean_number": 28.5 + (i % 10) * 0.1, "time": "2026-11-26T14:00:00+08:00"}
        for i in range(15000)
    ]
    t0 = time.perf_counter()
    mapped = tel._map_interval_rows(dev, 1, "temperature", "°C", sample_rows)
    elapsed = time.perf_counter() - t0
    assert len(mapped) == 15000
    assert elapsed < 3.0


def test_xm_ut_067_openapi_31_schema_snapshot_valid() -> None:
    app = create_app(BridgeSettings(mode="demo"), enable_background_sync=False)
    schema = app.openapi()
    assert schema["openapi"].startswith("3.")
    for expected in (
        "/api/v1/projects",
        "/api/v1/projects/{project_id}/devices",
        "/api/v1/projects/{project_id}/telemetry",
        "/api/v1/projects/{project_id}/telemetry/history",
        "/api/v1/mqtt/ingest",
        "/api/v1/stream",
    ):
        assert expected in schema["paths"]


def test_xm_ut_068_iso29119_traceability_matrix_completeness() -> None:
    platform_root = Path(__file__).resolve().parents[4]
    matrix_path = platform_root / "docs" / "traceability_matrix_29119.md"
    assert matrix_path.exists(), "docs/traceability_matrix_29119.md must exist"
    matrix_text = matrix_path.read_text(encoding="utf-8")
    for idx in range(1, 70):
        ut_id = f"XM-UT-{idx:03d}"
        assert ut_id in matrix_text, f"Missing {ut_id} in traceability matrix"
    for idx in range(1, 60):
        gut_id = f"XM-G-UT-{idx:03d}"
        assert gut_id in matrix_text, f"Missing {gut_id} in traceability matrix"
    for extra in (
        "TestPhase2_ConfigSMTPDefaultsValidationAndMasking",
        "TestPhase2_TokenRotationLifecycleAndRejection",
        "TestPhase2_AccessPaginationDefaultsAndMultiPageBoundaries",
        "TestPhase2_PaginateBoundsMaxIntOverflowGuard",
        "TestPhase2_AccessPaginationEndpointsHTTP",
        "TestDeviceModuleHoursQueryForwardingAndClamp",
    ):
        assert extra in matrix_text, f"Missing {extra} in traceability matrix"
