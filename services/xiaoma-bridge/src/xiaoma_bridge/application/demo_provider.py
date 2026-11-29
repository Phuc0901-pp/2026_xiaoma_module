"""Demo Xiaoma IoT Provider for offline CI, tests, and local verification (zero secrets)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import math

from xiaoma_bridge.domain.models import (
    AlertCondition,
    AlertHistoryItem,
    AlertPolicy,
    Asset,
    BatchTelemetryResult,
    Coordinates,
    Device,
    DeviceMetadata,
    DeviceTelemetrySnapshot,
    ExchangeTokenInfo,
    FieldLocation,
    ForecastDay,
    ForecastLocation,
    ForecastStep,
    GeoPolygonSite,
    Organisation,
    Project,
    ProjectForecastBundle,
    ProviderConnection,
    TelemetryReading,
    WeatherExchangeRow,
    WeatherForecastReport,
    XiaomaDeviceChunk,
)


class DemoXiaomaProvider:
    """Deterministic in-memory Xiaoma farm simulator with 5 realistic owned devices."""

    PROJECT_ID = "xiaoma-demo-farm-01"

    def __init__(self) -> None:
        self._tick = 0

    def bump_tick(self) -> None:
        self._tick += 1

    async def list_projects(self) -> list[Project]:
        return [
            Project(
                id=self.PROJECT_ID,
                name="Trang trại Xiaoma Demo (TBSG AgTech)",
                description="Mạng lưới cảm biến & bộ điều khiển nông nghiệp Xiaoma IoT (HTTP v6 + MQTT V1.6)",
                role="OWNER",
                organisation=Organisation(
                    id="org-xiaoma-demo",
                    name="TBSG AgTech · Xiaoma",
                    schema_name="xiaoma_demo",
                ),
            )
        ]

    async def list_devices(self, project_id: str) -> list[Device]:
        now = datetime.now(timezone.utc)
        return [
            Device(
                id="868956040789855",
                name="Trạm Khí tượng Siêu âm Xiaoma #1",
                description="MAC 868956040789855 · 9 cảm biến thời tiết & bức xạ",
                external_id="868956040789855",
                source_code="weather_station",
                sensor_set_code="A000001,A000003,A000007,A000008,A000010",
                comm_type="4G/MQTT",
                active=True,
                coordinates=Coordinates(latitude=10.8231, longitude=106.6297),
                updated_at=now,
                channels=[
                    XiaomaDeviceChunk(uid="8689560407898551A000001:temperature", mac="868956040789855", address=1, class_num="A000001", device_class_id=1, data_class="temperature", name="Nhiệt độ không khí", unit="°C"),
                    XiaomaDeviceChunk(uid="8689560407898551A000001:humidity", mac="868956040789855", address=1, class_num="A000001", device_class_id=1, data_class="humidity", name="Độ ẩm không khí", unit="%"),
                    XiaomaDeviceChunk(uid="8689560407898551A000007", mac="868956040789855", address=1, class_num="A000007", device_class_id=26, data_class="wind_velocity", name="Tốc độ gió", unit="m/s"),
                    XiaomaDeviceChunk(uid="8689560407898551A000010", mac="868956040789855", address=1, class_num="A000010", device_class_id=29, data_class="rainfall", name="Lượng mưa", unit="mm"),
                ],
            ),
            Device(
                id="868956049101847",
                name="Cảm biến Đất Đa tầng NPK-EC-pH #2",
                description="MAC 868956049101847 · 6 cảm biến đất 2 tầng (10cm/20cm)",
                external_id="868956049101847",
                source_code="soil_probe",
                sensor_set_code="A000004,A000005,A000006,A000025,A000026,A000027",
                comm_type="LoRa/ZLB",
                active=True,
                coordinates=Coordinates(latitude=10.8245, longitude=106.6312),
                updated_at=now,
                channels=[
                    XiaomaDeviceChunk(uid="8689560491018471A000004:soil_temperature", mac="868956049101847", address=1, class_num="A000004", device_class_id=13, data_class="soil_temperature", name="Nhiệt độ đất", unit="°C"),
                    XiaomaDeviceChunk(uid="8689560491018471A000004:soil_humidity", mac="868956049101847", address=1, class_num="A000004", device_class_id=13, data_class="soil_humidity", name="Độ ẩm đất", unit="%"),
                    XiaomaDeviceChunk(uid="8689560491018471A000005", mac="868956049101847", address=1, class_num="A000005", device_class_id=22, data_class="soil_ph", name="pH đất", unit="pH"),
                    XiaomaDeviceChunk(uid="8689560491018471A000006", mac="868956049101847", address=1, class_num="A000006", device_class_id=24, data_class="soil_ec", name="EC đất", unit="µS/cm"),
                ],
            ),
            Device(
                id="866262049426801",
                name="Trạm Tưới & Châm phân Thủy canh ZFB #3",
                description="MAC 866262049426801 · 3 cảm biến nước / 4 van điện từ",
                external_id="866262049426801",
                source_code="water_fertigation",
                sensor_set_code="A000032,B000022",
                comm_type="4G/ZFB",
                active=True,
                coordinates=Coordinates(latitude=10.8218, longitude=106.6285),
                updated_at=now,
            ),
            Device(
                id="865328069328598",
                name="Đèn Bẫy Côn trùng Tự động #4",
                description="MAC 865328069328598 · Thiết bị bảo vệ thực vật",
                external_id="865328069328598",
                source_code="insect_monitor",
                sensor_set_code="SPECIAL_INSECT_KILL",
                comm_type="4G",
                active=True,
                coordinates=Coordinates(latitude=10.8251, longitude=106.6274),
                updated_at=now,
            ),
            Device(
                id="300001013220004",
                name="Trạm Phân tích Bào tử Nấm #5 (Bảo trì)",
                description="MAC 300001013220004 · Đang ngoại tuyến kiểm tra",
                external_id="300001013220004",
                source_code="spore_analyzer",
                sensor_set_code="SPECIAL_SPORE",
                comm_type="4G",
                active=False,
                coordinates=Coordinates(latitude=10.8205, longitude=106.6320),
                updated_at=now - timedelta(hours=6),
            ),
        ]

    async def list_fields(self, project_id: str) -> list[FieldLocation]:
        return [
            FieldLocation(
                id="field-xiaoma-demo",
                project_id=project_id,
                name="Khu Nông nghiệp Công nghệ cao Xiaoma",
                category="Greenhouse & Open Field",
                address="TP. Hồ Chí Minh, Việt Nam",
                is_default=True,
                sites=[
                    GeoPolygonSite(
                        id="site-xm-1",
                        name="Khu Nhà màng A1",
                        category="Greenhouse",
                        area=2.4,
                        geojson={
                            "type": "Polygon",
                            "coordinates": [
                                [
                                    [106.6280, 10.8210],
                                    [106.6325, 10.8210],
                                    [106.6325, 10.8255],
                                    [106.6280, 10.8255],
                                    [106.6280, 10.8210],
                                ]
                            ],
                        },
                    )
                ],
            )
        ]

    async def list_assets(self, project_id: str) -> list[Asset]:
        return [
            Asset(
                id="asset-zfb-01",
                project_id=project_id,
                name="Tủ van thông minh ZFB #3",
                asset_type="Smart Valve Controller",
                description="4 kênh van điện từ + đồng hồ lưu lượng (Chỉ đọc)",
                make="XiaomaIoT",
                model="ZFB-4G",
                position=Coordinates(latitude=10.8218, longitude=106.6285),
            )
        ]

    async def list_providers(self, project_id: str) -> list[ProviderConnection]:
        return [
            ProviderConnection(id="xiaoma-v6", name="Xiaoma Cloud API v6", code="xiaoma_v6", status="CONNECTED"),
            ProviderConnection(id="xiaoma-mqtt", name="Xiaoma MQTT V1.6", code="xiaoma_mqtt", status="CONNECTED"),
        ]

    async def list_alert_policies(self, project_id: str) -> list[AlertPolicy]:
        return [
            AlertPolicy(
                id="pol-xm-temp",
                project_id=project_id,
                name="Ngưỡng nhiệt độ nhà màng cao",
                entity_id="868956040789855",
                device_name="Trạm Khí tượng Siêu âm Xiaoma #1",
                status="ACTIVE",
                priority="HIGH",
                frequency_window_minutes=30,
                notification_types=["ERP_INCIDENT"],
                conditions=[
                    AlertCondition(name="High Temp", condition_type="value", column="temperature", operator=">", threshold="38")
                ],
                message_template="Nhiệt độ không khí vượt ngưỡng 38°C",
            )
        ]

    async def list_alert_history(self, project_id: str, limit: int = 200) -> list[AlertHistoryItem]:
        now = datetime.now(timezone.utc)
        return [
            AlertHistoryItem(
                id="alr-xm-001",
                project_id=project_id,
                policy_name="Cảnh báo mất kết nối thiết bị Xiaoma",
                device_name="Trạm Phân tích Bào tử Nấm #5 (Bảo trì)",
                rule_description="Thiết bị 300001013220004 ngoại tuyến > 6 giờ",
                delivery_status="Delivered",
                notification_count=1,
                triggered_at_utc=now - timedelta(hours=2),
            )
        ][:limit]

    async def fetch_batch_telemetry(
        self,
        org_code: str,
        devices: list[Device],
        start_date: date,
        end_date: date,
        local_timezone: str,
    ) -> BatchTelemetryResult:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        wave = math.sin(self._tick * 0.4)
        snapshots: list[DeviceTelemetrySnapshot] = []

        for dev in devices:
            if dev.id == "868956040789855":
                readings = [
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="temperature", value=round(29.4 + wave * 1.1, 2), unit="°C", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="humidity", value=round(72.5 - wave * 2.5, 2), unit="%", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="co2", value=round(425.0 + wave * 15.0, 1), unit="ppm", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="illumination", value=round(28400.0 + wave * 1200.0, 1), unit="lx", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="solar_radiation", value=round(612.0 + wave * 35.0, 1), unit="W/m²", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="wind_velocity", value=round(2.8 + abs(wave) * 1.2, 2), unit="m/s", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="wind_direction", value=135.0, unit="deg", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="rainfall", value=0.4, unit="mm", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="air_pressure", value=101.2, unit="kPa", timestamp_utc=now),
                ]
                snapshots.append(
                    DeviceTelemetrySnapshot(
                        device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code,
                        status="LIVE", latest_timestamp_utc=now, earliest_timestamp_utc=now,
                        readings=readings, metadata=DeviceMetadata(last_reported_utc=now, signal_strength_dbm=-63.0),
                        uom={r.metric: r.unit for r in readings},
                    )
                )
            elif dev.id == "868956049101847":
                readings = [
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_temperature", value=round(26.1 + wave * 0.4, 2), unit="°C", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_humidity", value=round(48.2 + wave * 1.5, 2), unit="%", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_ph", value=6.4, unit="pH", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_ec", value=420.0, unit="µS/cm", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_nitrogen", value=84.0, unit="mg/kg", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_phosphorus", value=46.0, unit="mg/kg", depth_level=1, timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="soil_potassium", value=132.0, unit="mg/kg", depth_level=1, timestamp_utc=now),
                ]
                snapshots.append(
                    DeviceTelemetrySnapshot(
                        device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code,
                        status="LIVE", latest_timestamp_utc=now, earliest_timestamp_utc=now,
                        readings=readings, metadata=DeviceMetadata(last_reported_utc=now, battery_level=86.5, signal_strength_dbm=-67.0),
                        uom={r.metric: r.unit for r in readings},
                    )
                )
            elif dev.id == "866262049426801":
                readings = [
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="flow", value=round(1420.0 + self._tick * 12.0, 1), unit="L", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="water_ec", value=1280.0, unit="µS/cm", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="water_ph", value=6.1, unit="pH", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="instantaneous_flow", value=round(4.6 + wave * 0.3, 2), unit="m³/h", timestamp_utc=now),
                ]
                snapshots.append(
                    DeviceTelemetrySnapshot(
                        device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code,
                        status="LIVE", latest_timestamp_utc=now, earliest_timestamp_utc=now,
                        readings=readings, metadata=DeviceMetadata(last_reported_utc=now, signal_strength_dbm=-61.0),
                        uom={r.metric: r.unit for r in readings},
                    )
                )
            elif dev.id == "865328069328598":
                readings = [
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="kill_bugs", value=float(69 + (self._tick % 5)), unit="count", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="battery_voltage", value=12.6, unit="V", timestamp_utc=now),
                    TelemetryReading(device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code, metric="solar_panel_voltage", value=18.2, unit="V", timestamp_utc=now),
                ]
                snapshots.append(
                    DeviceTelemetrySnapshot(
                        device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code,
                        status="LIVE", latest_timestamp_utc=now, earliest_timestamp_utc=now,
                        readings=readings, metadata=DeviceMetadata(last_reported_utc=now, signal_strength_dbm=-65.0),
                        uom={r.metric: r.unit for r in readings},
                    )
                )
            else:
                snapshots.append(
                    DeviceTelemetrySnapshot(
                        device_id=dev.id, external_id=dev.external_id, source_code=dev.source_code,
                        status="OFFLINE", latest_timestamp_utc=dev.updated_at, earliest_timestamp_utc=dev.updated_at,
                        readings=[], metadata=DeviceMetadata(last_reported_utc=dev.updated_at),
                    )
                )

        return BatchTelemetryResult(snapshots=snapshots, errors=[])

    async def fetch_device_history(
        self,
        project_id: str,
        device: Device,
        hours: int = 24,
    ) -> list[TelemetryReading]:
        if not device.active:
            return []
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        readings: list[TelemetryReading] = []
        for h in range(hours, 0, -1):
            ts = now - timedelta(hours=h)
            phase = math.sin(h * 0.35)
            if device.id == "868956040789855":
                readings.append(TelemetryReading(device_id=device.id, external_id=device.external_id, source_code=device.source_code, metric="temperature", value=round(27.5 + phase * 3.0, 2), unit="°C", timestamp_utc=ts))
                readings.append(TelemetryReading(device_id=device.id, external_id=device.external_id, source_code=device.source_code, metric="humidity", value=round(74.0 - phase * 6.0, 2), unit="%", timestamp_utc=ts))
            elif device.id == "868956049101847":
                readings.append(TelemetryReading(device_id=device.id, external_id=device.external_id, source_code=device.source_code, metric="soil_humidity", value=round(47.0 + phase * 2.5, 2), unit="%", depth_level=1, timestamp_utc=ts))
                readings.append(TelemetryReading(device_id=device.id, external_id=device.external_id, source_code=device.source_code, metric="soil_ec", value=round(415.0 + phase * 18.0, 1), unit="µS/cm", depth_level=1, timestamp_utc=ts))
            elif device.id == "866262049426801":
                readings.append(TelemetryReading(device_id=device.id, external_id=device.external_id, source_code=device.source_code, metric="instantaneous_flow", value=round(4.4 + abs(phase) * 0.8, 2), unit="m³/h", timestamp_utc=ts))
        return readings

    async def fetch_weather_exchange(
        self,
        org_code: str,
        project_id: str,
        limit: int = 15000,
    ) -> list[WeatherExchangeRow]:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        return [
            WeatherExchangeRow(
                code="868956040789855",
                time=now,
                temperature_avg=29.4,
                humidity_avg=72.5,
                atmos_pressure_avg=101.2,
                rainfall=0.4,
                wind_speed_avg=2.8,
                wind_dir_deg_avg=135.0,
                solar_rad_avg=612.0,
            )
        ][:limit]

    async def fetch_project_forecast(self, project_id: str) -> ProjectForecastBundle:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        steps = [
            ForecastStep(
                time_utc=now + timedelta(hours=i),
                temperature=round(28.0 + math.sin(i * 0.4) * 3.0, 1),
                humidity=round(74.0 - math.sin(i * 0.4) * 8.0, 1),
                pressure=1011.5,
                wind_speed=2.9,
                precipitation_1h=0.0 if i % 4 else 0.6,
                symbol="partlycloudy_day",
            )
            for i in range(12)
        ]
        days = [
            ForecastDay(
                date=(now + timedelta(days=d)).date().isoformat(),
                temperature_min=24.5,
                temperature_max=32.5,
                precipitation=1.2 if d % 2 == 0 else 0.0,
                symbol="partlycloudy_day",
                wind_max=4.2,
            )
            for d in range(5)
        ]
        return ProjectForecastBundle(
            project_id=project_id,
            met_norway=WeatherForecastReport(
                provider="Xiaoma Demo Weather",
                status="CONNECTED",
                location=ForecastLocation(
                    name="Trang trại Xiaoma Demo",
                    latitude=10.8231,
                    longitude=106.6297,
                    time_zone="Asia/Ho_Chi_Minh",
                ),
                updated_at_utc=now,
                days=days,
                steps=steps,
            ),
            janes_weather=WeatherForecastReport(provider="Not Configured", status="DISCONNECTED"),
        )
