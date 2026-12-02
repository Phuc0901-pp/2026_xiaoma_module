# PostgreSQL 16 ISO 4-Schema Database Architecture (`XiaomaAgtech_db`)

Implemented idempotently across `db/migrations/001_iso_schema.sql` through `006_phase2_token_access_and_reports.sql`:
1. **`core`**: `organisations`, `projects`, `devices`, `fields`, `assets`, `providers`, `users`, `user_sessions` (WGS84 `CHECK` constraints, email index).
2. **`telemetry`**: `metric_catalog` (Vietnamese labels & tooltips seeded for Xiaoma sensors), range-partitioned `readings` (`timestamp_utc > '1971-01-01T00:00:00Z'`), `device_snapshots`, `forecast_bundles`.
3. **`ops`**: `alert_policies`, `alert_deliveries`, `incidents` (`OPEN`, `ACKNOWLEDGED`, `RESOLVED`), `sync_cursors`, `dedup_keys`, encrypted `outbox_events` (`PENDING`, `DELIVERED`, `DEAD_LETTER`, `DLQ`).
4. **`compliance`**:
   - Append-only `audit_log` with trigger-protected immutability & Row-Level Security policies (`003_security_rls_and_audit_immutability.sql`).
   - **Phase 2 Token Rotation, API Access Telemetry & Email Report Logs (`006_phase2_token_access_and_reports.sql`, zero plaintext secrets)**:
     - Tables: `token_rotation_policy` (singleton `id = 1` row), `token_rotation_history` (`MANUAL` / `AUTO_TTL` / `BOOTSTRAP`), `api_access_devices`, `api_access_logs` (`API_PAGE` / `API_DATA`), and `email_report_logs` (`DRY_RUN_PREVIEW` / `SMTP_SENT` / `SMTP_FAILED`).
     - Descending timestamp indexes: `idx_compliance_rot_hist_ts`, `idx_compliance_access_devices_last`, `idx_compliance_access_logs_ts`, `idx_compliance_email_reports_ts`.
     - Least-privilege grants: conditional `GRANT SELECT, INSERT, UPDATE` on all 5 tables to role `agtech_erp_app`.

## Synology Upgrade Note (`synology_pg_data` Existing Volume)

PostgreSQL's `/docker-entrypoint-initdb.d` scripts only auto-run when `synology_pg_data` is initialized for the first time. On existing Synology deployments where `synology_pg_data` already contains `XiaomaAgtech_db`, apply migration `006` once manually against the running `xiaoma_postgres` container:

```bash
docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db < db/migrations/006_phase2_token_access_and_reports.sql
```

(If `./db/migrations` is already mounted read-only inside `xiaoma_postgres`, you can equivalently run `docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db -f /docker-entrypoint-initdb.d/006_phase2_token_access_and_reports.sql`. Replace `agtech_admin` with your configured `POSTGRES_USER` if customized.)
