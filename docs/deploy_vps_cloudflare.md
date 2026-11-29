# VPS (Caddy Auto-HTTPS) & Cloudflare Tunnel Deployment

1. Provision Ubuntu/Debian VPS and run bootstrap script:
   ```bash
   bash deploy/setup_vps.sh
   ```
2. Edit `.env.prod` with `PUBLIC_DOMAIN`, `XIAOMA_APPID`, and `XIAOMA_APP_KEY`.
3. Start production stack (`postgres`, `xiaoma-bridge`, `erp-platform`, `caddy`):
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
   ```
4. For Zero-Trust Cloudflare Tunnel without inbound 80/443 exposure:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.prod --profile tunnel up -d --build
   ```
