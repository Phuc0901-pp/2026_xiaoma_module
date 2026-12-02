package config

import (
	"strings"
	"testing"
)

func TestXMGUT001_DefaultXiaomaPortsAndURLs(t *testing.T) {
	t.Setenv("ERP_PORT", "")
	t.Setenv("BRIDGE_BASE_URL", "")
	t.Setenv("BRIDGE_API_KEY", "")
	t.Setenv("POSTGRES_HOST", "")

	cfg, err := LoadFromEnv()
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if cfg.Port != 8089 {
		t.Fatalf("expected default ERP_PORT 8089, got %d", cfg.Port)
	}
	if cfg.BridgeBaseURL != "http://127.0.0.1:8002" {
		t.Fatalf("expected default BridgeBaseURL http://127.0.0.1:8002, got %s", cfg.BridgeBaseURL)
	}
}

func TestXMGUT002_PostgresDSNAssemblyFromSplitVars(t *testing.T) {
	t.Setenv("ERP_DATABASE_URL", "")
	t.Setenv("DATABASE_URL", "")
	t.Setenv("POSTGRES_HOST", "postgres")
	t.Setenv("POSTGRES_PORT", "5432")
	t.Setenv("POSTGRES_USER", "agtech_admin")
	t.Setenv("POSTGRES_PASSWORD", "dummy-pg-secret")
	t.Setenv("POSTGRES_DB", "XiaomaAgtech_db")

	cfg, err := LoadFromEnv()
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !strings.HasPrefix(cfg.DatabaseURL, "postgresql://agtech_admin:") || !strings.HasSuffix(cfg.DatabaseURL, "@postgres:5432/XiaomaAgtech_db") {
		t.Fatalf("unexpected assembled DatabaseURL: %q", cfg.DatabaseURL)
	}
}

func TestXMGUT003_ConfigValidationBounds(t *testing.T) {
	cases := []struct {
		name string
		cfg  Config
	}{
		{"port-zero", Config{Port: 0, BridgeBaseURL: "http://127.0.0.1:8002", BridgeAPIKey: "k", SyncIntervalSec: 10, RateLimitRPM: 100}},
		{"port-high", Config{Port: 70000, BridgeBaseURL: "http://127.0.0.1:8002", BridgeAPIKey: "k", SyncIntervalSec: 10, RateLimitRPM: 100}},
		{"bad-scheme", Config{Port: 8089, BridgeBaseURL: "ftp://127.0.0.1:8002", BridgeAPIKey: "k", SyncIntervalSec: 10, RateLimitRPM: 100}},
		{"empty-bridge-key", Config{Port: 8089, BridgeBaseURL: "http://127.0.0.1:8002", BridgeAPIKey: " ", SyncIntervalSec: 10, RateLimitRPM: 100}},
		{"bad-db-scheme", Config{Port: 8089, BridgeBaseURL: "http://127.0.0.1:8002", BridgeAPIKey: "k", SyncIntervalSec: 10, RateLimitRPM: 100, DatabaseURL: "mysql://host/db"}},
	}
	for _, tc := range cases {
		if err := tc.cfg.Validate(); err == nil {
			t.Errorf("case %s expected validation error", tc.name)
		}
	}
}

func TestXMGUT004_StringRedactsAllSecretsAndDSN(t *testing.T) {
	cfg := Config{
		Port:            8089,
		BridgeBaseURL:   "http://127.0.0.1:8002",
		BridgeAPIKey:    "ultra-secret-bridge-key",
		ERPAPIKey:       "ultra-secret-erp-key",
		EncryptionKey:   "ultra-secret-aes-key",
		DatabaseURL:     "postgresql://user:supersecretpass@host:5432/db",
		SyncIntervalSec: 15,
		RateLimitRPM:    300,
	}
	s := cfg.String()
	for _, leak := range []string{"ultra-secret-bridge-key", "ultra-secret-erp-key", "ultra-secret-aes-key", "supersecretpass"} {
		if strings.Contains(s, leak) {
			t.Fatalf("Config.String() leaked secret %q in %s", leak, s)
		}
	}
	if !strings.Contains(s, "[REDACTED]") {
		t.Fatalf("expected [REDACTED] markers in %s", s)
	}
}

func TestXMGUT005_InvalidNumericEnvRejected(t *testing.T) {
	t.Setenv("ERP_PORT", "not-a-number")
	if _, err := LoadFromEnv(); err == nil {
		t.Fatal("expected error for invalid ERP_PORT")
	}
	t.Setenv("ERP_PORT", "8089")
	t.Setenv("SYNC_INTERVAL_SEC", "99999")
	if _, err := LoadFromEnv(); err == nil {
		t.Fatal("expected error for out-of-range SYNC_INTERVAL_SEC")
	}
}

func TestPhase2_ConfigSMTPDefaultsValidationAndMasking(t *testing.T) {
	// Verify Phase 2 defaults when env vars are unset
	for _, k := range []string{
		"SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM",
		"REPORT_RECIPIENT_EMAIL", "REPORT_HOUR_VN", "TOKEN_DEFAULT_TTL_DAYS",
	} {
		t.Setenv(k, "")
	}
	defCfg, err := LoadFromEnv()
	if err != nil {
		t.Fatalf("unexpected error loading Phase 2 defaults: %v", err)
	}
	if defCfg.SMTPPort != 587 || defCfg.ReportRecipientEmail != "phphuc0539@gmail.com" || defCfg.ReportHourVN != 7 || defCfg.TokenDefaultTTLDays != 7 {
		t.Fatalf("unexpected Phase 2 defaults: %+v", defCfg)
	}

	t.Setenv("SMTP_HOST", "smtp.gmail.com")
	t.Setenv("SMTP_PORT", "587")
	t.Setenv("SMTP_USERNAME", "alerts@tanbaocorp.vn")
	t.Setenv("SMTP_PASSWORD", "SUPER_SECRET_SMTP_PASS")
	t.Setenv("SMTP_FROM", "alerts@tanbaocorp.vn")
	t.Setenv("REPORT_RECIPIENT_EMAIL", "phphuc0539@gmail.com")
	t.Setenv("REPORT_HOUR_VN", "7")
	t.Setenv("TOKEN_DEFAULT_TTL_DAYS", "14")

	cfg, err := LoadFromEnv()
	if err != nil {
		t.Fatalf("unexpected error loading Phase 2 config: %v", err)
	}
	if cfg.SMTPPort != 587 || cfg.ReportHourVN != 7 || cfg.TokenDefaultTTLDays != 14 || cfg.ReportRecipientEmail != "phphuc0539@gmail.com" {
		t.Fatalf("unexpected Phase 2 config values: %+v", cfg)
	}
	cfgStr := cfg.String()
	if strings.Contains(cfgStr, "SUPER_SECRET_SMTP_PASS") || !strings.Contains(cfgStr, `SMTPPassword:"[REDACTED]"`) {
		t.Fatalf("Config.String() did not properly redact SMTPPassword: %s", cfgStr)
	}

	for _, tc := range []struct {
		key string
		val string
	}{
		{"SMTP_PORT", "-1"},
		{"SMTP_PORT", "65536"},
		{"REPORT_HOUR_VN", "-1"},
		{"REPORT_HOUR_VN", "24"},
		{"TOKEN_DEFAULT_TTL_DAYS", "-1"},
		{"TOKEN_DEFAULT_TTL_DAYS", "366"},
	} {
		t.Setenv("SMTP_PORT", "587")
		t.Setenv("REPORT_HOUR_VN", "7")
		t.Setenv("TOKEN_DEFAULT_TTL_DAYS", "7")
		t.Setenv(tc.key, tc.val)
		if _, err := LoadFromEnv(); err == nil {
			t.Fatalf("expected validation error for %s=%s", tc.key, tc.val)
		}
	}
}
