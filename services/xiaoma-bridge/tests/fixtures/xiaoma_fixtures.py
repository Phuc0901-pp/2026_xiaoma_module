"""Anonymized Xiaoma Cloud API v6 & MQTT V1.6 Binary Protocol Fixtures (Zero Real Secrets)."""

from __future__ import annotations

DUMMY_TOKEN_RESPONSE = {
    "data": {"token": "dummy-xiaoma-jwt-token-001"},
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/access_token/get",
}

DEVICE_CHUNK_ALL_FIXTURE = {
    "data": [
        {
            "address": 1,
            "class_num": "A000001",
            "cn_data_class": "温度传感器",
            "data_class": "temperature",
            "device_class_id": 1,
            "id": 857,
            "mac": "868956040789855",
            "method": 0,
            "name": "温湿度1",
            "unit": "℃",
        },
        {
            "address": 1,
            "class_num": "A000001",
            "cn_data_class": "湿度传感器",
            "data_class": "humidity",
            "device_class_id": 1,
            "id": 857,
            "mac": "868956040789855",
            "method": 0,
            "name": "温湿度1",
            "unit": "%",
        },
        {
            "address": 1,
            "class_num": "A000007",
            "cn_data_class": "风速传感器",
            "data_class": "wind_velocity",
            "device_class_id": 26,
            "id": 907,
            "mac": "868956040789855",
            "method": 0,
            "name": "风速",
            "unit": "m/s",
        },
        {
            "address": 1,
            "class_num": "A000025",
            "cn_data_class": "土壤氮传感器",
            "data_class": "soil_nitrogen",
            "device_class_id": 45,
            "id": 11526,
            "mac": "868956049101847",
            "method": 0,
            "name": "1",
            "unit": "mg/kg",
        },
        {
            "address": 2,
            "class_num": "A000025",
            "cn_data_class": "土壤氮传感器",
            "data_class": "soil_nitrogen",
            "device_class_id": 45,
            "id": 11522,
            "mac": "868956049101847",
            "method": 0,
            "name": "2",
            "unit": "mg/kg",
        },
        {
            "address": 1,
            "class_num": "A000032",
            "cn_data_class": "流量传感器",
            "data_class": "flow",
            "device_class_id": 52,
            "id": 15676,
            "mac": "866262049426801",
            "method": 0,
            "name": "1",
            "unit": "L",
        },
        {
            "address": 4,
            "class_num": "B000022",
            "cn_data_class": None,
            "data_class": None,
            "device_class_id": 1006,
            "id": 15588,
            "mac": "866262049426801",
            "method": 2,
            "name": "4",
            "unit": None,
        },
        {
            "address": 1,
            "class_num": "B000027",
            "cn_data_class": None,
            "data_class": None,
            "device_class_id": 1011,
            "id": 37613,
            "mac": " 862167053308254",
            "method": 3,
            "name": "Roll",
            "unit": None,
        },
    ],
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/device_chunk/all",
}

MONITOR_ALL_FIXTURE = {
    "data": [
        {"class_id": 1, "mac": "868956049101847", "monitor_type": 1, "name": "土壤墒情监测"},
        {"class_id": 3, "mac": "868956040789855", "monitor_type": 2, "name": "气象监测站"},
    ],
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/monitor/all",
}

END_DATA_ONE_WEATHER = {
    "data": {
        "data": [
            {"address": "1", "data_class": "wind_velocity", "mac": "868956040789855", "number": 1.4, "time": "2026-11-26T16:09:16"},
            {"address": "1", "data_class": "wind_direction", "mac": "868956040789855", "number": 135, "time": "2026-11-26T16:09:16"},
            {"address": "1", "data_class": "temperature", "mac": "868956040789855", "number": 28.5, "time": "2026-11-26T16:09:16"},
            {"address": "1", "data_class": "humidity", "mac": "868956040789855", "number": 74.2, "time": "2026-11-26T16:09:16"},
        ],
        "msg": "请求成功",
        "status": 200,
    },
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/device_chunk/end_data/one",
}

END_DATA_ONE_SOIL = {
    "data": {
        "data": [
            {"address": "1", "data_class": "soil_nitrogen", "mac": "868956049101847", "number": 82.0, "time": "2026-11-26T16:09:16"},
            {"address": "2", "data_class": "soil_nitrogen", "mac": "868956049101847", "number": 64.0, "time": "2026-11-26T16:09:16"},
        ],
        "msg": "请求成功",
        "status": 200,
    },
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/device_chunk/end_data/one",
}

INTERVAL_ONE_FIXTURE = {
    "data": [
        {"mean_number": 27.1, "time": "2026-11-26T14:00:00+08:00"},
        {"mean_number": 28.5, "time": "2026-11-26T15:00:00+08:00"},
    ],
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/device_chunk/interval_one",
}

SPECIAL_INSECT_KILL_FIXTURE = {
    "data": [
        {
            "description": "频振式杀虫灯",
            "device_data": {
                "alarm": 0,
                "battery_voltage": 12.6,
                "humidity": 65,
                "kill_bugs": 69,
                "lamp_status": 1,
                "mac": "865328069328598",
                "signal_number": 24,
                "sleet": 0,
                "solar_panel_voltage": 18.2,
                "temperature": 25,
                "update_time": "2026-11-26 15:03:43",
            },
            "farm_id": 195,
            "mac": "865328069328598",
            "type": 9,
        }
    ],
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/special_device/insect_kill_all",
}

SPECIAL_SPORE_FIXTURE = {
    "data": [
        {
            "description": "孢子j",
            "device_data": {
                "deviceAddr": "1013220004",
                "deviceName": "1013220004",
                "deviceType": "4",
                "lat": 10.8205,
                "lng": 106.6320,
                "mac": "300001013220004",
                "sporeAnalyzerRealData": {
                    "PulseCurrent": "3",
                    "PulseTotal": "42",
                    "ZBDMotorPulse": "430",
                    "controlMode": "0",
                },
                "status": "online",
                "timeStamp": 1700000000000,
            },
            "farm_id": 1,
            "mac": "300001013220004",
        }
    ],
    "error_code": 0,
    "msg": "ok",
    "request": "POST /v6/special_device/spore_all",
}

# Official Xiaoma IoT MQTT V1.6 PDF Hex Vectors
MQTT_VECTORS = {
    "air_temp_pos_5_9": "AA 00 01 E6 08 7A 32 01 00 12 02 00 00 00 3B",
    "air_temp_and_hum": "AA 00 00 E6 10 88 55 01 00 12 02 00 00 00 3B 01 00 13 02 00 00 01 16",
    "air_temp_pos_and_neg": "AA 00 00 E6 10 B1 15 01 00 12 02 00 00 00 3B 02 00 12 02 00 00 FF C5",
    "relay_ctrl_on": "AA 00 00 1C 08 14 C0 01 01 05 00 00 00 00 06",
    "relay_ctrl_receipt": "AA 00 00 DC 09 52 29 01 01 05 00 00 00 00 06 01",
    "relay_status_query": "AA 00 00 1D 01 32 E6 01",
    "relay_status_resp": "AA 00 00 DD 0B 18 CC 01 05 05 06 00 00 00 00 00 00 00",
    "wireless_decoder_receipt_1": "AA 00 03 E7 04 9E 2F 01 05 0F 44",
    "wireless_decoder_receipt_2": "AA 00 03 E7 04 67 1E 02 06 0F E9",
    "wired_decoder_receipt": "AA 00 00 FB 04 A6 BF 01 01 01 05",
    "4g_decoder_receipt": "AA 00 01 53 07 97 D4 05 00 00 00 00 06 01",
    "valve_ctrl_resp_1": "AA 00 01 7B 0E 8C 4E 01 01 32 00 00 00 00 00 06 0F 50 10 E1 01",
    "valve_query_resp_3": "AA 00 01 7B 05 8B 38 02 2A FF FF FF",
    "v3_wired_ctrl_resp": "AA 00 01 85 0D 79 D7 FF 02 01 02 01 05 01 00 00 00 00 00 01",
    "v3_wired_query_resp": "AA 00 01 85 07 B6 E1 FF 01 02 03 02 05 01",
    "decoder_status_resp": "AA 00 0A 8F 05 4A 49 FF 01 02 05 01",
    "sensor_read_count_query": "AA 00 00 33 00 4E 1E",
    "sensor_read_count_resp": "AA 00 00 F3 01 E6 0F 05",
    "sensor_read_interval_resp": "AA 00 00 45 02 39 7B 00 5A",
}
