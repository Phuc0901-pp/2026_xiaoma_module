package logger

import (
	"bytes"
	"encoding/json"
	"testing"
)

func TestXMGUT006_JSONLoggerRedactsSensitiveKeys(t *testing.T) {
	var buf bytes.Buffer
	log := NewJSONLogger(&buf, "INFO")
	log.Info("auth check",
		"app_key", "xm-secret-app-key-999",
		"password", "plain-pass",
		"access_token", "tok-abc",
		"device_id", "868956040789855",
	)
	var row map[string]any
	if err := json.Unmarshal(buf.Bytes(), &row); err != nil {
		t.Fatalf("invalid json log: %v", err)
	}
	for _, k := range []string{"app_key", "password", "access_token"} {
		if row[k] != RedactedValue {
			t.Errorf("key %q was not redacted: got %v", k, row[k])
		}
	}
	if row["device_id"] != "868956040789855" {
		t.Errorf("non-sensitive key altered: %v", row["device_id"])
	}
}

func TestXMGUT007_LogLevelFiltering(t *testing.T) {
	var buf bytes.Buffer
	log := NewJSONLogger(&buf, "WARN")
	log.Info("ignored info line")
	if buf.Len() != 0 {
		t.Fatalf("expected WARN logger to drop INFO message, got %q", buf.String())
	}
	log.Warn("visible warn")
	if buf.Len() == 0 {
		t.Fatal("expected WARN logger to emit WARN message")
	}
}

func TestXMGUT008_IsSensitiveKeyCaseInsensitive(t *testing.T) {
	if !isSensitiveKey("X-API-Key") || !isSensitiveKey("Xiaoma_AppKey") || !isSensitiveKey("SESSION_COOKIE") {
		t.Fatal("expected case-insensitive sensitive detection")
	}
	if isSensitiveKey("station_name") {
		t.Fatal("false positive on station_name")
	}
}
