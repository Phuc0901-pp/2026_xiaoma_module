"""Phase 2 Domain Models, ISO Normalizers & Hexagonal Boundary Tests (XM-UT-007 to XM-UT-016)."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError as PydanticValidationError
import pytest

from xiaoma_bridge.core.exceptions import SecurityViolationError, ValidationError
from xiaoma_bridge.domain.models import TelemetryReading
from xiaoma_bridge.domain.normalizers import (
    canonical_device_uid,
    classify_device_status,
    csq_to_dbm,
    gcj02_to_wgs84,
    lithium_mv_to_pct,
    normalize_coordinates,
    normalize_unit,
    parse_numeric,
    parse_xiaoma_timestamp,
    validate_geojson_geometry,
    validate_safe_path_segment,
)


def test_xm_ut_007_mixed_timestamp_formats_to_utc() -> None:
    # ISO with +08:00
    dt1 = parse_xiaoma_timestamp("2020-11-16T08:00:00+08:00")
    assert dt1 == datetime(2020, 11, 16, 0, 0, 0, tzinfo=timezone.utc)

    # Naive ISO assumed Asia/Shanghai (+08:00)
    dt2 = parse_xiaoma_timestamp("2020-11-16T16:09:16", default_tz="Asia/Shanghai")
    assert dt2 == datetime(2020, 11, 16, 8, 9, 16, tzinfo=timezone.utc)

    # Space datetime
    dt3 = parse_xiaoma_timestamp("2023-04-20 15:03:43", default_tz="Asia/Shanghai")
    assert dt3 == datetime(2023, 4, 20, 7, 3, 43, tzinfo=timezone.utc)

    # 13-digit epoch ms & 10-digit epoch s
    dt4 = parse_xiaoma_timestamp(1700000000000)
    dt5 = parse_xiaoma_timestamp("1700000000")
    assert dt4 == dt5
    assert dt4 is not None and dt4.tzinfo == timezone.utc


def test_xm_ut_008_epoch_1970_and_zero_sentinels_return_none() -> None:
    for raw in (None, "", 0, "0", "1970-01-01T00:00:00Z", "1970-05-01 00:00:00", 1000):
        assert parse_xiaoma_timestamp(raw) is None

    assert classify_device_status(is_online=None, latest_timestamp_utc=None) == "NO_DATA"
    assert classify_device_status(is_online=False, latest_timestamp_utc=None) == "OFFLINE"


def test_xm_ut_009_numeric_parsing_and_sentinel_rejection() -> None:
    assert parse_numeric("28.50") == 28.5
    assert parse_numeric("-12.3") == -12.3
    assert parse_numeric(0) == 0.0
    for bad in ("NaN", "Infinity", "-9999", "N/A", "", None, True):
        assert parse_numeric(bad) is None
    with pytest.raises(ValidationError):
        parse_numeric("NaN", strict=True)


def test_xm_ut_010_iso_80000_unit_registry() -> None:
    assert normalize_unit("℃") == "°C"
    assert normalize_unit("degC") == "°C"
    assert normalize_unit("%RH") == "%"
    assert normalize_unit("Kpa") == "kPa"
    assert normalize_unit("us/cm") == "µS/cm"
    assert normalize_unit("ug/m3") == "µg/m³"
    assert normalize_unit("Kwh") == "kWh"
    assert normalize_unit("hz") == "Hz"
    assert normalize_unit("uw/cm²") == "µW/cm²"
    assert normalize_unit("LUX") == "lx"
    assert normalize_unit("PH") == "pH"


def test_xm_ut_011_csq_to_dbm_and_quality_classification() -> None:
    assert csq_to_dbm(0) == (-113.0, "POOR")
    assert csq_to_dbm(15) == (-83.0, "MODERATE")
    assert csq_to_dbm(31) == (-51.0, "GOOD")
    assert csq_to_dbm(99) == (None, "UNKNOWN")
    assert csq_to_dbm(-1) == (None, "UNKNOWN")


def test_xm_ut_012_lithium_battery_mv_to_pct_piecewise_linear() -> None:
    assert lithium_mv_to_pct(2900) == 0.0
    assert lithium_mv_to_pct(3080) == 0.0
    assert lithium_mv_to_pct(3380) == 5.0
    assert lithium_mv_to_pct(3680) == 10.0
    assert lithium_mv_to_pct(3870) == 50.0
    assert lithium_mv_to_pct(4060) == 90.0
    assert lithium_mv_to_pct(4130) == 95.0
    assert lithium_mv_to_pct(4200) == 100.0
    assert lithium_mv_to_pct(4350) == 100.0
    # 2-series pack (8120 mV -> 4060 mV/cell -> 90.0%)
    assert lithium_mv_to_pct(8120, series_cells=2) == 90.0


def test_xm_ut_013_wgs84_gcj02_and_geojson_validation() -> None:
    assert normalize_coordinates(0.0, 0.0) is None
    wgs = normalize_coordinates(10.8231, 106.6297, coord_system="wgs84")
    assert wgs is not None and wgs.latitude == 10.8231

    # GCJ-02 inside China shifts back to WGS84 cleanly
    lat_w, lng_w = gcj02_to_wgs84(31.2304, 121.4737)
    assert abs(lat_w - 31.2304) < 0.02 and abs(lng_w - 121.4737) < 0.02

    valid_poly = {
        "type": "Polygon",
        "coordinates": [[[106.6, 10.8], [106.7, 10.8], [106.7, 10.9], [106.6, 10.8]]],
    }
    assert validate_geojson_geometry(valid_poly) == valid_poly
    with pytest.raises(ValidationError):
        validate_geojson_geometry({"type": "Polygon", "coordinates": [[[106.6, 10.8], [106.7, 10.8], [106.7, 10.9], [106.65, 10.85]]]})


def test_xm_ut_014_immutable_frozen_models_and_utc_validator() -> None:
    ts = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)
    r = TelemetryReading(
        device_id="868956040789855",
        external_id="868956040789855",
        source_code="weather_station",
        metric="temperature",
        value=29.5,
        unit="°C",
        timestamp_utc=ts,
    )
    with pytest.raises(PydanticValidationError):
        r.value = 30.0  # type: ignore[misc]
    with pytest.raises(PydanticValidationError):
        TelemetryReading(
            device_id="d1",
            external_id="d1",
            source_code="weather_station",
            metric="temperature",
            value=29.5,
            timestamp_utc=datetime(2026, 11, 26, 8, 0),  # naive
        )
    assert canonical_device_uid(" 862167053308254 ", 1, "B000027") == "8621670533082541B000027"


def test_xm_ut_015_ssrf_and_path_traversal_guard() -> None:
    assert validate_safe_path_segment("868956040789855", "mac") == "868956040789855"
    for bad in ("../etc/passwd", "mac/evil", "id@evil.com", "has space", ""):
        with pytest.raises(SecurityViolationError):
            validate_safe_path_segment(bad, "param")


def test_xm_ut_016_hexagonal_ast_domain_isolation() -> None:
    domain_dir = Path(__file__).resolve().parents[2] / "src" / "xiaoma_bridge" / "domain"
    forbidden = {"httpx", "fastapi", "sqlite3", "psycopg", "psycopg_pool", "uvicorn"}
    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, f"Forbidden import {alias.name} in {py_file}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, f"Forbidden import {node.module} in {py_file}"
