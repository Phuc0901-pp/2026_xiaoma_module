"""Xiaoma Cloud v6 Telemetry, 24h/Historical Intervals, Control Status & Read-Only Guard."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import logging
from typing import Any

from xiaoma_bridge.core.exceptions import (
    SchemaDriftError,
    SecurityViolationError,
    UpstreamNotFoundError,
    ValidationError,
)
from xiaoma_bridge.domain.models import (
    Device,
    DeviceMetadata,
    DeviceTelemetrySnapshot,
    TelemetryReading,
)
from xiaoma_bridge.domain.normalizers import (
    classify_device_status,
    csq_to_dbm,
    normalize_unit,
    parse_numeric,
    parse_xiaoma_timestamp,
)
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.xiaoma.envelope import unwrap_xiaoma_response

logger = logging.getLogger("xiaoma_bridge.acl.telemetry")

# Default SI units by Xiaoma data_class (API documentation.html)
DATA_CLASS_DEFAULT_UNIT: dict[str, str] = {
    "temperature": "°C",
    "humidity": "%",
    "co2": "ppm",
    "illumination": "lx",
    "soil_temperature": "°C",
    "soil_humidity": "%",
    "soil_ph": "pH",
    "soil_ec": "µS/cm",
    "wind_velocity": "m/s",
    "wind_direction": "deg",
    "sleet": "",
    "rainfall": "mm",
    "water_ec": "µS/cm",
    "water_ph": "pH",
    "water_temperature": "°C",
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "noise": "dB",
    "air_pressure": "kPa",
    "electric": "A",
    "electric_energy": "kWh",
    "frequency": "Hz",
    "ultraviolet": "µW/cm²",
    "soil_nitrogen": "mg/kg",
    "soil_phosphorus": "mg/kg",
    "soil_potassium": "mg/kg",
    "water_oxygen": "mg/L",
    "water_turbidity": "NTU",
    "water_ammonia": "mg/L",
    "water_potassium": "mg/L",
    "water_ammonium": "mg/L",
    "solar_radiation": "W/m²",
    "flow": "L",
    "ammonia": "ppm",
    "hydrogen_sulfide": "ppm",
    "foliage_temperature": "°C",
    "foliage_humidity": "%",
    "solution_salinity": "mg/L",
    "solar_power": "W",
    "wind_power": "W",
    "soil_salinity": "ppm",
    "oxygen": "%",
    "nitrate": "mg/L",
    "cod": "mg/L",
    "longitude": "deg",
    "latitude": "deg",
    "altitude": "m",
    "evaporation": "mm",
    "pressure": "kPa",
    "level": "m",
    "instantaneous_flow": "m³/h",
    "soil_calcium": "mg/kg",
    "dewpoint_temperature": "°C",
    "ozone": "ppm",
    "negative_oxygen": "ions/cm³",
    "flow_m": "m³",
    "level_cm": "cm",
    "sunshine_hours": "h",
    "orp": "mV",
    "photosynthetically_radiation": "µmol/(m²·s)",
    "liquid_flow_rate": "m/s",
    "fruit_diamete": "mm",
    "inclinometer_x": "deg",
    "inclinometer_y": "deg",
    "total_dissolved_solids": "mg/L",
    "practical_salinity": "PSU",
}


def chunk_date_range(start_date: date, end_date: date, *, chunk_days: int = 7) -> list[tuple[date, date]]:
    """Split a date range into inclusive chunks; reject start > end."""
    if start_date > end_date:
        raise ValidationError(f"start_date {start_date} cannot be after end_date {end_date}")
    if chunk_days < 1:
        raise ValidationError("chunk_days must be >= 1")
    chunks: list[tuple[date, date]] = []
    cur = start_date
    delta = timedelta(days=chunk_days - 1)
    while cur <= end_date:
        chunk_end = min(end_date, cur + delta)
        chunks.append((cur, chunk_end))
        cur = chunk_end + timedelta(days=1)
    return chunks


class XiaomaTelemetryClient:
    """Fetches & maps Xiaoma telemetry, historical intervals, and read-only control logs."""

    def __init__(
        self,
        http_client: ResilientHttpClient,
        *,
        base_url: str = "https://backend-zs.farmapi.xiaomaiot.com",
        server_timezone: str = "Asia/Shanghai",
        read_only_mode: bool = True,
        staleness_threshold_sec: int = 3600,
    ) -> None:
        self._http = http_client
        self.base_url = base_url.rstrip("/")
        self.server_timezone = server_timezone
        self.read_only_mode = read_only_mode
        self.staleness_threshold_sec = staleness_threshold_sec

    def map_end_data_snapshot(
        self,
        device: Device,
        raw_data: Any,
        *,
        is_online: bool | None = None,
        now_utc: datetime | None = None,
    ) -> DeviceTelemetrySnapshot:
        """Map `/v6/device_chunk/end_data/one` `data` object to canonical DeviceTelemetrySnapshot."""
        items: list[dict[str, Any]] = []
        if isinstance(raw_data, dict):
            nested = raw_data.get("data")
            if isinstance(nested, list):
                items = nested
        elif isinstance(raw_data, list):
            items = raw_data

        unit_by_class = {
            c.data_class: c.unit for c in device.channels if c.data_class and c.unit
        }
        # Count distinct addresses per data_class to detect multi-depth sensors
        addrs_per_metric: dict[str, set[int]] = {}
        for row in items:
            dc = str(row.get("data_class") or "").strip()
            if dc:
                try:
                    addrs_per_metric.setdefault(dc, set()).add(int(row.get("address") or 1))
                except (TypeError, ValueError):
                    pass

        readings: list[TelemetryReading] = []
        uom: dict[str, str] = {}
        latest_ts: datetime | None = None
        earliest_ts: datetime | None = None

        for row in items:
            metric = str(row.get("data_class") or "").strip()
            if not metric:
                continue
            val = parse_numeric(row.get("number"))
            ts = parse_xiaoma_timestamp(row.get("time"), default_tz=self.server_timezone)
            if val is None or ts is None:
                continue
            try:
                addr = int(row.get("address") or 1)
            except (TypeError, ValueError):
                addr = 1
            multi = len(addrs_per_metric.get(metric, set())) > 1
            depth_level = addr if (multi or addr > 1) else None
            unit = normalize_unit(unit_by_class.get(metric) or DATA_CLASS_DEFAULT_UNIT.get(metric, ""))
            uom[metric] = unit
            if latest_ts is None or ts > latest_ts:
                latest_ts = ts
            if earliest_ts is None or ts < earliest_ts:
                earliest_ts = ts
            readings.append(
                TelemetryReading(
                    device_id=device.id,
                    external_id=device.external_id,
                    source_code=device.source_code,
                    metric=metric,
                    value=val,
                    unit=unit,
                    depth_level=depth_level,
                    timestamp_utc=ts,
                )
            )

        status = classify_device_status(
            is_online=is_online,
            latest_timestamp_utc=latest_ts,
            now_utc=now_utc,
            staleness_threshold_sec=self.staleness_threshold_sec,
        )
        return DeviceTelemetrySnapshot(
            device_id=device.id,
            external_id=device.external_id,
            source_code=device.source_code,
            status=status,
            latest_timestamp_utc=latest_ts,
            earliest_timestamp_utc=earliest_ts,
            readings=readings,
            metadata=DeviceMetadata(last_reported_utc=latest_ts),
            uom=uom,
        )

    def map_special_device_snapshot(
        self,
        device: Device,
        special_kind: str,
        raw_item: dict[str, Any],
        *,
        now_utc: datetime | None = None,
    ) -> DeviceTelemetrySnapshot:
        """Map `/v6/special_device/*` payload into canonical telemetry snapshot."""
        ddata = raw_item.get("device_data") or {}
        if not isinstance(ddata, dict):
            ddata = {}
        ts = parse_xiaoma_timestamp(
            ddata.get("update_time") or ddata.get("timeStamp") or raw_item.get("update_time"),
            default_tz=self.server_timezone,
        )
        if ts is None:
            ts = datetime.now(timezone.utc)

        readings: list[TelemetryReading] = []
        uom: dict[str, str] = {}
        sig_dbm: float | None = None

        if special_kind == "insect_kill":
            metric_specs = [
                ("temperature", ddata.get("temperature"), "°C"),
                ("humidity", ddata.get("humidity"), "%"),
                ("battery_voltage", ddata.get("battery_voltage"), "V"),
                ("solar_panel_voltage", ddata.get("solar_panel_voltage"), "V"),
                ("kill_bugs", ddata.get("kill_bugs"), "count"),
                ("lamp_status", ddata.get("lamp_status"), "index"),
                ("sleet", ddata.get("sleet"), ""),
                ("alarm", ddata.get("alarm"), "index"),
            ]
            sig_dbm, _ = csq_to_dbm(parse_numeric(ddata.get("signal_number")))
        elif special_kind == "sexual_lure":
            metric_specs = [
                ("temperature", raw_item.get("at"), "°C"),
                ("humidity", raw_item.get("ah"), "%"),
                ("battery_voltage", raw_item.get("b_v"), "V"),
                ("battery_current", raw_item.get("b_c"), "A"),
                ("solar_panel_voltage", raw_item.get("p_v"), "V"),
                ("solar_panel_current", raw_item.get("p_c"), "A"),
                ("kill_bugs", raw_item.get("pest"), "count"),
            ]
        elif special_kind == "insect_detection":
            metric_specs = [
                ("heating_chamber_temperature", raw_item.get("heating_chamber_temperature"), "°C"),
                ("work_status", raw_item.get("work_status"), "index"),
                ("control_mode", raw_item.get("control_mode"), "index"),
                ("light_trap_status", raw_item.get("light_trap_status"), "index"),
            ]
            sig_dbm, _ = csq_to_dbm(parse_numeric(raw_item.get("signal")))
        else:  # spore
            spore = ddata.get("sporeAnalyzerRealData") or {}
            metric_specs = [
                ("pulse_current", spore.get("PulseCurrent"), "count"),
                ("pulse_total", spore.get("PulseTotal"), "count"),
                ("zbd_motor_pulse", spore.get("ZBDMotorPulse"), "count"),
            ]

        for metric, raw_val, raw_unit in metric_specs:
            val = parse_numeric(raw_val)
            if val is None:
                continue
            unit = normalize_unit(raw_unit)
            uom[metric] = unit
            readings.append(
                TelemetryReading(
                    device_id=device.id,
                    external_id=device.external_id,
                    source_code=device.source_code,
                    metric=metric,
                    value=val,
                    unit=unit,
                    timestamp_utc=ts,
                )
            )

        is_online = None
        if str(ddata.get("status", "")).lower() == "online":
            is_online = True
        elif str(ddata.get("status", "")).lower() == "offline":
            is_online = False

        status = classify_device_status(
            is_online=is_online,
            latest_timestamp_utc=ts if readings else None,
            now_utc=now_utc,
            staleness_threshold_sec=self.staleness_threshold_sec,
        )
        return DeviceTelemetrySnapshot(
            device_id=device.id,
            external_id=device.external_id,
            source_code=device.source_code,
            status=status,
            latest_timestamp_utc=ts if readings else None,
            earliest_timestamp_utc=ts if readings else None,
            readings=readings,
            metadata=DeviceMetadata(last_reported_utc=ts if readings else None, signal_strength_dbm=sig_dbm),
            uom=uom,
        )

    async def fetch_latest_by_mac(
        self,
        device: Device,
        *,
        is_online: bool | None = None,
        now_utc: datetime | None = None,
    ) -> DeviceTelemetrySnapshot:
        try:
            payload = await self._http.request_json(
                "POST",
                f"{self.base_url}/v6/device_chunk/end_data/one",
                json_body={"mac": device.external_id.strip()},
            )
            data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/end_data/one")
            return self.map_end_data_snapshot(
                device, data, is_online=is_online, now_utc=now_utc
            )
        except UpstreamNotFoundError:
            return DeviceTelemetrySnapshot(
                device_id=device.id,
                external_id=device.external_id,
                source_code=device.source_code,
                status="OFFLINE" if is_online is False else "NO_DATA",
                readings=[],
            )

    async def fetch_interval_24h(
        self,
        device: Device,
        *,
        address: int,
        data_class: str,
        start_time: datetime,
        stop_time: datetime,
        time_class: str = "m",
        time_number: int = 30,
        unit: str = "",
    ) -> list[TelemetryReading]:
        if start_time > stop_time:
            raise ValidationError("start_time cannot be after stop_time")
        payload = await self._http.request_json(
            "POST",
            f"{self.base_url}/v6/device_chunk/interval_one",
            json_body={
                "mac": device.external_id.strip(),
                "address": address,
                "data_class": data_class,
                "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "stop_time": stop_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "time_class": time_class,
                "time_number": time_number,
            },
        )
        data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/interval_one") or []
        return self._map_interval_rows(device, address, data_class, unit, data)

    async def fetch_interval_history(
        self,
        device: Device,
        *,
        address: int,
        data_class: str,
        start_date: date,
        end_date: date,
        time_class: str = "h",
        time_number: int = 2,
        unit: str = "",
        chunk_days: int = 7,
    ) -> list[TelemetryReading]:
        chunks = chunk_date_range(start_date, end_date, chunk_days=chunk_days)
        all_rows: list[TelemetryReading] = []
        for s_date, e_date in chunks:
            payload = await self._http.request_json(
                "POST",
                f"{self.base_url}/v6/device_chunk/interval_day_one",
                json_body={
                    "mac": device.external_id.strip(),
                    "address": address,
                    "data_class": data_class,
                    "start_time": f"{s_date.isoformat()}T00:00:00",
                    "stop_time": f"{e_date.isoformat()}T23:59:59",
                    "time_class": time_class,
                    "time_number": time_number,
                },
            )
            data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/interval_day_one") or []
            all_rows.extend(self._map_interval_rows(device, address, data_class, unit, data))
        return all_rows

    def _map_interval_rows(
        self,
        device: Device,
        address: int,
        data_class: str,
        unit: str,
        rows: Any,
    ) -> list[TelemetryReading]:
        if not isinstance(rows, list):
            raise SchemaDriftError("Interval response data must be a list")
        norm_unit = normalize_unit(unit or DATA_CLASS_DEFAULT_UNIT.get(data_class, ""))
        out: list[TelemetryReading] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            val = parse_numeric(row.get("mean_number"))
            ts = parse_xiaoma_timestamp(row.get("time"), default_tz=self.server_timezone)
            if val is None or ts is None:
                continue
            out.append(
                TelemetryReading(
                    device_id=device.id,
                    external_id=device.external_id,
                    source_code=device.source_code,
                    metric=data_class,
                    value=val,
                    unit=norm_unit,
                    depth_level=address if address > 1 else None,
                    timestamp_utc=ts,
                )
            )
        return out

    async def fetch_control_status(self, mac: str, address: int, device_class_id: int) -> int:
        payload = await self._http.request_json(
            "POST",
            f"{self.base_url}/v6/device_chunk/status",
            json_body={
                "mac": mac.strip(),
                "address": address,
                "device_class_id": device_class_id,
            },
        )
        data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/status") or {}
        return int(data.get("status", 0))

    async def fetch_control_logs(
        self,
        *,
        mac: str | None = None,
        address: int | None = None,
        device_class_id: int | None = None,
        max_pages: int = 10,
    ) -> list[dict[str, Any]]:
        """Auto-paginate `/v6/device_chunk/unified_control/log` safely capped at max_pages."""
        items: list[dict[str, Any]] = []
        page = 1
        while page <= max_pages:
            body: dict[str, Any] = {"page": page}
            if mac:
                body["mac"] = mac.strip()
            if address is not None:
                body["address"] = address
            if device_class_id is not None:
                body["device_class_id"] = device_class_id
            try:
                payload = await self._http.request_json(
                    "POST",
                    f"{self.base_url}/v6/device_chunk/unified_control/log",
                    json_body=body,
                )
            except UpstreamNotFoundError:
                break
            data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/unified_control/log") or {}
            page_items = data.get("items") or []
            if not page_items:
                break
            items.extend(page_items)
            total_pages = int(data.get("pages") or 1)
            if page >= total_pages:
                break
            page += 1
        return items

    async def send_control_command(self, **kwargs: Any) -> Any:
        """Strictly blocked when read_only_mode=True (AxisTech parity)."""
        if self.read_only_mode:
            raise SecurityViolationError(
                "POST /v6/device_chunk/unified_control is blocked in read-only monitoring mode"
            )
        raise SecurityViolationError("Actuator control is disabled by policy")
