# 06 — Testing & ISO/IEC 29119 Quality Assurance

## Test Suites (123 Automated Unit Tests)
1. **Python Bridge (`services/xiaoma-bridge/tests`) — 68 Tests (`XM-UT-001`..`XM-UT-068`)**:
   - P1 Core & SecretStr/Log Redaction (`001..006`)
   - P2 Domain ISO Normalizers & AST Layer Boundary (`007..016`)
   - P2b MQTT V1.6 Official PDF Hex Vectors, CRC-16/MODBUS & Read-Only Guard (`017..024`)
   - P3 HTTP Retry, Circuit Breaker & Single-Flight Re-auth (`025..033`)
   - P4 Xiaoma v6 ACL Mappers & Error Codes (`034..044`)
   - P6 AEAD Outbox, SQLite Persistence, Postgres Schema & MQTT Ingest (`045..056`)
   - P7 FastAPI Gateway, Constant-Time API Key Guard & RFC 9457 Problem JSON (`057..062`)
   - P8 E2E Mocked Pipeline, Zero-Secret Scan, Zero-AxisTech Leak, 15k SLA, Traceability Matrix (`063..068`)
2. **Golang ISO ERP (`services/erp-platform`) — 55 Tests (`XM-G-UT-001`..`XM-G-UT-055`)**:
   - Config, JSON Logger, AES-256-GCM/PBKDF2/Tokens, BridgeClient, Store/Postgres Sanitizer, Realtime SSE Hub, ERPService, HTTP API & Static Embedded Asset Checks.

See full traceability in [`docs/traceability_matrix_29119.md`](../traceability_matrix_29119.md).
