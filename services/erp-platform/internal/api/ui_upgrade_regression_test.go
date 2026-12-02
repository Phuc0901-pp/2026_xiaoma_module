package api

import (
	"io/fs"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/tanbaocorp/xiaoma-erp/internal/security"
)

func setupUIUpgradeAuthenticatedRouter(t *testing.T) (http.Handler, *http.Cookie) {
	t.Helper()
	router, _, _, _ := setupTestRouter(RouterSecurityOptions{
		RateLimitRPM:  300,
		RequireAPIKey: true,
		APIKey:        "xmgut-ui-test-key",
	})

	loginReq := httptest.NewRequest(http.MethodPost, "/api/auth/login", strings.NewReader(`{"email":"tester@xiaoma.local","password":"TestPass!2026"}`))
	loginReq.Header.Set("Content-Type", "application/json")
	loginRec := httptest.NewRecorder()
	router.ServeHTTP(loginRec, loginReq)
	if loginRec.Code != http.StatusOK {
		t.Fatalf("expected 200 from /api/auth/login, got %d: %s", loginRec.Code, loginRec.Body.String())
	}

	var sessionCookie *http.Cookie
	for _, c := range loginRec.Result().Cookies() {
		if c.Name == security.SessionCookieName {
			sessionCookie = c
			break
		}
	}
	if sessionCookie == nil {
		t.Fatalf("expected %s cookie from /api/auth/login", security.SessionCookieName)
	}
	return router, sessionCookie
}

func assertNoLegacyDomainOrBrandLeaks(t *testing.T, name, body string) {
	t.Helper()
	lower := strings.ToLower(body)
	legacyDomain := "axisstream" + ".co"
	if strings.Contains(lower, legacyDomain) {
		t.Fatalf("%s must not leak legacy domain %q", name, legacyDomain)
	}
	if strings.Contains(lower, "module axistech") {
		t.Fatalf("%s must not leak legacy brand \"Module Axistech\"", name)
	}
}

func TestXMGUT058_StaticAssetCacheBustingAndBackwardsCompat(t *testing.T) {
	router, sessionCookie := setupUIUpgradeAuthenticatedRouter(t)

	if staticBuildVersion == "" {
		t.Fatal("expected non-empty staticBuildVersion")
	}

	pageAssetExpectations := []struct {
		path   string
		assets []struct {
			attr string
			href string
		}
	}{
		{
			path: "/",
			assets: []struct {
				attr string
				href string
			}{
				{attr: "href", href: "/css/charts-interactive.css"},
				{attr: "href", href: "/css/kpi-u098.css"},
				{attr: "href", href: "/css/toasts-u070.css"},
				{attr: "href", href: "/css/copy-u008.css"},
				{attr: "src", href: "/js/kpi-u098.js"},
				{attr: "src", href: "/js/toasts-u070.js"},
				{attr: "src", href: "/js/copy-u008.js"},
			},
		},
		{
			path: "/module-view.html",
			assets: []struct {
				attr string
				href string
			}{
				{attr: "href", href: "/css/charts-interactive.css"},
				{attr: "href", href: "/css/toasts-u070.css"},
				{attr: "href", href: "/css/copy-u008.css"},
				{attr: "src", href: "/js/toasts-u070.js"},
				{attr: "src", href: "/js/copy-u008.js"},
			},
		},
	}

	// 1. Authenticated / and /module-view.html version headers, no-store Cache-Control, ?v=<hash> injection, and Xiaoma branding.
	for _, tc := range pageAssetExpectations {
		req := httptest.NewRequest(http.MethodGet, tc.path, nil)
		req.AddCookie(sessionCookie)
		rec := httptest.NewRecorder()
		router.ServeHTTP(rec, req)

		if rec.Code != http.StatusOK {
			t.Fatalf("GET %s expected 200, got %d", tc.path, rec.Code)
		}
		if gotVer := rec.Header().Get("X-App-Version"); gotVer != staticBuildVersion {
			t.Fatalf("GET %s X-App-Version = %q, want %q", tc.path, gotVer, staticBuildVersion)
		}
		if gotCC := rec.Header().Get("Cache-Control"); gotCC != "no-store, no-cache, must-revalidate" {
			t.Fatalf("GET %s Cache-Control = %q, want %q", tc.path, gotCC, "no-store, no-cache, must-revalidate")
		}

		body := rec.Body.String()
		if !strings.Contains(body, "Module Xiaoma") {
			t.Fatalf("GET %s missing \"Module Xiaoma\" branding", tc.path)
		}
		assertNoLegacyDomainOrBrandLeaks(t, tc.path, body)

		for _, asset := range tc.assets {
			versionedAttr := asset.attr + `="` + asset.href + `?v=` + staticBuildVersion + `"`
			if !strings.Contains(body, versionedAttr) {
				t.Fatalf("GET %s missing versioned asset attribute %s", tc.path, versionedAttr)
			}
			unversionedAttr := asset.attr + `="` + asset.href + `"`
			if strings.Contains(body, unversionedAttr) {
				t.Fatalf("GET %s still contains unversioned asset attribute %s", tc.path, unversionedAttr)
			}
		}
	}

	// Fetching versioned CSS & JS assets must return immutable Cache-Control.
	for _, assetPath := range []string{
		"/css/charts-interactive.css?v=" + staticBuildVersion,
		"/js/toasts-u070.js?v=" + staticBuildVersion,
	} {
		req := httptest.NewRequest(http.MethodGet, assetPath, nil)
		req.AddCookie(sessionCookie)
		rec := httptest.NewRecorder()
		router.ServeHTTP(rec, req)

		if rec.Code != http.StatusOK {
			t.Fatalf("GET %s expected 200, got %d", assetPath, rec.Code)
		}
		if gotCC := rec.Header().Get("Cache-Control"); gotCC != "public, max-age=31536000, immutable" {
			t.Fatalf("GET %s Cache-Control = %q, want %q", assetPath, gotCC, "public, max-age=31536000, immutable")
		}
		if rec.Body.Len() == 0 {
			t.Fatalf("GET %s returned empty body", assetPath)
		}
	}

	// 2. static/index.html Xiaoma branding & device roster label.
	indexRaw, err := fs.ReadFile(staticFiles, "static/index.html")
	if err != nil {
		t.Fatalf("read static/index.html: %v", err)
	}
	indexHTML := string(indexRaw)
	for _, required := range []string{"Module Xiaoma", "Các thiết bị hoạt động"} {
		if !strings.Contains(indexHTML, required) {
			t.Fatalf("static/index.html missing required token %q", required)
		}
	}

	// 3. static/js/app.js backwards compatibility, pagination constants, module wiring, and zero inline onclick=.
	appRaw, err := fs.ReadFile(staticFiles, "static/js/app.js")
	if err != nil {
		t.Fatalf("read static/js/app.js: %v", err)
	}
	appJS := string(appRaw)
	for _, required := range []string{
		"const PAGE_SIZE = 20;",
		"const ACCESS_PAGE_SIZE = 10;",
		"orientationchange",
		"ERPToasts",
		"ERPCopyButton",
		"ERPKpiRolling",
	} {
		if !strings.Contains(appJS, required) {
			t.Fatalf("static/js/app.js missing required token %q", required)
		}
	}
	if strings.Contains(strings.ToLower(appJS), "onclick=") {
		t.Fatal("static/js/app.js must not contain inline onclick= handlers")
	}

	// 4. static/js/module-view.js backwards compatibility, module wiring, ts: timestamps, and zero inline onclick=.
	mvRaw, err := fs.ReadFile(staticFiles, "static/js/module-view.js")
	if err != nil {
		t.Fatalf("read static/js/module-view.js: %v", err)
	}
	mvJS := string(mvRaw)
	for _, required := range []string{
		"orientationchange",
		"ERPToasts",
		"ERPCopyButton",
		"renderRealtimeSeries",
		"ts:",
	} {
		if !strings.Contains(mvJS, required) {
			t.Fatalf("static/js/module-view.js missing required token %q", required)
		}
	}
	if strings.Contains(strings.ToLower(mvJS), "onclick=") {
		t.Fatal("static/js/module-view.js must not contain inline onclick= handlers")
	}

	// 5. No legacy domain or brand leaks across embedded static assets.
	_ = fs.WalkDir(staticFiles, "static", func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil || d == nil || d.IsDir() {
			return walkErr
		}
		if strings.HasSuffix(p, ".html") || strings.HasSuffix(p, ".js") || strings.HasSuffix(p, ".css") {
			raw, readErr := fs.ReadFile(staticFiles, p)
			if readErr != nil {
				t.Fatalf("read %s: %v", p, readErr)
			}
			assertNoLegacyDomainOrBrandLeaks(t, p, string(raw))
		}
		return nil
	})
}

func TestXMGUT059_Phase2UIControlsAccessPaginationAndSandboxIframe(t *testing.T) {
	readStatic := func(path string) string {
		t.Helper()
		raw, err := fs.ReadFile(staticFiles, path)
		if err != nil {
			t.Fatalf("read %s: %v", path, err)
		}
		return string(raw)
	}

	indexHTML := readStatic("static/index.html")
	moduleHTML := readStatic("static/module-view.html")
	loginHTML := readStatic("static/login.html")
	appJS := readStatic("static/js/app.js")
	mvJS := readStatic("static/js/module-view.js")

	// 1. Token rotation + access monitor + daily report UI IDs in static/index.html
	requiredIndexIDs := []string{
		// Token Rotation Governance
		`id="tokenPolicyGenBadge"`,
		`id="tokenPolicyAutoBadge"`,
		`id="tokenRotatedAtVal"`,
		`id="tokenNextRotationVal"`,
		`id="tokenUpdatedByVal"`,
		`id="tokenTtlSelect"`,
		`id="saveTokenPolicyBtn"`,
		`id="rotateTokenNowBtn"`,
		`id="tokenActionFeedback"`,
		`id="tokenHistoryBody"`,
		`id="apiTokenGenBadge"`,
		`id="quickRotateTokenBtn"`,
		// Access Monitor
		`id="accessSummaryBadge"`,
		`id="refreshAccessBtn"`,
		`id="accessTotalHits"`,
		`id="accessUniqueDevices"`,
		`id="accessMacKnown"`,
		`id="accessDeniedHits"`,
		`id="accessDevicesBody"`,
		`id="accessDevicesPagination"`,
		`id="accessLogsBody"`,
		`id="accessLogsPagination"`,
		// Daily Email Report
		`id="dailyReportModeBadge"`,
		`id="dailyReportScheduleBadge"`,
		`id="sendDailyReportBtn"`,
		`id="dailyReportsBody"`,
		`id="dailyReportPreviewFrame"`,
	}
	for _, idToken := range requiredIndexIDs {
		if !strings.Contains(indexHTML, idToken) {
			t.Fatalf("static/index.html missing Phase 2 UI element %s", idToken)
		}
	}

	// 2. Sandboxed iframe for email report preview
	expectedIframePrefix := `<iframe id="dailyReportPreviewFrame"`
	if !strings.Contains(indexHTML, expectedIframePrefix) {
		t.Fatalf("static/index.html missing %s", expectedIframePrefix)
	}
	iframeStart := strings.Index(indexHTML, expectedIframePrefix)
	iframeEnd := strings.Index(indexHTML[iframeStart:], ">")
	if iframeEnd < 0 {
		t.Fatal("static/index.html malformed dailyReportPreviewFrame tag")
	}
	iframeOpenTag := indexHTML[iframeStart : iframeStart+iframeEnd+1]
	if !strings.Contains(iframeOpenTag, `sandbox=""`) {
		t.Fatalf("dailyReportPreviewFrame must have strict sandbox=\"\", got %s", iframeOpenTag)
	}

	// 3. escapeHtml() XSS escaping and Phase 2 pagination/API wiring in app.js & module-view.js
	for name, jsBody := range map[string]string{
		"static/js/app.js":         appJS,
		"static/js/module-view.js": mvJS,
	} {
		if !strings.Contains(jsBody, "function escapeHtml(") || !strings.Contains(jsBody, "escapeHtml(") {
			t.Fatalf("%s missing escapeHtml() sanitization", name)
		}
	}

	for _, appToken := range []string{
		"const ACCESS_PAGE_SIZE = 10;",
		"buildAccessSummaryUrl",
		"devices_page=",
		"logs_page=",
		`$("accessDevicesPagination")`,
		`$("accessLogsPagination")`,
		`$("dailyReportPreviewFrame")`,
		"frame.srcdoc =",
		`"/api/erp/v1/tokens/policy"`,
		`"/api/erp/v1/reports/daily"`,
		`$("saveTokenPolicyBtn")`,
		`$("rotateTokenNowBtn")`,
		`$("sendDailyReportBtn")`,
	} {
		if !strings.Contains(appJS, appToken) {
			t.Fatalf("static/js/app.js missing Phase 2 UI wiring token %q", appToken)
		}
	}

	// 4. Zero inline onclick= and zero legacy domain/brand leaks
	for name, body := range map[string]string{
		"static/index.html":        indexHTML,
		"static/module-view.html":  moduleHTML,
		"static/login.html":        loginHTML,
		"static/js/app.js":         appJS,
		"static/js/module-view.js": mvJS,
	} {
		if strings.Contains(strings.ToLower(body), "onclick=") {
			t.Fatalf("%s must not contain inline onclick= handlers", name)
		}
		assertNoLegacyDomainOrBrandLeaks(t, name, body)
	}
}
