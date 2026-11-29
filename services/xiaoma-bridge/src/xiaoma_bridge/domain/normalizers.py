"""Pure ISO 8601, ISO 80000, WGS84/GCJ-02 GeoJSON, CSQ, Battery & SSRF normalizers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from functools import lru_cache
import math
import re
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from xiaoma_bridge.core.exceptions import SecurityViolationError, ValidationError
from xiaoma_bridge.domain.models import Coordinates

EPOCH_SENTINEL_CUTOFF = datetime(1971, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

UNIT_REGISTRY: dict[str, str] = {
    "°C": "°C",
    "℃": "°C",
    "C": "°C",
    "degC": "°C",
    "%": "%",
    "%RH": "%",
    "pct": "%",
    "mm": "mm",
    "cm": "cm",
    "m": "m",
    "hPa": "hPa",
    "kPa": "kPa",
    "Kpa": "kPa",
    "kpa": "kPa",
    "MPa": "MPa",
    "m/s": "m/s",
    "km/h": "km/h",
    "kph": "km/h",
    "W/m²": "W/m²",
    "W/m2": "W/m²",
    "w/m²": "W/m²",
    "µW/cm²": "µW/cm²",
    "μW/cm²": "µW/cm²",
    "uw/cm²": "µW/cm²",
    "uW/cm2": "µW/cm²",
    "µmol/(m²·s)": "µmol/(m²·s)",
    "μmol/(㎡·s)": "µmol/(m²·s)",
    "μmol/㎡·s": "µmol/(m²·s)",
    "lx": "lx",
    "LUX": "lx",
    "lux": "lx",
    "ppm": "ppm",
    "PPM": "ppm",
    "mg/kg": "mg/kg",
    "mg/L": "mg/L",
    "mg/m³": "mg/m³",
    "µg/m³": "µg/m³",
    "μg/m³": "µg/m³",
    "ug/m³": "µg/m³",
    "ug/m3": "µg/m³",
    "µS/cm": "µS/cm",
    "uS/cm": "µS/cm",
    "us/cm": "µS/cm",
    "mS/cm": "mS/cm",
    "pH": "pH",
    "PH": "pH",
    "NTU": "NTU",
    "PSU": "PSU",
    "dB": "dB",
    "dBm": "dBm",
    "A": "A",
    "V": "V",
    "v": "V",
    "mV": "mV",
    "W": "W",
    "kWh": "kWh",
    "Kwh": "kWh",
    "Hz": "Hz",
    "hz": "Hz",
    "L": "L",
    "l": "L",
    "ml": "ml",
    "L/min": "L/min",
    "m³/h": "m³/h",
    "m³": "m³",
    "g": "g",
    "h": "h",
    "deg": "deg",
    "°": "deg",
    "ions/cm³": "ions/cm³",
    "个/cm³": "ions/cm³",
    "count": "count",
    "次": "count",
    "index": "index",
    "-": "",
    "": "",
}

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_US_SHORT_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_LOCALE_DATETIME_RE = re.compile(
    r"^(\d{1,2})/(\d{1,2})/(\d{4}),\s*(\d{1,2}):(\d{2}):(\d{2})\s*(AM|PM)$",
    re.IGNORECASE,
)


@lru_cache(maxsize=16)
def _resolve_tz(tz_name: str) -> tzinfo:
    upper = tz_name.upper()
    if upper in ("UTC", "Z"):
        return timezone.utc
    if upper == "ASIA/SHANGHAI":
        try:
            return ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            return timezone(timedelta(hours=8))
    if upper == "ASIA/HO_CHI_MINH":
        try:
            return ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            return timezone(timedelta(hours=7))
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return timezone.utc


def parse_xiaoma_timestamp(
    value: Any,
    *,
    default_tz: str = "Asia/Shanghai",
) -> datetime | None:
    """Parse Xiaoma HTTP/MQTT timestamps into UTC-aware datetime.

    Supports:
    - Epoch seconds (int/str 10 digits) and Epoch milliseconds (int/str 13 digits)
    - ISO 8601 with tz (`2020-11-16T08:00:00+08:00`, `2026-11-26T08:00:00Z`)
    - Naive ISO or space-separated (`2020-11-16T16:09:16`, `2023-04-20 15:03:43`)
    - US short date (`12/2/2025`) & locale AM/PM (`8/7/2024, 5:14:41 PM`)

    Returns None for null/empty values, 0, or Epoch sentinels (<= 1971-01-01 UTC).
    """
    if value is None or isinstance(value, bool):
        return None
    tz = _resolve_tz(default_tz)

    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=tz)
        dt_utc = dt.astimezone(timezone.utc)
        return None if dt_utc <= EPOCH_SENTINEL_CUTOFF else dt_utc

    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or value <= 0:
            return None
        sec = float(value) / 1000.0 if abs(float(value)) >= 1e12 else float(value)
        dt_utc = datetime.fromtimestamp(sec, tz=timezone.utc)
        return None if dt_utc <= EPOCH_SENTINEL_CUTOFF else dt_utc

    text = str(value).strip()
    if not text or text in ("0", "null", "None", "NULL"):
        return None

    # Numeric epoch string
    if re.fullmatch(r"\d{1,16}", text):
        num = int(text)
        if num <= 0:
            return None
        sec = num / 1000.0 if len(text) >= 13 else float(num)
        dt_utc = datetime.fromtimestamp(sec, tz=timezone.utc)
        return None if dt_utc <= EPOCH_SENTINEL_CUTOFF else dt_utc

    dt_parsed: datetime | None = None
    m_loc = _LOCALE_DATETIME_RE.match(text)
    if m_loc:
        month, day, year, hour, minute, second, ampm = m_loc.groups()
        h = int(hour)
        if ampm.upper() == "PM" and h != 12:
            h += 12
        elif ampm.upper() == "AM" and h == 12:
            h = 0
        dt_parsed = datetime(int(year), int(month), int(day), h, int(minute), int(second), tzinfo=tz)
    else:
        m_short = _US_SHORT_DATE_RE.match(text)
        if m_short:
            month, day, year = m_short.groups()
            dt_parsed = datetime(int(year), int(month), int(day), 0, 0, 0, tzinfo=tz)
        else:
            iso_candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
            try:
                dt_parsed = datetime.fromisoformat(iso_candidate)
            except ValueError as exc:
                raise ValidationError(f"Unparseable timestamp: {text!r}") from exc
            if dt_parsed.tzinfo is None:
                dt_parsed = dt_parsed.replace(tzinfo=tz)

    dt_utc = dt_parsed.astimezone(timezone.utc)
    if dt_utc <= EPOCH_SENTINEL_CUTOFF:
        return None
    return dt_utc


def parse_numeric(value: Any, *, strict: bool = False) -> float | None:
    """Safely parse string-encoded or numeric sensor values into finite floats."""
    if value is None or isinstance(value, bool):
        if strict and value is not None:
            raise ValidationError(f"Boolean is not numeric: {value!r}")
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    else:
        text = str(value).strip()
        if not text or text.upper() in ("N/A", "NA", "NULL", "NONE", "-", "NAN", "INF", "-INF", "INFINITY"):
            if strict and text.upper() in ("NAN", "INF", "-INF", "INFINITY"):
                raise ValidationError(f"Non-finite numeric value: {text!r}")
            return None
        try:
            num = float(text)
        except ValueError as exc:
            if strict:
                raise ValidationError(f"Invalid numeric value: {text!r}") from exc
            return None

    if not math.isfinite(num) or num <= -9999.0:
        if strict:
            raise ValidationError(f"Non-finite or sentinel numeric value: {value!r}")
        return None
    return num


def normalize_unit(raw_unit: str | None) -> str:
    """Normalize measurement units against ISO 80000 / Xiaoma unit registry."""
    if raw_unit is None:
        return ""
    cleaned = raw_unit.strip()
    return UNIT_REGISTRY.get(cleaned, cleaned)


def csq_to_dbm(csq: int | float | None) -> tuple[float | None, str]:
    """Convert Xiaoma CSQ (Appendix 6.6) to dBm and signal quality class.

    Valid CSQ: 0..31 -> dBm = -113 + 2 * CSQ.
    CSQ == 99 or out of range -> (None, "UNKNOWN").
    """
    if csq is None or isinstance(csq, bool):
        return None, "UNKNOWN"
    val = int(csq)
    if val < 0 or val > 31 or val == 99:
        return None, "UNKNOWN"
    dbm = float(-113 + 2 * val)
    if val < 10:
        return dbm, "POOR"
    if val < 25:
        return dbm, "MODERATE"
    return dbm, "GOOD"


def lithium_mv_to_pct(mv: float | int | None, series_cells: int = 1) -> float | None:
    """Convert Lithium battery voltage (mV) to % using Xiaoma Appendix 6.5 piecewise linear rules."""
    if mv is None or isinstance(mv, bool):
        return None
    if series_cells < 1:
        raise ValidationError("series_cells must be >= 1")
    u = float(mv) / float(series_cells)
    if not math.isfinite(u) or u < 0:
        return None
    if u < 3080.0:
        return 0.0
    if u < 3680.0:
        pct = ((u - 3080.0) / (3680.0 - 3080.0)) * 10.0
    elif u < 4060.0:
        pct = 10.0 + ((u - 3680.0) / (4060.0 - 3680.0)) * 80.0
    elif u < 4200.0:
        pct = 90.0 + ((u - 4060.0) / (4200.0 - 4060.0)) * 10.0
    else:
        return 100.0
    return round(pct, 1)


def _out_of_china(lat: float, lng: float) -> bool:
    return lng < 72.004 or lng > 137.8347 or lat < 0.8293 or lat > 55.8271


def _transform_lat(x: float, y: float) -> float:
    ret = (
        -100.0
        + 2.0 * x
        + 3.0 * y
        + 0.2 * y * y
        + 0.1 * x * y
        + 0.2 * math.sqrt(abs(x))
    )
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lng(x: float, y: float) -> float:
    ret = (
        300.0
        + x
        + 2.0 * y
        + 0.1 * x * x
        + 0.1 * x * y
        + 0.1 * math.sqrt(abs(x))
    )
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def gcj02_to_wgs84(lat: float, lng: float) -> tuple[float, float]:
    """Convert GCJ-02 (Mars coordinates) to WGS84."""
    if _out_of_china(lat, lng):
        return lat, lng
    a = 6378245.0
    ee = 0.00669342162296594323
    d_lat = _transform_lat(lng - 105.0, lat - 35.0)
    d_lng = _transform_lng(lng - 105.0, lat - 35.0)
    rad_lat = lat / 180.0 * math.pi
    magic = math.sin(rad_lat)
    magic = 1 - ee * magic * magic
    sqrt_magic = math.sqrt(magic)
    d_lat = (d_lat * 180.0) / ((a * (1 - ee)) / (magic * sqrt_magic) * math.pi)
    d_lng = (d_lng * 180.0) / (a / sqrt_magic * math.cos(rad_lat) * math.pi)
    return round(lat - d_lat, 7), round(lng - d_lng, 7)


def validate_coordinates(lon: float, lat: float) -> None:
    """Validate WGS84 longitude and latitude bounds."""
    if not math.isfinite(lon) or not (-180.0 <= lon <= 180.0):
        raise ValidationError(f"Longitude out of range [-180, 180]: {lon}")
    if not math.isfinite(lat) or not (-90.0 <= lat <= 90.0):
        raise ValidationError(f"Latitude out of range [-90, 90]: {lat}")


def normalize_coordinates(
    lat_raw: Any,
    lng_raw: Any,
    *,
    coord_system: Literal["wgs84", "gcj02"] = "wgs84",
) -> Coordinates | None:
    """Parse & validate coordinates, rejecting (0, 0) uncalibrated device sentinels."""
    lat = parse_numeric(lat_raw)
    lng = parse_numeric(lng_raw)
    if lat is None or lng is None:
        return None
    if abs(lat) < 1e-9 and abs(lng) < 1e-9:
        return None
    validate_coordinates(lng, lat)
    if coord_system == "gcj02":
        lat, lng = gcj02_to_wgs84(lat, lng)
        validate_coordinates(lng, lat)
    return Coordinates(latitude=lat, longitude=lng)


def _validate_polygon_ring(ring: list[Any]) -> None:
    if len(ring) < 4:
        raise ValidationError("GeoJSON Polygon ring must have at least 4 positions")
    for pt in ring:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise ValidationError(f"Invalid GeoJSON coordinate point: {pt!r}")
        validate_coordinates(float(pt[0]), float(pt[1]))
    if list(ring[0][:2]) != list(ring[-1][:2]):
        raise ValidationError("GeoJSON Polygon ring must be closed (first == last coordinate)")


def validate_geojson_geometry(geojson: dict[str, Any] | None) -> dict[str, Any] | None:
    """Validate Point, Polygon, Feature, or FeatureCollection GeoJSON payloads."""
    if geojson is None:
        return None
    gtype = geojson.get("type")
    if gtype == "FeatureCollection":
        features = geojson.get("features")
        if not isinstance(features, list):
            raise ValidationError("FeatureCollection 'features' must be a list")
        for feat in features:
            validate_geojson_geometry(feat)
        return geojson
    if gtype == "Feature":
        geom = geojson.get("geometry")
        if geom is not None:
            validate_geojson_geometry(geom)
        return geojson
    if gtype == "Point":
        coords = geojson.get("coordinates", [])
        if not isinstance(coords, (list, tuple)) or len(coords) < 2:
            raise ValidationError("GeoJSON Point requires [lon, lat]")
        validate_coordinates(float(coords[0]), float(coords[1]))
        return geojson
    if gtype == "Polygon":
        rings = geojson.get("coordinates", [])
        if not isinstance(rings, list) or not rings:
            raise ValidationError("GeoJSON Polygon requires non-empty coordinate rings")
        for ring in rings:
            _validate_polygon_ring(ring)
        return geojson
    raise ValidationError(f"Unsupported GeoJSON type: {gtype!r}")


def validate_safe_path_segment(value: str, field_name: str = "segment") -> str:
    """Ensure dynamic URL path segments cannot perform path traversal or SSRF injection."""
    cleaned = value.strip()
    if not cleaned or ".." in cleaned or not _SAFE_SEGMENT_RE.match(cleaned):
        raise SecurityViolationError(
            f"Unsafe path segment for {field_name}: {value!r}"
        )
    return cleaned


def canonical_device_uid(mac: str, address: int | str, class_num: str) -> str:
    """Build Xiaoma's recommended unique identifier: mac + address + class_num (whitespace-free)."""
    clean_mac = str(mac).strip()
    clean_addr = str(address).strip()
    clean_cls = str(class_num).strip()
    if not clean_mac or not clean_cls:
        raise ValidationError("Device UID requires non-empty mac and class_num")
    return f"{clean_mac}{clean_addr}{clean_cls}"


def classify_device_status(
    *,
    is_online: bool | None,
    latest_timestamp_utc: datetime | None,
    now_utc: datetime | None = None,
    staleness_threshold_sec: int = 3600,
) -> Literal["LIVE", "LATE", "OFFLINE", "NO_DATA"]:
    """Determine canonical device health state from Xiaoma online flag & reading staleness."""
    if is_online is False:
        return "OFFLINE"
    if latest_timestamp_utc is None:
        return "LIVE" if is_online is True else "NO_DATA"
    ref = now_utc or datetime.now(timezone.utc)
    age_sec = (ref - latest_timestamp_utc).total_seconds()
    if age_sec > float(staleness_threshold_sec):
        return "LATE" if is_online is True else "OFFLINE"
    return "LIVE"
