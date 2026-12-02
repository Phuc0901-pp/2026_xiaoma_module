# PM & BA Plan — Owned vs Active Fleet, Access Monitor 10/Page Pagination, Lucian Charts UX & Hardening Sprint Decoupling

> **Project**: `xiaoma_erp_platform` (**Module Xiaoma** — Synology NAS & Render Deployment, `:8002` / `:8089`)
> **Governance Alignment**: [docs/phase2_org_and_charter.md](phase2_org_and_charter.md) · [docs/enterprise_architecture_raci_and_work_plan.md](enterprise_architecture_raci_and_work_plan.md) (12-Role AI Engineering Organization)
> **Standards**: ISO/IEC/IEEE 42010 · ISO/IEC 27001:2022 · ISO/IEC 25010:2023 · WCAG 2.2 AA · ISO 9241 / ISA-101 · ISO 8000 / 80000 · ISO/IEC/IEEE 29119

---

## 1. Executive Objective & Scope

This implementation and coordination plan guides **Phase 2 Feature Delivery** and **Security Hardening Decoupling** for `xiaoma_erp_platform`:
1. **Owned vs Active Device Accounting (`FR-XM-01`)**: Preserve Xiaoma HTTP v6 multi-endpoint discovery (`total_devices`) vs online/live telemetry (`active_devices`), surfaced as `Các thiết bị hoạt động (active_devices / total_devices)` with `XIAOMA_READ_ONLY_MODE=true` default (`XM-UT-006`, `XM-UT-024`, `XM-UT-043`, `XM-G-UT-037`, `XM-G-UT-045`).
2. **Access Monitor 10-Record/Page Pagination (`FR-XM-02`)**: Server-side and client-side pagination (`10` records/page default, `1..100` bounded) for `#accessDevicesBody` and `#accessLogsBody` inside `#tab-audit`, preserving global KPIs, `.mobile-cards` responsiveness, SSE cursor state, and strict CSP (`script-src 'self'`).
3. **Lucian UX & Interactive Charts (`FR-XM-03`)**: Interactive HiDPI Canvas charts (`charts.js`), touch/mouse tooltips, Google Satellite Leaflet Explorer (`map-engine.js`), `#417` spring-rail sidebar, `#062` login, and `UTC+7` (`window.ERPTime`) / Vietnamese localization inside `//go:embed static` with zero `node`/`npm` runtime dependencies.
4. **Hardening Sprint Decoupling (`Section 3`)**: Isolate breaking `P0`–`P3` security upgrades (authenticated `GET /api/erp/v1/*`, RBAC, `423` lockout, CSRF, `007` SQL admin seed fix, non-root `xiaoma_bridge` container, `AESGCM` `ENC:v2:`) into a dedicated post-Phase-2 **Hardening Sprint** so baseline `XM-UT-001..068` and `XM-G-UT-001..055` remain green throughout Phase 2.

---

## 2. BA Functional Requirements (`ba-agent` & `po-agent`)

### 2.1 `FR-XM-01` — Owned vs Active Devices & Read-Only Fleet Telemetry
- **Business Rule**: Xiaoma Cloud separates total registered fleet inventory from currently active/reporting stations.
  - **Owned Discovery (`total_devices`)**: `xiaoma-bridge` (`services/xiaoma-bridge`, `:8002`) aggregates owned stations across `POST /v6/device_chunk/all`, `POST /v6/monitor/all`, and `POST /v6/special_device/{all,insect_detection_all,insect_kill_all,spore_all}`, stripping leading whitespace on Xiaoma MAC strings (`XM-UT-034..044`).
  - **Active Fleet (`active_devices`)**: Compared against `POST /v6/device_chunk/online` and `POST /v6/device_chunk/end_data/one`, computing `active_devices`, `live_devices`, `late_devices`, `offline_devices`, and `no_data_devices` (`XM-G-UT-037`).
  - **API & UI Contract**: `GET /api/erp/v1/dashboard` (`internal/api/handlers.go:90-92`) exposes `active_devices` and `total_devices` (`XM-G-UT-045`); `app.js:457,783-786` renders `Các thiết bị hoạt động` (`active_devices / total_devices`).
  - **Safety Invariant**: `XIAOMA_READ_ONLY_MODE=true` remains enforced by default, blocking `POST /v6/device_chunk/unified_control` and all MQTT V1.6 write frames (`0x1C`, `0x27`, `0x34`, `0x3B`, `0x46`, `0x52`, `0x7A(01)`, `0x85(02)`).

### 2.2 `FR-XM-02` — Access Monitor 10-Record/Page Pagination (API & UI)
- **Baseline Observation on Disk**:
  - `static/index.html` (`#tab-audit`, lines `477-497`) currently hosts `#securityPostureGrid` and `#auditBody` + `#auditPagination` (`line 495`), and uses `.table-pagination` below `#alertHistoryBody` (`line 382`) and `#apiModuleTableBody` (`line 460`). Phase 2 adds Token Governance, Access Monitor (`#accessDevicesBody`, `#accessLogsBody`), and Daily Report Preview cards to `#tab-audit`.
  - `static/js/app.js` defines `const PAGE_SIZE = 20;` (`line 4`, for Audit & Alert History) and `const API_MODULE_PAGE_SIZE = 10;` (`line 5`, asserted by `XM-G-UT-050`).
  - `renderTablePagination(pagerEl, totalItems, currentPage, pageSize, onPageChange)` (`app.js:95-130`) renders `Prev` / 5-button sliding window / `Next` with `addEventListener("click", ...)` (zero inline `onclick=`). **Observed defect (`app.js:100`)**: when `totalItems === 0`, it hardcodes `(20 records/page)` instead of `(${pageSize} records/page)`.
  - `internal/api/handlers.go:356` already defines `parsePageParams(r *http.Request, defaultSize int)` (default `1`, clamps `page_size` to `1..100`), used with `10` in `GetDeviceModule` (`handlers.go:558`) and `GetForecastModule` (`handlers.go:692`).
- **Required Phase 2 API Contract**:
  1. **`GET /api/erp/v1/access/summary`**:
     - Independent query params: `devices_page` (default `1`), `devices_page_size` (default `10`, clamped `1..100`), `logs_page` (default `1`), `logs_page_size` (default `10`, clamped `1..100`), with optional `page` / `page_size` fallback aliases for omitted tables.
     - Preserve global KPIs across **all** tracked records (`total_hits`, `page_hits`, `api_hits`, `denied_hits`, `unique_devices`, `mac_known_devices`), return non-nil JSON slices (`[]`, never `null`) for `devices` and `recent_logs`, unlock up to `500` retained logs (no 30/60-row truncation), and include `devices_pagination` + `logs_pagination` (`page`, `page_size`, `total_count`, `total_pages`).
  2. **Dedicated Resource Endpoints**:
     - `GET /api/erp/v1/access/devices?page=1&page_size=10` (`{ "devices": [...], "pagination": ... }`)
     - `GET /api/erp/v1/access/logs?page=1&page_size=10` (`{ "logs": [...], "pagination": ... }`)
- **Required Phase 2 UI/UX Contract**:
  - Keep `const PAGE_SIZE = 20;` (`app.js:4`) and `const API_MODULE_PAGE_SIZE = 10;` (`app.js:5`) untouched; add `const ACCESS_PAGE_SIZE = 10;` plus `state.accessDevicesPage = 1` and `state.accessLogsPage = 1`.
  - Add `<div id="accessDevicesPagination" class="table-pagination"></div>` and `<div id="accessLogsPagination" class="table-pagination"></div>` in `static/index.html`.
  - Fix `app.js:100` to `0 records (${pageSize} records/page)`.
  - Centralize URL query assembly in `buildAccessSummaryUrl()` across `refreshPhase2Governance()`, `refreshAll()` (including SSE `sync_update` ticks), `#refreshAccessBtn`, and pager click handlers so active page cursors never reset on background updates.
  - Render server-paginated slices directly (defensively `.slice(0, ACCESS_PAGE_SIZE)` — **never** double-slice by `(page - 1) * 10`), escaping every dynamic field with `escapeHtml(...)`.

### 2.3 `FR-XM-03` — Lucian UX & Interactive Charts (`uiux-charts-agent` + `uiux-modules-agent`)
- **Charting Engine (`static/js/charts.js`)**:
  - HiDPI Canvas (`devicePixelRatio`) with viewport-safe width clamping (`setupCanvas`, `charts.js:3-20`) preventing horizontal overflow on `<=768px` and `<=480px` viewports.
  - Interactive pointer & touch tooltips (`bindPointerTooltip`, `charts.js:22-39`) supporting mouse hover and mobile touch scrubbing across `renderForecastChart`, `renderTrendChart`, per-metric split component charts (`#forecastComponentCharts`, `#telemetryComponentCharts`), and 3-depth Xiaoma soil profile charts.
  - Single-scale ISO 80000 units per component graph (temperature `°C`, humidity `%`, pressure `hPa`, wind `km/h`, rain `mm`, soil EC/VWC/temperature by depth `address=1,2,3...`).
- **Lucian Shell & Localization**:
  - `#417` spring-rail collapsible sidebar (`sidebar-u417.js` / `sidebar-u417.css`) + `#062` interactive login (`login.html` / `login-u062.js`) + Light/Dark tokens (`tokens.css`, `axs_theme`).
  - Google Satellite / Hybrid / Terrain / Roadmap Leaflet Explorer (`map-engine.js`, vendor `leaflet.min.js`) + Lucide icons (`icons.js`, `vendor/lucide.min.js`).
  - All timestamps formatted via `window.ERPTime` to `UTC+7 (Asia/Ho_Chi_Minh)`; all sensor labels mapped via Vietnamese `getMetricMeta` / `004_seed_metric_catalog_vi.sql`.
  - **Zero-Dependency Constraint**: No `node`, `npm`, or `package.json`; all assets live in `services/erp-platform/internal/api/static/` (`//go:embed static`) with SHA-256 content-hash cache busting (`app-build-version` + `?v=<hash>`, `XM-G-UT-053`).

---

## 3. Hardening Sprint Decoupling Plan (`pm-agent` + `security-agent` + `po-agent`)

To prevent Phase 2 feature delivery (`AC-XM-P2-01`..`AC-XM-P2-06`, `FR-XM-01`..`FR-XM-03`) from breaking baseline tests (`XM-G-UT-044..055`), security remediations are decoupled across two strictly bounded sprints:

| Sprint | Allowed Scope & Guardrails | Protected / Locked Files (Do Not Alter in Phase 2 Sprint) | Target Verification |
|---|---|---|---|
| **Sprint A — Phase 2 Feature & UX Delivery** | `006_phase2_token_access_and_reports.sql`, `internal/domain/governance.go`, `internal/service/phase2_governance.go`, `internal/api/phase2_handlers.go`, `config.go` (SMTP/TTL fields), `token.go` (generation rotation), `postgres_mirror.go`, `router.go` (Phase 2 routes + `SessionVerifier` on governance `POST`), `#tab-audit` UI & `charts.js` polish. | Existing `GET /api/erp/v1/*` unauthenticated test expectations in `handlers_test.go`, `auth.go` login flow (`XM-G-UT-049`), `db/migrations/001..005`, `deploy/*`, `docker-compose*.yml`, `init.js` (NEVER touch). | All 68 Python (`XM-UT-001..068` + `XM-UT-069`) + 55 Go (`XM-G-UT-001..055` + Phase 2 UTs) PASS. |
| **Sprint B — Dedicated Security Hardening Sprint (`P0`–`P3`)** | **P0 Auth/RBAC**: Require `xiaoma_session` or `X-API-Key` on `GET /api/erp/v1/*` and `/api/tbsgagtech/v1/modules/catalog`; enforce `ADMIN`/`OPERATOR`/`VIEWER` RBAC; enforce `locked_until_utc` (`423 Locked`); add `Secure: true` cookie + CSRF `X-CSRF-Token` checks; fix `005` admin seed overwrite via `007_hardening_admin_seed_and_retention.sql` (`ON CONFLICT DO NOTHING`).<br>**P1 XSS/SSDF**: `escapeHtml()` audit across `inspector.js`, `map-engine.js`, `charts.js`, `module-view.js`; CSV formula prefix `'` in `ExportWeatherCSV`; `ListAudit <= 500`; `url.PathEscape(projectID)` in `bridgeclient`; `logger.go` redaction for `encryption_key`, `database_url`, `dsn`; `AESGCM` `ENC:v2:` in `xiaoma_bridge/infrastructure/security/crypto.py`; fail-closed `ERP_ENV=production` / `XIAOMA_MODE=live` config checks.<br>**P2/P3 Infra & Supply Chain**: `TRUSTED_PROXY_CIDRS` + `ipRateLimiter` TTL eviction + login throttle; fail-closed `STARTTLS`; HTTPS + SSRF check on `webhook_url`; non-root `USER bridgeuser` in `services/xiaoma-bridge/Dockerfile` & `Dockerfile.render`; `.dockerignore`; `TUNNEL_TOKEN` env in `docker-compose.synology.yml`; `@sha256` image digests + `govulncheck` / `pip-audit` / `trivy` CI gate. | `XIAOMA_READ_ONLY_MODE=true` remains mandatory default; zero `init.js` / real secrets; zero AxisTech domain leaks (`XM-UT-065`, `XM-G-UT-054`). | Full `go test ./...` (updated with `401`/`403`/`423`/CSRF/XSS assertions), `pytest -q`, `govulncheck`, `pip-audit`, `trivy` (`0` High/Critical CVE). |

---

## 4. 12-Role Task Allocation, Milestones & Risk Register

### 4.1 12-Role Sprint Task Allocation

| Role (`Agent ID`) | Sprint A (Phase 2) Ownership | Sprint B (Hardening) Ownership |
|---|---|---|
| `pm-agent` | Coordinate `M1`–`M4`, enforce RACI & Sprint Decoupling, run `git status` scope checks. | Sequence `P0`–`P3` patches, coordinate NAS redeploy & DORA tracking. |
| `ba-agent` | Own `FR-XM-01..03` & `10/page` pagination specification. | Map `P0`–`P3` data retention & RBAC operational rules (`db_data_dictionary_iso8000.md`). |
| `po-agent` | Approve `AC-XM-P2-01..06` and M4 Release Gate. | Approve breaking auth/RBAC/catalog lockdown acceptance criteria. |
| `dba-agent` | Author `db/migrations/006_phase2_token_access_and_reports.sql` (`XiaomaAgtech_db`). | Author `007_hardening_admin_seed_and_retention.sql` (`ON CONFLICT DO NOTHING` + retention). |
| `backend-agent` | Implement Go Phase 2 token rotation, `AccessTracker` + `10/page` endpoints, `DailyReportService` (`07:00 UTC+7`), `postgres_mirror.go`. | Implement `P0`–`P2` Go & `xiaoma-bridge` hardening (`AESGCM`, CSV escape, `TRUSTED_PROXY_CIDRS`, `STARTTLS` fail-closed). |
| `uiux-modules-agent` | Build `#tab-audit` governance cards, `#accessDevicesPagination` & `#accessLogsPagination` (`ACCESS_PAGE_SIZE = 10`), `app.js:100` fix, `<iframe sandbox="" srcdoc>`. | Audit/apply `escapeHtml()` across `inspector.js`/`module-view.js` & wire `X-CSRF-Token` on all `fetch()`. |
| `uiux-charts-agent` | Refine Lucian HiDPI Canvas charts (`charts.js`), touch/mouse tooltips & Leaflet layers (`map-engine.js`). | Audit `escapeHtml()` in `map-engine.js` Leaflet popups & `charts.js` tooltips; WCAG 2.2 AA report. |
| `qc-lead-agent` | Manage M3/M4 QC gates & update `docs/traceability_matrix_29119.md` (`XM-UT-068`). | Lead Hardening regression & CI security-scan gate sign-off. |
| `qc-backend-agent` | Add `XM-UT-069` (`006` migration contract) & Go Phase 2 backend/pagination UTs. | Add `401`/`403`/`423`/CSRF/fail-closed/CSV/redaction UTs across Go & Python. |
| `qc-ui-agent` | Add Go static UI contract UTs for `ACCESS_PAGE_SIZE = 10`, `<iframe sandbox>`, `escapeHtml`, zero `onclick=`. | Add static XSS & WCAG 2.2 AA verification assertions in `handlers_test.go`. |
| `system-agent` | Execute Synology NAS 5-step deployment (`xiaoma_postgres`, `XiaomaAgtech_db`, `:8089`). | Harden `docker-compose.synology.yml`, `Dockerfile` non-root, `.dockerignore`, CI/SBOM & DR drills. |
| `security-agent` | Audit CSP, zero-secret hygiene (`XM-UT-064`, `XM-G-UT-054`), `XIAOMA_READ_ONLY_MODE=true`, token crypto. | Lead `P0`–`P3` threat verification (`OWASP ASVS 5.0`, `NIST SSDF`, `ISO 27001/27033/27034`). |

### 4.2 Milestone Schedule (`M1`–`M4`)

| Milestone | Gate Name | Scope | Exit Criteria |
|---|---|---|---|
| **M1** | Governance & Discovery | Wave 1 docs (`phase2_org_and_charter.md`, `enterprise_architecture_raci_and_work_plan.md`, `pm_plan_access_pagination_and_security.md`) + baseline test run | Baseline **123 UTs** (`68` Python `XM-UT` + `55` Go `XM-G-UT`) green. |
| **M2** | Schema, Backend & Lucian UI | `006` SQL (`dba-agent`) → Go Phase 2 + `10/page` APIs (`backend-agent`) → `#tab-audit` UI + `charts.js` (`uiux-modules-agent`, `uiux-charts-agent`) | `go build ./cmd/erp-server` green; `10/page` & `<iframe sandbox>` wired CSP-safely. |
| **M3** | QC Verification & Traceability | `XM-UT-069` + Go Phase 2 / pagination / UI UTs (`qc-backend-agent`, `qc-ui-agent`) + `traceability_matrix_29119.md` (`qc-lead-agent`) | `go vet ./...`, `go test -count=1 ./...`, `pytest -q` 100% PASS. |
| **M4** | NAS Cutover & Sign-Off | Synology NAS 5-step migration (`system-agent`, `security-agent`) + `AC-XM-P2-01..06` sign-off (`po-agent`, `pm-agent`) | `:8089` / `PUBLIC_DOMAIN` smoke tests pass; Hardening Sprint backlog queued. |

### 4.3 Continuous Progress Reporting & Risk Register

- **3-Tier Reporting Loop**: (1) Worker state & test logs updated at each transition; (2) Structured `send_message` handoffs between sequential owners (`BA/PO → DBA → Backend → UI/UX → QC → System/Security`); (3) Milestone gate summaries delivered to stakeholders at `M1`, `M2`, `M3`, and `M4` with exact `go test` / `pytest` counts.
- **Key Delivery Risks**:
  - **Double-Slicing Bug**: `app.js` must render the server-returned 10-row slices directly (never re-slice by `(page - 1) * 10`).
  - **Breaking `PAGE_SIZE = 20` or `API_MODULE_PAGE_SIZE = 10`**: Preserve both constants (`app.js:4-5`); add scoped `ACCESS_PAGE_SIZE = 10` and fix `app.js:100`.
  - **SSE Cursor Reset**: `buildAccessSummaryUrl()` must read `state.accessDevicesPage` and `state.accessLogsPage` on every 10s `sync_update` refresh.
  - **Scope Creep into Hardening**: Enforce non-modification lock on auth/deploy configs during Sprint A; track Hardening items strictly in Sprint B.
