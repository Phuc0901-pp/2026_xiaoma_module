"""Phase 5 PostgreSQL 16 ISO Schema Migrations & PostgresStateStore Tests (XM-UT-054 to XM-UT-056)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from xiaoma_bridge.domain.models import TelemetryReading
from xiaoma_bridge.infrastructure.storage.postgres_store import PostgresStateStore


class _FakeCursor:
    def __init__(self, state: dict) -> None:
        self._state = state
        self._rows: list = []
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql: str, params=None) -> None:
        s = " ".join(sql.split()).upper()
        params = params or ()
        if s == "SELECT 1":
            self._rows = [(1,)]
        elif "INSERT INTO OPS.SYNC_CURSORS" in s:
            self._state["cursors"][params[0]] = params[1]
        elif "SELECT CURSOR_UTC FROM OPS.SYNC_CURSORS" in s:
            v = self._state["cursors"].get(params[0])
            self._rows = [(v,)] if v is not None else []
        elif "INSERT INTO OPS.DEDUP_KEYS" in s:
            if params[0] in self._state["dedup"]:
                self.rowcount = 0
            else:
                self._state["dedup"].add(params[0])
                self.rowcount = 1
        elif "INSERT INTO OPS.OUTBOX_EVENTS" in s:
            self._state["outbox"][params[0]] = {
                "event_id": params[0],
                "event_type": params[1],
                "payload_encrypted": params[2],
                "status": "PENDING",
                "retry_count": 0,
                "last_error": "",
            }
        elif "FROM OPS.OUTBOX_EVENTS WHERE STATUS = 'PENDING'" in s:
            self._rows = [
                (e["event_id"], e["event_type"], e["payload_encrypted"], e["status"], e["retry_count"], e["last_error"])
                for e in self._state["outbox"].values()
                if e["status"] == "PENDING"
            ]
        elif "SELECT DEVICE_ID, EXTERNAL_ID" in s and "FROM TELEMETRY.READINGS" in s:
            pid = params[0]
            self._rows = [
                r for r in self._state["readings"] if r[8] == pid
            ]
            # transform tuple to expected 8-col output
            self._rows = [r[:8] for r in self._rows]

    def executemany(self, sql: str, seq) -> None:
        for row in seq:
            pid, dev_id, ext_id, src, metric, depth, val, unit, ts = row
            self._state["readings"].append((dev_id, ext_id, src, metric, depth, val, unit, ts, pid))

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakeConn:
    def __init__(self, state: dict) -> None:
        self._state = state

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self._state)

    def commit(self) -> None:
        return None


class _FakePool:
    def __init__(self) -> None:
        self.state = {"cursors": {}, "dedup": set(), "outbox": {}, "readings": []}

    def connection(self) -> _FakeConn:
        return _FakeConn(self.state)


def test_xm_ut_054_sql_migrations_iso_schemas_partitions_and_rls() -> None:
    mig_dir = Path(__file__).resolve().parents[4] / "db" / "migrations"
    m1 = (mig_dir / "001_iso_schema.sql").read_text(encoding="utf-8")
    m2 = (mig_dir / "002_indexes_and_partitions.sql").read_text(encoding="utf-8")
    m3 = (mig_dir / "003_security_rls_and_audit_immutability.sql").read_text(encoding="utf-8")

    for schema in ("core", "telemetry", "ops", "compliance"):
        assert f"CREATE SCHEMA IF NOT EXISTS {schema}" in m1
    assert "PARTITION BY RANGE (timestamp_utc)" in m1
    assert "1971-01-01" in m1
    assert "ensure_monthly_partition" in m2
    assert "USING brin (timestamp_utc)" in m2
    assert "WHERE status = 'PENDING'" in m2
    assert "ENABLE ROW LEVEL SECURITY" in m3
    assert "trg_compliance_audit_immutable" in m3


def test_xm_ut_055_seed_metric_catalog_vi_and_pbkdf2_users() -> None:
    mig_dir = Path(__file__).resolve().parents[4] / "db" / "migrations"
    m4 = (mig_dir / "004_seed_metric_catalog_vi.sql").read_text(encoding="utf-8")
    m5 = (mig_dir / "005_users_and_sessions.sql").read_text(encoding="utf-8")

    for key in ("temperature", "soil_nitrogen", "water_ec", "kill_bugs", "photosynthetically_radiation", "battery_mv"):
        assert f"'{key}'" in m4
    assert "core.users" in m5
    assert "core.user_sessions" in m5
    assert "pbkdf2_sha256$" in m5


def test_xm_ut_056_postgres_state_store_aead_epoch_guard_and_masked_dsn() -> None:
    pool = _FakePool()
    dsn = "postgresql://agtech_admin:SuperSecretPass99@pg-host:5432/TbsgAgtech_db"
    store = PostgresStateStore(dsn, encryption_key="pg-enc-key", pool=pool)
    assert store.is_healthy() is True
    assert "SuperSecretPass99" not in repr(store)

    now = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)
    store.set_cursor("telemetry:p1", now)
    assert store.get_cursor("telemetry:p1") == now

    assert store.check_and_record_dedup("dhash-1") is True
    assert store.check_and_record_dedup("dhash-1") is False

    store.enqueue_outbox("ev-1", "telemetry_update", {"mac": "868956040789855"})
    assert str(pool.state["outbox"]["ev-1"]["payload_encrypted"]).startswith("ENC:v1:")
    assert store.list_pending_outbox()[0]["payload"]["mac"] == "868956040789855"

    # Epoch-1970 reading rejected, valid reading persisted
    saved = store.save_telemetry_readings(
        "p1",
        [
            TelemetryReading(device_id="d1", external_id="d1", source_code="weather_station", metric="temperature", value=1.0, unit="°C", timestamp_utc=datetime(1970, 1, 1, tzinfo=timezone.utc)),
            TelemetryReading(device_id="d1", external_id="d1", source_code="weather_station", metric="temperature", value=29.2, unit="°C", timestamp_utc=now),
        ],
    )
    assert saved == 1
    assert len(store.query_telemetry_history("p1")) == 1


def test_xm_ut_069_phase2_migration_contract() -> None:
    root = Path(__file__).resolve().parents[4]
    sql_006 = (root / "db" / "migrations" / "006_phase2_token_access_and_reports.sql").read_text(
        encoding="utf-8"
    )
    for table in (
        "compliance.token_rotation_policy",
        "compliance.token_rotation_history",
        "compliance.api_access_devices",
        "compliance.api_access_logs",
        "compliance.email_report_logs",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in sql_006
    assert "ttl_days" in sql_006
    assert "DEFAULT 7 CHECK (ttl_days >= 0)" in sql_006
    assert "ON CONFLICT (id) DO NOTHING" in sql_006
    for idx_name in (
        "idx_compliance_rot_hist_ts",
        "idx_compliance_access_devices_last",
        "idx_compliance_access_logs_ts",
        "idx_compliance_email_reports_ts",
    ):
        assert f"CREATE INDEX IF NOT EXISTS {idx_name}" in sql_006
    assert "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agtech_erp_app')" in sql_006
    assert "GRANT SELECT, INSERT, UPDATE ON" in sql_006
    assert "TO agtech_erp_app" in sql_006
    assert "timestamptz" in sql_006

    lowered = sql_006.lower()
    for forbidden in (
        "password",
        "smtp_pass",
        "api_key",
        "bearer ",
        "private key",
        "secret_key",
    ):
        assert forbidden not in lowered
