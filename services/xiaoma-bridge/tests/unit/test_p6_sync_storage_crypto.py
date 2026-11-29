"""Phase 5 Encryption at Rest, SQLite Storage, Sync Orchestrator & MQTT Ingest Tests (XM-UT-045 to XM-UT-053)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

import pytest

from tests.fixtures.xiaoma_fixtures import MQTT_VECTORS
from xiaoma_bridge.application.demo_provider import DemoXiaomaProvider
from xiaoma_bridge.application.sync_service import IncrementalSyncOrchestrator, SseEventHub
from xiaoma_bridge.core.exceptions import SecurityViolationError, UpstreamTransientError
from xiaoma_bridge.domain.models import TelemetryReading
from xiaoma_bridge.infrastructure.security.crypto import FieldEncryptor
from xiaoma_bridge.infrastructure.storage.state_store import SqliteStateStore, compute_dedup_key


def test_xm_ut_045_aead_field_encryptor_roundtrip_and_tamper_reject() -> None:
    enc = FieldEncryptor("test-xiaoma-enc-key")
    assert enc.enabled is True
    assert enc.algorithm == "HKDF-SHA256-CTR-HMAC-SHA256"

    plaintext = '{"mac":"868956040789855","metric":"temperature","value":29.4}'
    token = enc.encrypt_text(plaintext)
    assert token.startswith("ENC:v1:")
    assert "868956040789855" not in token
    assert enc.decrypt_text(token) == plaintext

    with pytest.raises(SecurityViolationError):
        FieldEncryptor("wrong-key").decrypt_text(token)

    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    with pytest.raises(SecurityViolationError):
        enc.decrypt_text(tampered)

    pt = FieldEncryptor("")
    assert pt.enabled is False and pt.encrypt_text(plaintext) == plaintext


def test_xm_ut_046_encrypted_sqlite_outbox_at_rest(tmp_path: Path) -> None:
    db_file = tmp_path / "xiaoma_encrypted.db"
    store = SqliteStateStore(str(db_file), encryption_key="xiaoma-master-key")
    store.enqueue_outbox("evt-1", "telemetry_update", {"mac": "868956040789855", "secret": "sensitive-farm-data"})

    raw_conn = sqlite3.connect(str(db_file))
    row = raw_conn.execute("SELECT payload_json FROM outbox_events WHERE event_id = 'evt-1'").fetchone()
    raw_conn.close()
    assert row is not None
    assert str(row[0]).startswith("ENC:v1:")
    assert "sensitive-farm-data" not in str(row[0])

    pending = store.list_pending_outbox()
    store.close()
    assert len(pending) == 1
    assert pending[0]["payload"]["secret"] == "sensitive-farm-data"

    wrong = SqliteStateStore(str(db_file), encryption_key="bad-key")
    with pytest.raises(SecurityViolationError):
        wrong.list_pending_outbox()
    wrong.close()


def test_xm_ut_047_sha256_deduplication() -> None:
    store = SqliteStateStore(":memory:")
    ts = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)
    k1 = compute_dedup_key("xiaoma_iot", "868956040789855", "temperature", ts, 1)
    k2 = compute_dedup_key("xiaoma_iot", "868956040789855", "temperature", ts, 1)
    k3 = compute_dedup_key("xiaoma_iot", "868956040789855", "temperature", ts, 2)
    assert k1 == k2 and k1 != k3
    assert store.check_and_record_dedup(k1) is True
    assert store.check_and_record_dedup(k2) is False
    assert store.check_and_record_dedup(k3) is True
    store.close()


async def test_xm_ut_048_rollback_safe_cursor_on_sync_failure() -> None:
    class FailingProvider(DemoXiaomaProvider):
        async def fetch_batch_telemetry(self, *args, **kwargs):
            raise UpstreamTransientError("upstream outage")

    store = SqliteStateStore(":memory:")
    initial_cursor = datetime(2026, 11, 25, 0, 0, tzinfo=timezone.utc)
    store.set_cursor("telemetry:xiaoma-demo-farm-01", initial_cursor)
    orch = IncrementalSyncOrchestrator(provider=FailingProvider(), state_store=store, event_hub=SseEventHub())
    with pytest.raises(UpstreamTransientError):
        await orch.sync_all()
    assert store.get_cursor("telemetry:xiaoma-demo-farm-01") == initial_cursor
    store.close()


def test_xm_ut_049_outbox_delivered_and_dead_letter_lifecycle() -> None:
    store = SqliteStateStore(":memory:")
    store.enqueue_outbox("e1", "telemetry_update", {"a": 1})
    store.enqueue_outbox("e2", "telemetry_update", {"a": 2})
    store.mark_outbox_delivered("e1")
    assert store.mark_outbox_failed("e2", "timeout", max_attempts=2) == "PENDING"
    assert store.mark_outbox_failed("e2", "timeout", max_attempts=2) == "DEAD_LETTER"
    assert store.list_pending_outbox() == []
    store.close()


def test_xm_ut_050_sqlite_persistence_across_reopen(tmp_path: Path) -> None:
    db_file = tmp_path / "persist.db"
    ts = datetime.now(timezone.utc) - timedelta(hours=1)
    s1 = SqliteStateStore(str(db_file), encryption_key="k1")
    s1.set_cursor("telemetry:p1", ts)
    s1.enqueue_outbox("e-persist", "telemetry_update", {"ok": True})
    s1.save_telemetry_readings(
        "p1",
        [
            TelemetryReading(
                device_id="868956049101847",
                external_id="868956049101847",
                source_code="soil_probe",
                metric="soil_ph",
                value=6.5,
                unit="pH",
                depth_level=1,
                timestamp_utc=ts,
            )
        ],
    )
    s1.close()

    s2 = SqliteStateStore(str(db_file), encryption_key="k1")
    assert s2.get_cursor("telemetry:p1") == ts
    assert len(s2.list_pending_outbox()) == 1
    hist = s2.query_telemetry_history("p1", device_id="868956049101847", hours=24)
    assert len(hist) == 1 and hist[0]["metric"] == "soil_ph" and hist[0]["value"] == 6.5
    s2.close()


def test_xm_ut_051_telemetry_history_chronological_and_fallback() -> None:
    store = SqliteStateStore(":memory:")
    old_ts = datetime.now(timezone.utc) - timedelta(days=5)
    store.save_telemetry_readings(
        "p1",
        [
            TelemetryReading(device_id="d1", external_id="d1", source_code="weather_station", metric="temperature", value=25.0, unit="°C", timestamp_utc=old_ts),
            TelemetryReading(device_id="d1", external_id="d1", source_code="weather_station", metric="temperature", value=26.5, unit="°C", timestamp_utc=old_ts + timedelta(hours=1)),
        ],
    )
    # Falls back to latest stored rows even when outside 24h cutoff
    rows = store.query_telemetry_history("p1", device_id="d1", hours=24)
    assert len(rows) == 2
    assert [r["value"] for r in rows] == [25.0, 26.5]
    store.close()


async def test_xm_ut_052_degraded_sync_resilience() -> None:
    class PartialDemoProvider(DemoXiaomaProvider):
        async def fetch_device_history(self, project_id, device, hours=24):
            raise RuntimeError("history timeout")

    store = SqliteStateStore(":memory:")
    orch = IncrementalSyncOrchestrator(provider=PartialDemoProvider(), state_store=store, event_hub=SseEventHub())
    summary = await orch.sync_all()
    assert summary["projects"] == 1
    assert summary["new_readings"] > 0
    store.close()


async def test_xm_ut_053_mqtt_0xe6_ingest_updates_history_and_sse() -> None:
    store = SqliteStateStore(":memory:")
    hub = SseEventHub()
    q = hub.subscribe()
    orch = IncrementalSyncOrchestrator(provider=DemoXiaomaProvider(), state_store=store, event_hub=hub)
    await orch.sync_all()

    res = await orch.ingest_mqtt_frame(
        mac="868956040789855",
        frame_hex=MQTT_VECTORS["air_temp_pos_and_neg"],
    )
    assert res["kind"] == "sensor_report_0xE6"
    assert res["saved_readings"] == 2
    hist = orch.get_telemetry_history(DemoXiaomaProvider.PROJECT_ID, device_id="868956040789855", hours=24)
    assert any(r["value"] == -5.9 for r in hist)
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e.payload.get("source") == "mqtt_v16" for e in events)
    store.close()
