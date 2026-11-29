"""Phase 2B Xiaoma IoT MQTT Integration Specification V1.6 Binary Protocol Tests (XM-UT-017 to XM-UT-024)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests.fixtures.xiaoma_fixtures import MQTT_VECTORS
from xiaoma_bridge.core.exceptions import ProtocolDecodeError, SecurityViolationError
from xiaoma_bridge.domain.mqtt_protocol import (
    SENSOR_CODE_TABLE,
    build_frame,
    crc16_modbus,
    decode_e6_sensor_report,
    decode_uplink_receipt,
    parse_frame,
    verify_frame_crc,
)


def test_xm_ut_017_crc16_modbus_verified_against_official_pdf_vectors() -> None:
    expected_vectors = [
        "air_temp_pos_5_9",
        "air_temp_and_hum",
        "air_temp_pos_and_neg",
        "relay_ctrl_on",
        "relay_ctrl_receipt",
        "relay_status_query",
        "relay_status_resp",
        "wireless_decoder_receipt_1",
        "valve_ctrl_resp_1",
        "v3_wired_ctrl_resp",
        "decoder_status_resp",
        "sensor_read_count_query",
        "sensor_read_interval_resp",
    ]
    for name in expected_vectors:
        frame = parse_frame(MQTT_VECTORS[name])
        assert frame.header == 0xAA

    # 1-bit tamper must fail CRC verification
    tampered = bytearray.fromhex(MQTT_VECTORS["air_temp_pos_5_9"])
    tampered[-1] ^= 0x01
    assert verify_frame_crc(bytes(tampered)) is False
    with pytest.raises(ProtocolDecodeError):
        parse_frame(bytes(tampered))
    assert crc16_modbus(b"\xAA\x00\x00\x33\x00\x00\x00") == 0x4E1E


def test_xm_ut_018_0xe6_positive_and_negative_sign_inversion_decoding() -> None:
    ts = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)
    f_multi = parse_frame(MQTT_VECTORS["air_temp_and_hum"])
    readings_1 = decode_e6_sensor_report(f_multi, mac="868956040789855", timestamp_utc=ts)
    assert len(readings_1) == 2
    assert readings_1[0].metric == "temperature" and readings_1[0].value == 5.9
    assert readings_1[1].metric == "humidity" and readings_1[1].value == 27.8

    f_neg = parse_frame(MQTT_VECTORS["air_temp_pos_and_neg"])
    readings_2 = decode_e6_sensor_report(f_neg, mac="868956040789855", timestamp_utc=ts)
    assert len(readings_2) == 2
    assert readings_2[0].value == 5.9 and readings_2[0].depth_level == 1
    assert readings_2[1].value == -5.9 and readings_2[1].depth_level == 2


def test_xm_ut_019_appendix_6_1_sensor_table_and_unknown_fallback() -> None:
    assert len(SENSOR_CODE_TABLE) == 91
    assert SENSOR_CODE_TABLE[0x12].metric == "temperature"
    assert SENSOR_CODE_TABLE[0x1A].metric == "soil_nitrogen"
    assert SENSOR_CODE_TABLE[0x42].metric == "photosynthetically_radiation"
    assert SENSOR_CODE_TABLE[0x61].metric == "cell_signal_quality"

    # Unknown sensor code 0xFE falls back gracefully to sensor_0xfe
    raw = build_frame(0x0000, 0xE6, bytes.fromhex("01 00 FE 02 00 00 00 2A"), read_only=False)
    frame = parse_frame(raw)
    res = decode_e6_sensor_report(frame, mac="010203040506071")
    assert len(res) == 1
    assert res[0].metric == "sensor_0xfe"
    assert res[0].value == 42.0


def test_xm_ut_020_decode_0xdc_and_0xdd_relay_receipts() -> None:
    rc_dc = decode_uplink_receipt(parse_frame(MQTT_VECTORS["relay_ctrl_receipt"]))
    assert rc_dc.kind == "relay_control_receipt"
    assert rc_dc.success is True
    assert rc_dc.details["action"] == "ON"

    rc_dd = decode_uplink_receipt(parse_frame(MQTT_VECTORS["relay_status_resp"]))
    assert rc_dd.kind == "relay_status_response"
    assert rc_dd.details["relays"]["relay_1"] == "ON"
    assert rc_dd.details["relays"]["relay_2"] == "ON"
    assert rc_dd.details["relays"]["relay_3"] == "OFF"
    assert rc_dd.details["relays"]["relay_4"] == "UNKNOWN"


def test_xm_ut_021_decode_0xe7_and_0xfb_decoder_receipts() -> None:
    rc1 = decode_uplink_receipt(parse_frame(MQTT_VECTORS["wireless_decoder_receipt_1"]))
    assert rc1.kind == "wireless_decoder_receipt"
    assert rc1.details["battery_mv"] == 3908
    assert rc1.details["battery_pct"] == 58.0

    rc2 = decode_uplink_receipt(parse_frame(MQTT_VECTORS["wireless_decoder_receipt_2"]))
    assert rc2.details["battery_mv"] == 4073
    assert rc2.details["status"] == "OFF"

    rc_fb = decode_uplink_receipt(parse_frame(MQTT_VECTORS["wired_decoder_receipt"]))
    assert rc_fb.kind == "wired_decoder_receipt"
    assert rc_fb.details["zfb_address"] == 1
    assert rc_fb.details["decoder_address"] == 1


def test_xm_ut_022_decode_0x53_and_0x7b_valve_responses() -> None:
    rc_53 = decode_uplink_receipt(parse_frame(MQTT_VECTORS["4g_decoder_receipt"]))
    assert rc_53.kind == "4g_decoder_receipt" and rc_53.success is True

    rc_7b_ctrl = decode_uplink_receipt(parse_frame(MQTT_VECTORS["valve_ctrl_resp_1"]))
    assert rc_7b_ctrl.kind == "digital_valve_control_response"
    assert rc_7b_ctrl.details["opening_pct"] == 50
    assert rc_7b_ctrl.details["battery_mv"] == 3920
    assert rc_7b_ctrl.details["solar_panel_mv"] == 4321

    rc_7b_qry = decode_uplink_receipt(parse_frame(MQTT_VECTORS["valve_query_resp_3"]))
    assert rc_7b_qry.kind == "digital_valve_query_response"
    assert rc_7b_qry.details["port_1_pct"] == 42
    assert rc_7b_qry.details["port_2_pct"] is None


def test_xm_ut_023_decode_0x85_0x8f_0xf3_0x45_responses() -> None:
    rc_85_c = decode_uplink_receipt(parse_frame(MQTT_VECTORS["v3_wired_ctrl_resp"]))
    assert rc_85_c.kind == "wired_decoder_v3_control_response" and rc_85_c.success is True

    rc_85_q = decode_uplink_receipt(parse_frame(MQTT_VECTORS["v3_wired_query_resp"]))
    assert rc_85_q.kind == "wired_decoder_v3_query_response"
    assert rc_85_q.details["status"] == "ON"

    rc_8f = decode_uplink_receipt(parse_frame(MQTT_VECTORS["decoder_status_resp"]))
    assert rc_8f.kind == "decoder_status_response" and rc_8f.details["status"] == "ON"

    rc_f3 = decode_uplink_receipt(parse_frame(MQTT_VECTORS["sensor_read_count_resp"]))
    assert rc_f3.details["sensor_read_count"] == 5

    rc_45 = decode_uplink_receipt(parse_frame(MQTT_VECTORS["sensor_read_interval_resp"]))
    assert rc_45.details["interval_sec"] == 90


def test_xm_ut_024_read_only_frame_builder_blocks_control_writes() -> None:
    # Read-only queries are permitted
    q1 = build_frame(0x0000, 0x33, b"", read_only=True)
    assert q1.hex().upper() == "AA000033004E1E"
    q2 = build_frame(0x0001, 0x7A, b"\x02", read_only=True)
    assert parse_frame(q2).command_code == 0x7A

    # Control write frames are strictly blocked when read_only=True
    for cmd, payload in (
        (0x1C, bytes.fromhex("01 01 05 00 00 00 00 06")),
        (0x27, bytes.fromhex("01 05")),
        (0x3B, bytes.fromhex("01 01 01 05")),
        (0x52, bytes.fromhex("05 00 00 00 00 06")),
        (0x7A, bytes.fromhex("01 01 32 00 00 00 00 00 06")),
        (0x85, bytes.fromhex("02 00 01 02 01 05 01 00 00 00 00 00 00")),
    ):
        with pytest.raises(SecurityViolationError):
            build_frame(0x0001, cmd, payload, read_only=True)
