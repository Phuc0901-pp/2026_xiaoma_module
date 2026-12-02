# Xiaoma IoT Enterprise ERP Platform (Module Xiaoma)

ISO/IEC 42010, 27001, 25010, 29119 & ISA-101 compliant AgTech ERP platform for **Xiaoma IoT** sensors, weather stations, multi-depth soil probes, water flow meters, insect/spore analyzers, and MQTT V1.6 telemetry frames.

## Quickstart (Local Demo Mode)
1. Start the Python Xiaoma Bridge on `:8002`:
   ```powershell
   cd services/xiaoma-bridge
   $env:XIAOMA_MODE = "demo"
   $env:PYTHONPATH = "src"
   python -m uvicorn xiaoma_bridge.interfaces.api.app:app --host 127.0.0.1 --port 8002
   ```
2. Build & start the Golang ISO ERP + Embedded UI on `:8089`:
   ```powershell
   cd services/erp-platform
   go build -o erp-server.exe ./cmd/erp-server
   ./erp-server.exe
   ```
3. Open `http://127.0.0.1:8089/login` (sign in with `ERP_ADMIN_EMAIL` / `ERP_ADMIN_PASSWORD` or default seeded account in dev).

## Quickstart (Live Mode)
Copy `init.example.js` to `init.js` (gitignored), fill in your Xiaoma `appid` and `app_key`, then run:
```powershell
./start_live.ps1
```

## Architecture & ISO Standards
- **Python Bridge (`:8002`)**: FastAPI + Pydantic v2 + HTTPX + AES-256-GCM SQLite outbox + PostgreSQL 16 mirror + Xiaoma MQTT V1.6 CRC-16/MODBUS codec.
- **Golang ISO ERP (`:8089`)**: Zero-dependency Go stdlib HTTP server (`pgx/v5` optional for Postgres), AES-256-GCM snapshot store, SHA-256 hash-chained audit trail, PBKDF2-SHA256 `xiaoma_session` auth, `tbsgagtech` portable device URLs, embedded ISA-101 dark control-room UI.
- **Verification**: **141 automated unit tests** (`69` Python pytest + `72` Go tests across 8 packages) mapped in [`docs/traceability_matrix_29119.md`](docs/traceability_matrix_29119.md) and [`docs/unit_tests_detailed_summary.md`](docs/unit_tests_detailed_summary.md).
- **12-Agent Governance & Hardening**: [`docs/phase2_org_and_charter.md`](docs/phase2_org_and_charter.md), [`docs/enterprise_architecture_raci_and_work_plan.md`](docs/enterprise_architecture_raci_and_work_plan.md), and [`docs/security_assessment_iso_nas_report.md`](docs/security_assessment_iso_nas_report.md).

See [`BRAIN.md`](BRAIN.md) for full architecture and operations documentation.
