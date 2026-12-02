package api

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
	"github.com/tanbaocorp/xiaoma-erp/internal/logger"
	"github.com/tanbaocorp/xiaoma-erp/internal/realtime"
	"github.com/tanbaocorp/xiaoma-erp/internal/repository"
	"github.com/tanbaocorp/xiaoma-erp/internal/security"
	"github.com/tanbaocorp/xiaoma-erp/internal/service"
)

type phase2HoursCapturingBridge struct {
	apiMockBridge
	lastHistoryHours int
}

func (b *phase2HoursCapturingBridge) FetchTelemetryHistory(ctx context.Context, projectID, deviceID string, hours int, cid string) ([]domain.TelemetryReading, error) {
	b.lastHistoryHours = hours
	return b.apiMockBridge.FetchTelemetryHistory(ctx, projectID, deviceID, hours, cid)
}

func TestPhase2_TokenGovernanceAccessSummaryDailyReportAndSessionBypass(t *testing.T) {
	log := logger.NewJSONLogger(io.Discard, "INFO")
	store, _ := repository.NewEncryptedStore("", "test-erp-aes-key")
	hub := realtime.NewHub(8)
	bridge := &phase2HoursCapturingBridge{}
	svc := service.NewERPService(store, bridge, hub, log)
	if err := svc.SyncOnce(context.Background(), "phase2-init"); err != nil {
		t.Fatal(err)
	}

	h := NewHandler(svc, store, hub, log)
	if err := h.auth.RegisterUser("phase2admin@tanbaocorp.vn", "Phase2 Admin", "ADMIN", "AdminPass!2026"); err != nil {
		t.Fatal(err)
	}
	router := NewRouterWithOptions(h, log, RouterSecurityOptions{
		RateLimitRPM:  300,
		RequireAPIKey: true,
		APIKey:        "internal-mutation-secret",
	})

	// 1. Unauthenticated POST mutation must fail 401 when RequireAPIKey=true
	noAuthRec := httptest.NewRecorder()
	router.ServeHTTP(noAuthRec, httptest.NewRequest(http.MethodPost, "/api/erp/v1/tokens/rotate", strings.NewReader(`{"reason":"test"}`)))
	if noAuthRec.Code != http.StatusUnauthorized {
		t.Fatalf("expected 401 without API key or session cookie, got %d", noAuthRec.Code)
	}

	// 2. Login to acquire xiaoma_session cookie
	loginReq := httptest.NewRequest(http.MethodPost, "/api/auth/login", strings.NewReader(`{"email":"phase2admin@tanbaocorp.vn","password":"AdminPass!2026"}`))
	loginReq.Header.Set("Content-Type", "application/json")
	loginRec := httptest.NewRecorder()
	router.ServeHTTP(loginRec, loginReq)
	if loginRec.Code != http.StatusOK {
		t.Fatalf("login failed: %d %s", loginRec.Code, loginRec.Body.String())
	}
	var sessionCookie *http.Cookie
	for _, c := range loginRec.Result().Cookies() {
		if c.Name == security.SessionCookieName {
			sessionCookie = c
			break
		}
	}
	if sessionCookie == nil {
		t.Fatalf("expected %s session cookie", security.SessionCookieName)
	}

	// 3. Fetch module catalog and hit standalone page + data API (with ?hours=48) to record access
	catRec := httptest.NewRecorder()
	router.ServeHTTP(catRec, httptest.NewRequest(http.MethodGet, "/api/tbsgagtech/v1/modules/catalog", nil))
	var cat struct {
		Devices []struct {
			Token  string `json:"token"`
			UIURL  string `json:"ui_url"`
			APIURL string `json:"api_url"`
		} `json:"devices"`
	}
	if err := json.Unmarshal(catRec.Body.Bytes(), &cat); err != nil || len(cat.Devices) == 0 {
		t.Fatalf("unexpected catalog: %s", catRec.Body.String())
	}

	pageReq := httptest.NewRequest(http.MethodGet, cat.Devices[0].UIURL, nil)
	pageReq.Header.Set("X-Device-MAC", "aa:bb:cc:11:22:33")
	pageReq.Header.Set("X-Forwarded-For", "198.51.100.25")
	pageRec := httptest.NewRecorder()
	router.ServeHTTP(pageRec, pageReq)
	if pageRec.Code != http.StatusOK {
		t.Fatalf("standalone page failed: %d", pageRec.Code)
	}

	dataReq := httptest.NewRequest(http.MethodGet, cat.Devices[0].APIURL+"?hours=48", nil)
	dataReq.Header.Set("X-Device-MAC", "aa:bb:cc:11:22:33")
	dataReq.Header.Set("X-Forwarded-For", "198.51.100.25")
	dataRec := httptest.NewRecorder()
	router.ServeHTTP(dataRec, dataReq)
	if dataRec.Code != http.StatusOK {
		t.Fatalf("device API failed: %d", dataRec.Code)
	}
	if bridge.lastHistoryHours != 48 {
		t.Fatalf("expected ?hours=48 forwarded to telemetry history, got %d", bridge.lastHistoryHours)
	}

	// Check clamping of ?hours=9999 -> 720
	clampReq := httptest.NewRequest(http.MethodGet, cat.Devices[0].APIURL+"?hours=9999", nil)
	clampRec := httptest.NewRecorder()
	router.ServeHTTP(clampRec, clampReq)
	if clampRec.Code != http.StatusOK || bridge.lastHistoryHours != 720 {
		t.Fatalf("expected ?hours=9999 clamped to 720, got %d (status %d)", bridge.lastHistoryHours, clampRec.Code)
	}

	// 4. Verify access summary captured API_PAGE and API_DATA
	sumRec := httptest.NewRecorder()
	router.ServeHTTP(sumRec, httptest.NewRequest(http.MethodGet, "/api/erp/v1/access/summary", nil))
	if sumRec.Code != http.StatusOK {
		t.Fatalf("access summary failed: %d", sumRec.Code)
	}
	var sum service.AccessSummary
	if err := json.Unmarshal(sumRec.Body.Bytes(), &sum); err != nil {
		t.Fatal(err)
	}
	if sum.TotalHits != 3 || sum.PageHits != 1 || sum.APIHits != 2 || sum.MACKnownDevices < 1 {
		t.Fatalf("unexpected access summary: %+v", sum)
	}

	// 5. Update token policy using session cookie (without X-API-Key!)
	polReq := httptest.NewRequest(http.MethodPost, "/api/erp/v1/tokens/policy", strings.NewReader(`{"ttl_days":14,"auto_rotate_enabled":true}`))
	polReq.Header.Set("Content-Type", "application/json")
	polReq.AddCookie(sessionCookie)
	polRec := httptest.NewRecorder()
	router.ServeHTTP(polRec, polReq)
	if polRec.Code != http.StatusOK || !strings.Contains(polRec.Body.String(), `"ttl_days":14`) {
		t.Fatalf("POST /api/erp/v1/tokens/policy failed: %d %s", polRec.Code, polRec.Body.String())
	}

	// 6. Rotate token manually using session cookie -> invalidates old device token
	rotReq := httptest.NewRequest(http.MethodPost, "/api/erp/v1/tokens/rotate", strings.NewReader(`{"reason":"Phase 2 security reset"}`))
	rotReq.Header.Set("Content-Type", "application/json")
	rotReq.AddCookie(sessionCookie)
	rotRec := httptest.NewRecorder()
	router.ServeHTTP(rotRec, rotReq)
	if rotRec.Code != http.StatusOK || !strings.Contains(rotRec.Body.String(), `"generation":2`) {
		t.Fatalf("POST /api/erp/v1/tokens/rotate failed: %d %s", rotRec.Code, rotRec.Body.String())
	}

	// Old token must now be rejected with 400 and tracked as denied hit
	oldRec := httptest.NewRecorder()
	router.ServeHTTP(oldRec, httptest.NewRequest(http.MethodGet, cat.Devices[0].APIURL, nil))
	if oldRec.Code != http.StatusBadRequest || !strings.Contains(oldRec.Body.String(), "expired or rotated") {
		t.Fatalf("expected old token rejection after rotation, got %d %s", oldRec.Code, oldRec.Body.String())
	}

	// 7. GET /api/erp/v1/tokens/policy returns Gen 2 and history
	getPolRec := httptest.NewRecorder()
	router.ServeHTTP(getPolRec, httptest.NewRequest(http.MethodGet, "/api/erp/v1/tokens/policy", nil))
	if getPolRec.Code != http.StatusOK || !strings.Contains(getPolRec.Body.String(), `"generation":2`) {
		t.Fatalf("GET /api/erp/v1/tokens/policy failed: %d %s", getPolRec.Code, getPolRec.Body.String())
	}

	// 8. Trigger daily report preview via session cookie & inspect GET /api/erp/v1/reports/daily
	repPostReq := httptest.NewRequest(http.MethodPost, "/api/erp/v1/reports/send-now", nil)
	repPostReq.AddCookie(sessionCookie)
	repPostRec := httptest.NewRecorder()
	router.ServeHTTP(repPostRec, repPostReq)
	if repPostRec.Code != http.StatusOK || !strings.Contains(repPostRec.Body.String(), `"DRY_RUN_PREVIEW"`) || !strings.Contains(repPostRec.Body.String(), `Module Xiaoma`) {
		t.Fatalf("POST /api/erp/v1/reports/send-now failed: %d %s", repPostRec.Code, repPostRec.Body.String())
	}

	repGetRec := httptest.NewRecorder()
	router.ServeHTTP(repGetRec, httptest.NewRequest(http.MethodGet, "/api/erp/v1/reports/daily", nil))
	if repGetRec.Code != http.StatusOK || !strings.Contains(repGetRec.Body.String(), `"07:00 UTC+7"`) || !strings.Contains(repGetRec.Body.String(), `"phphuc0539@gmail.com"`) {
		t.Fatalf("GET /api/erp/v1/reports/daily failed: %d %s", repGetRec.Code, repGetRec.Body.String())
	}

	// 9. Preserve POST /api/erp/v1/mqtt/ingest with session cookie
	mqttReq := httptest.NewRequest(http.MethodPost, "/api/erp/v1/mqtt/ingest", bytes.NewBufferString(`{"mac":"868956040789855","frame_hex":"AA 00 01 E6 08 7A 32 01 00 12 02 00 00 00 3B","project_id":"xm-ws"}`))
	mqttReq.AddCookie(sessionCookie)
	mqttRec := httptest.NewRecorder()
	router.ServeHTTP(mqttRec, mqttReq)
	if mqttRec.Code != http.StatusOK || !strings.Contains(mqttRec.Body.String(), `"ok":true`) {
		t.Fatalf("POST /api/erp/v1/mqtt/ingest failed: %d %s", mqttRec.Code, mqttRec.Body.String())
	}

	// 10. Verify audit trail recorded Phase 2 governance actions and hash chain stays valid
	if !store.VerifyAuditChain() {
		t.Fatal("audit chain integrity broken after Phase 2 actions")
	}
}

func TestPhase2_AccessPaginationEndpointsHTTP(t *testing.T) {
	log := logger.NewJSONLogger(io.Discard, "INFO")
	store, _ := repository.NewEncryptedStore("", "test-erp-aes-key")
	hub := realtime.NewHub(8)
	svc := service.NewERPService(store, &apiMockBridge{}, hub, log)
	h := NewHandler(svc, store, hub, log)

	base := time.Date(2026, 12, 1, 2, 0, 0, 0, time.UTC)
	devices := make([]domain.AccessDeviceRecord, 0, 23)
	for i := 0; i < 23; i++ {
		devices = append(devices, domain.AccessDeviceRecord{
			DeviceKey:         fmt.Sprintf("fp:FP-%012d", i),
			DeviceFingerprint: fmt.Sprintf("FP-%012d", i),
			AccessCount:       3,
			APIHits:           3,
			LastResource:      fmt.Sprintf("Device-%02d", i),
			FirstSeenUTC:      base,
			LastSeenUTC:       base.Add(time.Duration(i) * time.Minute),
		})
	}
	logs := make([]domain.AccessLogRecord, 0, 75)
	for i := 0; i < 75; i++ {
		logs = append(logs, domain.AccessLogRecord{
			ID:            fmt.Sprintf("log-%03d", i),
			DeviceKey:     "fp:FP-000000000000",
			ResourceType:  "API_DATA",
			ResourcePath:  "/api/tbsgagtech/v1/modules/devices/dev_1",
			HTTPStatus:    http.StatusOK,
			AccessedAtUTC: base.Add(time.Duration(i) * time.Second),
		})
	}
	h.access.LoadState(devices, logs)
	router := NewRouter(h, log)

	recDefault := httptest.NewRecorder()
	router.ServeHTTP(recDefault, httptest.NewRequest(http.MethodGet, "/api/erp/v1/access/summary", nil))
	if recDefault.Code != http.StatusOK {
		t.Fatalf("GET /api/erp/v1/access/summary default failed: %d", recDefault.Code)
	}
	var sumDef service.AccessSummary
	if err := json.Unmarshal(recDefault.Body.Bytes(), &sumDef); err != nil {
		t.Fatal(err)
	}
	if len(sumDef.Devices) != 10 || len(sumDef.RecentLogs) != 10 ||
		sumDef.DevicesPagination.PageSize != 10 || sumDef.DevicesPagination.TotalCount != 23 || sumDef.DevicesPagination.TotalPages != 3 ||
		sumDef.LogsPagination.PageSize != 10 || sumDef.LogsPagination.TotalCount != 75 || sumDef.LogsPagination.TotalPages != 8 {
		t.Fatalf("expected default 10/page summary pagination, got devs=%d logs=%d devMeta=%+v logMeta=%+v",
			len(sumDef.Devices), len(sumDef.RecentLogs), sumDef.DevicesPagination, sumDef.LogsPagination)
	}

	recSum := httptest.NewRecorder()
	router.ServeHTTP(recSum, httptest.NewRequest(http.MethodGet, "/api/erp/v1/access/summary?devices_page=3&logs_page=8", nil))
	if recSum.Code != http.StatusOK {
		t.Fatalf("GET /api/erp/v1/access/summary failed: %d", recSum.Code)
	}
	var sum service.AccessSummary
	if err := json.Unmarshal(recSum.Body.Bytes(), &sum); err != nil {
		t.Fatal(err)
	}
	if len(sum.Devices) != 3 || len(sum.RecentLogs) != 5 {
		t.Fatalf("expected 3 devices and 5 logs on partial last pages, got %d / %d", len(sum.Devices), len(sum.RecentLogs))
	}

	recDevs := httptest.NewRecorder()
	router.ServeHTTP(recDevs, httptest.NewRequest(http.MethodGet, "/api/erp/v1/access/devices?page=2", nil))
	if recDevs.Code != http.StatusOK || !strings.Contains(recDevs.Body.String(), `"total_count":23`) {
		t.Fatalf("GET /api/erp/v1/access/devices failed: %d %s", recDevs.Code, recDevs.Body.String())
	}

	recLogs := httptest.NewRecorder()
	router.ServeHTTP(recLogs, httptest.NewRequest(http.MethodGet, "/api/erp/v1/access/logs?page=7", nil))
	if recLogs.Code != http.StatusOK || !strings.Contains(recLogs.Body.String(), `"total_count":75`) {
		t.Fatalf("GET /api/erp/v1/access/logs failed: %d %s", recLogs.Code, recLogs.Body.String())
	}
}
