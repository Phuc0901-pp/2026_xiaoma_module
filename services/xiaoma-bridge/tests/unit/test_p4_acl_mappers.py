"""Phase 4 Xiaoma v6 ACL, Mappers, Intervals, Special Devices & Read-Only Guard Tests (XM-UT-034 to XM-UT-044)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import httpx
import pytest
import respx

from tests.fixtures.xiaoma_fixtures import (
    DEVICE_CHUNK_ALL_FIXTURE,
    DUMMY_TOKEN_RESPONSE,
    END_DATA_ONE_SOIL,
    END_DATA_ONE_WEATHER,
    INTERVAL_ONE_FIXTURE,
    MONITOR_ALL_FIXTURE,
    SPECIAL_INSECT_KILL_FIXTURE,
    SPECIAL_SPORE_FIXTURE,
)
from xiaoma_bridge.application.live_provider import LiveXiaomaProvider
from xiaoma_bridge.core.config import BridgeSettings
from xiaoma_bridge.core.exceptions import (
    AuthenticationError,
    RateLimitError,
    SchemaDriftError,
    SecurityViolationError,
    UpstreamNotFoundError,
    ValidationError,
)
from xiaoma_bridge.infrastructure.http.circuit_breaker import CircuitBreaker
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.http.rate_limiter import TokenBucketRateLimiter
from xiaoma_bridge.infrastructure.xiaoma.envelope import unwrap_xiaoma_response
from xiaoma_bridge.infrastructure.xiaoma.inventory_client import XiaomaInventoryClient
from xiaoma_bridge.infrastructure.xiaoma.telemetry_client import (
    XiaomaTelemetryClient,
    chunk_date_range,
)


def test_xm_ut_034_envelope_unwrapper_business_error_codes() -> None:
    assert unwrap_xiaoma_response({"error_code": 0, "data": [1, 2]}) == [1, 2]
    with pytest.raises(ValidationError):
        unwrap_xiaoma_response({"error_code": 1000, "msg": "bad param"})
    with pytest.raises(UpstreamNotFoundError):
        unwrap_xiaoma_response({"error_code": 1001, "msg": "not found"})
    with pytest.raises(AuthenticationError):
        unwrap_xiaoma_response({"error_code": 1005, "msg": "auth failed"})
    with pytest.raises(AuthenticationError):
        unwrap_xiaoma_response({"error_code": 90001, "msg": "device auth failed"})
    with pytest.raises(RateLimitError):
        unwrap_xiaoma_response({"error_code": 90003, "msg": "rate limit"})
    with pytest.raises(SchemaDriftError):
        unwrap_xiaoma_response({"error_code": 90002, "msg": "class error"})


@respx.mock
async def test_xm_ut_035_device_chunk_all_mac_trim_and_grouping() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        return_value=httpx.Response(200, json=DEVICE_CHUNK_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/monitor/all").mock(
        return_value=httpx.Response(200, json=MONITOR_ALL_FIXTURE)
    )

    http = ResilientHttpClient()
    inv = XiaomaInventoryClient(http)
    try:
        chunks = await inv.list_device_chunks()
        assert len(chunks) == 8
        # Verify leading space stripped on " 862167053308254"
        roll = [c for c in chunks if c.name == "Roll"][0]
        assert roll.mac == "862167053308254"
        assert roll.kind == "control"

        mons = await inv.list_outdoor_monitors()
        devices = inv.build_device_inventory(chunks=chunks, monitors=mons)
        by_id = {d.id: d for d in devices}
        assert len(devices) == 4
        assert by_id["868956040789855"].source_code == "weather_station"
        assert by_id["868956049101847"].source_code == "soil_probe"
        assert by_id["866262049426801"].source_code == "water_fertigation"
        assert by_id["862167053308254"].source_code == "greenhouse_controller"
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_036_online_status_query_mapping() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/online").mock(
        side_effect=[
            httpx.Response(200, json={"error_code": 0, "data": {"is_online": 1, "mac": "868956040789855", "online_time": "2026-11-26 15:44:47"}}),
            httpx.Response(200, json={"error_code": 0, "data": {"is_online": 0, "mac": "862167053308254", "online_time": "2026-11-25 10:00:00"}}),
        ]
    )
    http = ResilientHttpClient()
    inv = XiaomaInventoryClient(http)
    try:
        on1, ts1 = await inv.query_online_status("868956040789855")
        on2, ts2 = await inv.query_online_status("862167053308254")
        assert on1 is True and ts1 is not None and ts1.tzinfo == timezone.utc
        assert on2 is False and ts2 is not None
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_037_end_data_one_mapping_and_multi_depth_soil() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        return_value=httpx.Response(200, json=DEVICE_CHUNK_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/end_data/one").mock(
        side_effect=[
            httpx.Response(200, json=END_DATA_ONE_WEATHER),
            httpx.Response(200, json=END_DATA_ONE_SOIL),
        ]
    )
    http = ResilientHttpClient()
    inv = XiaomaInventoryClient(http)
    tel = XiaomaTelemetryClient(http)
    try:
        chunks = await inv.list_device_chunks()
        devs = {d.id: d for d in inv.build_device_inventory(chunks=chunks)}
        snap_w = await tel.fetch_latest_by_mac(
            devs["868956040789855"],
            is_online=True,
            now_utc=datetime(2026, 11, 26, 8, 15, tzinfo=timezone.utc),
        )
        assert snap_w.status == "LIVE"
        assert len(snap_w.readings) == 4
        assert snap_w.uom["temperature"] == "°C"

        snap_s = await tel.fetch_latest_by_mac(
            devs["868956049101847"],
            is_online=True,
            now_utc=datetime(2026, 11, 26, 8, 15, tzinfo=timezone.utc),
        )
        assert len(snap_s.readings) == 2
        assert {r.depth_level for r in snap_s.readings} == {1, 2}
        assert snap_s.readings[0].unit == "mg/kg"
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_038_interval_24h_and_date_range_chunking() -> None:
    chunks = chunk_date_range(date(2026, 9, 1), date(2026, 9, 20), chunk_days=7)
    assert len(chunks) == 3
    assert chunks[0] == (date(2026, 9, 1), date(2026, 9, 7))
    assert chunks[-1][1] == date(2026, 9, 20)
    with pytest.raises(ValidationError):
        chunk_date_range(date(2026, 9, 10), date(2026, 9, 1))

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/interval_one").mock(
        return_value=httpx.Response(200, json=INTERVAL_ONE_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/interval_day_one").mock(
        return_value=httpx.Response(200, json=INTERVAL_ONE_FIXTURE)
    )

    http = ResilientHttpClient()
    inv = XiaomaInventoryClient(http)
    tel = XiaomaTelemetryClient(http)
    try:
        dev = inv.build_device_inventory(chunks=[inv.map_chunk(DEVICE_CHUNK_ALL_FIXTURE["data"][0])])[0]
        r24 = await tel.fetch_interval_24h(
            dev,
            address=1,
            data_class="temperature",
            start_time=datetime(2026, 11, 26, 0, 0),
            stop_time=datetime(2026, 11, 26, 23, 59),
        )
        assert len(r24) == 2
        assert r24[0].timestamp_utc == datetime(2026, 11, 26, 6, 0, tzinfo=timezone.utc)

        rhist = await tel.fetch_interval_history(
            dev,
            address=1,
            data_class="temperature",
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 10),
        )
        assert len(rhist) == 4  # 2 chunks * 2 rows
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_039_special_devices_insect_and_spore_mapping() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/all").mock(
        return_value=httpx.Response(200, json={"error_code": 1001, "msg": "none"})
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
    http = ResilientHttpClient()
    inv = XiaomaInventoryClient(http)
    tel = XiaomaTelemetryClient(http)
    try:
        specials = await inv.list_special_devices()
        devs = {d.id: d for d in inv.build_device_inventory(chunks=[], specials=specials)}
        assert devs["865328069328598"].source_code == "insect_monitor"
        assert devs["300001013220004"].source_code == "spore_analyzer"
        assert devs["300001013220004"].coordinates is not None

        snap_ik = tel.map_special_device_snapshot(
            devs["865328069328598"],
            "insect_kill",
            specials["insect_kill"][0],
            now_utc=datetime(2026, 11, 26, 7, 10, tzinfo=timezone.utc),
        )
        assert snap_ik.metadata.signal_strength_dbm == -65.0
        assert any(r.metric == "kill_bugs" and r.value == 69.0 for r in snap_ik.readings)

        snap_sp = tel.map_special_device_snapshot(
            devs["300001013220004"],
            "spore",
            specials["spore"][0],
            now_utc=datetime(2023, 11, 14, 22, 20, tzinfo=timezone.utc),
        )
        assert snap_sp.status == "LIVE"
        assert any(r.metric == "pulse_total" and r.value == 42.0 for r in snap_sp.readings)
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_040_safe_auto_pagination_unified_control_log() -> None:
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "error_code": 0,
                "data": {
                    "items": [{"mac": "866262049426801", "command": "6", "page": calls}],
                    "pages": 50,
                    "total": 500,
                },
            },
        )

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/unified_control/log").mock(side_effect=handler)
    http = ResilientHttpClient(rate_limiter=TokenBucketRateLimiter(rate_per_sec=200.0, burst=50))
    tel = XiaomaTelemetryClient(http)
    try:
        rows = await tel.fetch_control_logs(max_pages=3)
        assert len(rows) == 3
        assert calls == 3
    finally:
        await http.aclose()


def test_xm_ut_041_schema_drift_guard(caplog: pytest.LogCaptureFixture) -> None:
    # Extra unknown field triggers warning but succeeds
    chunk = XiaomaInventoryClient.map_chunk(
        {"mac": "868956040789855", "class_num": "A000001", "address": 1, "unexpected_v7_field": 123}
    )
    assert chunk.mac == "868956040789855"

    # Missing primary key raises SchemaDriftError
    with pytest.raises(SchemaDriftError):
        XiaomaInventoryClient.map_chunk({"address": 1, "name": "no mac"})


@respx.mock
async def test_xm_ut_042_batch_per_mac_partial_error_isolation() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/access_token/get").mock(
        return_value=httpx.Response(200, json=DUMMY_TOKEN_RESPONSE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/all").mock(
        return_value=httpx.Response(200, json=DEVICE_CHUNK_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/monitor/all").mock(
        return_value=httpx.Response(200, json=MONITOR_ALL_FIXTURE)
    )
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/all").mock(return_value=httpx.Response(200, json={"error_code": 0, "data": []}))
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/insect_detection_all").mock(return_value=httpx.Response(200, json={"error_code": 0, "data": []}))
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/insect_kill_all").mock(return_value=httpx.Response(200, json={"error_code": 0, "data": []}))
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/special_device/spore_all").mock(return_value=httpx.Response(200, json={"error_code": 0, "data": []}))
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/online").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": {"is_online": 1}})
    )

    def end_data_handler(req: httpx.Request) -> httpx.Response:
        if b"862167053308254" in req.content:
            return httpx.Response(500)
        return httpx.Response(200, json=END_DATA_ONE_WEATHER)

    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/end_data/one").mock(side_effect=end_data_handler)

    cfg = BridgeSettings(mode="live", appid="dummy-id", app_key="dummy-key", max_retries=0, circuit_failure_threshold=20)
    lp = LiveXiaomaProvider(cfg)
    try:
        devs = await lp.list_devices("xiaoma-cloud-workspace")
        batch = await lp.fetch_batch_telemetry("xiaoma_iot", devs, date(2026, 11, 26), date(2026, 11, 26), "Asia/Ho_Chi_Minh")
        assert len(batch.snapshots) == 3
        assert len(batch.errors) == 1
        assert batch.errors[0].target_id == "862167053308254"
    finally:
        await lp.aclose()


async def test_xm_ut_043_read_only_guard_blocks_unified_control() -> None:
    http = ResilientHttpClient()
    tel = XiaomaTelemetryClient(http, read_only_mode=True)
    try:
        with pytest.raises(SecurityViolationError):
            await tel.send_control_command(mac="866262049426801", address=1, control=5)
    finally:
        await http.aclose()


@respx.mock
async def test_xm_ut_044_control_status_query_read_only_allowed() -> None:
    respx.post("https://backend-zs.farmapi.xiaomaiot.com/v6/device_chunk/status").mock(
        return_value=httpx.Response(200, json={"error_code": 0, "data": {"status": 5}})
    )
    http = ResilientHttpClient()
    tel = XiaomaTelemetryClient(http, read_only_mode=True)
    try:
        status = await tel.fetch_control_status("866262049426801", 1, 1006)
        assert status == 5
    finally:
        await http.aclose()
