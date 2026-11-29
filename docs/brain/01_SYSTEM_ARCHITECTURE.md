# 01 — System Architecture (ISO/IEC 42010 & ISA-101)

## Layer Boundaries
- **Domain (`xiaoma_bridge/domain`)**: Pure Python + Pydantic v2 models (`Device`, `XiaomaDeviceChunk`, `DeviceTelemetrySnapshot`, `TelemetryReading`), normalizers (ISO 8601 UTC, ISO 80000 units, CSQ-to-dBm, piecewise lithium battery curve, WGS84/GCJ-02, GeoJSON, SSRF path segment guard), and MQTT V1.6 pure binary codec (`mqtt_protocol.py`). Zero infrastructure/HTTP/DB imports enforced by AST test `XM-UT-016`.
- **Infrastructure (`xiaoma_bridge/infrastructure`)**: Xiaoma v6 HTTP ACL (`inventory_client.py`, `telemetry_client.py`, `envelope.py`), `XiaomaTokenManager` single-flight auth (`token_auth.py`), `ResilientHttpClient` with circuit breaker + token-bucket rate limiter + TLS host-suffix guard, AES-256-GCM field crypto (`crypto.py`), SQLite outbox (`state_store.py`), and PostgreSQL 16 mirror (`postgres_store.py`).
- **Application (`xiaoma_bridge/application`)**: `LiveXiaomaProvider`, `DemoXiaomaProvider`, `IncrementalSyncOrchestrator` with SHA-256 dedup & dead-letter outbox.
- **ERP Service (`services/erp-platform`)**: Go backend consuming Bridge REST & SSE (`/api/v1/stream`), mirroring state to Postgres 16 / encrypted JSON, maintaining hash-chained compliance audit logs, and serving embedded static assets (`index.html`, `login.html`, `module-view.html`).
