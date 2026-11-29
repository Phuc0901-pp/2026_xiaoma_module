"""Live Xiaoma Cloud HTTP API v6 & MQTT V1.6 Provider (Read-Only)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import logging
from typing import Any

import httpx

from xiaoma_bridge.core.config import BridgeSettings
from xiaoma_bridge.core.exceptions import XiaomaError
from xiaoma_bridge.domain.models import (
    AlertCondition,
    AlertHistoryItem,
    AlertPolicy,
    Asset,
    BatchTelemetryResult,
    Device,
    DeviceTelemetrySnapshot,
    ExchangeTokenInfo,
    FieldLocation,
    ForecastLocation,
    GeoPolygonSite,
    PartialError,
    Project,
    ProjectForecastBundle,
    ProviderConnection,
    Organisation,
    TelemetryReading,
    WeatherExchangeRow,
    WeatherForecastReport,
)
from xiaoma_bridge.infrastructure.auth.token_auth import XiaomaTokenAuthenticator
from xiaoma_bridge.infrastructure.http.circuit_breaker import CircuitBreaker
from xiaoma_bridge.infrastructure.http.client import ResilientHttpClient
from xiaoma_bridge.infrastructure.http.rate_limiter import TokenBucketRateLimiter
from xiaoma_bridge.infrastructure.xiaoma.inventory_client import XiaomaInventoryClient
from xiaoma_bridge.infrastructure.xiaoma.telemetry_client import XiaomaTelemetryClient

logger = logging.getLogger("xiaoma_bridge.live")

DEFAULT_XIAOMA_PROJECT_ID = "xiaoma-cloud-workspace"


class LiveXiaomaProvider:
    """Read-only live provider backed by https://backend-zs.farmapi.xiaomaiot.com."""

    def __init__(
        self,
        settings: BridgeSettings,
        *,
        circuit_breaker: CircuitBreaker | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.cb = circuit_breaker or CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_timeout_sec=settings.circuit_recovery_sec,
        )
        self.rl = TokenBucketRateLimiter(
            rate_per_sec=settings.rate_limit_rps,
            burst=settings.rate_limit_burst,
        )
        self.auth = XiaomaTokenAuthenticator(
            base_url=settings.base_url,
            allowed_host_suffix=settings.allowed_host_suffix,
            appid=settings.appid.get_secret_value(),
            app_key=settings.app_key.get_secret_value(),
            token_ttl_sec=settings.token_ttl_sec,
            refresh_margin_sec=settings.token_refresh_margin_sec,
            timeout_sec=settings.request_timeout_sec,
            transport=transport,
        )
        self.http = ResilientHttpClient(
            allowed_host_suffix=settings.allowed_host_suffix,
            timeout_sec=settings.request_timeout_sec,
            max_retries=settings.max_retries,
            circuit_breaker=self.cb,
            rate_limiter=self.rl,
            auth=self.auth,
            transport=transport,
        )
        self.inventory = XiaomaInventoryClient(
            self.http,
            base_url=settings.base_url,
            server_timezone=settings.server_timezone,
            coord_system=settings.coord_system,
        )
        self.telemetry = XiaomaTelemetryClient(
            self.http,
            base_url=settings.base_url,
            server_timezone=settings.server_timezone,
            read_only_mode=settings.read_only_mode,
            staleness_threshold_sec=settings.staleness_threshold_sec,
        )
        self._cached_devices: list[Device] = []
        self._cached_specials: dict[str, list[dict[str, Any]]] = {}
        self._cached_online: dict[str, tuple[bool | None, datetime | None]] = {}
        self._cached_snapshots: list[DeviceTelemetrySnapshot] = []

    async def aclose(self) -> None:
        await self.http.aclose()
        await self.auth.aclose()

    async def list_projects(self) -> list[Project]:
        return [
            Project(
                id=DEFAULT_XIAOMA_PROJECT_ID,
                name="Xiaoma IoT Cloud Workspace",
                description="Không gian quản lý thiết bị nông nghiệp thông minh Xiaoma (HTTP v6 + MQTT V1.6)",
                role="OWNER",
                organisation=Organisation(
                    id="org-xiaoma-01",
                    name="Xiaoma Smart Agriculture",
                    schema_name="xiaoma_iot",
                ),
            )
        ]

    async def list_devices(self, project_id: str) -> list[Device]:
        chunks = await self.inventory.list_device_chunks()
        monitors = await self.inventory.list_outdoor_monitors()
        specials = await self.inventory.list_special_devices()

        unique_macs = sorted(
            {c.mac for c in chunks}
            | {str(m.get("mac") or "").strip() for m in monitors if m.get("mac")}
            | {
                str(item.get("mac") or "").strip()
                for items in specials.values()
                for item in items
                if item.get("mac")
            }
        )
        online_map: dict[str, tuple[bool | None, datetime | None]] = {}
        for mac in unique_macs:
            try:
                online_map[mac] = await self.inventory.query_online_status(mac)
            except Exception:
                online_map[mac] = (None, None)

        devices = self.inventory.build_device_inventory(
            chunks=chunks,
            monitors=monitors,
            specials=specials,
            online_map=online_map,
        )
        self._cached_devices = devices
        self._cached_specials = specials
        self._cached_online = online_map
        return devices

    async def list_fields(self, project_id: str) -> list[FieldLocation]:
        sites: list[GeoPolygonSite] = []
        for dev in self._cached_devices:
            if dev.coordinates is not None:
                sites.append(
                    GeoPolygonSite(
                        id=f"site-{dev.id}",
                        name=dev.name,
                        category=dev.source_code,
                        geojson={
                            "type": "Point",
                            "coordinates": [dev.coordinates.longitude, dev.coordinates.latitude],
                        },
                    )
                )
        if not sites:
            return []
        return [
            FieldLocation(
                id="field-xiaoma-main",
                project_id=project_id,
                name="Khu vực thiết bị Xiaoma",
                category="IoT Station",
                is_default=True,
                sites=sites,
            )
        ]

    async def list_assets(self, project_id: str) -> list[Asset]:
        assets: list[Asset] = []
        for dev in self._cached_devices:
            ctrl_channels = [c for c in dev.channels if c.kind == "control"]
            if ctrl_channels:
                assets.append(
                    Asset(
                        id=f"asset-{dev.id}",
                        project_id=project_id,
                        name=dev.name,
                        asset_type="Smart Control Gateway",
                        description=f"{len(ctrl_channels)} kênh điều khiển (Chế độ chỉ đọc)",
                        make="XiaomaIoT",
                        model=dev.sensor_set_code or "ZLB/ZKB/ZFB",
                        position=dev.coordinates,
                    )
                )
        return assets

    async def list_providers(self, project_id: str) -> list[ProviderConnection]:
        return [
            ProviderConnection(
                id="xiaoma-cloud-v6",
                name="Xiaoma Cloud API v6",
                code="xiaoma_v6",
                status="CONNECTED" if self.cb.state.value != "OPEN" else "DEGRADED",
            ),
            ProviderConnection(
                id="xiaoma-mqtt-v16",
                name="Xiaoma MQTT V1.6 Binary Gateway",
                code="xiaoma_mqtt",
                status="CONNECTED",
            ),
        ]

    async def list_exchange_tokens(self, project_id: str) -> list[ExchangeTokenInfo]:
        return []

    async def list_alert_policies(self, project_id: str) -> list[AlertPolicy]:
        return [
            AlertPolicy(
                id="pol-xiaoma-offline",
                project_id=project_id,
                name="Cảnh báo mất kết nối thiết bị Xiaoma",
                entity_id=project_id,
                device_name="Tất cả thiết bị Xiaoma",
                status="ACTIVE",
                priority="HIGH",
                frequency_window_minutes=30,
                notification_types=["ERP_INCIDENT"],
                conditions=[
                    AlertCondition(
                        name="Device Offline",
                        condition_type="connectivity",
                        column="is_online",
                        operator="==",
                        threshold="0",
                    )
                ],
                message_template="Thiết bị Xiaoma ngoại tuyến quá ngưỡng cho phép",
            )
        ]

    async def list_alert_history(self, project_id: str, limit: int = 200) -> list[AlertHistoryItem]:
        alerts: list[AlertHistoryItem] = []
        now = datetime.now(timezone.utc)
        for dev in self._cached_devices:
            is_online, online_ts = self._cached_online.get(dev.external_id, (None, None))
            if is_online is False:
                alerts.append(
                    AlertHistoryItem(
                        id=f"alr-offline-{dev.id}",
                        project_id=project_id,
                        policy_name="Cảnh báo mất kết nối thiết bị Xiaoma",
                        device_name=dev.name,
                        rule_description=f"MAC {dev.external_id} đang ngoại tuyến (is_online=0)",
                        delivery_status="Open",
                        notification_count=1,
                        triggered_at_utc=online_ts or now,
                    )
                )
        return alerts[:limit]

    async def fetch_batch_telemetry(
        self,
        org_code: str,
        devices: list[Device],
        start_date: date,
        end_date: date,
        local_timezone: str,
    ) -> BatchTelemetryResult:
        snapshots: list[DeviceTelemetrySnapshot] = []
        errors: list[PartialError] = []

        special_index: dict[str, tuple[str, dict[str, Any]]] = {}
        for kind, items in self._cached_specials.items():
            for item in items:
                mac = str(item.get("mac") or "").strip()
                if mac:
                    special_index[mac] = (kind, item)

        for dev in devices:
            is_online, _ = self._cached_online.get(dev.external_id, (None, None))
            try:
                if dev.channels or dev.external_id not in special_index:
                    snap = await self.telemetry.fetch_latest_by_mac(dev, is_online=is_online)
                else:
                    kind, raw_item = special_index[dev.external_id]
                    snap = self.telemetry.map_special_device_snapshot(dev, kind, raw_item)
                snapshots.append(snap)
            except XiaomaError as exc:
                errors.append(
                    PartialError(
                        target_id=dev.id,
                        endpoint="/v6/device_chunk/end_data/one",
                        status_code=exc.http_status_hint,
                        message=str(exc),
                    )
                )
            except Exception as exc:
                errors.append(
                    PartialError(
                        target_id=dev.id,
                        endpoint="/v6/device_chunk/end_data/one",
                        status_code=500,
                        message=f"Unexpected telemetry failure: {type(exc).__name__}",
                    )
                )

        self._cached_snapshots = snapshots
        return BatchTelemetryResult(snapshots=snapshots, errors=errors)

    async def fetch_device_history(
        self,
        project_id: str,
        device: Device,
        hours: int = 24,
    ) -> list[TelemetryReading]:
        now = datetime.now(timezone.utc)
        start = now - timedelta(hours=min(24, max(1, hours)))
        readings: list[TelemetryReading] = []
        seen_channels: set[tuple[int, str]] = set()
        for ch in device.channels:
            if ch.kind != "sensor" or not ch.data_class:
                continue
            key = (ch.address, ch.data_class)
            if key in seen_channels:
                continue
            seen_channels.add(key)
            try:
                rows = await self.telemetry.fetch_interval_24h(
                    device,
                    address=ch.address,
                    data_class=ch.data_class,
                    start_time=start,
                    stop_time=now,
                    time_class="h",
                    time_number=1,
                    unit=ch.unit,
                )
                readings.extend(rows)
            except Exception as exc:
                logger.warning(
                    "Skipping 24h interval hydration for channel",
                    extra={"mac": device.external_id, "data_class": ch.data_class, "error": str(exc)},
                )
        return readings

    async def fetch_weather_exchange(
        self,
        org_code: str,
        project_id: str,
        limit: int = 15000,
    ) -> list[WeatherExchangeRow]:
        rows: list[WeatherExchangeRow] = []
        for snap in self._cached_snapshots:
            if not snap.readings or not snap.latest_timestamp_utc:
                continue
            by_metric = {r.metric: r.value for r in snap.readings if r.value is not None}
            if not any(k in by_metric for k in ("temperature", "humidity", "wind_velocity", "rainfall")):
                continue
            rows.append(
                WeatherExchangeRow(
                    code=snap.external_id,
                    time=snap.latest_timestamp_utc,
                    temperature_avg=by_metric.get("temperature"),
                    humidity_avg=by_metric.get("humidity"),
                    dewpoint_avg=by_metric.get("dewpoint_temperature"),
                    atmos_pressure_avg=by_metric.get("air_pressure"),
                    rainfall=by_metric.get("rainfall"),
                    wind_speed_avg=by_metric.get("wind_velocity"),
                    wind_dir_deg_avg=by_metric.get("wind_direction"),
                    solar_rad_avg=by_metric.get("solar_radiation"),
                    uv_index_avg=by_metric.get("ultraviolet"),
                )
            )
        return rows[:limit]

    async def fetch_project_forecast(self, project_id: str) -> ProjectForecastBundle:
        first_coords = next(
            (d.coordinates for d in self._cached_devices if d.coordinates is not None), None
        )
        loc = (
            ForecastLocation(
                name="Xiaoma IoT Farm",
                latitude=first_coords.latitude,
                longitude=first_coords.longitude,
                time_zone=self.settings.local_timezone,
            )
            if first_coords
            else None
        )
        return ProjectForecastBundle(
            project_id=project_id,
            met_norway=WeatherForecastReport(
                provider="Xiaoma Telemetry Snapshot",
                status="DISCONNECTED",
                location=loc,
            ),
            janes_weather=WeatherForecastReport(
                provider="Not Configured",
                status="DISCONNECTED",
            ),
        )
