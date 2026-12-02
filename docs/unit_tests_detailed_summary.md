# Tổng hợp Chi tiết Toàn bộ Unit Tests (`141` Tests — Go & Python)

> **Cập nhật lần cuối**: 2026-12-02  
> **Tiêu chuẩn áp dụng**: ISO/IEC/IEEE 29119 · ISO/IEC 27001 · ISO/IEC 25010 · OWASP ASVS · WCAG 2.2 AA  
> **Tổng quy mô kiểm thử**: **`141` tests** (`72` Go `Test*` trên `8` packages + `69` Python `pytest` trên `9` tệp kiểm thử), đồng bộ 100% với [docs/traceability_matrix_29119.md](traceability_matrix_29119.md).

---

## 1. Bảng Tổng quan Theo Ngôn ngữ & Package / Module

### 1.1 Golang ISO ERP Platform (`services/erp-platform`) — **72 Tests**

| Package | Số test | Tệp test | Phạm vi kiểm chứng chính |
|---|---|---|---|
| `cmd/erp-server` | `0` (`[no test files]`) | — | Entrypoint ghép dependency & chạy server (`go build ./cmd/erp-server`) |
| `internal/api` | **`19`** | `handlers_test.go`, `phase2_handlers_test.go`, `charts_interactive_test.go`, `lucian_modules_test.go`, `ui_upgrade_regression_test.go` | HTTP REST/SSE, RFC 9457, CSP/HSTS/Headers, Login `xiaoma_session` PBKDF2, Opaque Tokens, MQTT Ingest, Access Monitor `10/page`, Đồ thị Tương tác (`Zoom/Range/Min-Avg-Max` + `?hours=1..720`), Lucian `#098/#070/#008`, `?v=<sha256>` cache-busting, Zero leaks |
| `internal/bridgeclient` | **`7`** | `client_test.go` | HTTP `X-API-Key` & `X-Correlation-ID`, Retry 503, Circuit Breaker, `IngestMQTTFrame`, SSE Stream |
| `internal/config` | **`6`** | `config_test.go` | Nạp & kiểm tra giới hạn env (`8089`, `8002`, `XiaomaAgtech_db`, `SMTP_*`, `REPORT_HOUR_VN=7`, `TOKEN_DEFAULT_TTL_DAYS=7`), che giấu secret |
| `internal/domain` | `0` (`[no test files]`) | — | Structs & Phase 2 Governance DTO |
| `internal/logger` | **`3`** | `logger_test.go` | Cấu trúc JSON `slog` hợp lệ & lọc `app_key`/`password`/`token` theo ISO 27001 |
| `internal/realtime` | **`4`** | `hub_test.go` | Multi-client SSE fan-out, hủy đăng ký sạch sẽ & chống nghẽn slow-consumer |
| `internal/repository` | **`7`** | `store_test.go` | Mã hóa `AES-256-GCM` atomic file, chống trùng telemetry, giới hạn 2000 bản ghi, giữ trạng thái sự cố, chuẩn hóa Postgres Epoch-1970 & WGS84 |
| `internal/security` | **`9`** | `crypto_test.go`, `token_rotation_test.go` | `AES-256-GCM`, chuỗi hash audit `SHA-256`, PBKDF2 lockout/session, opaque token `dev_`/`fcp_`, xoay vòng token & thu hồi theo TTL |
| `internal/service` | **`17`** | `erp_service_test.go`, `phase2_governance_test.go` | KPI sở hữu vs hoạt động (`active_devices / total_devices`), Incident FSM, CSV 17 cột, MQTT ingest proxy, Hybrid MAC/IP Access Tracker, Email Digest `Module Xiaoma`, phân trang `ACCESS_PAGE_SIZE = 10`, chống tràn `math.MaxInt`, giới hạn 500 log |
| **Tổng Go** | **`72`** | — | **8 packages test + `cmd/erp-server` build** |

### 1.2 Python Xiaoma Bridge (`services/xiaoma-bridge`) — **69 Tests**

| Tệp kiểm thử | Số test | Mã truy vết | Phạm vi kiểm chứng chính |
|---|---|---|---|
| `tests/unit/test_p1_core_security.py` | **`6`** | `XM-UT-001`..`006` | HTTPS `.xiaomaiot.com`, `SecretStr`, redaction log, `correlation_id`, lỗi chuẩn, `read_only_mode=True` mặc định |
| `tests/unit/test_p2_domain_iso.py` | **`10`** | `XM-UT-007`..`016` | ISO 8601 UTC, Epoch-1970 `NO_DATA`, ISO 80000 units, CSQ->dBm, Lithium SoC, WGS84/GCJ-02/GeoJSON, AST isolation |
| `tests/unit/test_p2b_mqtt_protocol.py` | **`8`** | `XM-UT-017`..`024` | CRC-16/MODBUS Big-Endian trên 7 vector PDF, giải mã `0xE6` (âm/dương) + Appendix 6.1 + `0xDC`/`0xDD`/`0xE7`/`0xFB`/`0x53`/`0x7B`/`0x85`/`0x8F`/`0xF3`/`0x45` + khóa ghi MQTT |
| `tests/unit/test_p3_http_auth.py` | **`9`** | `XM-UT-025`..`033` | Circuit Breaker, Rate Limiter, Retry 503/429/`90003`, single-flight re-auth 401/`1005`, redirect guard |
| `tests/unit/test_p4_acl_mappers.py` | **`11`** | `XM-UT-034`..`044` | Xiaoma HTTP v6 envelope, `.strip()` MAC, `/online`, `/end_data/one` đa độ sâu, `/interval_*`, `insect_kill`/`spore`, phân trang an toàn, khóa `unified_control` |
| `tests/unit/test_p6_sync_storage_crypto.py` | **`9`** | `XM-UT-045`..`053` | AEAD `ENC:v1:` SQLite outbox, SHA-256 dedup, cursor rollback an toàn, DLQ, lịch sử 24h & MQTT `0xE6` ingest SSE |
| `tests/unit/test_postgres_store.py` | **`4`** | `XM-UT-054`..`056`, `XM-UT-069` | Migration PostgreSQL `001`–`006` (4 schema, partition, BRIN, RLS, PBKDF2 zero-plaintext, Phase 2 tables) & `PostgresStateStore` |
| `tests/unit/test_p7_api_gateway.py` | **`6`** | `XM-UT-057`..`062` | `X-API-Key` constant-time, REST contracts + `/api/v1/mqtt/ingest`, `/health/ready` 503, RFC 9457, Webhook HMAC, `/metrics` |
| `tests/security/test_p8_iso_compliance.py` | **`6`** | `XM-UT-063`..`068` | E2E mocked v6 pipeline, quét **0 credentials thật**, **0 domain AxisTech**, SLA 15.000 bản ghi `< 3s`, OpenAPI 3.x, đủ ma trận 29119 |
| **Tổng Python** | **`69`** | **`XM-UT-001`..`069`** | **9 tệp kiểm thử (`unit` + `security`)** |

---

## 2. Lệnh Chạy Cổng Kiểm định Toàn phần (M3 QC Gate)

```powershell
# 1. Go Static Analysis, Full Unit/UI Tests & Production Build
cd d:\Project\2026_SATO\xiaoma_erp_platform\services\erp-platform
$env:GOCACHE="$PWD\.gocache"; $env:GOPATH="d:\Project\2026_SATO\axisstream_erp_platform\services\erp-platform\.gopath"
go vet ./...
go test -count=1 -cover ./...
go build -o erp-server.exe ./cmd/erp-server

# 2. Python Bridge Unit & ISO Security Suite
cd d:\Project\2026_SATO\xiaoma_erp_platform\services\xiaoma-bridge
$env:PYTHONPATH="src;."
d:\Project\2026_SATO\axisstream_erp_platform\services\axisstream-bridge\.venv\Scripts\python.exe -m pytest tests -q --cov=xiaoma_bridge
```
