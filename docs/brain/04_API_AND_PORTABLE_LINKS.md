# 04 — API Contracts & Portable Encrypted Links (`tbsgagtech`)

## Python Xiaoma Bridge (`127.0.0.1:8002`)
- `GET /health/live`, `GET /health/ready` (503 when circuit breaker `OPEN` or fatal initial sync error), `GET /metrics`
- Protected by `X-API-Key` (`XIAOMA_INBOUND_API_KEY`):
  - `GET /api/v1/projects`, `/devices`, `/telemetry`, `/telemetry/history`, `/fields`, `/assets`, `/alerts/{policies,history}`, `/providers`, `/exchange/weather`, `/forecast`
  - `POST /api/v1/mqtt/ingest` (validates CRC-16/MODBUS, decodes V1.6 hex frames, persists readings, broadcasts SSE)
  - `POST /api/v1/sync/trigger`, `GET /api/v1/stream` (SSE)

## Golang ISO ERP (`:8089` local / `:8080` Docker)
- **Auth**: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- **Core ERP**: `GET /api/erp/v1/dashboard` (`total_devices`, `active_devices`, `live_devices`, `late_devices`, `offline_devices`, `no_data_devices`), `/devices`, `/telemetry`, `/telemetry/history`, `/incidents`, `POST /api/erp/v1/incidents/{id}/{acknowledge,resolve}`, `POST /api/erp/v1/mqtt/ingest`, `POST /api/erp/v1/sync/now`, `GET /api/erp/v1/events`
- **Portable Encrypted Modules (`tbsgagtech`)**:
  - `GET /api/tbsgagtech/v1/modules/catalog`
  - `GET /api/tbsgagtech/v1/modules/devices/dev_<token>?metric=&page=1&page_size=10` (AES-256-GCM opaque token, 10 rows/page)
  - `GET /tbsgagtech/v1/modules/devices/dev_<token>` (isolated `module-view.html` with optional `?embed=1`)
