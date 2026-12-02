# Xiaoma IoT ERP Platform — 3-Phase Enterprise Architecture RACI & 12-Role Work Plan (20 Standards)

> **Project**: `xiaoma_erp_platform` (**Module Xiaoma** — `services/erp-platform` Go + `services/xiaoma-bridge` Python FastAPI + PostgreSQL 16 `XiaomaAgtech_db` + Synology NAS Docker Stack on `:8002` / `:8089`)
> **Organization**: 12-Role AI Engineering Organization (`pm-agent`, `ba-agent`, `po-agent`, `qc-lead-agent`, `qc-backend-agent`, `qc-ui-agent`, `uiux-charts-agent`, `uiux-modules-agent`, `backend-agent`, `dba-agent`, `system-agent`, `security-agent`) per [docs/phase2_org_and_charter.md](phase2_org_and_charter.md).
> **Companion Plans**: [docs/pm_plan_access_pagination_and_security.md](pm_plan_access_pagination_and_security.md) · [docs/traceability_matrix_29119.md](traceability_matrix_29119.md) · [docs/iso_architecture_42010.md](iso_architecture_42010.md) · [docs/iso_security_27001.md](iso_security_27001.md) · [docs/iso_database_architecture.md](iso_database_architecture.md).
> **Wave 1 Governance Scope**: Planning & RACI specification only. Existing source code (`services/`), SQL (`db/migrations/001..005`), `init.js`, and deploy configs remain unmodified; uncreated target files are marked **`[Planned]`**.

---

## Part 1 — Governance Principles, RACI Invariants & Delivery Pipeline

### 1.1 20-Standard 3-Phase Enterprise Architecture Scope

`xiaoma_erp_platform` already implements a verified Phase 1 baseline (**123 automated unit tests**: `XM-UT-001..068` in `services/xiaoma-bridge/tests/` and `XM-G-UT-001..055` in `services/erp-platform/internal/`), Xiaoma HTTP v6 + MQTT V1.6 read-only telemetry (`XIAOMA_READ_ONLY_MODE=true`), Owned vs Active fleet accounting (`active_devices / total_devices`), 4-schema PostgreSQL 16 (`001..005`), and `//go:embed static` Lucian UI. This plan maps all **20 Enterprise Standards across 3 Phases** to the **12 specialized AI roles** to guide Phase 2 delivery, the dedicated Security Hardening Sprint, and Phase 3 operational governance:

- **Phase 1 — Core Foundation (7 Standards)**: `ISO/IEC 25010:2023`, `ISO/IEC 25012:2008`, `WCAG 2.2 AA`, `OWASP ASVS 5.0`, `OpenAPI`, `Database Engineering Checklist`, `CI/CD & Automated Testing`.
- **Phase 2 — Enterprise Engineering (7 Standards)**: `ISO 9241 Series`, `ISO/IEC 9075`, `ISO 8000 Series`, `NIST SSDF`, `OpenTelemetry`, `DORA Metrics`, `Data Governance`.
- **Phase 3 — Enterprise Governance (6 Standards)**: `ISO 22301`, `ISO/IEC 20000-1`, `ISO/IEC 27031`, `SLSA / SBOM`, `SRE / SLO / SLA`, `Disaster Recovery Testing`.

### 1.2 Mandatory RACI Invariants

| Code | Role | Binding Governance Rule |
|---|---|---|
| **R** | **Responsible** | Directly authors code, SQL migrations, UI assets, security controls, infra manifests, or automated verification/audit artifacts. |
| **A** | **Accountable** | Final sign-off authority for acceptance criteria, architectural compliance, or release gate approval. |
| **C** | **Consulted** | Cross-layer reviewer providing domain input before locking contracts or merging. |
| **I** | **Informed** | Notified of milestone transitions, schema changes, or release outcomes. |

**Strict Table Invariants (Enforced on Every Row Below)**:
1. **EXACTLY ONE `A` per row** — zero rows without `A`, zero rows with `>= 2` `A`s.
2. **AT LEAST ONE `R` (`>= 1`) per row** — every standard and sub-task has an explicit executor.
3. **Disjoint `R` File Ownership** — when multiple `R`s collaborate on a standard, their exact file paths and duties are separated in Section 3.2–3.4 and Section 4.

### 1.3 Sequential Delivery & Sprint Decoupling Rules

1. **Delivery Pipeline**: `ba-agent / po-agent (FR & AC)` → `dba-agent (006/007 SQL)` → `backend-agent (Go + Python Bridge)` → `uiux-charts-agent & uiux-modules-agent (//go:embed static)` → `qc-backend-agent & qc-ui-agent → qc-lead-agent (M3 Gate)` → `system-agent + security-agent (NAS/VPS Cutover & M4 Gate)`.
2. **Sprint Decoupling**: Security hardening items that break Phase 1 baseline tests (`XM-G-UT-044..055` expecting unauthenticated `GET /api/erp/v1/*`) are explicitly decoupled into the post-Phase-2 **Hardening Sprint** ([docs/pm_plan_access_pagination_and_security.md](pm_plan_access_pagination_and_security.md), Section 3).
3. **Zero-Dependency Static UI Gate**: Build host uses no `node`/`npm`/`package.json`. All DOM, JS (`escapeHtml`, zero `onclick=`, `PAGE_SIZE = 20`, `ACCESS_PAGE_SIZE = 10`, `<iframe sandbox>`), and CSS checks execute hermetically inside `go test ./...` (`internal/api/handlers_test.go`).
4. **Inviolable Xiaoma Constraints**: Ports `:8002` (Bridge) / `:8089` (ERP), zero AxisTech domain leaks (`XM-UT-065`, `XM-G-UT-054`), `XIAOMA_READ_ONLY_MODE=true` (`XM-UT-006`, `XM-UT-024`, `XM-UT-043`), and zero real secrets / `init.js` (`XM-UT-064`).

---

## Part 2 — 12-Role Ownership & Repo Grounding

| Role & Agent ID | Core Charter | Verified Existing Xiaoma Assets | Planned Target Assets `[Planned]` | Primary Verification Gate |
|---|---|---|---|---|
| **PM** (`pm-agent`) | Roadmap, WBS, RACI enforcement, Sprint Decoupling, risk & ITSM/DORA governance. | `docs/phase2_org_and_charter.md`, `docs/pm_plan_access_pagination_and_security.md`, `docs/enterprise_architecture_raci_and_work_plan.md` | `docs/itsm_change_incident_20000.md`, `docs/dora_metrics_log.md`, `docs/bcm_dr_plan_22301.md` | `git status --short`, Milestone Gates `M1`–`M4` |
| **BA** (`ba-agent`) | Business & functional requirements (`FR-XM-01..03`), data dictionary alignment, Owned vs Active & pagination rules. | `docs/pm_plan_access_pagination_and_security.md` (Sec. 2), `docs/brain/02_MODULE_XIAOMA.md` *(ref)* | `docs/requirements/phase2_fr_spec.md`, `docs/db_data_dictionary_iso8000.md` | `FR` ↔ `AC` ↔ `XM-UT`/`XM-G-UT` mapping |
| **PO** (`po-agent`) | Business outcomes, `AC-XM-P2-01..06`, `P0`–`P3` backlog priority, SLA/RPO/RTO & M4 release sign-off. | `docs/phase2_org_and_charter.md` (Sec. 3), `docs/brain/04_API_AND_PORTABLE_LINKS.md`, `docs/iso_architecture_42010.md` | `docs/data_governance_charter.md`, `docs/sla_slo_catalog.md` | `AC-XM-P2-01..06` E2E acceptance sign-off |
| **QC Lead** (`qc-lead-agent`) | ISO 29119 test governance, traceability completeness (`XM-UT-068`), M3/M4 release gate sign-off. | `docs/traceability_matrix_29119.md`, `docs/brain/06_TESTING_AND_ISO_QA.md` | `scripts/verify_all.ps1`, Phase 2 rows in `docs/traceability_matrix_29119.md` | `XM-UT-068` matrix check + full M3 gate |
| **QC Backend** (`qc-backend-agent`) | Python Bridge (`pytest`: `XM-UT-001..068`) & Go backend/DB tests (`XM-G-UT-001..043`). | `services/xiaoma-bridge/tests/**/*.py`, `services/erp-platform/internal/{config,logger,security,bridgeclient,repository,realtime,service}/*_test.go` | `XM-UT-069` (`006` migration contract), Go `phase2_governance_test.go`, `phase2_handlers_test.go`, `token_rotation_test.go` | `go test -count=1 ./...` & `pytest -q` |
| **QC UI/UX** (`qc-ui-agent`) | Embedded static DOM/JS/CSS/CSP/WCAG/pagination/chart tests (`XM-G-UT-044..055`). | `services/erp-platform/internal/api/handlers_test.go` | `XM-G-UT-056+` (Phase 2 UI, 10/page Access pagination, `<iframe sandbox>`, `escapeHtml` lint) | `go test -count=1 ./internal/api/...` |
| **UI/UX Charts** (`uiux-charts-agent`) | Lucian UX visual tokens, HiDPI Canvas charts (`charts.js`), tooltips, Leaflet satellite (`map-engine.js`), ISO 80000 / `UTC+7`. | `services/erp-platform/internal/api/static/js/{charts.js,map-engine.js,icons.js}`, `static/css/tokens.css`, `docs/brain/03_UI_DESIGN_SYSTEM.md` | Interactive zoom/crosshair & series legend enhancements in `charts.js`; `docs/ux_accessibility_wcag_iso9241.md` | `XM-G-UT-053`, `XM-G-UT-054`, chart UX checks |
| **UI/UX Modules** (`uiux-modules-agent`) | `#tab-audit` governance cards, 10/page Access Monitor pagers, `<iframe sandbox>`, `#417` sidebar, `#062` login, `module-view.html`, `.mobile-cards`. | `services/erp-platform/internal/api/static/{index.html,login.html,module-view.html}`, `static/js/{app.js,inspector.js,module-view.js,sidebar-u417.js,login-u062.js}`, `static/css/{app.css,sidebar-u417.css,login-u062.css}` | `#accessDevicesPagination`, `#accessLogsPagination`, `#dailyReportPreviewFrame`, `ACCESS_PAGE_SIZE = 10`, `escapeHtml` coverage | `XM-G-UT-050`, `XM-G-UT-053`, `XM-G-UT-054`, Phase 2 UI tests |
| **Backend** (`backend-agent`) | Go ERP (`services/erp-platform`) & Python Bridge (`services/xiaoma-bridge`) APIs, HTTP v6/MQTT V1.6 ACL, token rotation, access tracking, 07:00 email reports. | `services/erp-platform/cmd/erp-server/main.go`, `internal/{api,bridgeclient,config,domain,logger,realtime,repository,security,service}/*.go`, `services/xiaoma-bridge/src/xiaoma_bridge/**` | `internal/domain/governance.go`, `internal/service/phase2_governance.go`, `internal/api/phase2_handlers.go`, `docs/api/openapi_{erp,bridge}.yaml` | `go vet ./...`, `go build ./cmd/erp-server`, `pytest -q` |
| **DBA** (`dba-agent`) | PostgreSQL 16 `XiaomaAgtech_db` 4-schema (`core`, `telemetry`, `ops`, `compliance`), partitions, BRIN, RLS, `agtech_erp_app` grants. | `db/migrations/001..005`, `docs/iso_database_architecture.md` | `db/migrations/006_phase2_token_access_and_reports.sql`, `db/migrations/007_hardening_admin_seed_and_retention.sql` | `tests/unit/test_postgres_store.py`, `XM-G-UT-030` |
| **System** (`system-agent`) | Docker Compose, Synology NAS (`xiaoma_postgres`, `xiaoma_bridge`, `xiaoma_erp`, `xiaoma_cloudflared`), Caddy, CI/CD, OTel, SBOM, DR drills. | `docker-compose*.yml`, `Dockerfile.render`, `services/*/Dockerfile`, `deploy/*`, `docs/deploy_synology_nas.md`, `docs/deploy_vps_cloudflare.md` | `.github/workflows/{ci,security-scan}.yml`, `.dockerignore`, `scripts/dr_restore_drill.sh`, `sbom/` | Container healthchecks, `docker inspect`, DR drill logs |
| **Security** (`security-agent`) | ISO 27001/27002/27033/27034, OWASP ASVS 5.0, NIST SSDF, CSP, `XIAOMA_READ_ONLY_MODE=true`, zero-secret scans, Hardening Sprint fixes. | `docs/iso_security_27001.md`, `internal/security/*.go`, `internal/api/middleware.go`, `xiaoma_bridge/infrastructure/security/crypto.py`, `tests/security/test_p8_iso_compliance.py` | Security Hardening specs (`TRUSTED_PROXY_CIDRS`, `AESGCM` `ENC:v2:`, RBAC/CSRF/423 specs) | `XM-UT-001..006`, `XM-UT-024`, `XM-UT-064..065`, `XM-G-UT-046..054` |

---

## Part 3 — Master 20-Standard RACI Matrix (12 Roles × 3 Phases)

### 3.1 Master 20-Standard RACI Table

> **Invariant Verification**: Every row below has **EXACTLY ONE `A`** and **AT LEAST ONE `R`** across all 12 columns.

| Code / Phase | Enterprise Standard | `pm-agent` | `ba-agent` | `po-agent` | `qc-lead-agent` | `qc-backend-agent` | `qc-ui-agent` | `uiux-charts-agent` | `uiux-modules-agent` | `backend-agent` | `dba-agent` | `system-agent` | `security-agent` | Xiaoma Artifacts *(Existing / `[Planned]`)* |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P1-01** (Ph 1) | **ISO/IEC 25010:2023** | C | C | **A** | **R** | **R** | **R** | C | C | **R** | C | I | C | `docs/iso_architecture_42010.md`, `services/erp-platform`, `services/xiaoma-bridge`, `XM-UT-066`, `XM-G-UT-018..043` |
| **P1-02** (Ph 1) | **ISO/IEC 25012:2008** | I | **R** | **A** | C | **R** | I | I | I | **R** | C | I | I | `xiaoma_bridge/domain/{models,normalizers}.py`, `erp-platform/internal/domain/models.go`, `XM-UT-007..014`, `XM-G-UT-026` |
| **P1-03** (Ph 1) | **WCAG 2.2 AA** | I | C | **A** | C | I | **R** | **R** | **R** | I | I | I | C | `static/css/{tokens,app,sidebar-u417,login-u062}.css`, `static/{index,login,module-view}.html`, `[Planned] docs/ux_accessibility_wcag_iso9241.md` |
| **P1-04** (Ph 1) | **OWASP ASVS 5.0** | C | I | **A** | C | C | C | I | **R** | **R** | **R** | I | **R** | `internal/api/{middleware,auth_handlers,handlers}.go`, `internal/security/*.go`, `005_users_and_sessions.sql`, `XM-G-UT-046..054` |
| **P1-05** (Ph 1) | **OpenAPI** | C | C | **A** | C | **R** | I | I | C | **R** | I | I | I | `xiaoma_bridge/interfaces/api/app.py`, `internal/api/{router,handlers}.go`, `XM-UT-059`, `XM-UT-067`, `[Planned] docs/api/openapi_*.yaml` |
| **P1-06** (Ph 1) | **Database Engineering Checklist** | **A** | C | C | C | **R** | I | I | I | C | **R** | I | C | `db/migrations/001..005` (`[Planned] 006..007`), `docs/iso_database_architecture.md`, `test_postgres_store.py` |
| **P1-07** (Ph 1) | **CI/CD & Automated Testing** | **A** | I | C | **R** | **R** | **R** | I | I | C | I | **R** | C | `services/*/tests`, `*_test.go`, `docs/traceability_matrix_29119.md`, `[Planned] .github/workflows/ci.yml` |
| **P2-01** (Ph 2) | **ISO 9241 Series** | C | C | **A** | C | I | **R** | **R** | **R** | I | I | I | I | `static/js/{charts,app,map-engine,sidebar-u417}.js`, `docs/brain/03_UI_DESIGN_SYSTEM.md`, `[Planned] docs/ux_accessibility_wcag_iso9241.md` |
| **P2-02** (Ph 2) | **ISO/IEC 9075** | **A** | I | C | I | **R** | I | I | I | **R** | **R** | I | C | `db/migrations/001..005`, `internal/repository/postgres_mirror.go`, `xiaoma_bridge/infrastructure/storage/postgres_store.py` |
| **P2-03** (Ph 2) | **ISO 8000 Series** | I | **R** | **A** | C | C | C | **R** | **R** | **R** | **R** | I | I | `004_seed_metric_catalog_vi.sql`, `normalizers.py`, `app.js` (`ERPTime`), `XM-UT-007..010`, `[Planned] docs/db_data_dictionary_iso8000.md` |
| **P2-04** (Ph 2) | **NIST SSDF** | **A** | I | C | C | **R** | C | I | C | **R** | I | C | **R** | `config.go`, `logger.go`, `config.py`, `XM-UT-001..005`, `XM-UT-064`, `XM-G-UT-004..010`, `[Planned]` Hardening fixes |
| **P2-05** (Ph 2) | **OpenTelemetry** | **A** | I | I | C | C | I | I | I | **R** | I | **R** | C | `internal/logger/logger.go`, `xiaoma_bridge/core/logging.py`, `/health/{live,ready}`, `/metrics`, `[Planned]` OTel SDK/OTLP |
| **P2-06** (Ph 2) | **DORA Metrics** | **R** | I | **A** | **R** | I | I | I | I | C | I | **R** | I | `[Planned] .github/workflows/ci.yml`, `[Planned] docs/dora_metrics_log.md` |
| **P2-07** (Ph 2) | **Data Governance** | C | C | **A** | C | C | I | I | C | **R** | **R** | I | **R** | `003_security_rls_and_audit_immutability.sql`, `[Planned] 006_*`, `token.go`, `[Planned] docs/data_governance_charter.md` |
| **P3-01** (Ph 3) | **ISO 22301** | **R** | I | **A** | C | C | I | I | I | **R** | C | **R** | C | `store.go` (`data/erp_state.json`), `state_store.py` (`data/bridge_state.db`), `[Planned] docs/bcm_dr_plan_22301.md` |
| **P3-02** (Ph 3) | **ISO/IEC 20000-1** | **R** | C | **A** | C | C | I | I | I | **R** | C | C | I | `erp_service.go` (Incident FSM), `XM-G-UT-040`, `[Planned] docs/itsm_change_incident_20000.md` |
| **P3-03** (Ph 3) | **ISO/IEC 27031** | **R** | I | **A** | C | C | I | I | I | **R** | C | **R** | **R** | `docker-compose.synology.yml`, `deploy/Caddyfile`, `docs/deploy_synology_nas.md`, `docs/deploy_vps_cloudflare.md` |
| **P3-04** (Ph 3) | **SLSA / SBOM** | **A** | I | I | **R** | **R** | I | I | I | **R** | I | **R** | **R** | `go.mod`, `go.sum`, `requirements.txt`, `Dockerfile*`, `[Planned] .dockerignore`, `[Planned] security-scan.yml`, `[Planned] sbom/` |
| **P3-05** (Ph 3) | **SRE / SLO / SLA** | C | C | **A** | C | **R** | I | I | I | **R** | C | **R** | C | `middleware.go` (RPM), `circuit_breaker.py`, `rate_limiter.py`, `XM-UT-025..033`, `XM-G-UT-047`, `[Planned] docs/sla_slo_catalog.md` |
| **P3-06** (Ph 3) | **Disaster Recovery Testing** | **A** | I | C | **R** | **R** | I | I | I | C | **R** | **R** | C | `docs/deploy_synology_nas.md`, `[Planned] scripts/dr_restore_drill.sh`, `[Planned] docs/dr_drill_records/` |

---

### 3.2 Phase 1 Detailed Breakdown (Core Foundation — Disjoint `R` Assignment)

| Sub-ID | Standard | Scoped Deliverable | `pm-agent` | `ba-agent` | `po-agent` | `qc-lead-agent` | `qc-backend-agent` | `qc-ui-agent` | `uiux-charts-agent` | `uiux-modules-agent` | `backend-agent` | `dba-agent` | `system-agent` | `security-agent` | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P1-01a** | `ISO 25010` | Quality targets & concurrency/resilience across Go ERP (`:8089`) & Xiaoma Bridge (`:8002`) | C | C | **A** | C | **R** | I | I | I | **R** | C | I | I | `XM-UT-066`, `XM-G-UT-018..043` |
| **P1-02a** | `ISO 25012` | Domain data quality rules (`NO_DATA`, Epoch-1970, WGS84, dedup) | I | **R** | **A** | C | **R** | I | I | I | **R** | C | I | I | `XM-UT-007..014`, `XM-G-UT-026`, `030` |
| **P1-03a** | `WCAG 2.2 AA` | Light/Dark contrast tokens, `:focus-visible`, `>=44px` touch, `prefers-reduced-motion` | I | I | **A** | C | I | **R** | **R** | **R** | I | I | I | C | `static/css/*.css`, `[Planned]` WCAG audit |
| **P1-04a** | `OWASP ASVS` | Hardening auth `GET /api/erp/v1/*`, RBAC, `423` lockout, `Secure` cookie + CSRF (`APP-01..04`) | C | I | **A** | C | C | I | I | I | **R** | I | I | **R** | `[Planned]` `401`/`403`/`423` & CSRF tests |
| **P1-04b** | `OWASP ASVS` | Fix `005_users_and_sessions.sql` admin hash overwrite (`ON CONFLICT DO NOTHING` in `007`) | **A** | I | C | C | **R** | I | I | I | C | **R** | I | C | `[Planned]` `007` migration test |
| **P1-04c** | `OWASP ASVS` | `escapeHtml()` across `app.js`, `inspector.js`, `map-engine.js`, `charts.js`, `module-view.js` + `<iframe sandbox>` | I | I | **A** | C | I | **R** | **R** | **R** | I | I | I | **R** | `XM-G-UT-046`, `[Planned]` XSS static check |
| **P1-05a** | `OpenAPI` | Bridge OpenAPI 3.1 + Go RFC 9457 `ProblemJSON` + bounded pagination contracts | C | C | **A** | C | **R** | I | I | C | **R** | I | I | I | `XM-UT-059`, `XM-UT-067`, `XM-G-UT-051` |
| **P1-06a** | `DB Checklist` | `001..005` + `[Planned] 006` (`compliance.*` Phase 2 tables) + zero-plaintext SQL check | **A** | I | C | C | **R** | I | I | I | C | **R** | I | C | `test_postgres_store.py`, `[Planned] XM-UT-069` |
| **P1-07a** | `CI/CD & Test` | `.github/workflows/ci.yml` + `docs/traceability_matrix_29119.md` (`123` + Phase 2 UTs) | **A** | I | C | **R** | **R** | **R** | I | I | C | I | **R** | C | `go vet`, `go test -count=1 ./...`, `pytest -q` |

### 3.3 Phase 2 Detailed Breakdown (Enterprise Engineering — Disjoint `R` Assignment)

| Sub-ID | Standard | Scoped Deliverable | `pm-agent` | `ba-agent` | `po-agent` | `qc-lead-agent` | `qc-backend-agent` | `qc-ui-agent` | `uiux-charts-agent` | `uiux-modules-agent` | `backend-agent` | `dba-agent` | `system-agent` | `security-agent` | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P2-01a** | `ISO 9241` | Lucian HMI/ISA-101 charts, anti-overflow grid, `.mobile-cards` `data-label`, SSE cursor safety | C | C | **A** | C | I | **R** | **R** | **R** | I | I | I | I | `charts.js`, `app.js`, `[Planned]` Phase 2 UI tests |
| **P2-02a** | `ISO 9075` | Parameterized SQL (`$1`/`%s`) in `postgres_mirror.go` & `postgres_store.py` (`LIMIT $1 OFFSET $2`) | **A** | I | C | I | **R** | I | I | I | **R** | **R** | I | C | `go test ./internal/repository/...` |
| **P2-03a** | `ISO 8000` | `timestamptz` UTC + `004_seed_metric_catalog_vi.sql` + `ERPTime` `UTC+7` + `[Planned]` dictionary | I | **R** | **A** | C | C | C | **R** | **R** | **R** | **R** | I | I | `XM-UT-007..010`, `XM-G-UT-030`, `053` |
| **P2-04a** | `NIST SSDF` | Fail-closed prod config, `ListAudit <= 500`, `ExportWeatherCSV` formula escape, `AESGCM` `ENC:v2:` | **A** | I | C | C | **R** | I | I | I | **R** | I | C | **R** | `XM-UT-064`, `XM-G-UT-004`, `[Planned]` Hardening tests |
| **P2-05a** | `OpenTelemetry` | `encryption_key`/`database_url`/`dsn` log redaction + OTLP spans across `:8089` ↔ `:8002` | **A** | I | I | C | C | I | I | I | **R** | I | **R** | C | `XM-UT-003..004`, `XM-G-UT-006..008`, `[Planned]` OTel |
| **P2-06a** | `DORA Metrics` | CI release telemetry & `docs/dora_metrics_log.md` (Deploy Freq, Lead Time, CFR, MTTR) | **R** | I | **A** | **R** | I | I | I | I | C | I | **R** | I | `[Planned]` CI workflow + DORA log |
| **P2-07a** | `Data Gov` | Token TTL rotation (`dev_`/`fcp_`), hybrid MAC/IP tracking, SHA-256 audit chain, RLS | C | C | **A** | C | C | I | I | C | **R** | **R** | I | **R** | `XM-G-UT-012`, `015..016`, `[Planned]` Phase 2 tests |

### 3.4 Phase 3 Detailed Breakdown (Enterprise Governance — Disjoint `R` Assignment)

| Sub-ID | Standard | Scoped Deliverable | `pm-agent` | `ba-agent` | `po-agent` | `qc-lead-agent` | `qc-backend-agent` | `qc-ui-agent` | `uiux-charts-agent` | `uiux-modules-agent` | `backend-agent` | `dba-agent` | `system-agent` | `security-agent` | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P3-01a** | `ISO 22301` | RPO/RTO targets, `docs/bcm_dr_plan_22301.md`, AES-256-GCM JSON & SQLite offline fallback | **R** | I | **A** | C | C | I | I | I | **R** | C | **R** | C | `XM-UT-048`, `XM-G-UT-024`, `[Planned]` BCM sign-off |
| **P3-02a** | `ISO 20000-1` | Change/Incident ITSM runbook & `OPEN -> ACKNOWLEDGED -> RESOLVED` incident FSM | **R** | C | **A** | C | C | I | I | I | **R** | C | C | I | `XM-G-UT-040`, `[Planned]` Change log |
| **P3-03a** | `ISO 27031` | `TUNNEL_TOKEN` env, DSM TLS 1.2/1.3, `STARTTLS` fail-closed, HTTPS webhook + SSRF check | **R** | I | **A** | C | C | I | I | I | **R** | C | **R** | **R** | NAS 5-step smoke + `XM-UT-001`, `[Planned]` TLS checks |
| **P3-04a** | `SLSA / SBOM` | Non-root `xiaoma-bridge` Dockerfile, `.dockerignore`, hash-pinned `requirements.txt`, `@sha256` | **A** | I | I | **R** | **R** | I | I | I | **R** | I | **R** | **R** | `docker inspect`, `govulncheck`, `pip-audit`, `trivy` |
| **P3-05a** | `SRE/SLO/SLA` | `TRUSTED_PROXY_CIDRS`, login rate limit, `ipRateLimiter` TTL eviction, `docs/sla_slo_catalog.md` | C | C | **A** | C | **R** | I | I | I | **R** | C | **R** | C | `XM-UT-025..033`, `XM-G-UT-047`, `[Planned]` SLO checks |
| **P3-06a** | `DR Testing` | Encrypted Synology Hyper Backup + quarterly `pg_dump`/`psql` restore drills (`XiaomaAgtech_db`) | **A** | I | C | **R** | **R** | I | I | I | C | **R** | **R** | C | `[Planned]` `scripts/dr_restore_drill.sh` & checksum logs |

---

## Part 4 — Detailed Work Plan by Agent Role (12 Roles)

1. **`pm-agent` (Project Manager)**: Orchestrates sequential handoffs (`BA/PO → DBA → Backend → UI/UX → QC → System/Security`), enforces Sprint Decoupling so Phase 2 pagination/token/report/chart work never stalls behind Hardening Sprint auth locks, maintains risk registers (`RISK-XM-P2-*`), and authors `[Planned]` `docs/bcm_dr_plan_22301.md`, `docs/itsm_change_incident_20000.md`, and `docs/dora_metrics_log.md`.
2. **`ba-agent` (Business Analyst)**: Owns functional decomposition (`FR-XM-01` Owned vs Active fleet `active_devices / total_devices`, `FR-XM-02` Access Monitor 10/page pagination, `FR-XM-03` Lucian UX & Interactive Charts) in [docs/pm_plan_access_pagination_and_security.md](pm_plan_access_pagination_and_security.md), and aligns `[Planned] docs/db_data_dictionary_iso8000.md` with Xiaoma HTTP v6 / MQTT V1.6 Appendix 6.1 semantics.
3. **`po-agent` (Product Owner)**: Owns business acceptance gates `AC-XM-P2-01`..`AC-XM-P2-06`, guards `XIAOMA_READ_ONLY_MODE=true` telemetry-only scope, prioritizes `P0`–`P3` Hardening Sprint backlog, approves `[Planned] docs/data_governance_charter.md` & `docs/sla_slo_catalog.md`, and executes final M4 sign-off.
4. **`qc-lead-agent` (QC/QA Lead)**: Owns ISO/IEC/IEEE 29119 governance, maintains [docs/traceability_matrix_29119.md](traceability_matrix_29119.md) (baseline 123 UTs + Phase 2 additions), extends `XM-UT-068` (`test_xm_ut_068_iso29119_traceability_matrix_completeness`), and coordinates M3 verification across `qc-backend-agent` and `qc-ui-agent`.
5. **`qc-backend-agent` (QC Backend)**: Executes Python Bridge suite (`services/xiaoma-bridge`: `XM-UT-001..068` + `[Planned] XM-UT-069` for `006_phase2_token_access_and_reports.sql` zero-secret contract) and Go backend/repository/handler suites (`XM-G-UT-001..043` + Phase 2 token rotation, hybrid MAC/IP, 10/page pagination, and 07:00 UTC+7 email report UTs).
6. **`qc-ui-agent` (QC UI/UX)**: Executes zero-dependency static UI tests inside `services/erp-platform/internal/api/handlers_test.go` (`XM-G-UT-044..055` + `[Planned]` Phase 2 UI tests) validating `#accessDevicesPagination`, `#accessLogsPagination`, `PAGE_SIZE = 20` vs `ACCESS_PAGE_SIZE = 10`, `<iframe id="dailyReportPreviewFrame" sandbox="">`, `escapeHtml()`, zero inline `onclick=`, and WCAG 2.2 AA / `.mobile-cards` CSS contracts.
7. **`uiux-charts-agent` (UI/UX Charts)**: Enhances Lucian interactive HiDPI canvas visualizations in `static/js/charts.js` (forecast, multi-metric trend, split component graphs, 3-depth soil profiles), pointer/touch tooltips (`bindPointerTooltip`), Leaflet Google Satellite layers (`map-engine.js`), Lucide icons (`icons.js`), `tokens.css`, and `[Planned] docs/ux_accessibility_wcag_iso9241.md`.
8. **`uiux-modules-agent` (UI/UX Modules)**: Builds Phase 2 governance panels in `#tab-audit` (`static/index.html`, `static/js/app.js`, `static/css/app.css`), adds `#accessDevicesPagination` & `#accessLogsPagination` (10/page), fixes `app.js:100` hardcoded `(20 records/page)` empty-state text to `${pageSize}`, preserves `state.accessDevicesPage`/`state.accessLogsPage` across SSE `sync_update`, and embeds `<iframe id="dailyReportPreviewFrame" sandbox="" srcdoc>`.
9. **`backend-agent` (Backend Engineer)**: Implements Go Phase 2 files (`[Planned]` `internal/domain/governance.go`, `internal/service/phase2_governance.go`, `internal/api/phase2_handlers.go`) plus updates to `config.go`, `token.go`, `postgres_mirror.go`, `handlers.go`, `router.go`, `cmd/erp-server/main.go`, and Hardening Sprint fixes across `services/erp-platform` and `services/xiaoma-bridge` (`AESGCM`, `ExportWeatherCSV` formula escape, `ListAudit <= 500`, `[Planned]` OpenAPI YAML).
10. **`dba-agent` (Database Administrator)**: Authors `[Planned] db/migrations/006_phase2_token_access_and_reports.sql` (5 `compliance.*` tables, 4 descending indexes, `GRANT SELECT, INSERT, UPDATE` to `agtech_erp_app`) and `[Planned] 007_hardening_admin_seed_and_retention.sql` (fixing `005_users_and_sessions.sql:37-42` `ON CONFLICT DO UPDATE` password reset overwrite + log retention), verifying parameterized SQL (`ISO/IEC 9075`).
11. **`system-agent` (System & Infra Engineer)**: Operates `docker-compose.synology.yml` (`xiaoma_postgres`, `xiaoma_bridge` `:8002`, `xiaoma_erp` `127.0.0.1:8089:8080`, `xiaoma_cloudflared`), `deploy/Caddyfile`, `[Planned]` `.github/workflows/{ci,security-scan}.yml`, `.dockerignore`, non-root container hardening, `@sha256` pinning, OTel Collector wiring, and quarterly Synology DR restore drills (`scripts/dr_restore_drill.sh`).
12. **`security-agent` (Security Engineer)**: Audits ISO 27001/27002/27033/27034, OWASP ASVS 5.0, and NIST SSDF controls; enforces `XIAOMA_READ_ONLY_MODE=true`, zero-secret / `init.js` hygiene (`XM-UT-064`, `XM-G-UT-054`), strict CSP (`middleware.go:118`), `TRUSTED_PROXY_CIDRS`, `STARTTLS` fail-closed enforcement, and signs off security gates for Phase 2 and Hardening Sprint.

---

## Part 5 — Baseline Verification Gates (Executable Today on `xiaoma_erp_platform`)

| Gate | Working Directory | Command | Expected Baseline Result |
|---|---|---|---|
| **Gate 1 — Go Static Analysis** | `services/erp-platform` | `$env:GOCACHE="$PWD\.gocache"; $env:GOPATH="$PWD\.gopath"; go vet ./...` | Exit `0`, `0` warnings |
| **Gate 2 — Go Unit & Embedded UI Tests** | `services/erp-platform` | `$env:GOCACHE="$PWD\.gocache"; $env:GOPATH="$PWD\.gopath"; go test -count=1 ./...` | Exit `0`, **55 Go tests** (`XM-G-UT-001`..`XM-G-UT-055`) PASS |
| **Gate 3 — Go Binary Build** | `services/erp-platform` | `go build -o $env:TEMP\xiaoma-erp-server.exe ./cmd/erp-server` | Exit `0` (keep repo tree clean) |
| **Gate 4 — Python Bridge & ISO Security Tests** | `services/xiaoma-bridge` | `.\.venv\Scripts\python.exe -m pytest -q` | Exit `0`, **68 Python tests** (`XM-UT-001`..`XM-UT-068`) PASS |
| **Gate 5 — Hygiene & Isolation Check** | `xiaoma_erp_platform` | `git status --short` | Only sprint-approved files modified; zero `init.js`/`.env.prod` tracked |
