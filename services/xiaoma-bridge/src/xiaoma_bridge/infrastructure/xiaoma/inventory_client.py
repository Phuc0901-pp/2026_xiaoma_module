"""Xiaoma Cloud v6 Device Inventory, Outdoor Monitor, Online Status & Special Device ACL Client."""

from __future__ import annotations

import logging
from typing import Any, Literal

from xiaoma_bridge.core.exceptions import SchemaDriftError, UpstreamNotFoundError
from xiaoma_bridge.domain.models import Device, XiaomaDeviceChunk
from xiaoma_bridge.domain.normalizers import (
    canonical_device_uid,
    normalize_coordinates,
    normalize_unit,
    parse_xiaoma_timestamp,
)
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.xiaoma.envelope import unwrap_xiaoma_response

logger = logging.getLogger("xiaoma_bridge.acl.inventory")

_SOIL_CLASSES = frozenset(
    {
        "soil_temperature",
        "soil_humidity",
        "soil_ph",
        "soil_ec",
        "soil_nitrogen",
        "soil_phosphorus",
        "soil_potassium",
        "soil_salinity",
        "soil_calcium",
    }
)
_WATER_CLASSES = frozenset(
    {
        "water_ec",
        "water_ph",
        "water_temperature",
        "water_oxygen",
        "water_turbidity",
        "water_ammonia",
        "water_potassium",
        "water_ammonium",
        "solution_salinity",
        "flow",
        "flow_m",
        "instantaneous_flow",
        "level",
        "level_cm",
        "pressure",
        "orp",
        "total_dissolved_solids",
        "practical_salinity",
        "nitrate",
        "cod",
    }
)
_WEATHER_CLASSES = frozenset(
    {
        "temperature",
        "humidity",
        "wind_velocity",
        "wind_direction",
        "rainfall",
        "sleet",
        "illumination",
        "solar_radiation",
        "ultraviolet",
        "air_pressure",
        "pm25",
        "pm10",
        "noise",
        "evaporation",
        "dewpoint_temperature",
        "sunshine_hours",
        "photosynthetically_radiation",
    }
)

_KNOWN_CHUNK_KEYS = frozenset(
    {
        "id",
        "mac",
        "address",
        "class_num",
        "cn_data_class",
        "data_class",
        "device_class_id",
        "method",
        "name",
        "unit",
    }
)


def classify_source_code(
    chunks: list[XiaomaDeviceChunk],
    monitor_types: set[int] | None = None,
    special_kind: str | None = None,
) -> str:
    if special_kind in ("insect_detection", "insect_kill", "sexual_lure"):
        return "insect_monitor"
    if special_kind == "spore":
        return "spore_analyzer"

    data_classes = {c.data_class for c in chunks if c.data_class}
    if monitor_types and 2 in monitor_types:
        return "weather_station"
    if monitor_types and 1 in monitor_types and not (data_classes & _WEATHER_CLASSES):
        return "soil_probe"
    if data_classes & _WATER_CLASSES:
        return "water_fertigation"
    if data_classes & _WEATHER_CLASSES:
        return "weather_station"
    if data_classes & _SOIL_CLASSES:
        return "soil_probe"
    if any(c.kind == "control" for c in chunks):
        return "greenhouse_controller"
    return "generic_iot"


class XiaomaInventoryClient:
    """Fetches & normalizes Xiaoma user devices, outdoor monitors, and online status."""

    def __init__(
        self,
        http_client: ResilientHttpClient,
        *,
        base_url: str = "https://backend-zs.farmapi.xiaomaiot.com",
        server_timezone: str = "Asia/Shanghai",
        coord_system: Literal["wgs84", "gcj02"] = "wgs84",
    ) -> None:
        self._http = http_client
        self.base_url = base_url.rstrip("/")
        self.server_timezone = server_timezone
        self.coord_system = coord_system

    @staticmethod
    def map_chunk(raw: dict[str, Any]) -> XiaomaDeviceChunk:
        if not isinstance(raw, dict):
            raise SchemaDriftError("Device chunk must be a JSON object")
        mac = str(raw.get("mac") or "").strip()
        class_num = str(raw.get("class_num") or "").strip()
        if not mac or not class_num:
            raise SchemaDriftError(
                "Missing primary keys 'mac' or 'class_num' in /v6/device_chunk/all item",
                details={"keys": list(raw.keys())},
            )
        extra_keys = set(raw.keys()) - _KNOWN_CHUNK_KEYS
        if extra_keys:
            logger.warning(
                "Schema drift detected on /v6/device_chunk/all item (extra keys ignored)",
                extra={"extra_keys": sorted(extra_keys)},
            )

        address = int(raw.get("address") or 1)
        method = int(raw.get("method") or 0)
        kind: Literal["sensor", "control"] = (
            "control" if class_num.upper().startswith("B") or method > 0 else "sensor"
        )
        data_class_raw = raw.get("data_class")
        data_class = str(data_class_raw).strip() if data_class_raw else None
        cn_raw = raw.get("cn_data_class")
        cn_data_class = str(cn_raw).strip() if cn_raw else None
        uid = canonical_device_uid(mac, address, class_num)
        if data_class:
            uid = f"{uid}:{data_class}"

        return XiaomaDeviceChunk(
            uid=uid,
            mac=mac,
            address=address,
            class_num=class_num,
            device_class_id=int(raw.get("device_class_id") or 0),
            data_class=data_class,
            cn_data_class=cn_data_class,
            method=method,
            name=str(raw.get("name") or "").strip(),
            unit=normalize_unit(raw.get("unit")),
            kind=kind,
        )

    async def list_device_chunks(self) -> list[XiaomaDeviceChunk]:
        payload = await self._http.request_json(
            "POST", f"{self.base_url}/v6/device_chunk/all", json_body={}
        )
        data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/all") or []
        if not isinstance(data, list):
            raise SchemaDriftError("/v6/device_chunk/all data must be a list")
        return [self.map_chunk(item) for item in data]

    async def list_outdoor_monitors(self) -> list[dict[str, Any]]:
        try:
            payload = await self._http.request_json(
                "POST", f"{self.base_url}/v6/monitor/all", json_body={}
            )
            data = unwrap_xiaoma_response(payload, endpoint="/v6/monitor/all") or []
            return data if isinstance(data, list) else []
        except UpstreamNotFoundError:
            return []

    async def query_online_status(self, mac: str) -> tuple[bool | None, Any]:
        clean_mac = mac.strip()
        try:
            payload = await self._http.request_json(
                "POST",
                f"{self.base_url}/v6/device_chunk/online",
                json_body={"mac": clean_mac},
            )
            data = unwrap_xiaoma_response(payload, endpoint="/v6/device_chunk/online")
            if not isinstance(data, dict):
                return None, None
            is_online = bool(int(data.get("is_online", 0)) == 1)
            online_ts = parse_xiaoma_timestamp(
                data.get("online_time"), default_tz=self.server_timezone
            )
            return is_online, online_ts
        except UpstreamNotFoundError:
            return None, None

    async def list_special_devices(self) -> dict[str, list[dict[str, Any]]]:
        endpoints = {
            "sexual_lure": "/v6/special_device/all",
            "insect_detection": "/v6/special_device/insect_detection_all",
            "insect_kill": "/v6/special_device/insect_kill_all",
            "spore": "/v6/special_device/spore_all",
        }
        out: dict[str, list[dict[str, Any]]] = {}
        for kind, ep in endpoints.items():
            try:
                payload = await self._http.request_json("POST", f"{self.base_url}{ep}", json_body={})
                data = unwrap_xiaoma_response(payload, endpoint=ep) or []
                if isinstance(data, list):
                    out[kind] = data
            except UpstreamNotFoundError:
                out[kind] = []
            except Exception as exc:
                logger.warning("Optional special_device endpoint unavailable", extra={"endpoint": ep, "error": str(exc)})
                out[kind] = []
        return out

    def build_device_inventory(
        self,
        *,
        chunks: list[XiaomaDeviceChunk],
        monitors: list[dict[str, Any]] | None = None,
        specials: dict[str, list[dict[str, Any]]] | None = None,
        online_map: dict[str, tuple[bool | None, Any]] | None = None,
    ) -> list[Device]:
        """Group Xiaoma chunks, monitors, and special devices into canonical physical Devices."""
        by_mac: dict[str, list[XiaomaDeviceChunk]] = {}
        for c in chunks:
            by_mac.setdefault(c.mac, []).append(c)

        monitor_by_mac: dict[str, dict[str, Any]] = {}
        for m in monitors or []:
            mac = str(m.get("mac") or "").strip()
            if not mac:
                continue
            entry = monitor_by_mac.setdefault(mac, {"names": [], "types": set()})
            if m.get("name"):
                entry["names"].append(str(m["name"]).strip())
            if m.get("monitor_type") is not None:
                entry["types"].add(int(m["monitor_type"]))

        special_by_mac: dict[str, dict[str, Any]] = {}
        for kind, items in (specials or {}).items():
            for item in items:
                mac = str(item.get("mac") or "").strip()
                if not mac:
                    continue
                ddata = item.get("device_data") or {}
                coords = normalize_coordinates(
                    ddata.get("lat"),
                    ddata.get("lng"),
                    coord_system=self.coord_system,
                )
                ts = parse_xiaoma_timestamp(
                    ddata.get("update_time") or ddata.get("timeStamp") or item.get("update_time"),
                    default_tz=self.server_timezone,
                )
                special_by_mac[mac] = {
                    "kind": kind,
                    "description": str(item.get("description") or "").strip(),
                    "coordinates": coords,
                    "updated_at": ts,
                    "farm_id": item.get("farm_id"),
                }

        all_macs = sorted(set(by_mac.keys()) | set(monitor_by_mac.keys()) | set(special_by_mac.keys()))
        devices: list[Device] = []
        for mac in all_macs:
            mac_chunks = by_mac.get(mac, [])
            mon = monitor_by_mac.get(mac, {})
            spec = special_by_mac.get(mac, {})
            mon_types: set[int] = mon.get("types", set())
            source_code = classify_source_code(
                mac_chunks,
                monitor_types=mon_types,
                special_kind=spec.get("kind"),
            )
            mon_names = mon.get("names") or []
            chunk_names = [c.name for c in mac_chunks if c.name and c.kind == "sensor"]
            display_name = (
                spec.get("description")
                or (mon_names[0] if mon_names else "")
                or (f"Xiaoma {source_code.replace('_', ' ').title()} ({mac[-6:]})")
            )
            sensor_count = sum(1 for c in mac_chunks if c.kind == "sensor")
            control_count = sum(1 for c in mac_chunks if c.kind == "control")
            desc = (
                f"MAC {mac} · {sensor_count} cảm biến / {control_count} kênh điều khiển"
                if mac_chunks
                else f"MAC {mac} · Thiết bị chuyên dụng ({spec.get('kind', 'special')})"
            )
            is_online, online_ts = (online_map or {}).get(mac, (None, None))
            active = True if is_online is None else bool(is_online)

            devices.append(
                Device(
                    id=mac,
                    name=display_name,
                    description=desc,
                    external_id=mac,
                    source_code=source_code,
                    sensor_set_code=",".join(sorted({c.class_num for c in mac_chunks})[:8]),
                    comm_type="4G/LoRa/MQTT",
                    active=active,
                    preferred_uom="metric",
                    coordinates=spec.get("coordinates"),
                    updated_at=online_ts or spec.get("updated_at"),
                    channels=mac_chunks,
                )
            )
        return devices
