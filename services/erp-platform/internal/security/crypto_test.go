package security

import (
	"bytes"
	"context"
	"strings"
	"testing"
	"time"

	"github.com/tanbaocorp/xiaoma-erp/internal/domain"
)

func TestXMGUT009_AESCipherRoundtripAndUniqueNonces(t *testing.T) {
	c, err := NewAESCipher("xiaoma-iso27001-key")
	if err != nil {
		t.Fatalf("init cipher: %v", err)
	}
	plain := []byte(`{"device":"868956040789855","temp":28.5}`)
	enc1, err := c.EncryptEnvelope(plain)
	if err != nil {
		t.Fatalf("encrypt1: %v", err)
	}
	enc2, err := c.EncryptEnvelope(plain)
	if err != nil {
		t.Fatalf("encrypt2: %v", err)
	}
	if bytes.Equal(enc1, enc2) {
		t.Fatal("expected random nonces so ciphertexts differ")
	}
	dec, wasEnc, err := c.DecryptEnvelope(enc1)
	if err != nil || !wasEnc || !bytes.Equal(dec, plain) {
		t.Fatalf("decrypt mismatch: wasEnc=%v err=%v", wasEnc, err)
	}
}

func TestXMGUT010_AESCipherRejectsTamperAndWrongKey(t *testing.T) {
	c1, _ := NewAESCipher("key-one")
	c2, _ := NewAESCipher("key-two")
	enc, _ := c1.EncryptEnvelope([]byte("sensitive-telemetry"))
	if _, _, err := c2.DecryptEnvelope(enc); err == nil {
		t.Fatal("expected wrong key decryption to fail")
	}
	tampered := bytes.Replace(enc, []byte("AES-256-GCM"), []byte("AES-128-CBC"), 1)
	if _, _, err := c1.DecryptEnvelope(tampered); err == nil {
		t.Fatal("expected unsupported algorithm tampering to fail")
	}
}

func TestXMGUT011_AESCipherLegacyPlaintextPassthroughAndEmptyKey(t *testing.T) {
	if _, err := NewAESCipher("   "); err == nil {
		t.Fatal("expected empty passphrase error")
	}
	var nilCipher *AESCipher
	plain := []byte(`{"legacy":true}`)
	out, wasEnc, err := nilCipher.DecryptEnvelope(plain)
	if err != nil || wasEnc || !bytes.Equal(out, plain) {
		t.Fatalf("expected legacy passthrough, got wasEnc=%v err=%v", wasEnc, err)
	}
}

func TestXMGUT012_AuditHashChainVerificationAndTamperDetection(t *testing.T) {
	t0 := time.Date(2026, 11, 26, 8, 0, 0, 0, time.UTC)
	e1 := domain.AuditEntry{ID: "a1", TimestampUTC: t0, Actor: "admin", Action: "SYNC", ResourceType: "bridge", ResourceID: "1", CorrelationID: "c1", Details: "ok", PrevHash: "GENESIS"}
	e1.EntryHash = ComputeAuditHash("GENESIS", e1)
	e2 := domain.AuditEntry{ID: "a2", TimestampUTC: t0.Add(time.Second), Actor: "admin", Action: "ACK", ResourceType: "inc", ResourceID: "2", CorrelationID: "c2", Details: "done", PrevHash: e1.EntryHash}
	e2.EntryHash = ComputeAuditHash(e1.EntryHash, e2)

	if !VerifyAuditChain([]domain.AuditEntry{e1, e2}) {
		t.Fatal("valid audit chain rejected")
	}
	e2.Details = "tampered"
	if VerifyAuditChain([]domain.AuditEntry{e1, e2}) {
		t.Fatal("tampered audit entry passed verification")
	}
}

func TestXMGUT013_PBKDF2HashAndConstantTimeVerify(t *testing.T) {
	digest, err := HashPasswordPBKDF2("StrongPass!2026")
	if err != nil {
		t.Fatalf("hash err: %v", err)
	}
	if !strings.HasPrefix(digest, "pbkdf2_sha256$100000$") {
		t.Fatalf("unexpected digest format: %s", digest)
	}
	if !VerifyPasswordPBKDF2("StrongPass!2026", digest) {
		t.Fatal("valid password failed verify")
	}
	if VerifyPasswordPBKDF2("WrongPass", digest) {
		t.Fatal("wrong password verified")
	}
	if VerifyPasswordPBKDF2("x", "invalid$digest") {
		t.Fatal("malformed digest verified")
	}
}

func TestXMGUT014_AuthManagerLockoutCountdownAndSessionCookie(t *testing.T) {
	am := NewAuthManager("session-signing-secret")
	if err := am.RegisterUser("op@xiaoma.local", "Operator", "OPERATOR", "OpSecret!1"); err != nil {
		t.Fatalf("register err: %v", err)
	}
	ctx := context.Background()
	_, left1, ok1 := am.Authenticate(ctx, "op@xiaoma.local", "bad1")
	_, left2, ok2 := am.Authenticate(ctx, "op@xiaoma.local", "bad2")
	_, left3, ok3 := am.Authenticate(ctx, "op@xiaoma.local", "bad3")
	if ok1 || ok2 || ok3 || left1 != 2 || left2 != 1 || left3 != 0 {
		t.Fatalf("unexpected lockout sequence: ok=(%v,%v,%v) left=(%d,%d,%d)", ok1, ok2, ok3, left1, left2, left3)
	}
	user, leftOK, ok := am.Authenticate(ctx, "op@xiaoma.local", "OpSecret!1")
	if !ok || leftOK != maxLoginTries || user.Role != "OPERATOR" {
		t.Fatalf("expected valid auth after tries, got ok=%v left=%d", ok, leftOK)
	}
	tok, err := am.SignSession(user, time.Hour)
	if err != nil {
		t.Fatalf("sign session err: %v", err)
	}
	claims, valid := am.VerifySession(tok)
	if !valid || claims.Email != "op@xiaoma.local" {
		t.Fatalf("session verify failed: %v", claims)
	}
	if _, validTampered := am.VerifySession(tok + "tamper"); validTampered {
		t.Fatal("tampered session token verified")
	}
}

func TestXMGUT015_ResourceTokenDeviceRoundtripAndTamperReject(t *testing.T) {
	codec := NewResourceTokenCodec("portable-link-secret")
	tok, err := codec.EncodeDeviceToken("xiaoma-ws", "868956040789855")
	if err != nil || !strings.HasPrefix(tok, DeviceTokenPrefix) {
		t.Fatalf("encode device token failed: %v %s", err, tok)
	}
	pid, did, err := codec.DecodeDeviceToken(tok)
	if err != nil || pid != "xiaoma-ws" || did != "868956040789855" {
		t.Fatalf("decode device token mismatch: pid=%s did=%s err=%v", pid, did, err)
	}
	if _, _, err := codec.DecodeDeviceToken(tok + "x"); err == nil {
		t.Fatal("expected tampered token to fail")
	}
}

func TestXMGUT016_ResourceTokenForecastWGS84Bounds(t *testing.T) {
	codec := NewResourceTokenCodec("portable-link-secret")
	tok, err := codec.EncodeForecastToken("xiaoma-ws", 10.7769, 106.7009)
	if err != nil || !strings.HasPrefix(tok, ForecastTokenPrefix) {
		t.Fatalf("encode forecast token err: %v", err)
	}
	pid, lat, lon, err := codec.DecodeForecastToken(tok)
	if err != nil || pid != "xiaoma-ws" || lat < 10.77 || lon < 106.70 {
		t.Fatalf("decode forecast token failed: %v %v %v %v", pid, lat, lon, err)
	}
	if _, err := codec.EncodeForecastToken("xiaoma-ws", 99.0, 106.0); err == nil {
		t.Fatal("expected out-of-range latitude error")
	}
}
