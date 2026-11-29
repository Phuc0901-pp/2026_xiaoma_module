# 02 — Module Xiaoma (HTTP v6 & MQTT V1.6 Specification)

## A. Xiaoma Cloud HTTP v6 Integration
- **Host Whitelist**: `https://backend-zs.farmapi.xiaomaiot.com` (suffix `.xiaomaiot.com`, HTTPS enforced).
- **Auth**: `POST /v6/access_token/get` (`appid`, `app_key`) -> 7-day token (`XIAOMA_TOKEN_TTL_SEC=604800`, proactive refresh margin `3600s`, single-flight lock on HTTP 401 or business code `1005`).
- **Device & Owned vs Active Discovery**:
  - `POST /v6/device_chunk/all`: Discovers all owned sensor/control channels (`A*` sensor, `B*` relay/control). Leading whitespace in MAC (`" 862167053308254"`) is stripped via `.strip()`.
  - `POST /v6/monitor/all`: Enriches friendly monitor station names & types.
  - `POST /v6/special_device/{all,insect_detection_all,insect_kill_all,spore_all}`: Discovers pest insect lamps & spore analyzers.
  - `POST /v6/device_chunk/online`: Checks per-MAC online/offline flag and `offline_time`.
  - `POST /v6/device_chunk/end_data/one`: Fetches latest multi-channel & multi-depth (`address=1,2,3...`) soil/weather telemetry.
  - `POST /v6/device_chunk/interval_one` & `/interval_day_one`: Historical 24h & multi-day series chunked in <=7-day windows.
  - `POST /v6/device_chunk/status` & `unified_control/log`: Read-only control status and auto-paginated command logs.
- **Error Taxonomy**: `0` success; `1001` empty/no data; `1005` token expired (triggers single-flight refresh + 1 replay); `90003` rate limit (backoff retry); `1000`, `40002`, `90001`, `90002` typed domain errors.

## B. Xiaoma IoT MQTT V1.6 Binary Protocol
- **Topics**: Downlink `/command_topic/{MAC}`, Uplink `/data_topic/{MAC}`.
- **Frame Layout**: `[0xAA, seq_hi, seq_lo, cmd, data_len, crc_hi, crc_lo, ...payload]` (CRC-16/MODBUS poly `0xA001`, init `0xFFFF` packed **Big-Endian** into bytes `5..6`).
- **Sensor Upload (`0xE6`)**: 8-byte blocks `[sensor_idx, status, type_hi, type_lo, decimals, raw4[0..3]]`. Supports **Appendix 6.1** full sensor table and negative sign-inversion (`raw4[4 - data_len] >= 0x80`).
- **Receipt & Query Decoders**: `0xDC`/`0xDD` relays, `0xE7`/`0xFB` decoders, `0x53`/`0x7B`/`0x85`/`0x8F` valves/decoders, `0xF3`/`0x45` sensor read count & interval.
- **Read-Only Guard (`XM-UT-024`, `XM-UT-043`)**: Blocks `/v6/device_chunk/unified_control` and MQTT write commands `0x1C`, `0x27`, `0x34`, `0x3B`, `0x46`, `0x52`, `0x7A(01)`, `0x85(02)`.
