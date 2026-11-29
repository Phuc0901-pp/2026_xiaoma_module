package realtime

import (
	"strings"
	"sync"
	"testing"
	"time"
)

func TestXMGUT031_HubSubscribeAndUnsubscribe(t *testing.T) {
	hub := NewHub(4)
	ch, unsub := hub.Subscribe()
	if hub.SubscriberCount() != 1 {
		t.Fatalf("expected 1 subscriber, got %d", hub.SubscriberCount())
	}
	unsub()
	unsub() // idempotent
	if hub.SubscriberCount() != 0 {
		t.Fatalf("expected 0 subscribers after unsub, got %d", hub.SubscriberCount())
	}
	if _, open := <-ch; open {
		t.Fatal("expected closed channel after unsubscribe")
	}
}

func TestXMGUT032_HubFanoutBroadcast(t *testing.T) {
	hub := NewHub(4)
	c1, u1 := hub.Subscribe()
	c2, u2 := hub.Subscribe()
	defer u1()
	defer u2()

	hub.Broadcast(Event{Type: "sync_update", Payload: map[string]int{"count": 3}})
	for idx, ch := range []chan Event{c1, c2} {
		select {
		case ev := <-ch:
			if ev.Type != "sync_update" || ev.TimestampUTC.IsZero() {
				t.Fatalf("subscriber %d got invalid event: %+v", idx, ev)
			}
		case <-time.After(time.Second):
			t.Fatalf("subscriber %d timed out waiting for event", idx)
		}
	}
}

func TestXMGUT033_SlowConsumerNonBlockingDrop(t *testing.T) {
	hub := NewHub(1)
	_, uSlow := hub.Subscribe()
	defer uSlow()
	fastCh, uFast := hub.Subscribe()
	defer uFast()

	hub.Broadcast(Event{Type: "evt1"})
	hub.Broadcast(Event{Type: "evt2"})
	select {
	case ev := <-fastCh:
		if ev.Type != "evt1" {
			t.Fatalf("unexpected first event: %+v", ev)
		}
	case <-time.After(time.Second):
		t.Fatal("fast subscriber blocked by slow subscriber")
	}
}

func TestXMGUT034_FormatSSEAndConcurrentRace(t *testing.T) {
	ev := Event{Type: "telemetry_update", Payload: "ok"}
	formatted := ev.FormatSSE()
	if !strings.HasPrefix(formatted, "event: telemetry_update\ndata: ") || !strings.HasSuffix(formatted, "\n\n") {
		t.Fatalf("unexpected SSE wire format: %q", formatted)
	}

	hub := NewHub(8)
	var wg sync.WaitGroup
	for i := 0; i < 10; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ch, unsub := hub.Subscribe()
			hub.Broadcast(Event{Type: "ping"})
			select {
			case <-ch:
			default:
			}
			unsub()
		}()
	}
	wg.Wait()
}
