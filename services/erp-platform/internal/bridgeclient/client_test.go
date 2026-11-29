package bridgeclient

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
)

func TestXMGUT017_FetchProjectsAndHeaderPropagation(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-API-Key") != "bridge-secret" || r.Header.Get("X-Correlation-ID") != "cid-017" {
			w.WriteHeader(http.StatusUnauthorized)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{
			"data": []domain.Project{{ID: "xiaoma-ws", Name: "Xiaoma Farm"}},
		})
	}))
	defer srv.Close()

	c := New(srv.URL, "bridge-secret")
	projs, err := c.FetchProjects(context.Background(), "cid-017")
	if err != nil || len(projs) != 1 || projs[0].ID != "xiaoma-ws" {
		t.Fatalf("FetchProjects failed: len=%d err=%v", len(projs), err)
	}
}

func TestXMGUT018_RetriesOn503ThenRecovers(t *testing.T) {
	var attempts atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if attempts.Add(1) < 3 {
			w.WriteHeader(http.StatusServiceUnavailable)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"data": []domain.Device{{ID: "868956040789855", Active: true}}})
	}))
	defer srv.Close()

	c := New(srv.URL, "k", WithRetries(3, 5*time.Millisecond))
	devs, err := c.FetchDevices(context.Background(), "p1", "c1")
	if err != nil || len(devs) != 1 || attempts.Load() != 3 {
		t.Fatalf("expected 3 attempts and success, got attempts=%d len=%d err=%v", attempts.Load(), len(devs), err)
	}
}

func TestXMGUT019_NoRetryOn401Unauthorized(t *testing.T) {
	var attempts atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		attempts.Add(1)
		w.WriteHeader(http.StatusUnauthorized)
	}))
	defer srv.Close()

	c := New(srv.URL, "bad", WithRetries(3, time.Millisecond))
	_, err := c.FetchProjects(context.Background(), "c1")
	if !errors.Is(err, domain.ErrUnauthorized) || attempts.Load() != 1 {
		t.Fatalf("expected immediate ErrUnauthorized in 1 attempt, got attempts=%d err=%v", attempts.Load(), err)
	}
}

func TestXMGUT020_CircuitBreakerOpensAfterThreshold(t *testing.T) {
	var calls atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		calls.Add(1)
		w.WriteHeader(http.StatusBadGateway)
	}))
	defer srv.Close()

	c := New(srv.URL, "k", WithRetries(0, time.Millisecond), WithCircuitBreaker(2, time.Minute))
	_, _ = c.FetchProjects(context.Background(), "c1")
	_, _ = c.FetchProjects(context.Background(), "c2")
	_, err := c.FetchProjects(context.Background(), "c3")
	if !errors.Is(err, domain.ErrUpstream) || calls.Load() != 2 {
		t.Fatalf("expected circuit breaker short-circuit on 3rd call, calls=%d err=%v", calls.Load(), err)
	}
}

func TestXMGUT021_HealthReadyStatusAndDegraded503(t *testing.T) {
	var okFlag atomic.Bool
	okFlag.Store(true)
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		if !okFlag.Load() {
			w.WriteHeader(http.StatusServiceUnavailable)
			_, _ = w.Write([]byte(`{"status":"DEGRADED","mode":"live","last_error":"upstream timeout"}`))
			return
		}
		_, _ = w.Write([]byte(`{"status":"READY","mode":"demo"}`))
	}))
	defer srv.Close()

	c := New(srv.URL, "k")
	st, mode, lastErr, err := c.FetchHealthStatus(context.Background())
	if err != nil || st != "READY" || mode != "demo" || lastErr != "" {
		t.Fatalf("unexpected healthy status: st=%s mode=%s err=%v", st, mode, err)
	}
	okFlag.Store(false)
	st, _, lastErr, err = c.FetchHealthStatus(context.Background())
	if err == nil || st != "DEGRADED" || lastErr != "upstream timeout" {
		t.Fatalf("expected degraded error, got st=%s lastErr=%s err=%v", st, lastErr, err)
	}
}

func TestXMGUT022_IngestMQTTFramePostsHexAndMAC(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/mqtt/ingest" || r.Method != http.MethodPost {
			w.WriteHeader(http.StatusNotFound)
			return
		}
		var body map[string]any
		_ = json.NewDecoder(r.Body).Decode(&body)
		if body["mac"] != "868956040789855" {
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"ok": true, "readings_added": 2})
	}))
	defer srv.Close()

	c := New(srv.URL, "k")
	res, err := c.IngestMQTTFrame(context.Background(), "868956040789855", "AA 00 00 E6 08 7A 32 01 00 12 02 00 00 00 3B", "p1", "cid-22")
	if err != nil || res["ok"] != true {
		t.Fatalf("IngestMQTTFrame failed: res=%v err=%v", res, err)
	}
}

func TestXMGUT023_SubscribeStreamParsesSSEEvents(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		_, _ = w.Write([]byte("event: telemetry_update\ndata: {\"new_readings\":4}\n\n"))
	}))
	defer srv.Close()

	c := New(srv.URL, "k")
	var got []BridgeSSEEvent
	err := c.SubscribeStream(context.Background(), func(ev BridgeSSEEvent) {
		got = append(got, ev)
	})
	if err != nil || len(got) != 1 || got[0].EventType != "telemetry_update" {
		t.Fatalf("SSE subscribe mismatch: got=%v err=%v", got, err)
	}
}
