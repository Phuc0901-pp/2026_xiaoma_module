# ISO/IEC/IEEE 42010:2022 Architecture Description — Xiaoma IoT ERP

- **System-of-Interest**: Xiaoma IoT Enterprise ERP Platform (`xiaoma_erp_platform`).
- **Stakeholders & Concerns**: Agronomic operations, security engineering, SRE/infrastructure, and third-party integration consumers.
- **Architectural Viewpoints**:
  1. **Functional View**: Hexagonal Python Bridge (ACL for Xiaoma HTTP v6 & MQTT V1.6) + Golang ERP Service + Embedded UI.
  2. **Concurrency & State View**: Bounded worker loops, single-flight token acquisition, mutex-guarded Go state store, SHA-256 hash-chained compliance audit trail.
  3. **Information & Geolocation View**: ISO 8601 UTC storage (`> 1971-01-01`), ISO 80000 canonical units, WGS84/GCJ-02 coordinate transformation & GeoJSON validation.
