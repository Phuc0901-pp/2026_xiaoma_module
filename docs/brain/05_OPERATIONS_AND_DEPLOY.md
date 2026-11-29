# 05 — Operations, Docker, Synology NAS & Render Deploy

## Ports & Service Separation
- Local Windows Dev: Bridge `:8002`, Go ERP `:8089` (runs side-by-side with other ERP modules without port conflicts).
- Docker / NAS / VPS: Container internal Bridge `:8002`, container Go ERP `:8080` mapped to host `127.0.0.1:8089:8080` on Synology NAS or fronted by Caddy `80/443` / `cloudflared` tunnel.

## Security Rules for Production Deploy
- Copy `.env.example` or `deploy/.env.prod.example` to `.env.prod` (never commit `.env.prod` or `init.js`).
- PostgreSQL 16 stays strictly on the private `agtech_internal` Docker network (`5432` is never published to `0.0.0.0`).
- Read-only telemetry mode (`XIAOMA_READ_ONLY_MODE=true`) should remain enabled for pure monitoring deployments.
- See [Synology NAS Guide](../deploy_synology_nas.md) and [VPS + Cloudflare Guide](../deploy_vps_cloudflare.md).
