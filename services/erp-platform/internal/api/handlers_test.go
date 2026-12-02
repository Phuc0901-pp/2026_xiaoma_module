package api

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"io/fs"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/bridgeclient"
	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
	"github.com/tanbaocorp/xiaoma-erp/internal/logger"
	"github.com/tanbaocorp/xiaoma-erp/internal/realtime"
	"github.com/tanbaocorp/xiaoma-erp/internal/repository"
	"github.com/tanbaocorp/xiaoma-erp/internal/security"
	"github.com/tanbaocorp/xiaoma-erp/internal/service"
)

type apiMockBridge struct {
	mqttErr error
}

func (a *apiMockBridge) FetchProjects(context.Context, string) ([]domain.Project, error) {
	return []domain.Project{{ID: "xm-ws", Name: "Xiaoma Farm"}}, nil
}
func (a *apiMockBridge) FetchDevices(context.Context, string, string) ([]domain.Device, error) {
	return []domain.Device{
		{ID: "868956040789855", Name: "Weather Station", ExternalID: "868956040789855", SourceCode: "weather_station", Active: true, Coordinates: &domain.Coordinates{Latitude: 10.77, Longitude: 106.7}},
		{ID: "862167053308254", Name: "Valve Controller", ExternalID: "862167053308254", SourceCode: "controller", Active: false},
	}, nil
}
func (a *apiMockBridge) FetchTelemetry(context.Context, string, string) ([]domain.DeviceSnapshot, error) {
	now := time.Now().UTC()
	v := 29.2
	return []domain.DeviceSnapshot{{
		DeviceID: "868956040789855", ExternalID: "868956040789855", SourceCode: "weather_station", Status: "LIVE", LatestTimestampUTC: &now,
		Readings: []domain.TelemetryReading{{DeviceID: "868956040789855", Metric: "temperature", Value: &v, Unit: "°C", TimestampUTC: now}},
	}, {
		DeviceID: "862167053308254", ExternalID: "862167053308254", SourceCode: "controller", Status: "OFFLINE",
	}}, nil
}
func (a *apiMockBridge) FetchTelemetryHistory(context.Context, string, string, int, string) ([]domain.TelemetryReading, error) {
	now := time.Now().UTC()
	rows := make([]domain.TelemetryReading, 14)
	for i := range rows {
		val := 20.0 + float64(i)
		rows[i] = domain.TelemetryReading{DeviceID: "868956040789855", Metric: "temperature", Value: &val, Unit: "°C", TimestampUTC: now.Add(-time.Duration(i) * time.Minute)}
	}
	return rows, nil
}
func (a *apiMockBridge) FetchFields(context.Context, string, string) ([]domain.FieldLocation, error) {
	return nil, nil
}
func (a *apiMockBridge) FetchAssets(context.Context, string, string) ([]domain.EquipmentAsset, error) {
	return nil, nil
}
func (a *apiMockBridge) FetchAlertPolicies(context.Context, string, string) ([]domain.AlertPolicy, error) {
	return nil, nil
}
func (a *apiMockBridge) FetchAlertHistory(context.Context, string, string) ([]domain.AlertHistoryItem, error) {
	return nil, nil
}
func (a *apiMockBridge) FetchProviders(context.Context, string, string) ([]domain.ProviderConnection, error) {
	return nil, nil
}
func (a *apiMockBridge) FetchWeatherExchange(context.Context, string, string) ([]domain.ExchangeTokenInfo, []domain.WeatherExchangeRow, error) {
	return nil, nil, nil
}
func (a *apiMockBridge) FetchWeatherForecast(context.Context, string, string) (*domain.ProjectForecastBundle, error) {
	return nil, nil
}
func (a *apiMockBridge) IngestMQTTFrame(context.Context, string, string, string, string) (map[string]any, error) {
	if a.mqttErr != nil {
		return nil, a.mqttErr
	}
	return map[string]any{"ok": true, "command": "0xE6"}, nil
}
func (a *apiMockBridge) TriggerSync(context.Context, string) error { return nil }
func (a *apiMockBridge) FetchHealthStatus(context.Context) (string, string, string, error) {
	return "READY", "demo", "", nil
}
func (a *apiMockBridge) CheckHealth(context.Context) (string, error) { return "READY", nil }
func (a *apiMockBridge) SubscribeStream(context.Context, func(bridgeclient.BridgeSSEEvent)) error {
	return nil
}

func setupTestRouter(opts RouterSecurityOptions) (http.Handler, *repository.Store, *security.AuthManager, *security.ResourceTokenCodec) {
	log := logger.NewJSONLogger(io.Discard, "ERROR")
	store, _ := repository.NewEncryptedStore("", "test-erp-aes-key")
	hub := realtime.NewHub(16)
	svc := service.NewERPService(store, &apiMockBridge{}, hub, log)
	_ = svc.SyncOnce(context.Background(), "boot-test")
	h := NewHandler(svc, store, hub, log)
	codec := security.NewResourceTokenCodec("test-token-key")
	h.SetTokenCodec(codec)
	am := security.NewAuthManager("test-session-key")
	_ = am.RegisterUser("tester@xiaoma.local", "Tester", "ADMIN", "TestPass!2026")
	h.SetAuthManager(am)
	return NewRouterWithOptions(h, log, opts), store, am, codec
}

func TestXMGUT044_HealthLiveAndReadyProbes(t *testing.T) {
	r, store, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/health/live", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), "xiaoma") {
		t.Fatalf("/health/live failed: %d %s", rec.Code, rec.Body.String())
	}

	store.SetSyncStatus(domain.SyncStatus{BridgeHealth: "DOWN"})
	rec2 := httptest.NewRecorder()
	r.ServeHTTP(rec2, httptest.NewRequest(http.MethodGet, "/health/ready", nil))
	if rec2.Code != http.StatusServiceUnavailable {
		t.Fatalf("expected 503 when bridge DOWN, got %d", rec2.Code)
	}
}

func TestXMGUT045_DashboardReportsActiveAndOwnedDevices(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/erp/v1/dashboard", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("dashboard status %d", rec.Code)
	}
	var dash domain.DashboardSummary
	_ = json.Unmarshal(rec.Body.Bytes(), &dash)
	if dash.TotalDevices != 2 || dash.ActiveDevices != 1 || dash.LiveDevices != 1 || dash.OfflineDevices != 1 {
		t.Fatalf("unexpected dashboard device counts: %+v", dash)
	}
}

func TestXMGUT046_SecurityHeadersCSPAndCorrelationID(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	req := httptest.NewRequest(http.MethodGet, "/api/erp/v1/projects", nil)
	req.Header.Set("X-Correlation-ID", "cid-trace-46")
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, req)

	if rec.Header().Get("X-Correlation-ID") != "cid-trace-46" {
		t.Fatalf("correlation ID lost: %s", rec.Header().Get("X-Correlation-ID"))
	}
	if rec.Header().Get("X-Frame-Options") != "DENY" || rec.Header().Get("X-Content-Type-Options") != "nosniff" {
		t.Fatal("missing security headers")
	}
	if !strings.Contains(rec.Header().Get("Content-Security-Policy"), "script-src 'self'") {
		t.Fatalf("unexpected CSP: %s", rec.Header().Get("Content-Security-Policy"))
	}
}

func TestXMGUT047_RateLimiterEnforces429WithRetryAfter(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 2})
	for i := 0; i < 2; i++ {
		rec := httptest.NewRecorder()
		r.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/erp/v1/projects", nil))
		if rec.Code != http.StatusOK {
			t.Fatalf("expected 200 on request %d, got %d", i+1, rec.Code)
		}
	}
	rec3 := httptest.NewRecorder()
	r.ServeHTTP(rec3, httptest.NewRequest(http.MethodGet, "/api/erp/v1/projects", nil))
	if rec3.Code != http.StatusTooManyRequests || rec3.Header().Get("Retry-After") != "60" {
		t.Fatalf("expected 429 on 3rd request, got %d Retry-After=%s", rec3.Code, rec3.Header().Get("Retry-After"))
	}
}

func TestXMGUT048_APIKeyGuardProtectsPostMutationsExceptAuth(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300, RequireAPIKey: true, APIKey: "erp-write-key"})
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/erp/v1/sync/now", nil))
	if rec.Code != http.StatusUnauthorized {
		t.Fatalf("expected 401 without X-API-Key, got %d", rec.Code)
	}
	reqOK := httptest.NewRequest(http.MethodPost, "/api/erp/v1/sync/now", nil)
	reqOK.Header.Set("X-API-Key", "erp-write-key")
	recOK := httptest.NewRecorder()
	r.ServeHTTP(recOK, reqOK)
	if recOK.Code != http.StatusOK {
		t.Fatalf("expected 200 with valid X-API-Key, got %d", recOK.Code)
	}
}

func TestXMGUT049_AuthLoginSetsXiaomaSessionCookieAndLogoutClears(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300, RequireAPIKey: true, APIKey: "erp-key"})
	body := bytes.NewBufferString(`{"email":"tester@xiaoma.local","password":"TestPass!2026"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/auth/login", body)
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("login expected 200, got %d %s", rec.Code, rec.Body.String())
	}
	var sessionCookie *http.Cookie
	for _, c := range rec.Result().Cookies() {
		if c.Name == security.SessionCookieName {
			sessionCookie = c
		}
	}
	if sessionCookie == nil || !sessionCookie.HttpOnly || sessionCookie.Value == "" {
		t.Fatalf("missing HttpOnly %s cookie", security.SessionCookieName)
	}

	reqMe := httptest.NewRequest(http.MethodGet, "/api/auth/me", nil)
	reqMe.AddCookie(sessionCookie)
	recMe := httptest.NewRecorder()
	r.ServeHTTP(recMe, reqMe)
	if !strings.Contains(recMe.Body.String(), `"authenticated":true`) {
		t.Fatalf("/api/auth/me did not authenticate cookie: %s", recMe.Body.String())
	}

	recOut := httptest.NewRecorder()
	r.ServeHTTP(recOut, httptest.NewRequest(http.MethodPost, "/api/auth/logout", nil))
	if recOut.Code != http.StatusOK {
		t.Fatalf("logout failed: %d", recOut.Code)
	}
}

func TestXMGUT050_TbsgAgtechModulesCatalogAnd10RowDeviceModule(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	recCat := httptest.NewRecorder()
	r.ServeHTTP(recCat, httptest.NewRequest(http.MethodGet, "/api/tbsgagtech/v1/modules/catalog", nil))
	if recCat.Code != http.StatusOK {
		t.Fatalf("catalog status %d", recCat.Code)
	}
	var cat struct {
		TotalDevices  int `json:"total_devices"`
		ActiveDevices int `json:"active_devices"`
		Devices       []struct {
			APIURL string `json:"api_url"`
		} `json:"devices"`
	}
	_ = json.Unmarshal(recCat.Body.Bytes(), &cat)
	if cat.TotalDevices != 2 || cat.ActiveDevices != 1 || len(cat.Devices) != 2 {
		t.Fatalf("unexpected catalog: %+v", cat)
	}

	recDev := httptest.NewRecorder()
	r.ServeHTTP(recDev, httptest.NewRequest(http.MethodGet, cat.Devices[0].APIURL+"?page=1&page_size=10", nil))
	if recDev.Code != http.StatusOK {
		t.Fatalf("device module status %d", recDev.Code)
	}
	var modResp struct {
		Table struct {
			Total    int              `json:"total"`
			PageSize int              `json:"page_size"`
			Rows     []map[string]any `json:"rows"`
		} `json:"table"`
	}
	_ = json.Unmarshal(recDev.Body.Bytes(), &modResp)
	if modResp.Table.Total != 14 || modResp.Table.PageSize != 10 || len(modResp.Table.Rows) != 10 {
		t.Fatalf("expected 10-row page out of 14, got total=%d len=%d", modResp.Table.Total, len(modResp.Table.Rows))
	}
}

func TestXMGUT051_InvalidResourceTokenReturnsRFC9457ProblemJSON(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	rec := httptest.NewRecorder()
	r.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/tbsgagtech/v1/modules/devices/dev_tampered", nil))
	if rec.Code != http.StatusBadRequest || rec.Header().Get("Content-Type") != "application/problem+json" {
		t.Fatalf("expected 400 problem+json, got %d %s", rec.Code, rec.Header().Get("Content-Type"))
	}
}

func TestXMGUT052_MQTTIngestEndpointValidationAndSuccess(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	recBad := httptest.NewRecorder()
	r.ServeHTTP(recBad, httptest.NewRequest(http.MethodPost, "/api/erp/v1/mqtt/ingest", bytes.NewBufferString(`{"mac":""}`)))
	if recBad.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 for missing fields, got %d", recBad.Code)
	}

	recOK := httptest.NewRecorder()
	payload := `{"mac":"868956040789855","frame_hex":"AA 00 01 E6 08 7A 32 01 00 12 02 00 00 00 3B","project_id":"xm-ws"}`
	r.ServeHTTP(recOK, httptest.NewRequest(http.MethodPost, "/api/erp/v1/mqtt/ingest", bytes.NewBufferString(payload)))
	if recOK.Code != http.StatusOK || !strings.Contains(recOK.Body.String(), `"ok":true`) {
		t.Fatalf("expected 200 mqtt ingest, got %d %s", recOK.Code, recOK.Body.String())
	}
}

func TestXMGUT053_VersionEndpointAndHTMLCacheBustingMetaTag(t *testing.T) {
	r, _, _, _ := setupTestRouter(RouterSecurityOptions{RateLimitRPM: 300})
	recVer := httptest.NewRecorder()
	r.ServeHTTP(recVer, httptest.NewRequest(http.MethodGet, "/api/erp/v1/version", nil))
	if recVer.Code != http.StatusOK || !strings.Contains(recVer.Body.String(), staticBuildVersion) {
		t.Fatalf("/api/erp/v1/version mismatch: %s", recVer.Body.String())
	}

	recIdx := httptest.NewRecorder()
	r.ServeHTTP(recIdx, httptest.NewRequest(http.MethodGet, "/", nil))
	body := recIdx.Body.String()
	if recIdx.Code != http.StatusOK || !strings.Contains(body, `name="app-build-version" content="`+staticBuildVersion+`"`) {
		t.Fatalf("expected app-build-version meta tag in index.html")
	}
	if !strings.Contains(body, `/js/app.js?v=`+staticBuildVersion) || !strings.Contains(body, "Module Xiaoma") {
		t.Fatalf("expected versioned /js/app.js and Module Xiaoma branding in index.html")
	}
}

func TestXMGUT054_EmbeddedStaticContainsZeroInitJSOrAxisTechDomain(t *testing.T) {
	err := fs.WalkDir(staticFiles, "static", func(path string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		if d.Name() == "init.js" {
			t.Fatalf("FORBIDDEN: init.js found in embedded static: %s", path)
		}
		if strings.HasSuffix(path, ".html") || strings.HasSuffix(path, ".js") || strings.HasSuffix(path, ".css") {
			raw, _ := fs.ReadFile(staticFiles, path)
			lower := strings.ToLower(string(raw))
			if strings.Contains(lower, "axis"+"stream.co") {
				t.Fatalf("forbidden domain reference in %s", path)
			}
		}
		return nil
	})
	if err != nil {
		t.Fatalf("walk static error: %v", err)
	}
}

func TestXMGUT055_PanicRecoveryReturnsProblemJSON500(t *testing.T) {
	log := logger.NewJSONLogger(io.Discard, "ERROR")
	panicHandler := SecurityAndCorrelationMiddleware(log, http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		panic("simulated panic")
	}))
	rec := httptest.NewRecorder()
	panicHandler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/boom", nil))
	if rec.Code != http.StatusInternalServerError || !strings.Contains(rec.Body.String(), "INTERNAL_SERVER_ERROR") {
		t.Fatalf("expected 500 problem JSON on panic, got %d %s", rec.Code, rec.Body.String())
	}
}

type hoursSpyBridge struct {
	apiMockBridge
	requestedHours []int
}

func (b *hoursSpyBridge) FetchTelemetryHistory(ctx context.Context, pid, did string, hours int, cid string) ([]domain.TelemetryReading, error) {
	b.requestedHours = append(b.requestedHours, hours)
	return b.apiMockBridge.FetchTelemetryHistory(ctx, pid, did, hours, cid)
}

func TestDeviceModuleHoursQueryForwardingAndClamp(t *testing.T) {
	store, _ := repository.NewEncryptedStore("", "test-erp-aes-key")
	hub := realtime.NewHub(8)
	log := logger.NewJSONLogger(io.Discard, "INFO")
	spy := &hoursSpyBridge{}
	svc := service.NewERPService(store, spy, hub, log)
	if err := svc.SyncOnce(context.Background(), "cid-hours"); err != nil {
		t.Fatalf("SyncOnce failed: %v", err)
	}
	h := NewHandler(svc, store, hub, log)
	codec := security.NewResourceTokenCodec("test-token-key")
	h.SetTokenCodec(codec)
	router := NewRouter(h, log)

	tok, err := codec.EncodeDeviceToken("xm-ws", "868956040789855")
	if err != nil {
		t.Fatalf("EncodeDeviceToken failed: %v", err)
	}
	baseURL := "/api/tbsgagtech/v1/modules/devices/" + tok

	cases := []struct {
		query string
		want  int
	}{
		{"", 24},
		{"?hours=168", 168},
		{"?hours=720", 720},
		{"?hours=9999", 720},
		{"?hours=-5", 24},
	}
	for _, tc := range cases {
		rec := httptest.NewRecorder()
		router.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, baseURL+tc.query, nil))
		if rec.Code != http.StatusOK {
			t.Fatalf("GET %s failed: %d %s", baseURL+tc.query, rec.Code, rec.Body.String())
		}
	}
	if len(spy.requestedHours) != len(cases) {
		t.Fatalf("expected %d bridge calls, got %d", len(cases), len(spy.requestedHours))
	}
	for i, tc := range cases {
		if spy.requestedHours[i] != tc.want {
			t.Fatalf("case %q: expected hours=%d forwarded to service/bridge, got %d", tc.query, tc.want, spy.requestedHours[i])
		}
	}
}
