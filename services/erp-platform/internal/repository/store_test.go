package repository

import (
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
)

func TestXMGUT024_EncryptedStorePersistsAES256GCMAndReloads(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "erp_state.json")

	s1, err := NewEncryptedStore(path, "strong-xiaoma-encryption-key")
	if err != nil {
		t.Fatalf("NewEncryptedStore: %v", err)
	}
	s1.SaveProjects([]domain.Project{{ID: "xiaoma-cloud", Name: "Xiaoma Farm"}})

	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read encrypted file: %v", err)
	}
	if strings.Contains(string(raw), "Xiaoma Farm") || !strings.Contains(string(raw), "AES-256-GCM") {
		t.Fatalf("expected AES-256-GCM encrypted envelope on disk, got: %s", string(raw))
	}

	s2, err := NewEncryptedStore(path, "strong-xiaoma-encryption-key")
	if err != nil {
		t.Fatalf("reload store: %v", err)
	}
	projs := s2.GetProjects()
	if len(projs) != 1 || projs[0].Name != "Xiaoma Farm" {
		t.Fatalf("reloaded projects mismatch: %+v", projs)
	}
}

func TestXMGUT025_EncryptedStoreRejectsMissingKeyOrTamper(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "erp_state.json")
	s, _ := NewEncryptedStore(path, "key-a")
	s.SaveProjects([]domain.Project{{ID: "p1", Name: "Secret Site"}})

	if _, err := NewEncryptedStore(path, ""); err == nil {
		t.Fatal("expected error loading encrypted file without key")
	}
	if _, err := NewEncryptedStore(path, "wrong-key"); err == nil {
		t.Fatal("expected error loading encrypted file with wrong key")
	}
}

func TestXMGUT026_ReadingDeduplicationAcrossSyncCycles(t *testing.T) {
	s, _ := NewStore("")
	v := 27.4
	ts := time.Date(2026, 11, 26, 8, 0, 0, 0, time.UTC)
	r := domain.TelemetryReading{DeviceID: "868956040789855", Metric: "temperature", Value: &v, Unit: "°C", TimestampUTC: ts}
	snap := domain.DeviceSnapshot{DeviceID: "868956040789855", Status: "LIVE", LatestTimestampUTC: &ts, Readings: []domain.TelemetryReading{r}}

	added1 := s.SaveProjectData("p1", nil, []domain.DeviceSnapshot{snap}, nil, nil, nil, nil, nil, nil, nil)
	added2 := s.SaveProjectData("p1", nil, []domain.DeviceSnapshot{snap}, nil, nil, nil, nil, nil, nil, nil)
	if added1 != 1 || added2 != 0 || len(s.GetReadings("p1", "")) != 1 {
		t.Fatalf("dedup failed: added1=%d added2=%d stored=%d", added1, added2, len(s.GetReadings("p1", "")))
	}
}

func TestXMGUT027_BoundedReadingRingBuffer2000Max(t *testing.T) {
	s, _ := NewStore("")
	t0 := time.Date(2026, 11, 26, 0, 0, 0, 0, time.UTC)
	readings := make([]domain.TelemetryReading, 2150)
	v := 20.0
	for i := range readings {
		readings[i] = domain.TelemetryReading{
			DeviceID: "d1", Metric: "temperature", Value: &v, TimestampUTC: t0.Add(time.Duration(i) * time.Minute),
		}
	}
	s.SaveProjectData("p1", nil, []domain.DeviceSnapshot{{DeviceID: "d1", Status: "LIVE", Readings: readings}}, nil, nil, nil, nil, nil, nil, nil)
	stored := s.GetReadings("p1", "d1")
	if len(stored) != 2000 {
		t.Fatalf("expected 2000 bounded readings, got %d", len(stored))
	}
}

func TestXMGUT028_IncidentAckStatePreservedAcrossPolicyResync(t *testing.T) {
	s, _ := NewStore("")
	pol := domain.AlertPolicy{ID: "pol-1", ProjectID: "p1", Name: "High Temp", EntityID: "d1", DeviceName: "WS1", Status: "ACTIVE", Priority: "HIGH", MessageTemplate: "Temp > 35"}
	s.SaveProjectData("p1", nil, nil, nil, nil, []domain.AlertPolicy{pol}, nil, nil, nil, nil)

	inc, ok := s.GetIncident("inc-pol-1")
	if !ok || inc.Status != domain.IncidentOpen {
		t.Fatalf("expected OPEN incident, got %+v ok=%v", inc, ok)
	}
	inc.Status = domain.IncidentAcknowledged
	inc.AcknowledgedBy = "op1"
	if err := s.UpdateIncident(inc); err != nil {
		t.Fatalf("UpdateIncident: %v", err)
	}

	pol.MessageTemplate = "Updated message"
	s.SaveProjectData("p1", nil, nil, nil, nil, []domain.AlertPolicy{pol}, nil, nil, nil, nil)
	after, _ := s.GetIncident("inc-pol-1")
	if after.Status != domain.IncidentAcknowledged || after.Message != "Updated message" {
		t.Fatalf("expected ACKNOWLEDGED status preserved, got %+v", after)
	}
}

func TestXMGUT029_ConcurrentStoreReadsAndWritesSafe(t *testing.T) {
	s, _ := NewStore("")
	var wg sync.WaitGroup
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			s.SaveProjects([]domain.Project{{ID: "p1", Name: "Site"}})
			s.AppendAudit(domain.AuditEntry{ID: string(rune('a' + idx)), TimestampUTC: time.Now().UTC(), Actor: "go", Action: "TEST"})
			_ = s.GetProjects()
			_ = s.VerifyAuditChain()
		}(i)
	}
	wg.Wait()
	if !s.VerifyAuditChain() {
		t.Fatal("audit chain corrupted under concurrent appends")
	}
}

func TestXMGUT030_PostgresSanitizersEpochAndWGS84Guards(t *testing.T) {
	epoch1970 := time.Date(1970, 1, 1, 0, 0, 0, 0, time.UTC)
	valid2026 := time.Date(2026, 11, 26, 8, 0, 0, 0, time.UTC)
	if sanitizeTimestampPtr(&epoch1970) != nil || sanitizeTimestampPtr(nil) != nil {
		t.Fatal("expected epoch 1970 sentinel to sanitize to nil")
	}
	if out := sanitizeTimestampPtr(&valid2026); out == nil || !out.Equal(valid2026) {
		t.Fatalf("valid timestamp altered: %v", out)
	}
	latBad, lonBad := sanitizeWGS84(&domain.Coordinates{Latitude: 95, Longitude: 106})
	if latBad != nil || lonBad != nil {
		t.Fatal("out-of-bounds WGS84 should return nil")
	}
	latOK, lonOK := sanitizeWGS84(&domain.Coordinates{Latitude: 10.77, Longitude: 106.7})
	if latOK == nil || lonOK == nil || *latOK != 10.77 {
		t.Fatal("valid WGS84 coordinates rejected")
	}
}
