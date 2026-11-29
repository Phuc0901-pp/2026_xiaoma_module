package service

import (
	"context"
	"errors"
	"io"
	"strings"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/bridgeclient"
	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
	"github.com/tanbaocorp/xiaoma-erp/internal/logger"
	"github.com/tanbaocorp/xiaoma-erp/internal/realtime"
	"github.com/tanbaocorp/xiaoma-erp/internal/repository"
)

type fakeBridge struct {
	projects   []domain.Project
	devices    map[string][]domain.Device
	snapshots  map[string][]domain.DeviceSnapshot
	history    []domain.TelemetryReading
	exchange   []domain.WeatherExchangeRow
	errProj    error
	errTrigger error
	mqttResp   map[string]any
	mqttErr    error
}

func (f *fakeBridge) FetchProjects(context.Context, string) ([]domain.Project, error) {
	return f.projects, f.errProj
}
func (f *fakeBridge) FetchDevices(_ context.Context, pid, _ string) ([]domain.Device, error) {
	return f.devices[pid], nil
}
func (f *fakeBridge) FetchTelemetry(_ context.Context, pid, _ string) ([]domain.DeviceSnapshot, error) {
	return f.snapshots[pid], nil
}
func (f *fakeBridge) FetchTelemetryHistory(context.Context, string, string, int, string) ([]domain.TelemetryReading, error) {
	return f.history, nil
}
func (f *fakeBridge) FetchFields(context.Context, string, string) ([]domain.FieldLocation, error) {
	return nil, nil
}
func (f *fakeBridge) FetchAssets(context.Context, string, string) ([]domain.EquipmentAsset, error) {
	return nil, nil
}
func (f *fakeBridge) FetchAlertPolicies(context.Context, string, string) ([]domain.AlertPolicy, error) {
	return nil, nil
}
func (f *fakeBridge) FetchAlertHistory(context.Context, string, string) ([]domain.AlertHistoryItem, error) {
	return nil, nil
}
func (f *fakeBridge) FetchProviders(context.Context, string, string) ([]domain.ProviderConnection, error) {
	return []domain.ProviderConnection{{ID: "xm", Name: "Xiaoma v6", Code: "xiaoma", Status: "CONNECTED"}}, nil
}
func (f *fakeBridge) FetchWeatherExchange(context.Context, string, string) ([]domain.ExchangeTokenInfo, []domain.WeatherExchangeRow, error) {
	return nil, f.exchange, nil
}
func (f *fakeBridge) FetchWeatherForecast(context.Context, string, string) (*domain.ProjectForecastBundle, error) {
	return nil, nil
}
func (f *fakeBridge) IngestMQTTFrame(context.Context, string, string, string, string) (map[string]any, error) {
	return f.mqttResp, f.mqttErr
}
func (f *fakeBridge) TriggerSync(context.Context, string) error {
	return f.errTrigger
}
func (f *fakeBridge) FetchHealthStatus(context.Context) (string, string, string, error) {
	return "READY", "demo", "", nil
}
func (f *fakeBridge) CheckHealth(context.Context) (string, error) { return "READY", nil }
func (f *fakeBridge) SubscribeStream(context.Context, func(bridgeclient.BridgeSSEEvent)) error {
	return nil
}

func newTestService(fb *fakeBridge) (*ERPService, *repository.Store, *realtime.Hub) {
	store, _ := repository.NewEncryptedStore("", "svc-test-key")
	hub := realtime.NewHub(16)
	log := logger.NewJSONLogger(io.Discard, "ERROR")
	return NewERPService(store, fb, hub, log), store, hub
}

func TestXMGUT035_SyncOncePopulatesStoreAuditAndSSE(t *testing.T) {
	tempVal := 29.1
	fb := &fakeBridge{
		projects: []domain.Project{{ID: "xm-p1", Name: "Xiaoma Farm"}},
		devices:  map[string][]domain.Device{"xm-p1": {{ID: "d1", Name: "WS1", SourceCode: "weather_station", Active: true}}},
		snapshots: map[string][]domain.DeviceSnapshot{"xm-p1": {{
			DeviceID: "d1", SourceCode: "weather_station", Status: "LIVE",
			Readings: []domain.TelemetryReading{{DeviceID: "d1", Metric: "temperature", Value: &tempVal, Unit: "°C", TimestampUTC: time.Now().UTC()}},
		}}},
	}
	svc, store, hub := newTestService(fb)
	ch, unsub := hub.Subscribe()
	defer unsub()

	if err := svc.SyncOnce(context.Background(), "cid-35"); err != nil {
		t.Fatalf("SyncOnce err: %v", err)
	}
	if store.GetSyncStatus().SyncCount != 1 || store.AuditCount() == 0 {
		t.Fatalf("sync status/audit not updated: %+v", store.GetSyncStatus())
	}
	select {
	case ev := <-ch:
		if ev.Type != "sync_update" {
			t.Fatalf("unexpected SSE event: %+v", ev)
		}
	case <-time.After(time.Second):
		t.Fatal("expected SSE sync_update event")
	}
}

func TestXMGUT036_SyncOnceDegradesWhenBridgeFails(t *testing.T) {
	fb := &fakeBridge{errProj: errors.New("connection refused")}
	svc, store, _ := newTestService(fb)
	if err := svc.SyncOnce(context.Background(), "cid-36"); err == nil {
		t.Fatal("expected error when bridge fails")
	}
	st := store.GetSyncStatus()
	if st.BridgeHealth != "DEGRADED" || !strings.Contains(st.LastError, "connection refused") {
		t.Fatalf("expected DEGRADED status, got %+v", st)
	}
}

func TestXMGUT037_DashboardCountsActiveVsOwnedDevices(t *testing.T) {
	tempVal := 28.5
	fb := &fakeBridge{
		projects: []domain.Project{{ID: "xm-p1", Name: "Xiaoma Farm"}},
		devices: map[string][]domain.Device{"xm-p1": {
			{ID: "d1", Name: "WS1", SourceCode: "weather_station", Active: true},
			{ID: "d2", Name: "Soil1", SourceCode: "soil_sensor", Active: true},
			{ID: "d3", Name: "Valve1", SourceCode: "controller", Active: false},
			{ID: "d4", Name: "Flow1", SourceCode: "water_flow", Active: false},
		}},
		snapshots: map[string][]domain.DeviceSnapshot{"xm-p1": {
			{DeviceID: "d1", SourceCode: "weather_station", Status: "LIVE", Readings: []domain.TelemetryReading{{DeviceID: "d1", Metric: "temperature", Value: &tempVal, TimestampUTC: time.Now().UTC()}}},
			{DeviceID: "d2", SourceCode: "soil_sensor", Status: "LATE"},
			{DeviceID: "d3", SourceCode: "controller", Status: "OFFLINE"},
			{DeviceID: "d4", SourceCode: "water_flow", Status: "NO_DATA"},
		}},
	}
	svc, _, _ := newTestService(fb)
	_ = svc.SyncOnce(context.Background(), "cid-37")
	dash := svc.GetDashboard("xm-p1")
	if dash.TotalDevices != 4 || dash.ActiveDevices != 2 || dash.LiveDevices != 1 || dash.LateDevices != 1 || dash.OfflineDevices != 1 || dash.NoDataDevices != 1 {
		t.Fatalf("device count mismatch: %+v", dash)
	}
	if dash.LatestWeather["temperature"] != 28.5 {
		t.Fatalf("expected weather_station LatestWeather temperature=28.5, got %v", dash.LatestWeather)
	}
}

func TestXMGUT038_DashboardZeroProjectsDiagnosesMode(t *testing.T) {
	fb := &fakeBridge{projects: nil}
	svc, _, _ := newTestService(fb)
	_ = svc.SyncOnce(context.Background(), "cid-38")
	dash := svc.GetDashboard("")
	if !strings.Contains(dash.SyncStatus.LastError, "XIAOMA_MODE") {
		t.Fatalf("expected XIAOMA_MODE diagnostic hint, got %q", dash.SyncStatus.LastError)
	}
}

func TestXMGUT039_ForceSyncNowPropagatesTriggerError(t *testing.T) {
	fb := &fakeBridge{errTrigger: errors.New("upstream 502")}
	svc, store, _ := newTestService(fb)
	err := svc.ForceSyncNow(context.Background(), "cid-39")
	if err == nil || store.GetSyncStatus().BridgeHealth != "DEGRADED" {
		t.Fatalf("expected degraded status on trigger failure, got %v %+v", err, store.GetSyncStatus())
	}
}

func TestXMGUT040_IncidentAcknowledgeAndResolveFSM(t *testing.T) {
	fb := &fakeBridge{}
	svc, store, _ := newTestService(fb)
	store.SaveProjectData("p1", nil, nil, nil, nil, []domain.AlertPolicy{{ID: "pol-40", ProjectID: "p1", Name: "HighTemp", Status: "ACTIVE", Priority: "HIGH"}}, nil, nil, nil, nil)

	ack, err := svc.AcknowledgeIncident("inc-pol-40", "op-vn", "investigating", "c1")
	if err != nil || ack.Status != domain.IncidentAcknowledged {
		t.Fatalf("Ack failed: %+v %v", ack, err)
	}
	if _, err := svc.AcknowledgeIncident("inc-pol-40", "op-vn", "again", "c2"); !errors.Is(err, domain.ErrInvalidTransition) {
		t.Fatalf("expected ErrInvalidTransition re-acking, got %v", err)
	}
	res, err := svc.ResolveIncident("inc-pol-40", "op-vn", "fixed", "c3")
	if err != nil || res.Status != domain.IncidentResolved {
		t.Fatalf("Resolve failed: %+v %v", res, err)
	}
	if _, err := svc.ResolveIncident("inc-pol-40", "op-vn", "dup", "c4"); !errors.Is(err, domain.ErrInvalidTransition) {
		t.Fatalf("expected ErrInvalidTransition re-resolving, got %v", err)
	}
}

func TestXMGUT041_ExportWeatherCSV17ColumnsRFC4180(t *testing.T) {
	tVal := 27.5
	fb := &fakeBridge{
		projects: []domain.Project{{ID: "p1", Name: "Farm"}},
		devices:  map[string][]domain.Device{"p1": {{ID: "d1", Active: true}}},
		exchange: []domain.WeatherExchangeRow{{Code: "XM_WS1", Time: time.Date(2026, 11, 26, 8, 0, 0, 0, time.UTC), TemperatureAvg: &tVal}},
	}
	svc, _, _ := newTestService(fb)
	_ = svc.SyncOnce(context.Background(), "cid-41")
	csvBytes, err := svc.ExportWeatherCSV("p1")
	if err != nil {
		t.Fatalf("CSV export err: %v", err)
	}
	lines := strings.Split(strings.TrimSpace(string(csvBytes)), "\n")
	if len(lines) != 2 || len(strings.Split(lines[0], ",")) != 17 || !strings.Contains(lines[1], "XM_WS1") {
		t.Fatalf("unexpected CSV output: %s", string(csvBytes))
	}
}

func TestXMGUT042_GetTelemetryHistoryPrefersBridgeThenStoreFallback(t *testing.T) {
	v := 25.0
	ts := time.Date(2026, 11, 26, 9, 0, 0, 0, time.UTC)
	fb := &fakeBridge{history: []domain.TelemetryReading{{DeviceID: "d1", Metric: "temperature", Value: &v, TimestampUTC: ts}}}
	svc, store, _ := newTestService(fb)
	got := svc.GetTelemetryHistory(context.Background(), "p1", "d1", 24, "c1")
	if len(got) != 1 || *got[0].Value != 25.0 {
		t.Fatalf("expected bridge history, got %+v", got)
	}

	fb.history = nil
	vStore := 26.5
	store.SaveProjectData("p1", nil, []domain.DeviceSnapshot{{DeviceID: "d1", Status: "LIVE", Readings: []domain.TelemetryReading{{DeviceID: "d1", Metric: "temperature", Value: &vStore, TimestampUTC: ts}}}}, nil, nil, nil, nil, nil, nil, nil)
	gotFallback := svc.GetTelemetryHistory(context.Background(), "p1", "d1", 24, "c2")
	if len(gotFallback) != 1 || *gotFallback[0].Value != 26.5 {
		t.Fatalf("expected store fallback, got %+v", gotFallback)
	}
}

func TestXMGUT043_IngestMQTTFrameForwardsAndSyncs(t *testing.T) {
	fb := &fakeBridge{
		projects: []domain.Project{{ID: "xm-p1", Name: "Farm"}},
		mqttResp: map[string]any{"ok": true, "command": "0xE6"},
	}
	svc, store, _ := newTestService(fb)
	res, err := svc.IngestMQTTFrame(context.Background(), "868956040789855", "AA 00 01 E6 08 7A 32 01 00 12 02 00 00 00 3B", "xm-p1", "cid-43")
	if err != nil || res["ok"] != true || store.GetSyncStatus().SyncCount != 1 {
		t.Fatalf("IngestMQTTFrame mismatch: res=%v err=%v syncCount=%d", res, err, store.GetSyncStatus().SyncCount)
	}
}
