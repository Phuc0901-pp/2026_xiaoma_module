# Synology NAS Docker Deployment (`docker-compose.synology.yml`)

1. Copy repository onto NAS (e.g., `/volume1/docker/xiaoma_erp_platform`).
2. Create `.env.prod` from `deploy/.env.prod.example` and populate strong random keys plus `XIAOMA_APPID` / `XIAOMA_APP_KEY`.
3. Launch stack:
   ```bash
   docker compose -f docker-compose.synology.yml --env-file .env.prod up -d --build
   ```
4. Postgres runs privately inside `agtech_internal` (no `5432` host bind); Go ERP binds loopback `127.0.0.1:8089:8080` for Synology DSM Login Portal Reverse Proxy (HTTPS + WebSocket/SSE) or `--profile tunnel` with `cloudflared`.
