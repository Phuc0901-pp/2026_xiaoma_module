# BRAIN — Xiaoma IoT ISO Enterprise ERP Platform

This document is the canonical onboarding guide for human engineers and AI agents working on `xiaoma_erp_platform` (**Module Xiaoma**).

## 1. Platform Overview & Service Topology
- **Python Xiaoma Integration Bridge** (`services/xiaoma-bridge`, port `8002`): Hexagonal anti-corruption layer (ACL) talking to Xiaoma Cloud HTTP v6 (`https://backend-zs.farmapi.xiaomaiot.com`) and decoding Xiaoma IoT MQTT V1.6 binary frames. Stores AES-256-GCM encrypted outbox/cursor state in SQLite + mirrors into PostgreSQL 16.
- **Golang ISO ERP Server + Embedded UI** (`services/erp-platform`, port `8089` local / `8080` container): Concurrency-safe ERP state engine, AES-256-GCM state snapshot persistence, SHA-256 hash-chained audit trail, PBKDF2-HMAC-SHA256 authentication (`xiaoma_session`), SSE real-time hub, `tbsgagtech` portable encrypted resource tokens (`dev_...` / `fcp_...`), and embedded vanilla JS + CSS + Leaflet UI (`//go:embed static`).
- **PostgreSQL 16** (`db/migrations/001..005`): 4-schema layout (`core`, `telemetry`, `ops`, `compliance`) with monthly partitioned time-series tables, Row-Level Security, Epoch-1970 sentinel guards, WGS84 checks, Vietnamese sensor metric catalog seeds, and PBKDF2 user accounts.

## 2. Hard Non-Negotiable Constraints
1. **Strict Isolation**: Completely standalone module on ports `:8002` / `:8089`. Zero cross-module coupling or AxisTech upstream domains (`XM-UT-065`, `XM-G-UT-054`).
2. **Read-Only Default (`read_only_mode=True`)**: Blocks all actuator writes (`POST /v6/device_chunk/unified_control`) and all MQTT V1.6 write/control frames (`0x1C`, `0x27`, `0x34`, `0x3B`, `0x46`, `0x52`, `0x7A(01)`, `0x85(02)`) with `SecurityViolationError`.
3. **Owned vs Active Fleet Accounting**: Discovers ALL owned devices across `/v6/device_chunk/all`, `/v6/monitor/all`, and `/v6/special_device/*`, compares against `/v6/device_chunk/online` and `/v6/device_chunk/end_data/one`, and displays **Các thiết bị hoạt động (`active_devices / total_devices`)** in API and UI.
4. **Zero-Secret Hygiene**: Never commit `init.js`, `.env`, `.env.prod`, real `appid`/`app_key`, or private DB passwords (`XM-UT-064`).

## 3. Brain Documentation & Governance Index
- [GEMINI.md Guardrails](GEMINI.md)
- [12-Agent Engineering Organization & Phase 2 Charter](docs/phase2_org_and_charter.md)
- [20-Standard Enterprise Architecture RACI & Work Plan](docs/enterprise_architecture_raci_and_work_plan.md)
- [PM/BA Plan: Access Pagination 10/page & Security Decoupling](docs/pm_plan_access_pagination_and_security.md)
- [ISO Security & Synology NAS Malware Assessment](docs/security_assessment_iso_nas_report.md)
- [01 — System Architecture](docs/brain/01_SYSTEM_ARCHITECTURE.md)
- [02 — Module Xiaoma (HTTP v6 & MQTT V1.6)](docs/brain/02_MODULE_XIAOMA.md)
- [03 — UI Design System & Local Time (UTC+7)](docs/brain/03_UI_DESIGN_SYSTEM.md)
- [04 — API Contracts & Portable Encrypted Links](docs/brain/04_API_AND_PORTABLE_LINKS.md)
- [05 — Operations, Docker, NAS & Render Deploy](docs/brain/05_OPERATIONS_AND_DEPLOY.md)
- [06 — Testing & ISO/IEC 29119 QA](docs/brain/06_TESTING_AND_ISO_QA.md)
- [ISO 29119 Traceability Matrix (141 UTs)](docs/traceability_matrix_29119.md)
- [Detailed Unit Tests Summary (72 Go + 69 Python)](docs/unit_tests_detailed_summary.md)
