# Synology NAS Docker Deployment (`docker-compose.synology.yml`)

This guide covers deploying **Xiaoma IoT ISO Enterprise ERP** on Synology DSM 7.2+ using **Container Manager** (GUI) and **SSH**, while keeping PostgreSQL 16 and the Python Xiaoma Bridge completely private inside the `agtech_internal` Docker network.

## Port & Service Topology

| Service | Container Name | Internal Port | Host Binding | Notes |
| --- | --- | --- | --- | --- |
| PostgreSQL 16 | `xiaoma_postgres` | `5432` | None | Private to `agtech_internal`; DB `XiaomaAgtech_db` |
| Python Xiaoma Bridge | `xiaoma_bridge` | `8002` | None | Private to `agtech_internal`; HTTP v6 / MQTT ACL |
| Go ERP + Embedded UI | `xiaoma_erp` | `8080` | `127.0.0.1:8089:8080` | Loopback-only for DSM Reverse Proxy or `cloudflared` |
| Cloudflare Tunnel *(optional)* | `xiaoma_cloudflared` | — | None | Enabled only with `--profile tunnel` |

---

## Step 1: Prepare Project Directory & `.env.prod` on the NAS

1. **Upload the repository** to your Synology shared folder, for example:
   ```
   /volume1/docker/xiaoma_erp_platform
   ```
   *(Do not copy local `.env`, `init.js`, `*.db`, or `data/` snapshots from a dev workstation.)*

2. **SSH into the Synology NAS** (DSM **Control Panel → Terminal & SNMP → Enable SSH service**), then navigate to the project directory:
   ```bash
   ssh <admin_user>@<NAS_LAN_IP>
   cd /volume1/docker/xiaoma_erp_platform
   ```

3. **Create `.env.prod`** from the template and lock down permissions:
   ```bash
   cp deploy/.env.prod.example .env.prod
   chmod 600 .env.prod
   ```

4. **Edit `.env.prod`** and replace all `CHANGE_ME_*` placeholders:
   - `PUBLIC_DOMAIN`: your public hostname (e.g., `tbsg.xiaomaiot.synology.me` or `xiaoma.<domain>.synology.me`).
   - `POSTGRES_DB=XiaomaAgtech_db`, `POSTGRES_USER=agtech_admin`, and a strong `POSTGRES_PASSWORD`.
   - `XIAOMA_READ_ONLY_MODE=true` (recommended default to block actuator writes).
   - `XIAOMA_APPID` and `XIAOMA_APP_KEY` from Xiaoma Cloud.
   - Generate distinct random 32-byte/hex/base64 keys for `XIAOMA_INBOUND_API_KEY`, `XIAOMA_WEBHOOK_SECRET`, `XIAOMA_ENCRYPTION_KEY`, `BRIDGE_API_KEY` (must match `XIAOMA_INBOUND_API_KEY`), `ERP_API_KEY`, and `ERP_ENCRYPTION_KEY`.
   - Phase 2 token TTL & reports: `TOKEN_DEFAULT_TTL_DAYS=7`, `REPORT_HOUR_VN=7`, `REPORT_RECIPIENT_EMAIL=phphuc0539@gmail.com`.

---

## Step 2: Optional Gmail SMTP Setup (Daily Reports)

If you want automated daily email reports at `REPORT_HOUR_VN` (default `07:00` UTC+7):

1. Enable **2-Step Verification** on the sender Google account.
2. Create a **Google App Password** (16 characters, no spaces) under Google Account → Security → App passwords.
3. Set the SMTP variables in `.env.prod`:
   ```env
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USERNAME=your.sender@gmail.com
   SMTP_PASSWORD=CHANGE_ME_GMAIL_APP_PASSWORD
   SMTP_FROM=your.sender@gmail.com
   REPORT_RECIPIENT_EMAIL=phphuc0539@gmail.com
   REPORT_HOUR_VN=7
   ```
   Leave `SMTP_USERNAME` / `SMTP_PASSWORD` as placeholders or empty if email reporting is not needed yet.

---

## Step 3: Build & Launch the Stack (DSM 7.2+ CLI or Container Manager)

### Option A: SSH (`docker compose`)
```bash
cd /volume1/docker/xiaoma_erp_platform
sudo docker compose -f docker-compose.synology.yml --env-file .env.prod up -d --build
sudo docker compose -f docker-compose.synology.yml ps
```

### Option B: DSM 7.2+ Container Manager (GUI)
1. Open **Container Manager → Project → Create**.
2. Set **Project name**: `xiaoma_erp_platform`.
3. Set **Path**: `/volume1/docker/xiaoma_erp_platform`.
4. Choose **Use existing `docker-compose.yml`** → select `docker-compose.synology.yml` (or run the initial build once over SSH so `--env-file .env.prod` is applied cleanly), then manage start/stop/logs in **Container Manager → Containers**.

Verify local loopback health from NAS SSH:
```bash
curl -fsS http://127.0.0.1:8089/health/live
curl -fsS http://127.0.0.1:8089/health/ready
```

---

## Step 4: One-Time `psql` Migration for Phase 2 on Existing Volumes

PostgreSQL's `/docker-entrypoint-initdb.d` scripts only auto-run when `synology_pg_data` is brand new. If you are upgrading an existing NAS deployment that already initialized `XiaomaAgtech_db`, apply `006_phase2_token_access_and_reports.sql` once manually:

```bash
sudo docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db \
  < db/migrations/006_phase2_token_access_and_reports.sql
```

*(Alternatively, execute the mounted file directly inside the container:)*
```bash
sudo docker exec -i xiaoma_postgres psql -U agtech_admin -d XiaomaAgtech_db \
  -f /docker-entrypoint-initdb.d/006_phase2_token_access_and_reports.sql
```

Verify the schema migration succeeded cleanly (replace `agtech_admin` if you customized `POSTGRES_USER` in `.env.prod`).

---

## Step 5: Expose HTTPS via Synology DDNS & DSM Reverse Proxy (or Cloudflare Tunnel)

### Option A: Synology DDNS + DSM Login Portal Reverse Proxy
1. **DDNS & Wildcard Subdomain Note**:
   - In **DSM Control Panel → External Access → DDNS**, configure your Synology hostname (e.g. `xiaomaiot.synology.me` or `<domain>.synology.me`).
   - Synology DDNS supports wildcard subdomains such as `tbsg.xiaomaiot.synology.me` or `xiaoma.<domain>.synology.me` pointing to the same NAS public IP (alongside any separate module subdomain you run on the same NAS).
   - Ensure a Let's Encrypt wildcard/SAN certificate covering `xiaoma.<domain>.synology.me` (or `tbsg.xiaomaiot.synology.me`) is assigned under **Control Panel → Security → Certificate**.
2. **DSM Reverse Proxy Rule**:
   - Open **Control Panel → Login Portal → Advanced → Reverse Proxy → Create**.
   - **Reverse Proxy Name**: `Xiaoma ERP`
   - **Source**: Protocol `HTTPS`, Hostname `tbsg.xiaomaiot.synology.me` (or `xiaoma.<domain>.synology.me`), Port `443`, enable **HSTS**.
   - **Destination**: Protocol `HTTP`, Hostname `127.0.0.1`, Port `8089`.
   - **Custom Header tab**: Click **Create → WebSocket** (adds `Upgrade` and `Connection` headers required for SSE/live telemetry).

### Option B: Cloudflare Tunnel (`--profile tunnel`, No Router Port Forwarding)
If your NAS sits behind CGNAT or you prefer Zero Trust / no open inbound ports:

1. In **Cloudflare Zero Trust → Networks → Tunnels**, create a tunnel and copy its token.
2. Add a Public Hostname route in the tunnel configuration pointing to:
   - **Service**: `http://erp-platform:8080`
3. Set `CLOUDFLARE_TUNNEL_TOKEN=<your_tunnel_token>` in `.env.prod`.
4. Launch the stack with the `tunnel` profile:
   ```bash
   cd /volume1/docker/xiaoma_erp_platform
   sudo docker compose -f docker-compose.synology.yml --env-file .env.prod --profile tunnel up -d --build
   ```
5. Confirm `xiaoma_cloudflared` is connected:
   ```bash
   sudo docker logs --tail 30 xiaoma_cloudflared
   ```
