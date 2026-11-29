# PostgreSQL 16 ISO 4-Schema Database Architecture (`XiaomaAgtech_db`)

Implemented idempotently across `db/migrations/001_iso_schema.sql` through `005_users_and_sessions.sql`:
1. **`core`**: `organisations`, `projects`, `devices`, `fields`, `assets`, `providers`, `users`, `user_sessions` (WGS84 `CHECK` constraints, email index).
2. **`telemetry`**: `metric_catalog` (Vietnamese labels & tooltips seeded for Xiaoma sensors), range-partitioned `readings` (`timestamp_utc > '1971-01-01T00:00:00Z'`), `device_snapshots`, `forecast_bundles`.
3. **`ops`**: `alert_policies`, `alert_deliveries`, `incidents` (`OPEN`, `ACKNOWLEDGED`, `RESOLVED`), `sync_cursors`, `dedup_keys`, encrypted `outbox_events` (`PENDING`, `DELIVERED`, `DEAD_LETTER`, `DLQ`).
4. **`compliance`**: Append-only `audit_log` with trigger-protected immutability & Row-Level Security policies (`003_rls_and_views.sql`).
