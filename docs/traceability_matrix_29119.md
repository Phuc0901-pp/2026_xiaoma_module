# ISO/IEC/IEEE 29119 Traceability Matrix — Xiaoma IoT ERP Platform

Total Automated Unit Tests: **141** (**69 Python Bridge UTs** + **72 Go ERP UTs**).

## Part A: Python Xiaoma Bridge Unit Tests (`XM-UT-001` – `XM-UT-069`)

| UT ID | Test Function & Suite | Requirement / Standard |
|---|---|---|
| `XM-UT-001` | `test_xm_ut_001_https_and_xiaoma_host_whitelist` (`test_p1_core_security.py`) | ISO 27001: HTTPS & `.xiaomaiot.com` host suffix guard |
| `XM-UT-002` | `test_xm_ut_002_secret_str_isolation_in_repr_and_str` (`test_p1_core_security.py`) | ISO 27001: `SecretStr` prevents repr/str secret leakage |
| `XM-UT-003` | `test_xm_ut_003_json_log_secret_redaction` (`test_p1_core_security.py`) | ISO 27001: JSON formatter redacts credentials & tokens |
| `XM-UT-004` | `test_xm_ut_004_correlation_id_context_isolation` (`test_p1_core_security.py`) | ISO 42010: Async ContextVar correlation ID propagation |
| `XM-UT-005` | `test_xm_ut_005_domain_error_taxonomy_and_details_redaction` (`test_p1_core_security.py`) | ISO 25010: Typed error hierarchy with redacted details |
| `XM-UT-006` | `test_xm_ut_006_read_only_default_and_mode_validation` (`test_p1_core_security.py`) | ISO 27001: `read_only_mode=True` default & live cred check |
| `XM-UT-007` | `test_xm_ut_007_mixed_timestamp_formats_to_utc` (`test_p2_domain_iso.py`) | ISO 8601: Epoch s/ms, ISO, CN naive & US dates -> UTC |
| `XM-UT-008` | `test_xm_ut_008_epoch_1970_and_zero_sentinels_return_none` (`test_p2_domain_iso.py`) | ISO 8601: Guard `<= 1971-01-01` sentinel timestamps |
| `XM-UT-009` | `test_xm_ut_009_numeric_parsing_and_sentinel_rejection` (`test_p2_domain_iso.py`) | ISO 25010: Safe numeric coercion & NaN/Inf/N/A filtering |
| `XM-UT-010` | `test_xm_ut_010_iso_80000_unit_registry` (`test_p2_domain_iso.py`) | ISO 80000: Canonical unit symbol normalization |
| `XM-UT-011` | `test_xm_ut_011_csq_to_dbm_and_quality_classification` (`test_p2_domain_iso.py`) | Domain: 3GPP CSQ `[0..31, 99]` -> dBm conversion |
| `XM-UT-012` | `test_xm_ut_012_lithium_battery_mv_to_pct_piecewise_linear` (`test_p2_domain_iso.py`) | Domain: Lithium cell mV/V piecewise SoC % curve |
| `XM-UT-013` | `test_xm_ut_013_wgs84_gcj02_and_geojson_validation` (`test_p2_domain_iso.py`) | ISO 19115: WGS84/GCJ-02 transform & GeoJSON validation |
| `XM-UT-014` | `test_xm_ut_014_immutable_frozen_models_and_utc_validator` (`test_p2_domain_iso.py`) | ISO 42010: Frozen Pydantic domain entities & UTC check |
| `XM-UT-015` | `test_xm_ut_015_ssrf_and_path_traversal_guard` (`test_p2_domain_iso.py`) | ISO 27001: Path segment SSRF/traversal rejection |
| `XM-UT-016` | `test_xm_ut_016_hexagonal_ast_domain_isolation` (`test_p2_domain_iso.py`) | ISO 42010: AST enforcement of pure domain imports |
| `XM-UT-017` | `test_xm_ut_017_crc16_modbus_verified_against_official_pdf_vectors` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: Big-Endian CRC-16/MODBUS on 7 PDF vectors |
| `XM-UT-018` | `test_xm_ut_018_0xe6_positive_and_negative_sign_inversion_decoding` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: `0xE6` positive & negative sign-inversion |
| `XM-UT-019` | `test_xm_ut_019_appendix_6_1_sensor_table_and_unknown_fallback` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: Appendix 6.1 sensor catalog & fallback |
| `XM-UT-020` | `test_xm_ut_020_decode_0xdc_and_0xdd_relay_receipts` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: `0xDC`/`0xDD` relay frames |
| `XM-UT-021` | `test_xm_ut_021_decode_0xe7_and_0xfb_decoder_receipts` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: `0xE7`/`0xFB` decoder receipts |
| `XM-UT-022` | `test_xm_ut_022_decode_0x53_and_0x7b_valve_responses` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: `0x53`/`0x7B` valve controller frames |
| `XM-UT-023` | `test_xm_ut_023_decode_0x85_0x8f_0xf3_0x45_responses` (`test_p2b_mqtt_protocol.py`) | Xiaoma MQTT V1.6: `0x85`/`0x8F`/`0xF3`/`0x45` responses |
| `XM-UT-024` | `test_xm_ut_024_read_only_frame_builder_blocks_control_writes` (`test_p2b_mqtt_protocol.py`) | ISO 27001: Block MQTT actuator writes in read-only mode |
| `XM-UT-025` | `test_xm_ut_025_circuit_breaker_fsm` (`test_p3_http_auth.py`) | ISO 25010: CLOSED -> OPEN -> HALF_OPEN -> CLOSED FSM |
| `XM-UT-026` | `test_xm_ut_026_token_bucket_rate_limiter` (`test_p3_http_auth.py`) | ISO 25010: Token-bucket rate limiter bursts & refill |
| `XM-UT-027` | `test_xm_ut_027_retry_503_429_and_skip_404` (`test_p3_http_auth.py`) | ISO 25010: Backoff retry on 503/429, no retry on 404 |
| `XM-UT-028` | `test_xm_ut_028_single_flight_reauth_on_10_concurrent_401s` (`test_p3_http_auth.py`) | Xiaoma Auth: Single-flight `/v6/access_token/get` on 10x 401 |
| `XM-UT-029` | `test_xm_ut_029_single_flight_reauth_on_business_code_1005` (`test_p3_http_auth.py`) | Xiaoma HTTP v6: Token refresh + replay on `error_code=1005` |
| `XM-UT-030` | `test_xm_ut_030_retry_on_xiaoma_rate_limit_90003` (`test_p3_http_auth.py`) | Xiaoma HTTP v6: Backoff retry on `error_code=90003` |
| `XM-UT-031` | `test_xm_ut_031_anti_401_loop_stops_after_one_reauth` (`test_p3_http_auth.py`) | ISO 25010: Bound re-auth replay to max 1 attempt |
| `XM-UT-032` | `test_xm_ut_032_tls_and_cross_domain_redirect_whitelist` (`test_p3_http_auth.py`) | ISO 27001: Cross-domain redirect block |
| `XM-UT-033` | `test_xm_ut_033_proactive_token_refresh_and_error_log_non_leakage` (`test_p3_http_auth.py`) | ISO 27001: Proactive token refresh & log hygiene |
| `XM-UT-034` | `test_xm_ut_034_envelope_unwrapper_business_error_codes` (`test_p4_acl_mappers.py`) | Xiaoma HTTP v6: Error code taxonomy (`0,1000,1001,1005,40002,90001..90003`) |
| `XM-UT-035` | `test_xm_ut_035_device_chunk_all_mac_trim_and_grouping` (`test_p4_acl_mappers.py`) | Xiaoma Inventory: Trim MAC whitespace & group channels |
| `XM-UT-036` | `test_xm_ut_036_online_status_query_mapping` (`test_p4_acl_mappers.py`) | Xiaoma Fleet: `/v6/device_chunk/online` owned vs active |
| `XM-UT-037` | `test_xm_ut_037_end_data_one_mapping_and_multi_depth_soil` (`test_p4_acl_mappers.py`) | Xiaoma Telemetry: `/end_data/one` + multi-depth soil mapping |
| `XM-UT-038` | `test_xm_ut_038_interval_24h_and_date_range_chunking` (`test_p4_acl_mappers.py`) | Xiaoma History: 7-day chunking & `/interval_one` mapping |
| `XM-UT-039` | `test_xm_ut_039_special_devices_insect_and_spore_mapping` (`test_p4_acl_mappers.py`) | Xiaoma Special Devices: Insect kill lamp & spore analyzer |
| `XM-UT-040` | `test_xm_ut_040_safe_auto_pagination_unified_control_log` (`test_p4_acl_mappers.py`) | Xiaoma Logs: Safe loop-guarded `unified_control/log` pagination |
| `XM-UT-041` | `test_xm_ut_041_schema_drift_guard` (`test_p4_acl_mappers.py`) | ISO 42010: Fail cleanly on unexpected upstream schema drift |
| `XM-UT-042` | `test_xm_ut_042_batch_per_mac_partial_error_isolation` (`test_p4_acl_mappers.py`) | ISO 25010: Fault isolation across concurrent MAC fetches |
| `XM-UT-043` | `test_xm_ut_043_read_only_guard_blocks_unified_control` (`test_p4_acl_mappers.py`) | ISO 27001: Block `POST /v6/device_chunk/unified_control` |
| `XM-UT-044` | `test_xm_ut_044_control_status_query_read_only_allowed` (`test_p4_acl_mappers.py`) | Xiaoma Read-Only: Allow `/v6/device_chunk/status` queries |
| `XM-UT-045` | `test_xm_ut_045_aead_field_encryptor_roundtrip_and_tamper_reject` (`test_p6_sync_storage_crypto.py`) | ISO 27001: AEAD encrypt/decrypt & tamper detection |
| `XM-UT-046` | `test_xm_ut_046_encrypted_sqlite_outbox_at_rest` (`test_p6_sync_storage_crypto.py`) | ISO 27001: Outbox SQLite ciphertext verification |
| `XM-UT-047` | `test_xm_ut_047_sha256_deduplication` (`test_p6_sync_storage_crypto.py`) | ISO 25010: Idempotent SHA-256 reading deduplication |
| `XM-UT-048` | `test_xm_ut_048_rollback_safe_cursor_on_sync_failure` (`test_p6_sync_storage_crypto.py`) | ISO 25010: Cursor does not advance on partial/failed sync |
| `XM-UT-049` | `test_xm_ut_049_outbox_delivered_and_dead_letter_lifecycle` (`test_p6_sync_storage_crypto.py`) | ISO 25010: Outbox PENDING -> DELIVERED -> DEAD_LETTER |
| `XM-UT-050` | `test_xm_ut_050_sqlite_persistence_across_reopen` (`test_p6_sync_storage_crypto.py`) | ISO 25010: SQLite WAL persistence across process restart |
| `XM-UT-051` | `test_xm_ut_051_telemetry_history_chronological_and_fallback` (`test_p6_sync_storage_crypto.py`) | Time-Series: 24h chronological order & offline fallback |
| `XM-UT-052` | `test_xm_ut_052_degraded_sync_resilience` (`test_p6_sync_storage_crypto.py`) | ISO 25010: Partial device error preserves healthy snapshots |
| `XM-UT-053` | `test_xm_ut_053_mqtt_0xe6_ingest_updates_history_and_sse` (`test_p6_sync_storage_crypto.py`) | Xiaoma MQTT V1.6: Frame ingest updates DB & SSE hub |
| `XM-UT-054` | `test_xm_ut_054_sql_migrations_iso_schemas_partitions_and_rls` (`test_postgres_store.py`) | DB Schema: 4 schemas, partitions, epoch/WGS84 checks, RLS |
| `XM-UT-055` | `test_xm_ut_055_seed_metric_catalog_vi_and_pbkdf2_users` (`test_postgres_store.py`) | DB Seeds: Vietnamese metric catalog & PBKDF2 admin user |
| `XM-UT-056` | `test_xm_ut_056_postgres_state_store_aead_epoch_guard_and_masked_dsn` (`test_postgres_store.py`) | ISO 27001: Postgres store DSN masking & epoch guard |
| `XM-UT-057` | `test_xm_ut_057_inbound_api_key_guard_constant_time` (`test_p7_api_gateway.py`) | ISO 27001: Constant-time inbound `X-API-Key` enforcement |
| `XM-UT-058` | `test_xm_ut_058_gateway_rest_contracts_and_mqtt_ingest` (`test_p7_api_gateway.py`) | API Gateway: REST contracts & `POST /api/v1/mqtt/ingest` |
| `XM-UT-059` | `test_xm_ut_059_health_live_and_ready_503_when_cb_open` (`test_p7_api_gateway.py`) | ISO 25010: `/health/live` & `/health/ready` 503 degradation |
| `XM-UT-060` | `test_xm_ut_060_rfc9457_problem_json_and_security_posture_headers` (`test_p7_api_gateway.py`) | RFC 9457: Problem JSON error envelope & posture endpoint |
| `XM-UT-061` | `test_xm_ut_061_outbound_webhook_hmac_sha256_verify` (`test_p7_api_gateway.py`) | ISO 27001: Outbound webhook HMAC-SHA256 signing/verify |
| `XM-UT-062` | `test_xm_ut_062_metrics_and_sync_trigger` (`test_p7_api_gateway.py`) | Observability: `/api/v1/metrics` & `/api/v1/sync/trigger` |
| `XM-UT-063` | `test_xm_ut_063_full_e2e_mocked_xiaoma_v6_pipeline` (`test_p8_iso_compliance.py`) | E2E: Full mocked Xiaoma v6 pipeline -> 6 owned devices |
| `XM-UT-064` | `test_xm_ut_064_static_secret_scan_zero_real_credentials` (`test_p8_iso_compliance.py`) | ISO 27001: Zero real credentials or `init.js` in repo |
| `XM-UT-065` | `test_xm_ut_065_single_module_scope_zero_axistech_domain_leaks` (`test_p8_iso_compliance.py`) | Isolation: Zero cross-module upstream domain leaks |
| `XM-UT-066` | `test_xm_ut_066_performance_15000_xiaoma_readings_within_sla` (`test_p8_iso_compliance.py`) | Performance: 15,000 interval readings mapped `< 3.0s` |
| `XM-UT-067` | `test_xm_ut_067_openapi_31_schema_snapshot_valid` (`test_p8_iso_compliance.py`) | API Governance: OpenAPI 3.x contract snapshot verified |
| `XM-UT-068` | `test_xm_ut_068_iso29119_traceability_matrix_completeness` (`test_p8_iso_compliance.py`) | ISO 29119: Automated matrix ID completeness check |
| `XM-UT-069` | `test_xm_ut_069_phase2_migration_contract` (`test_postgres_store.py`) | DB Phase 2: `006_phase2_token_access_and_reports.sql` 5 tables, 4 indexes, grants & zero-plaintext |

## Part B: Golang ISO ERP Unit Tests (`XM-G-UT-001` – `XM-G-UT-059` + Phase 2 Suites = 72 Tests)

| UT ID | Test Function & Package | Requirement / Standard |
|---|---|---|
| `XM-G-UT-001` | `TestXMGUT001_DefaultXiaomaPortsAndURLs` (`internal/config`) | Config: Default `ERP_PORT=8089`, `BridgeBaseURL=127.0.0.1:8002` |
| `XM-G-UT-002` | `TestXMGUT002_PostgresDSNAssemblyFromSplitVars` (`internal/config`) | Config: Assemble Postgres DSN from split `POSTGRES_*` vars |
| `XM-G-UT-003` | `TestXMGUT003_ConfigValidationBounds` (`internal/config`) | Config: Validate port, URL scheme, sync interval & DB DSN |
| `XM-G-UT-004` | `TestXMGUT004_StringRedactsAllSecretsAndDSN` (`internal/config`) | ISO 27001: `Config.String()` masks all secrets & DSN |
| `XM-G-UT-005` | `TestXMGUT005_InvalidNumericEnvRejected` (`internal/config`) | Config: Reject malformed numeric environment variables |
| `XM-G-UT-006` | `TestXMGUT006_JSONLoggerRedactsSensitiveKeys` (`internal/logger`) | ISO 27001: Structured JSON logger redacts `app_key`/`password`/`token` |
| `XM-G-UT-007` | `TestXMGUT007_LogLevelFiltering` (`internal/logger`) | Observability: Log severity filtering (`WARN` drops `INFO`) |
| `XM-G-UT-008` | `TestXMGUT008_IsSensitiveKeyCaseInsensitive` (`internal/logger`) | ISO 27001: Case-insensitive sensitive attribute matching |
| `XM-G-UT-009` | `TestXMGUT009_AESCipherRoundtripAndUniqueNonces` (`internal/security`) | ISO 27001: AES-256-GCM random nonce & decrypt roundtrip |
| `XM-G-UT-010` | `TestXMGUT010_AESCipherRejectsTamperAndWrongKey` (`internal/security`) | ISO 27001: Reject wrong key or altered AEAD envelope |
| `XM-G-UT-011` | `TestXMGUT011_AESCipherLegacyPlaintextPassthroughAndEmptyKey` (`internal/security`) | Migration: Empty passphrase guard & plaintext passthrough |
| `XM-G-UT-012` | `TestXMGUT012_AuditHashChainVerificationAndTamperDetection` (`internal/security`) | ISO 27001: SHA-256 GENESIS hash-chain verification |
| `XM-G-UT-013` | `TestXMGUT013_PBKDF2HashAndConstantTimeVerify` (`internal/security`) | ISO 27001: PBKDF2-HMAC-SHA256 100k iter hash & verify |
| `XM-G-UT-014` | `TestXMGUT014_AuthManagerLockoutCountdownAndSessionCookie` (`internal/security`) | Auth: Try countdown, HMAC-signed `xiaoma_session` & tamper reject |
| `XM-G-UT-015` | `TestXMGUT015_ResourceTokenDeviceRoundtripAndTamperReject` (`internal/security`) | Portable URL: Encrypted `dev_...` token roundtrip & tamper reject |
| `XM-G-UT-016` | `TestXMGUT016_ResourceTokenForecastWGS84Bounds` (`internal/security`) | ISO 19115: Encrypted `fcp_...` token & WGS84 coordinate check |
| `XM-G-UT-017` | `TestXMGUT017_FetchProjectsAndHeaderPropagation` (`internal/bridgeclient`) | BridgeClient: `X-API-Key` & `X-Correlation-ID` propagation |
| `XM-G-UT-018` | `TestXMGUT018_RetriesOn503ThenRecovers` (`internal/bridgeclient`) | ISO 25010: Exponential backoff retry on transient HTTP 503 |
| `XM-G-UT-019` | `TestXMGUT019_NoRetryOn401Unauthorized` (`internal/bridgeclient`) | ISO 25010: Fail fast on HTTP 401 without wasted retries |
| `XM-G-UT-020` | `TestXMGUT020_CircuitBreakerOpensAfterThreshold` (`internal/bridgeclient`) | ISO 25010: Circuit breaker trips to OPEN after failure threshold |
| `XM-G-UT-021` | `TestXMGUT021_HealthReadyStatusAndDegraded503` (`internal/bridgeclient`) | Health: Ready vs Degraded 503 upstream diagnostic parsing |
| `XM-G-UT-022` | `TestXMGUT022_IngestMQTTFramePostsHexAndMAC` (`internal/bridgeclient`) | MQTT Proxy: `IngestMQTTFrame` JSON POST to Bridge |
| `XM-G-UT-023` | `TestXMGUT023_SubscribeStreamParsesSSEEvents` (`internal/bridgeclient`) | Real-Time: Bridge SSE wire frame parser |
| `XM-G-UT-024` | `TestXMGUT024_EncryptedStorePersistsAES256GCMAndReloads` (`internal/repository`) | Storage: AES-256-GCM encrypted atomic JSON persist/reload |
| `XM-G-UT-025` | `TestXMGUT025_EncryptedStoreRejectsMissingKeyOrTamper` (`internal/repository`) | ISO 27001: Reject encrypted state load with missing/wrong key |
| `XM-G-UT-026` | `TestXMGUT026_ReadingDeduplicationAcrossSyncCycles` (`internal/repository`) | Integrity: Telemetry reading dedup across repeated syncs |
| `XM-G-UT-027` | `TestXMGUT027_BoundedReadingRingBuffer2000Max` (`internal/repository`) | ISO 25010: Ring-buffer bounds reading history to 2000 entries |
| `XM-G-UT-028` | `TestXMGUT028_IncidentAckStatePreservedAcrossPolicyResync` (`internal/repository`) | ERP FSM: Preserve `ACKNOWLEDGED` state across upstream resync |
| `XM-G-UT-029` | `TestXMGUT029_ConcurrentStoreReadsAndWritesSafe` (`internal/repository`) | Concurrency: Mutex-safe concurrent state & audit updates |
| `XM-G-UT-030` | `TestXMGUT030_PostgresSanitizersEpochAndWGS84Guards` (`internal/repository`) | ISO 8601/19115: Mirror sanitizes Epoch-1970 & invalid WGS84 |
| `XM-G-UT-031` | `TestXMGUT031_HubSubscribeAndUnsubscribe` (`internal/realtime`) | SSE Hub: Subscription lifecycle & idempotent unsubscribe |
| `XM-G-UT-032` | `TestXMGUT032_HubFanoutBroadcast` (`internal/realtime`) | SSE Hub: Multi-subscriber broadcast with UTC timestamp |
| `XM-G-UT-033` | `TestXMGUT033_SlowConsumerNonBlockingDrop` (`internal/realtime`) | ISO 25010: Slow-consumer backpressure drop avoids head-of-line block |
| `XM-G-UT-034` | `TestXMGUT034_FormatSSEAndConcurrentRace` (`internal/realtime`) | SSE Hub: Wire format & concurrent subscribe/broadcast safety |
| `XM-G-UT-035` | `TestXMGUT035_SyncOncePopulatesStoreAuditAndSSE` (`internal/service`) | ERP Service: Sync populates store, audit trail & SSE event |
| `XM-G-UT-036` | `TestXMGUT036_SyncOnceDegradesWhenBridgeFails` (`internal/service`) | ERP Service: Mark `DEGRADED` when Bridge project fetch fails |
| `XM-G-UT-037` | `TestXMGUT037_DashboardCountsActiveVsOwnedDevices` (`internal/service`) | Fleet Metrics: Accurate `total_devices` vs `active_devices` counts |
| `XM-G-UT-038` | `TestXMGUT038_DashboardZeroProjectsDiagnosesMode` (`internal/service`) | Diagnostics: Surface `XIAOMA_MODE` diagnostic hint on 0 projects |
| `XM-G-UT-039` | `TestXMGUT039_ForceSyncNowPropagatesTriggerError` (`internal/service`) | ERP Service: Propagate Bridge trigger failures safely |
| `XM-G-UT-040` | `TestXMGUT040_IncidentAcknowledgeAndResolveFSM` (`internal/service`) | ERP Workflow: `OPEN -> ACKNOWLEDGED -> RESOLVED` state machine |
| `XM-G-UT-041` | `TestXMGUT041_ExportWeatherCSV17ColumnsRFC4180` (`internal/service`) | Export: 17-column RFC 4180 Weather CSV export |
| `XM-G-UT-042` | `TestXMGUT042_GetTelemetryHistoryPrefersBridgeThenStoreFallback` (`internal/service`) | Resilience: 24h history falls back to store when Bridge empty |
| `XM-G-UT-043` | `TestXMGUT043_IngestMQTTFrameForwardsAndSyncs` (`internal/service`) | MQTT Service: Forward frame to Bridge & refresh dashboard state |
| `XM-G-UT-044` | `TestXMGUT044_HealthLiveAndReadyProbes` (`internal/api`) | API: `/health/live` & `/health/ready` 200/503 status |
| `XM-G-UT-045` | `TestXMGUT045_DashboardReportsActiveAndOwnedDevices` (`internal/api`) | API: `/api/erp/v1/dashboard` reports owned & active devices |
| `XM-G-UT-046` | `TestXMGUT046_SecurityHeadersCSPAndCorrelationID` (`internal/api`) | ISO 27001: CSP, X-Frame-Options, nosniff & correlation ID |
| `XM-G-UT-047` | `TestXMGUT047_RateLimiterEnforces429WithRetryAfter` (`internal/api`) | ISO 25010: Per-IP RPM sliding-window 429 rate limiter |
| `XM-G-UT-048` | `TestXMGUT048_APIKeyGuardProtectsPostMutationsExceptAuth` (`internal/api`) | ISO 27001: Optional `X-API-Key` guard on POST endpoints |
| `XM-G-UT-049` | `TestXMGUT049_AuthLoginSetsXiaomaSessionCookieAndLogoutClears` (`internal/api`) | Auth API: `/api/auth/login` sets HttpOnly `xiaoma_session` |
| `XM-G-UT-050` | `TestXMGUT050_TbsgAgtechModulesCatalogAnd10RowDeviceModule` (`internal/api`) | `tbsgagtech`: Module catalog + 10-row paginated device view |
| `XM-G-UT-051` | `TestXMGUT051_InvalidResourceTokenReturnsRFC9457ProblemJSON` (`internal/api`) | RFC 9457: Tampered `dev_` token returns `application/problem+json` |
| `XM-G-UT-052` | `TestXMGUT052_MQTTIngestEndpointValidationAndSuccess` (`internal/api`) | API: `/api/erp/v1/mqtt/ingest` input validation & 200 response |
| `XM-G-UT-053` | `TestXMGUT053_VersionEndpointAndHTMLCacheBustingMetaTag` (`internal/api`) | Cache Busting: `app-build-version` meta + `?v=<hash>` & Module Xiaoma |
| `XM-G-UT-054` | `TestXMGUT054_EmbeddedStaticContainsZeroInitJSOrAxisTechDomain` (`internal/api`) | ISO 27001: Embedded static excludes `init.js` & AxisTech domains |
| `XM-G-UT-055` | `TestXMGUT055_PanicRecoveryReturnsProblemJSON500` (`internal/api`) | ISO 25010: Panic recovery emits RFC 9457 Problem JSON 500 |
| `XM-G-UT-056` | `TestXMGUT056_InteractiveChartZoomRangeMinMaxAvg` (`internal/api/charts_interactive_test.go`) | Interactive Charts: Zoom/Pan/Wheel/Scrubber/`1H..Tất cả`/Min-Avg-Max dashed Avg line & `?hours=` sync |
| `XM-G-UT-057` | `TestXMGUT057_LucianModules098_070_008StrictCSPAndMIT` (`internal/api/lucian_modules_test.go`) | Lucian `#098`/`#070`/`#008`: MIT headers, Dark/Light `--ux-*` tokens, strict `script-src 'self'` CSP |
| `XM-G-UT-058` | `TestXMGUT058_StaticAssetCacheBustingAndBackwardsCompat` (`internal/api/ui_upgrade_regression_test.go`) | Cache Busting: `?v=<sha256>`, `Module Xiaoma`, `PAGE_SIZE=20`, `ACCESS_PAGE_SIZE=10` & zero leaks |
| `XM-G-UT-059` | `TestXMGUT059_Phase2UIControlsAccessPaginationAndSandboxIframe` (`internal/api/ui_upgrade_regression_test.go`) | Phase 2 UI: Token/Access 10-per-page/Daily Report controls, `<iframe sandbox="">` & `escapeHtml()` |
| `XM-G-P2-01` | `TestPhase2_ConfigSMTPDefaultsValidationAndMasking` (`internal/config/config_test.go`) | Phase 2 Config: SMTP `587`, recipient, `07:00 VN`, TTL `7d`, bounds & `[REDACTED]` masking |
| `XM-G-P2-02` | `TestPhase2_TokenRotationLifecycleAndRejection` (`internal/security/token_rotation_test.go`) | Phase 2 Security: Generation-salted manual/AUTO_TTL rotation & old-token revocation |
| `XM-G-P2-03` | `TestPhase2_AccessTrackerHybridMACFingerprintAndARP` (`internal/service/phase2_governance_test.go`) | Phase 2 Tracking: Hybrid `X-Device-MAC` -> `/proc/net/arp` -> `FP-<12HEX>` fingerprint |
| `XM-G-P2-04` | `TestPhase2_DailyReportDryRunAndVietnameseHTML` (`internal/service/phase2_governance_test.go`) | Phase 2 Report: `DRY_RUN_PREVIEW` vs `SMTP_ACTIVE` STARTTLS & escaped Module Xiaoma HTML |
| `XM-G-P2-05` | `TestPhase2_AccessPaginationDefaultsAndMultiPageBoundaries` (`internal/service/phase2_governance_test.go`) | Phase 2 Access Pagination: 10/page defaults, >60 logs & partial last page |
| `XM-G-P2-06` | `TestPhase2_AccessPaginationEmptyAndNilTracker` (`internal/service/phase2_governance_test.go`) | Phase 2 Access Pagination: Safe handling of empty tracker & nil receiver |
| `XM-G-P2-07` | `TestPhase2_AccessPaginationIndependencePartitionOrderAndKPIInvariance` (`internal/service/phase2_governance_test.go`) | Phase 2 Access Pagination: Independent `devices`/`logs` cursors & KPI invariance |
| `XM-G-P2-08` | `TestPhase2_AccessPaginationNormalizationClampingAndLiveRecordAccess` (`internal/service/phase2_governance_test.go`) | Phase 2 Access Pagination: Page clamping (`[1..total_pages]`, `[1..100]`) & live counters |
| `XM-G-P2-09` | `TestPhase2_PaginateBoundsMaxIntOverflowGuard` (`internal/service/phase2_governance_test.go`) | Phase 2 Access Pagination: Integer overflow guard for `(page-1)*pageSize` (`math.MaxInt`) |
| `XM-G-P2-10` | `TestPhase2_AccessLog500CapEnforced` (`internal/service/phase2_governance_test.go`) | Phase 2 Memory Bound: Bounded 500-entry recent access log ring buffer |
| `XM-G-P2-11` | `TestDeviceModuleHoursQueryForwardingAndClamp` (`internal/api/handlers_test.go`) | Module Chart API: `?hours=1..720` forwarding (`default 24`, clamped) |
| `XM-G-P2-12` | `TestPhase2_TokenGovernanceAccessSummaryDailyReportAndSessionBypass` (`internal/api/phase2_handlers_test.go`) | Phase 2 API: Token policy/rotate, Access summary, Daily report & `xiaoma_session` POST bypass |
| `XM-G-P2-13` | `TestPhase2_AccessPaginationEndpointsHTTP` (`internal/api/phase2_handlers_test.go`) | Phase 2 API Pagination: `/access/summary`, `/access/devices`, `/access/logs` HTTP `10/page` |
