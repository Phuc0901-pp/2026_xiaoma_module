# Module Xiaoma — Phase 2 Engineering Organization Charter & Delivery Plan

> **Scope**: Phase 2 Governance, Token Lifecycle Rotation, Hybrid MAC/IP Access Telemetry, 10/Page Access Pagination, Lucian Interactive Charts & Daily Vietnamese Email Reporting for **Module Xiaoma** (`xiaoma_erp_platform/`).
> **Standards**: ISO/IEC/IEEE 42010 · ISO/IEC 27001:2022 · ISO/IEC/IEEE 29119 · ISO/IEC 25010:2023 · ISO 8601 (UTC / UTC+7 `Asia/Ho_Chi_Minh`).
> **Target Environment**: Synology NAS Docker (`docker-compose.synology.yml`) with PostgreSQL 16 (`xiaoma_postgres`, DB `XiaomaAgtech_db`), Python Bridge (`xiaoma_bridge`, `:8002`), and Go ERP (`xiaoma_erp`, `127.0.0.1:8089:8080`).

---

## 1. Organization Structure (12 Specialized AI Agents)

| Role | Agent ID | Charter & Core Responsibilities | Owned Xiaoma Artifacts & Deliverables *(Existing vs `[Planned]`)* |
|---|---|---|---|
| **Project Manager (1)** | `pm-agent` | Owns Phase 2 delivery roadmap, WBS sequencing, 12-role RACI invariants, Sprint Decoupling, risk register, and release gates (`M1`–`M4`). | [docs/phase2_org_and_charter.md](phase2_org_and_charter.md), [docs/enterprise_architecture_raci_and_work_plan.md](enterprise_architecture_raci_and_work_plan.md), [docs/pm_plan_access_pagination_and_security.md](pm_plan_access_pagination_and_security.md) |
| **Business Analyst (1)** | `ba-agent` | Translates Xiaoma HTTP v6 / MQTT V1.6 telemetry and operational workflows into testable Functional Requirements (`FR-XM-01`..`FR-XM-03`) for Owned vs Active fleet accounting (`active_devices / total_devices`), 10/page Access Monitor pagination, and Lucian UX/Charts. | [docs/pm_plan_access_pagination_and_security.md](pm_plan_access_pagination_and_security.md) (Section 2), [docs/brain/02_MODULE_XIAOMA.md](brain/02_MODULE_XIAOMA.md) *(ref)* |
| **Product Owner (1)** | `po-agent` | Defines Phase 2 business outcomes, compliance boundaries (`read_only_mode=True` default), Acceptance Criteria (`AC-XM-P2-01`..`AC-XM-P2-06`), `P0`–`P3` backlog priority, and E2E Release Gate sign-off. | Acceptance Gates `AC-XM-P2-01`..`AC-XM-P2-06`, [docs/brain/04_API_AND_PORTABLE_LINKS.md](brain/04_API_AND_PORTABLE_LINKS.md) *(ref)* |
| **QC / QA Lead (1)** | `qc-lead-agent` | Owns ISO/IEC/IEEE 29119 test strategy, traceability governance (`XM-UT-001..068`, `XM-G-UT-001..055`, plus Phase 2 IDs), and final M3/M4 regression sign-off. | [docs/traceability_matrix_29119.md](traceability_matrix_29119.md), [docs/brain/06_TESTING_AND_ISO_QA.md](brain/06_TESTING_AND_ISO_QA.md) |
| **QC Backend Engineer (1)** | `qc-backend-agent` | Verifies Python Bridge (`pytest`: `XM-UT-001..068` + `[Planned] XM-UT-069` migration contract), Go repository/service/handler Phase 2 suites, and PostgreSQL `006` schema invariants. | `services/xiaoma-bridge/tests/**/*.py`, `services/erp-platform/internal/{config,security,service,repository,api}/*_test.go` |
| **QC UI/UX Engineer (1)** | `qc-ui-agent` | Verifies zero-dependency `//go:embed static` DOM/JS/CSS contracts (`XM-G-UT-044..055` + `[Planned]` Phase 2 UI/pagination/CSP/sandboxed-iframe tests), `escapeHtml()`, zero inline `onclick=`, and WCAG 2.2 AA / mobile breakpoints. | `services/erp-platform/internal/api/handlers_test.go` (static contract & Phase 2 UI tests) |
| **UI/UX Charts Specialist (1)** | `uiux-charts-agent` | Owns Lucian UX visual language, interactive HiDPI Canvas charts (`renderForecastChart`, `renderTrendChart`, per-metric split charts, 3-depth soil profiles), pointer/touch tooltips, Google Satellite Leaflet layers, and ISO 80000 / `UTC+7` formatting. | `services/erp-platform/internal/api/static/js/{charts.js,map-engine.js,icons.js}`, `static/css/tokens.css`, [docs/brain/03_UI_DESIGN_SYSTEM.md](brain/03_UI_DESIGN_SYSTEM.md) |
| **UI/UX Modules Specialist (1)** | `uiux-modules-agent` | Owns `#tab-audit` Phase 2 Governance UI (token TTL/rotate controls, `#accessDevicesBody` / `#accessLogsBody` 10/page pagination, `<iframe id="dailyReportPreviewFrame" sandbox="" srcdoc>`), `#417` sidebar, `#062` login, `module-view.html`, and `.mobile-cards` responsiveness. | `services/erp-platform/internal/api/static/{index.html,login.html,module-view.html}`, `static/js/{app.js,inspector.js,module-view.js,sidebar-u417.js,login-u062.js}`, `static/css/{app.css,sidebar-u417.css,login-u062.css}` |
| **Backend Engineer (1)** | `backend-agent` | Implements Go ERP configuration, generation-salted AES-256-GCM token rotation, hybrid MAC/ARP/fingerprint access tracking + 10/page pagination APIs, STARTTLS 07:00 UTC+7 email reporting, PostgreSQL mirror, and Python Bridge HTTP v6 / MQTT V1.6 ACL. | `services/erp-platform/cmd/erp-server/main.go`, `internal/{config,domain,security,service,repository,api,bridgeclient,logger,realtime}/*.go` (`[Planned]` `domain/governance.go`, `service/phase2_governance.go`, `api/phase2_handlers.go`); `services/xiaoma-bridge/src/xiaoma_bridge/**` |
| **Database Administrator (1)** | `dba-agent` | Designs PostgreSQL 16 schema extensions (`core`, `telemetry`, `ops`, `compliance`) in `XiaomaAgtech_db`, zero-plaintext constraints, indexing, retention policies, and least-privilege `GRANT` rules for `agtech_erp_app`. | `db/migrations/001..005` *(existing)*, `[Planned] db/migrations/006_phase2_token_access_and_reports.sql`, `[Planned] db/migrations/007_hardening_admin_seed_and_retention.sql`, [docs/iso_database_architecture.md](iso_database_architecture.md) |
| **System & Infra Engineer (1)** | `system-agent` | Owns Docker Compose stacks, Synology NAS (`xiaoma_postgres`, `xiaoma_bridge`, `xiaoma_erp`, `xiaoma_cloudflared`), Caddy/DSM Reverse Proxy, CI/CD, OpenTelemetry, SBOM/container hardening, and DR backups/restores. | `docker-compose*.yml`, `Dockerfile.render`, `deploy/{.env.prod.example,Caddyfile,render_entrypoint.sh,setup_vps.sh}`, [docs/deploy_synology_nas.md](deploy_synology_nas.md), [docs/deploy_vps_cloudflare.md](deploy_vps_cloudflare.md) |
| **Security Engineer (1)** | `security-agent` | Owns ISO 27001/27002/27033/27034 & OWASP ASVS 5.0 / NIST SSDF compliance, strict CSP (`script-src 'self'`), zero-secret hygiene (`init.js` exclusion, `XM-UT-064`), token crypto review, read-only guard (`XM-UT-006`, `XM-UT-024`), and Hardening Sprint architecture. | [docs/iso_security_27001.md](iso_security_27001.md), `services/erp-platform/internal/security/*.go`, `internal/api/middleware.go`, `services/xiaoma-bridge/src/xiaoma_bridge/infrastructure/security/crypto.py`, `tests/security/test_p8_iso_compliance.py` |

### 1.1 Sequential Dependency & Handoff Chain

1. **Governance (`pm-agent` + `ba-agent` + `po-agent`)**: Lock `AC-XM-P2-01`..`AC-XM-P2-06`, `FR-XM-01`..`FR-XM-03`, and Hardening Sprint boundaries.
2. **Schema (`dba-agent`)**: Author `[Planned] db/migrations/006_phase2_token_access_and_reports.sql` (5 `compliance.*` tables + 4 descending indexes + `agtech_erp_app` grants) with `security-agent` zero-plaintext review.
3. **Backend (`backend-agent`)**: Implement Go config, generation-salted token codec, `AccessTracker` (hybrid MAC/ARP/fingerprint + 10/page pagination), `DailyReportService` (07:00 UTC+7), PostgreSQL persistence, and HTTP handlers/routes while keeping `XIAOMA_READ_ONLY_MODE=true` untouched.
4. **UI/UX (`uiux-modules-agent` + `uiux-charts-agent`)**: Implement `#tab-audit` governance cards, 10/page Access Monitor pagers (`#accessDevicesPagination`, `#accessLogsPagination`), sandboxed `<iframe sandbox="" srcdoc>` report preview, and Lucian interactive chart polish under strict `script-src 'self'` CSP.
5. **Quality Control (`qc-lead-agent` + `qc-backend-agent` + `qc-ui-agent`)**: Execute Python `pytest` (`XM-UT-001..068` + `XM-UT-069`), Go `go test -count=1 ./...` (`XM-G-UT-001..055` + Phase 2 UTs), and update `docs/traceability_matrix_29119.md`.
6. **Operations (`system-agent` + `security-agent`)**: Execute Synology NAS 5-step migration on `xiaoma_postgres` / `XiaomaAgtech_db` / `127.0.0.1:8089:8080` and verify post-deploy smoke checks.

---

## 2. Phase 2 WBS Deliverables & 12-Role RACI Matrix

> **Legend**: **R** = Responsible · **A** = Accountable *(exactly 1 per row)* · **C** = Consulted · **I** = Informed.
> **Invariant**: Every WBS row has **strictly 1 `A`** and **>= 1 `R`**.

| WBS | Phase 2 Deliverable | Primary Xiaoma Artifacts *(Existing / `[Planned]`)* | `pm-agent` | `ba-agent` | `po-agent` | `qc-lead-agent` | `qc-backend-agent` | `qc-ui-agent` | `uiux-charts-agent` | `uiux-modules-agent` | `backend-agent` | `dba-agent` | `system-agent` | `security-agent` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **WBS-XM-2.1** | **DB Migration (`006_phase2_token_access_and_reports.sql`)** | `[Planned] db/migrations/006_phase2_token_access_and_reports.sql`, `[Planned] XM-UT-069` in `services/xiaoma-bridge/tests/unit/test_postgres_store.py` | **A** | I | C | C | **R** | I | I | I | C | **R** | I | C |
| **WBS-XM-2.2** | **Token Rotation & TTL Policy** | `internal/security/token.go`, `[Planned] internal/api/phase2_handlers.go`, `internal/repository/postgres_mirror.go`, `cmd/erp-server/main.go` | C | C | **A** | I | C | I | I | I | **R** | C | I | C |
| **WBS-XM-2.3** | **Hybrid MAC/IP Access Tracking & 10/Page Pagination API** | `[Planned] internal/domain/governance.go`, `[Planned] internal/service/phase2_governance.go`, `internal/api/{handlers,router}.go`, `[Planned] phase2_handlers.go` | C | C | **A** | I | C | I | I | C | **R** | C | I | C |
| **WBS-XM-2.4** | **07:00 UTC+7 Daily Vietnamese Email Report** | `internal/config/config.go`, `[Planned] internal/service/phase2_governance.go`, `[Planned] internal/api/phase2_handlers.go`, `cmd/erp-server/main.go` | C | C | **A** | I | C | I | I | C | **R** | C | C | C |
| **WBS-XM-2.5** | **Governance UI, 10/Page Pagers & Lucian Charts UX** | `static/index.html`, `static/js/{app.js,charts.js}`, `static/css/app.css`, `internal/api/middleware.go` | C | C | **A** | I | I | C | **R** | **R** | C | I | I | C |
| **WBS-XM-2.6** | **QC Verification, Traceability & Release Gate** | `docs/traceability_matrix_29119.md`, `XM-UT-001..068` (`+069`), `XM-G-UT-001..055` (`+Phase 2`), `go test ./...`, `pytest -q` | C | I | C | **A** | **R** | **R** | C | C | C | C | I | C |
| **WBS-XM-2.7** | **Synology NAS Cutover (`XiaomaAgtech_db` / `:8089`)** | `docker-compose.synology.yml`, `deploy/.env.prod.example`, [docs/deploy_synology_nas.md](deploy_synology_nas.md) | **A** | I | C | C | I | I | I | I | C | C | **R** | C |

### 2.1 Observed Implementation Status Snapshot (Baseline Verified on Disk)

| WBS | Current Workspace Status | Evidence Observed on Disk |
|---|---|---|
| **Phase 1 Baseline (`001..005` + ERP + Bridge)** | **Implemented & Verified** | `services/xiaoma-bridge` (`:8002`, 68 tests `XM-UT-001..068`), `services/erp-platform` (`:8089`, 55 tests `XM-G-UT-001..055`), `db/migrations/001..005`, `docs/traceability_matrix_29119.md` (123 UTs). |
| **WBS-XM-2.1 (`006` SQL Migration)** | **Scheduled (`dba-agent`)** | Referenced in `docs/deploy_synology_nas.md:89-105`; SQL file `db/migrations/006_phase2_token_access_and_reports.sql` not yet created on disk. |
| **WBS-XM-2.2..2.4 (Go Phase 2 Backend)** | **Scheduled (`backend-agent`)** | `internal/security/token.go` (v1 `ResourceTokenCodec`), `internal/config/config.go`, `internal/api/router.go` are at Phase 1 baseline; `phase2_governance.go` & `phase2_handlers.go` not yet created. |
| **WBS-XM-2.5 (UI Governance + Access Pagination)** | **Scheduled (`uiux-modules-agent`, `uiux-charts-agent`)** | `#tab-audit` (`static/index.html:477-497`) currently contains `#securityPostureGrid` and `#auditBody`; Phase 2 token, access pagination (`#accessDevicesPagination`, `#accessLogsPagination`), and `<iframe sandbox>` preview panels are scheduled. |
| **WBS-XM-2.6 (QC Phase 2 & Traceability)** | **Scheduled (`qc-lead-agent`, `qc-backend-agent`, `qc-ui-agent`)** | Phase 2 UTs (`XM-UT-069`, `XM-G-UT-056+`) will be added after WBS-XM-2.1..2.5 completion. |

---

## 3. Phase 2 Acceptance Criteria (`AC-XM-P2-01`..`AC-XM-P2-06`)

| ID | Requirement Area | Acceptance Criteria | Technical Verification & Contract |
|---|---|---|---|
| **AC-XM-P2-01** | **Default 7-Day TTL & Policy Persistence** | Resource token policy defaults to `generation = 1`, `ttl_days = 7`, `auto_rotate_enabled = true`, and `next_rotation_utc = rotated_at_utc + 7 days`. Administrators can update `ttl_days` (`0..365`) and `auto_rotate_enabled` via `POST /api/erp/v1/tokens/policy` and inspect policy + history via `GET /api/erp/v1/tokens/policy`. State persists in `compliance.token_rotation_policy` and `compliance.token_rotation_history` inside `XiaomaAgtech_db`. | `[Planned]` `006_phase2_token_access_and_reports.sql`; `ResourceTokenCodec.UpdatePolicy` & `CheckAndAutoRotate` in `internal/security/token.go`; Go rotation lifecycle UT + Python `XM-UT-069` migration contract. |
| **AC-XM-P2-02** | **Manual Token Reset & Immediate Revocation** | Triggering `POST /api/erp/v1/tokens/rotate` immediately increments `generation`, creates a fresh random `rotation_salt`, appends a `MANUAL` row in `compliance.token_rotation_history` and `TOKEN_ROTATED_MANUAL` in the SHA-256 hash-chained audit trail, and rejects all prior-generation `dev_...` / `fcp_...` tokens with HTTP `400` RFC 9457 `application/problem+json`. Authenticated dashboard sessions (`xiaoma_session`) are accepted alongside `X-API-Key` for governance `POST` mutations. | `[Planned]` `ResourceTokenCodec.RotateManual`; `RouterSecurityOptions.SessionVerifier` in `internal/api/middleware.go` & `router.go`; preserves `XM-G-UT-048` (`X-API-Key`) and `XM-G-UT-049` (`xiaoma_session`). |
| **AC-XM-P2-03** | **Hybrid MAC / ARP / Fingerprint, IP Tracking & 10/Page Pagination** | Every portable module page (`API_PAGE` on `/tbsgagtech/v1/modules/...`) and module API (`API_DATA` on `/api/tbsgagtech/v1/modules/...`) resolves client IP (`CF-Connecting-IP` -> `X-Forwarded-For` -> `X-Real-IP` -> `RemoteAddr`), checks `X-Device-MAC`/`X-Client-MAC` (`HEADER_X_DEVICE_MAC`), then `/proc/net/arp` (`LAN_ARP`, ignoring `00:00:00:00:00:00`), else deterministic `FP-<12HEX>` (`INTERNET_FINGERPRINT`) from `SHA-256(ip\|ua)`. Stores device rollups in `compliance.api_access_devices` and logs in `compliance.api_access_logs`, exposed via paginated `GET /api/erp/v1/access/summary` (`10` records/page default, clamped `1..100`), `GET /api/erp/v1/access/devices`, and `GET /api/erp/v1/access/logs`. | `[Planned]` `AccessTracker.ResolveClientIdentity`, `RecordAccess`, `GetPaginatedSummary/Devices/Logs`; preserves `XM-G-UT-050` (10-row module pagination) and `XM-G-UT-051` (RFC 9457 token reject). |
| **AC-XM-P2-04** | **07:00 UTC+7 Daily Vietnamese Email Report** | `DailyReportService` runs daily at `07:00 UTC+7` (`REPORT_HOUR_VN=7`, `Asia/Ho_Chi_Minh`) targeting the configured `REPORT_RECIPIENT_EMAIL`. Computes trailing-24h `total_hits`, `page_hits`, `api_hits`, `denied_hits`, `unique_devices`, and top 10 devices (plus Xiaoma `active_devices / total_devices` fleet health), rendering an `html.EscapeString`-sanitized Vietnamese HTML report persisted to `compliance.email_report_logs`. Manual preview/trigger exposed via `GET /api/erp/v1/reports/daily` and `POST /api/erp/v1/reports/send-now`. | `[Planned]` `DailyReportService.StartScheduler`, `GenerateAndDispatch`, `StatsSince`; `renderDailyReportHTML` (`html.EscapeString`). |
| **AC-XM-P2-05** | **Safe Dual Delivery Mode (`DRY_RUN_PREVIEW` vs `SMTP_ACTIVE`)** | When any of `SMTP_HOST`, `SMTP_USERNAME`, or `SMTP_PASSWORD` is unset/placeholder, `DailyReportService.Mode()` defaults to `DRY_RUN_PREVIEW`, persisting HTML previews without external SMTP calls. When all three are configured, mode switches to `SMTP_ACTIVE` using `STARTTLS` (`MinVersion: tls.VersionTLS12`) on port `587`, recording `SMTP_SENT` or `SMTP_FAILED` with CRLF-stripped headers (`sanitizeEmailHeader`). | `[Planned]` `Config` SMTP validation & `[REDACTED]` masking (`XM-G-UT-004` extension); `DailyReportService.Mode()` & `sendSMTPStartTLS`. |
| **AC-XM-P2-06** | **Strict CSP, Zero-Plaintext Secrets & Sandboxed Iframe Preview** | `#tab-audit` governance controls (`static/index.html`, `app.js`, `app.css`) and Lucian chart enhancements (`charts.js`) render mobile-first without violating strict CSP (`script-src 'self'`, `X-Frame-Options: DENY`). Daily report previews render exclusively inside `<iframe id="dailyReportPreviewFrame" sandbox="" srcdoc="...">` (no `allow-scripts`, no `allow-same-origin`). Zero real `appid`/`app_key`, SMTP passwords, or `init.js` exist in migrations, static assets, or git (`XM-UT-064`, `XM-G-UT-054`). | `internal/api/middleware.go:114-118`; `XM-UT-064`, `XM-G-UT-054`, plus `[Planned]` Phase 2 UI/CSP/iframe contract test. |

---

## 4. Phase 2 Security & Delivery Risk Register

| Risk ID | Risk Description | Likelihood / Impact | Technical Mitigation & Owner | Verification Reference |
|---|---|---|---|---|
| **RISK-XM-P2-01** | **Layer-2 MAC Stripping Across Internet / Reverse Proxy**: Ethernet MACs do not survive Layer-3 routing, Cloudflare Tunnel (`xiaoma_cloudflared`), or Synology DSM Reverse Proxy. | High / Medium | `ResolveClientIdentity` uses 3-tier resolution: (1) `X-Device-MAC`/`X-Client-MAC` (`HEADER_X_DEVICE_MAC`), (2) `/proc/net/arp` (`LAN_ARP`, rejecting `00:00:00:00:00:00`), (3) deterministic `FP-<12HEX>` (`INTERNET_FINGERPRINT`) via `SHA-256(ip\|ua)` (`backend-agent` + `security-agent`). | `[Planned]` `TestPhase2_AccessTrackerHybridMACFingerprintAndARP` |
| **RISK-XM-P2-02** | **Proxy IP Spoofing / Loopback Masking**: Behind `xiaoma_cloudflared` or DSM Reverse Proxy, `r.RemoteAddr` shows `127.0.0.1` or Docker bridge IP. | High / Medium | `docker-compose.synology.yml` binds `xiaoma_erp` strictly to `127.0.0.1:8089:8080`; `extractRequestIP` reads `CF-Connecting-IP` -> `X-Forwarded-For` -> `X-Real-IP` -> `RemoteAddr`, with `TRUSTED_PROXY_CIDRS` hardening scheduled in Hardening Sprint (`system-agent` + `security-agent`). | `docker-compose.synology.yml:64-66`, `deploy/Caddyfile` |
| **RISK-XM-P2-03** | **Secret & SMTP Credential Leakage**: Committing `.env.prod`, `init.js`, Xiaoma `appid`/`app_key`, or Gmail App Password in SQL, code, or logs. | Medium / Critical | Zero-secret scan (`XM-UT-064`) + embedded static scan (`XM-G-UT-054`); `Config.String()` redacts all secrets (`XM-G-UT-004`); `logger.go` redacts sensitive keys (`XM-G-UT-006`); `sanitizeEmailHeader` strips `\r`/`\n` (`security-agent` + `qc-backend-agent`). | `XM-UT-064`, `XM-G-UT-004`, `XM-G-UT-006`, `XM-G-UT-054`, `[Planned] XM-UT-069` |
| **RISK-XM-P2-04** | **Stored HTML / XSS in Report Preview or Non-Phase-2 Renderers**: Unescaped device labels, user-agents, or paths in `email_report_logs.body_html` or DOM `.innerHTML`. | Medium / High | Server-side `html.EscapeString(...)` in `renderDailyReportHTML`; browser isolation via `<iframe sandbox="" srcdoc="...">`; `escapeHtml()` enforced on all Phase 2 tables and expanded to all legacy JS modules in Hardening Sprint (`uiux-modules-agent` + `security-agent`). | `middleware.go:118` (CSP), `[Planned]` Phase 2 UI contract test |
| **RISK-XM-P2-05** | **Existing `synology_pg_data` Skips `docker-entrypoint-initdb.d`**: PostgreSQL Docker images skip init scripts when `synology_pg_data` already exists. | High / Medium | `cmd/erp-server/main.go` degrades gracefully to in-memory + AES-256-GCM JSON snapshot (`data/erp_state.json`) with a warning log, while Section 5 mandates a 1-time `psql` migration against `xiaoma_postgres` / `XiaomaAgtech_db` (`dba-agent` + `system-agent`). | [docs/deploy_synology_nas.md](deploy_synology_nas.md) (Step 4) |
| **RISK-XM-P2-06** | **Accidental Regression of Read-Only Telemetry Guard**: Enabling write paths on Xiaoma HTTP v6 (`/v6/device_chunk/unified_control`) or MQTT V1.6 write frames (`0x1C`, `0x27`, `0x34`, `0x3B`, `0x46`, `0x52`, `0x7A(01)`, `0x85(02)`). | Low / Critical | `XIAOMA_READ_ONLY_MODE=true` remains mandatory default across `.env.example`, `deploy/.env.prod.example`, and `config.py`; enforced continuously by `XM-UT-006`, `XM-UT-024`, `XM-UT-043` (`po-agent` + `security-agent`). | `XM-UT-006`, `XM-UT-024`, `XM-UT-043` |

---

## 5. Synology NAS Deployment & Migration Checklist (`xiaoma_postgres` / `XiaomaAgtech_db` / `:8089`)

Target compose: [docker-compose.synology.yml](../docker-compose.synology.yml) · Environment template: [deploy/.env.prod.example](../deploy/.env.prod.example) · Detailed NAS guide: [docs/deploy_synology_nas.md](deploy_synology_nas.md).

### Step 1 — Pre-Flight Backup (`synology_pg_data`)
SSH into the Synology NAS (`<admin_user>@<NAS_LAN_IP>`) and back up `XiaomaAgtech_db` before applying Phase 2 DDL:
```bash
cd /volume1/docker/xiaoma_erp_platform
sudo docker exec xiaoma_postgres pg_dump -U agtech_admin -Fc XiaomaAgtech_db > backup_xiaoma_pre_phase2_$(date +%F).dump
```
> **Case-Sensitivity Note**: `docker-compose.synology.yml` and `deploy/.env.prod.example` default `POSTGRES_DB=XiaomaAgtech_db` and `POSTGRES_USER=agtech_admin`. Confirm the active `.env.prod` values before executing `pg_dump`/`psql`.

### Step 2 — Apply 1-Time Phase 2 Migration (`006_phase2_token_access_and_reports.sql`)
Because `synology_pg_data` already holds initialized `001..005` schemas, `/docker-entrypoint-initdb.d` will not auto-run `006`. Apply it once manually:
```bash
sudo docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db \
  < db/migrations/006_phase2_token_access_and_reports.sql
```
Verify all 5 `compliance.*` tables and the seeded `id = 1`, `generation = 1`, `ttl_days = 7` policy row:
```bash
sudo docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db \
  -c "\dt compliance.*" \
  -c "SELECT id, generation, ttl_days, auto_rotate_enabled, next_rotation_utc FROM compliance.token_rotation_policy;"
```

### Step 3 — Configure Phase 2 & Optional Gmail SMTP in `.env.prod`
Never commit `.env.prod` or `init.js`. When SMTP credentials are omitted, `DailyReportService` safely runs in **`DRY_RUN_PREVIEW`** mode at `07:00 UTC+7`. To enable live **`SMTP_ACTIVE`** delivery, add placeholder-replaced values to `.env.prod`:
```env
# Phase 2 Token Governance & Daily Report (keep real secrets only in .env.prod on NAS)
TOKEN_DEFAULT_TTL_DAYS=7
REPORT_HOUR_VN=7
REPORT_RECIPIENT_EMAIL=alerts@yourdomain.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=sender@yourdomain.com
SMTP_PASSWORD=CHANGE_ME_GMAIL_APP_PASSWORD
SMTP_FROM=sender@yourdomain.com
```

### Step 4 — Rebuild & Restart Stack on Synology NAS
```bash
# Option A: Synology DDNS Reverse Proxy (127.0.0.1:8089 -> container :8080)
sudo docker compose -f docker-compose.synology.yml --env-file .env.prod up -d --build

# Option B: Cloudflare Tunnel profile (`xiaoma_cloudflared`)
sudo docker compose -f docker-compose.synology.yml --env-file .env.prod --profile tunnel up -d --build
```

### Step 5 — Post-Deploy Smoke Verification (`:8089` / `PUBLIC_DOMAIN`)
1. **Local Loopback & Readiness**: `curl -fsS http://127.0.0.1:8089/health/live` and `curl -fsS http://127.0.0.1:8089/health/ready` return `200 OK`; `xiaoma_bridge` (`:8002` internal) reports healthy `read_only_mode: true`.
2. **Token Policy Hydration**: `GET /api/erp/v1/tokens/policy` returns `generation >= 1` and `ttl_days = 7`, with zero `"migration 006 may not be applied yet"` warnings in `sudo docker logs xiaoma_erp`.
3. **Owned vs Active Fleet & Access Telemetry**: `GET /api/erp/v1/dashboard` returns `active_devices / total_devices`; opening `/tbsgagtech/v1/modules/devices/<dev_token>` updates `GET /api/erp/v1/access/summary?devices_page=1&devices_page_size=10&logs_page=1&logs_page_size=10` with `INTERNET_FINGERPRINT` (`FP-...`) or `LAN_ARP`/`HEADER_X_DEVICE_MAC`.
4. **Daily Report Preview / Dispatch**: Trigger `POST /api/erp/v1/reports/send-now` (via authenticated `xiaoma_session` or `X-API-Key`) and confirm `GET /api/erp/v1/reports/daily` reports `schedule_vn: "07:00 UTC+7"` and `DRY_RUN_PREVIEW` (or `SMTP_SENT`), rendering cleanly inside `<iframe id="dailyReportPreviewFrame" sandbox="">`.
