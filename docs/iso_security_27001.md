# ISO/IEC 27001:2022 Information Security Controls — Xiaoma IoT ERP

1. **Zero-Secret Source Hygiene**: All runtime credentials injected via `env` or gitignored `init.js` / `.env.prod`. Secrets wrapped in Pydantic `SecretStr` (`xiaoma-bridge`) and redacted by structured JSON loggers (`[REDACTED]`).
2. **At-Rest & In-Transit Encryption**: AES-256-GCM authenticated encryption on SQLite outbox payloads, Go `erp_state.json`, Postgres outbox rows, and portable `tbsgagtech` resource tokens (`dev_...` / `fcp_...`). HTTPS enforced for `.xiaomaiot.com` upstream endpoints.
3. **Authentication & Least Privilege**: Salted PBKDF2-HMAC-SHA256 (100,000 iterations) user accounts + HttpOnly SameSite `xiaoma_session` cookies; constant-time `X-API-Key` validation; read-only actuation blocking (`/v6/device_chunk/unified_control` and MQTT control opcodes `0x1C`, `0x27`, `0x34`, `0x3B`, `0x46`, `0x52`, `0x7A(01)`, `0x85(02)`).
4. **Tamper-Evident Auditability**: Append-only `compliance.audit_log` linked via `GENESIS` -> SHA-256 chain.
