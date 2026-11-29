"""Pure Xiaoma IoT MQTT Integration Specification V1.6 Binary Protocol Parser & Guard.

Implements:
- Frame format: Header(0xAA, 1B) + Address(2B BE) + CommandCode(1B) + DataLength(1B) + CRC(2B BE) + Data(NB)
- CRC-16/MODBUS (polynomial x^16 + x^15 + x^2 + 1 => 0xA001)
- Multi-group sensor report 0xE6 decoding with Appendix 6.1 (91 sensor codes) & sign-inversion rule
- Uplink receipt decoding: 0xDC, 0xDD, 0xE7, 0xFB, 0x53, 0x7B, 0x85, 0x8F, 0xF3, 0xF4, 0x45, 0x47
- Read-Only safety guard blocking control write frames when read_only=True
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from xiaoma_bridge.core.exceptions import ProtocolDecodeError, SecurityViolationError
from xiaoma_bridge.domain.models import MqttFrame, MqttReceipt, TelemetryReading
from xiaoma_bridge.domain.normalizers import lithium_mv_to_pct, normalize_unit


@dataclass(frozen=True)
class SensorSpec:
    code: int
    metric: str
    name_en: str
    supports_negative: bool
    decimal_places: int
    unit: str


# Appendix 6.1 Sensor Types (PDF pages 27-30)
SENSOR_CODE_TABLE: dict[int, SensorSpec] = {
    0x01: SensorSpec(0x01, "temperature", "Air Temperature/Humidity Combo (Deprecated)", True, 1, "°C"),
    0x02: SensorSpec(0x02, "illumination", "Light Intensity", False, 0, "lx"),
    0x03: SensorSpec(0x03, "co2", "Carbon Dioxide", False, 0, "ppm"),
    0x04: SensorSpec(0x04, "soil_temperature", "Soil Temperature/Humidity Combo (Deprecated)", True, 1, "°C"),
    0x05: SensorSpec(0x05, "soil_ph", "Soil PH", False, 1, "pH"),
    0x06: SensorSpec(0x06, "soil_ec", "Soil Electrical Conductivity (EC)", False, 0, "µS/cm"),
    0x07: SensorSpec(0x07, "wind_velocity", "Wind Speed", False, 1, "m/s"),
    0x08: SensorSpec(0x08, "wind_direction", "Wind Direction", False, 0, "deg"),
    0x09: SensorSpec(0x09, "sleet", "Rain/Snow Status", False, 0, ""),
    0x0A: SensorSpec(0x0A, "rainfall", "Rainfall", False, 1, "mm"),
    0x0B: SensorSpec(0x0B, "water_ec", "Solution Electrical Conductivity (EC)", False, 0, "µS/cm"),
    0x0C: SensorSpec(0x0C, "water_ph", "Solution PH", False, 1, "pH"),
    0x0D: SensorSpec(0x0D, "water_temperature", "Solution Temperature", True, 1, "°C"),
    0x0E: SensorSpec(0x0E, "pm25", "PM2.5", False, 0, "µg/m³"),
    0x0F: SensorSpec(0x0F, "pm10", "PM10", False, 0, "µg/m³"),
    0x10: SensorSpec(0x10, "noise", "Noise", False, 1, "dB"),
    0x11: SensorSpec(0x11, "air_pressure", "Atmospheric Pressure", False, 1, "kPa"),
    0x12: SensorSpec(0x12, "temperature", "Air Temperature", True, 1, "°C"),
    0x13: SensorSpec(0x13, "humidity", "Air Humidity", False, 1, "%"),
    0x14: SensorSpec(0x14, "soil_temperature", "Soil Temperature", True, 1, "°C"),
    0x15: SensorSpec(0x15, "soil_humidity", "Soil Moisture", False, 1, "%"),
    0x16: SensorSpec(0x16, "electric", "Current", False, 3, "A"),
    0x17: SensorSpec(0x17, "electric_energy", "Electric Energy", False, 2, "kWh"),
    0x18: SensorSpec(0x18, "frequency", "Frequency", False, 2, "Hz"),
    0x19: SensorSpec(0x19, "ultraviolet", "UV Radiation", False, 0, "µW/cm²"),
    0x1A: SensorSpec(0x1A, "soil_nitrogen", "Soil Nitrogen Content", False, 0, "mg/kg"),
    0x1B: SensorSpec(0x1B, "soil_phosphorus", "Soil Phosphorus Content", False, 0, "mg/kg"),
    0x1C: SensorSpec(0x1C, "soil_potassium", "Soil Potassium Content", False, 0, "mg/kg"),
    0x1D: SensorSpec(0x1D, "water_oxygen", "Solution Dissolved Oxygen", False, 2, "mg/L"),
    0x1E: SensorSpec(0x1E, "water_turbidity", "Solution Turbidity", False, 0, "NTU"),
    0x1F: SensorSpec(0x1F, "water_ammonia", "Solution Ammonia Nitrogen", False, 0, "mg/L"),
    0x20: SensorSpec(0x20, "solar_radiation", "Solar Radiation", False, 0, "W/m²"),
    0x21: SensorSpec(0x21, "flow", "Flow Volume", False, 0, "L"),
    0x22: SensorSpec(0x22, "ammonia", "Ammonia", False, 1, "ppm"),
    0x23: SensorSpec(0x23, "hydrogen_sulfide", "Hydrogen Sulfide", False, 1, "ppm"),
    0x24: SensorSpec(0x24, "foliage_temperature", "Leaf Surface Temperature", True, 1, "°C"),
    0x25: SensorSpec(0x25, "foliage_humidity", "Leaf Surface Moisture", False, 1, "%"),
    0x26: SensorSpec(0x26, "solution_salinity", "Solution Salinity", False, 0, "mg/L"),
    0x27: SensorSpec(0x27, "solar_power", "Solar Power", False, 1, "W"),
    0x28: SensorSpec(0x28, "wind_power", "Wind Power", False, 1, "W"),
    0x29: SensorSpec(0x29, "soil_salinity", "Soil Salinity", False, 0, "ppm"),
    0x2A: SensorSpec(0x2A, "oxygen", "Oxygen Content", False, 1, "%"),
    0x2B: SensorSpec(0x2B, "nitrate", "Nitrate Ion", False, 1, "mg/L"),
    0x2C: SensorSpec(0x2C, "cod", "Chemical Oxygen Demand (COD)", False, 1, "mg/L"),
    0x2D: SensorSpec(0x2D, "longitude", "Longitude", False, 6, "deg"),
    0x2E: SensorSpec(0x2E, "latitude", "Latitude", False, 6, "deg"),
    0x2F: SensorSpec(0x2F, "altitude", "Altitude", False, 0, "m"),
    0x30: SensorSpec(0x30, "evaporation", "Evaporation", False, 1, "mm"),
    0x31: SensorSpec(0x31, "pressure", "Pressure Transmitter", False, 0, "kPa"),
    0x32: SensorSpec(0x32, "level", "Liquid Level", False, 3, "m"),
    0x33: SensorSpec(0x33, "instantaneous_flow", "Instantaneous Flow Rate", False, 1, "m³/h"),
    0x34: SensorSpec(0x34, "soil_calcium", "Soil Calcium Ion Content", False, 0, "mg/kg"),
    0x35: SensorSpec(0x35, "dewpoint_temperature", "Dew Point Temperature", True, 1, "°C"),
    0x36: SensorSpec(0x36, "ozone", "Ozone", False, 2, "ppm"),
    0x37: SensorSpec(0x37, "negative_oxygen", "Negative Oxygen Ions", False, 0, "ions/cm³"),
    0x38: SensorSpec(0x38, "flow_m", "Cumulative Flow", False, 2, "m³"),
    0x39: SensorSpec(0x39, "level_cm", "Liquid Level (cm)", True, 1, "cm"),
    0x40: SensorSpec(0x40, "sunshine_hours", "Sunshine Hours", False, 1, "h"),
    0x41: SensorSpec(0x41, "orp", "Oxidation-Reduction Potential (ORP)", True, 0, "mV"),
    0x42: SensorSpec(0x42, "photosynthetically_radiation", "Photosynthetically Active Radiation (PAR)", False, 0, "µmol/(m²·s)"),
    0x43: SensorSpec(0x43, "liquid_flow_rate", "Liquid Flow Velocity", False, 3, "m/s"),
    0x44: SensorSpec(0x44, "fruit_diamete", "Fruit Diameter", False, 2, "mm"),
    0x45: SensorSpec(0x45, "water_potassium", "Solution Potassium Ion", False, 2, "mg/L"),
    0x46: SensorSpec(0x46, "water_ammonium", "Solution Ammonium Ion", False, 2, "mg/L"),
    0x47: SensorSpec(0x47, "inclinometer_x", "Tilt Sensor X-Axis", True, 2, "deg"),
    0x48: SensorSpec(0x48, "inclinometer_y", "Tilt Sensor Y-Axis", True, 2, "deg"),
    0x49: SensorSpec(0x49, "total_dissolved_solids", "Total Dissolved Solids (TDS)", False, 0, "mg/L"),
    0x4A: SensorSpec(0x4A, "practical_salinity", "Practical Salinity", False, 1, "PSU"),
    0x4B: SensorSpec(0x4B, "pressure_signal", "Pressure Signal", False, 0, ""),
    0x4C: SensorSpec(0x4C, "evaporation_height", "Evaporation Height", False, 0, "mm"),
    0x4D: SensorSpec(0x4D, "evaporation_weight", "Evaporation Weight", False, 0, "g"),
    0x4E: SensorSpec(0x4E, "lightning_strike_count", "Lightning Strike Count", False, 0, "count"),
    0x4F: SensorSpec(0x4F, "battery_mv", "Battery Level", False, 0, "mV"),
    0x50: SensorSpec(0x50, "solar_panel_mv", "Solar Panel Voltage", False, 0, "mV"),
    0x51: SensorSpec(0x51, "liquid_level_signal", "Liquid Level Signal", False, 0, ""),
    0x52: SensorSpec(0x52, "flow_ml", "Cumulative Flow (ml)", False, 0, "ml"),
    0x53: SensorSpec(0x53, "flow_velocity_lpm", "Flow Velocity (L/min)", False, 1, "L/min"),
    0x54: SensorSpec(0x54, "carbon_monoxide", "Carbon Monoxide", False, 0, "ppm"),
    0x55: SensorSpec(0x55, "ozone_low_res", "Ozone (0.1 ppm)", False, 1, "ppm"),
    0x56: SensorSpec(0x56, "sulfur_dioxide", "Sulfur Dioxide", False, 1, "ppm"),
    0x57: SensorSpec(0x57, "nitrogen_dioxide", "Nitrogen Dioxide", False, 1, "ppm"),
    0x58: SensorSpec(0x58, "pm1_0", "PM1.0", False, 0, "µg/m³"),
    0x59: SensorSpec(0x59, "voc", "Volatile Organic Compounds (VOC)", False, 2, "mg/m³"),
    0x5A: SensorSpec(0x5A, "pressure_mpa", "Pressure (MPa)", False, 2, "MPa"),
    0x5B: SensorSpec(0x5B, "bidirectional_level", "Bidirectional Liquid Level", True, 3, "m"),
    0x5C: SensorSpec(0x5C, "air_distance", "Air Distance", False, 3, "m"),
    0x5D: SensorSpec(0x5D, "electric_voltage", "Electric Meter Voltage", False, 1, "V"),
    0x5E: SensorSpec(0x5E, "electric_current", "Electric Meter Current", False, 3, "A"),
    0x5F: SensorSpec(0x5F, "instantaneous_power", "Instantaneous Power", False, 1, "W"),
    0x60: SensorSpec(0x60, "door_magnetic", "door_magnetic", False, 0, ""),
    0x61: SensorSpec(0x61, "cell_signal_quality", "Cell Signal Quality", False, 0, ""),
}

CONTROL_STATUS_MAP: dict[int, str] = {
    0x00: "UNKNOWN",
    0x01: "FORWARD",
    0x02: "REVERSE",
    0x03: "STOP",
    0x05: "ON",
    0x06: "OFF",
}

_WRITE_COMMANDS = frozenset({0x1C, 0x27, 0x34, 0x3B, 0x46, 0x52})


def crc16_modbus(data: bytes) -> int:
    """Compute CRC-16/MODBUS checksum (polynomial x^16 + x^15 + x^2 + 1 => 0xA001)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def verify_frame_crc(raw: bytes) -> bool:
    """Verify Xiaoma V1.6 frame header, length, and CRC-16/MODBUS (with CRC bytes zeroed)."""
    if len(raw) < 7 or raw[0] != 0xAA:
        return False
    data_len = raw[4]
    if len(raw) != 7 + data_len:
        return False
    expected_crc = (raw[5] << 8) | raw[6]
    buf = bytearray(raw)
    buf[5] = 0
    buf[6] = 0
    return crc16_modbus(bytes(buf)) == expected_crc


def parse_frame(raw: bytes | str) -> MqttFrame:
    """Parse and CRC-verify a Xiaoma V1.6 binary/HEX MQTT frame."""
    if isinstance(raw, str):
        cleaned = raw.strip().replace(" ", "")
        if not cleaned or len(cleaned) % 2 != 0:
            raise ProtocolDecodeError("Invalid HEX frame string")
        try:
            frame_bytes = bytes.fromhex(cleaned)
        except ValueError as exc:
            raise ProtocolDecodeError("Malformed HEX characters in MQTT frame") from exc
    else:
        frame_bytes = bytes(raw)

    if len(frame_bytes) < 7:
        raise ProtocolDecodeError(f"Frame too short: {len(frame_bytes)} bytes")
    if frame_bytes[0] != 0xAA:
        raise ProtocolDecodeError(f"Invalid header byte 0x{frame_bytes[0]:02X}, expected 0xAA")
    data_len = frame_bytes[4]
    if len(frame_bytes) != 7 + data_len:
        raise ProtocolDecodeError(
            f"Frame length mismatch: header declares {data_len} payload bytes, got {len(frame_bytes) - 7}"
        )
    if not verify_frame_crc(frame_bytes):
        raise ProtocolDecodeError("CRC-16/MODBUS checksum verification failed")

    return MqttFrame(
        header=frame_bytes[0],
        address=(frame_bytes[1] << 8) | frame_bytes[2],
        command_code=frame_bytes[3],
        data_length=data_len,
        crc=(frame_bytes[5] << 8) | frame_bytes[6],
        data=frame_bytes[7:],
        raw_hex=" ".join(f"{b:02X}" for b in frame_bytes),
    )


def _is_write_command(cmd_code: int, payload: bytes) -> bool:
    if cmd_code in _WRITE_COMMANDS:
        return True
    if cmd_code == 0x7A and payload and payload[0] == 0x01:
        return True
    if cmd_code == 0x85 and payload and payload[0] == 0x02:
        return True
    return False


def build_frame(
    address: int,
    command_code: int,
    payload: bytes = b"",
    *,
    read_only: bool = True,
) -> bytes:
    """Build a Xiaoma V1.6 downlink frame with CRC-16/MODBUS; blocks writes in read_only mode."""
    if read_only and _is_write_command(command_code, payload):
        raise SecurityViolationError(
            f"Downlink write command 0x{command_code:02X} blocked in read-only mode"
        )
    if len(payload) > 255:
        raise ProtocolDecodeError("Payload exceeds 255-byte limit")
    buf = bytearray(7 + len(payload))
    buf[0] = 0xAA
    buf[1] = (address >> 8) & 0xFF
    buf[2] = address & 0xFF
    buf[3] = command_code & 0xFF
    buf[4] = len(payload)
    buf[5] = 0
    buf[6] = 0
    buf[7:] = payload
    crc = crc16_modbus(bytes(buf))
    buf[5] = (crc >> 8) & 0xFF
    buf[6] = crc & 0xFF
    return bytes(buf)


def decode_e6_sensor_report(
    frame: MqttFrame,
    *,
    mac: str,
    timestamp_utc: datetime | None = None,
    source_code: str = "mqtt_v16",
) -> list[TelemetryReading]:
    """Decode 0xE6 Multi-Group Sensor Data Report into canonical TelemetryReading list."""
    if frame.command_code != 0xE6:
        raise ProtocolDecodeError(f"Expected 0xE6 command, got 0x{frame.command_code:02X}")
    if len(frame.data) % 8 != 0:
        raise ProtocolDecodeError("0xE6 payload length must be a multiple of 8 bytes")

    ts = (timestamp_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clean_mac = mac.strip()
    readings: list[TelemetryReading] = []

    for offset in range(0, len(frame.data), 8):
        grp = frame.data[offset : offset + 8]
        sensor_addr = grp[0]
        sensor_code = grp[2]
        data_len = grp[3]
        raw4 = grp[4:8]

        spec = SENSOR_CODE_TABLE.get(sensor_code)
        metric = spec.metric if spec else f"sensor_0x{sensor_code:02x}"
        decimals = spec.decimal_places if spec else 0
        supports_neg = spec.supports_negative if spec else False
        unit = normalize_unit(spec.unit) if spec else ""

        raw_int = int.from_bytes(raw4, "big", signed=False)
        if supports_neg and 1 <= data_len <= 4:
            sign_byte = raw4[4 - data_len]
            if sign_byte >= 0x80:
                modulus = 1 << (8 * data_len)
                signed_val = -((modulus - raw_int) & (modulus - 1))
                # If raw_int equals modulus - raw_int (exact 0x8000), handle cleanly:
                if raw_int <= modulus:
                    signed_val = -(modulus - raw_int)
                value = round(signed_val / (10**decimals), decimals)
            else:
                value = round(raw_int / (10**decimals), decimals)
        else:
            value = round(raw_int / (10**decimals), decimals)

        readings.append(
            TelemetryReading(
                device_id=clean_mac,
                external_id=clean_mac,
                source_code=source_code,
                metric=metric,
                value=float(value),
                unit=unit,
                depth_level=int(sensor_addr),
                timestamp_utc=ts,
            )
        )
    return readings


def decode_uplink_receipt(frame: MqttFrame) -> MqttReceipt:
    """Decode Xiaoma V1.6 uplink control/query receipt frames."""
    cmd = frame.command_code
    d = frame.data

    if cmd == 0xDC and len(d) >= 9:
        return MqttReceipt(
            command_code=cmd,
            kind="relay_control_receipt",
            address=d[0],
            success=(d[8] == 0x01),
            details={
                "module_address": d[0],
                "channel": d[1],
                "action": CONTROL_STATUS_MAP.get(d[2], f"0x{d[2]:02X}"),
                "duration_sec": int.from_bytes(d[3:7], "big"),
            },
        )

    if cmd == 0xDD and len(d) >= 11:
        relays = {
            f"relay_{idx}": CONTROL_STATUS_MAP.get(d[idx], "UNKNOWN")
            for idx in range(1, 11)
        }
        return MqttReceipt(
            command_code=cmd,
            kind="relay_status_response",
            address=d[0],
            success=True,
            details={"module_address": d[0], "relays": relays},
        )

    if cmd == 0xE7 and len(d) >= 4:
        batt_mv = int.from_bytes(d[2:4], "big")
        return MqttReceipt(
            command_code=cmd,
            kind="wireless_decoder_receipt",
            address=frame.address,
            success=True,
            details={
                "channel": d[0],
                "status": CONTROL_STATUS_MAP.get(d[1], "UNKNOWN"),
                "battery_mv": batt_mv,
                "battery_pct": lithium_mv_to_pct(batt_mv),
            },
        )

    if cmd == 0xFB and len(d) >= 4:
        return MqttReceipt(
            command_code=cmd,
            kind="wired_decoder_receipt",
            address=d[0],
            success=True,
            details={
                "zfb_address": d[0],
                "decoder_address": d[1],
                "channel": d[2],
                "status": CONTROL_STATUS_MAP.get(d[3], "UNKNOWN"),
            },
        )

    if cmd == 0x53 and len(d) >= 7:
        return MqttReceipt(
            command_code=cmd,
            kind="4g_decoder_receipt",
            address=frame.address,
            success=(d[6] == 0x01),
            details={
                "channel": frame.address,
                "action": CONTROL_STATUS_MAP.get(d[0], "UNKNOWN"),
                "delay_sec": int.from_bytes(d[1:5], "big"),
            },
        )

    if cmd == 0x7B and d:
        msg_type = d[0]
        if msg_type == 0x01 and len(d) >= 14:
            batt_raw = int.from_bytes(d[9:11], "big")
            solar_raw = int.from_bytes(d[11:13], "big")
            batt_mv = None if batt_raw == 0xFFFF else batt_raw
            solar_mv = None if solar_raw == 0xFFFF else solar_raw
            return MqttReceipt(
                command_code=cmd,
                kind="digital_valve_control_response",
                address=frame.address,
                success=(d[13] == 0x01),
                details={
                    "port": d[1],
                    "opening_pct": min(100, d[2]),
                    "delay_sec": int.from_bytes(d[4:8], "big"),
                    "battery_mv": batt_mv,
                    "battery_pct": lithium_mv_to_pct(batt_mv),
                    "solar_panel_mv": solar_mv,
                },
            )
        if msg_type == 0x02 and len(d) >= 5:
            p1 = None if d[1] == 0xFF else d[1]
            p2 = None if d[2] == 0xFF else d[2]
            return MqttReceipt(
                command_code=cmd,
                kind="digital_valve_query_response",
                address=frame.address,
                success=True,
                details={"port_1_pct": p1, "port_2_pct": p2},
            )

    if cmd == 0x85 and len(d) >= 7 and d[0] == 0xFF:
        resp_flag = d[1]
        if resp_flag == 0x01:
            ok = d[6] == 0x01
            return MqttReceipt(
                command_code=cmd,
                kind="wired_decoder_v3_query_response",
                address=d[2],
                success=ok,
                details={
                    "zfb_address": d[2],
                    "decoder_address": d[3],
                    "channel": d[4],
                    "status": CONTROL_STATUS_MAP.get(d[5], "UNKNOWN") if ok else "UNKNOWN",
                },
            )
        if resp_flag == 0x02 and len(d) >= 13:
            return MqttReceipt(
                command_code=cmd,
                kind="wired_decoder_v3_control_response",
                address=d[2],
                success=(d[12] == 0x01),
                details={
                    "zfb_address": d[2],
                    "decoder_address": d[3],
                    "channel": d[4],
                    "target_status": CONTROL_STATUS_MAP.get(d[5], "UNKNOWN"),
                    "control_mode": d[6],
                    "flow_meter_address": d[7],
                    "param_value": int.from_bytes(d[8:12], "big"),
                },
            )

    if cmd == 0x8F and len(d) >= 5 and d[0] == 0xFF:
        ok = d[4] == 0x01
        return MqttReceipt(
            command_code=cmd,
            kind="decoder_status_response",
            address=frame.address,
            success=ok,
            details={
                "channel": "4G" if d[2] == 0xFF else d[2],
                "status": CONTROL_STATUS_MAP.get(d[3], "UNKNOWN") if ok else "UNKNOWN",
            },
        )

    if cmd in (0xF3, 0xF4) and len(d) >= 1:
        return MqttReceipt(
            command_code=cmd,
            kind="sensor_read_count_response",
            address=frame.address,
            success=True,
            details={"sensor_read_count": d[0]},
        )

    if cmd in (0x45, 0x47) and len(d) >= 2:
        return MqttReceipt(
            command_code=cmd,
            kind="sensor_read_interval_response",
            address=frame.address,
            success=True,
            details={"interval_sec": int.from_bytes(d[0:2], "big")},
        )

    raise ProtocolDecodeError(f"Unsupported or malformed uplink receipt 0x{cmd:02X}")
