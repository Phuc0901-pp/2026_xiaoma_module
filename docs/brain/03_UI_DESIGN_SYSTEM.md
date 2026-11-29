# 03 — UI Design System & Localization (UTC+7 / Vietnamese)

- **Auth & Theme**: `#062` interactive login form (`login.html`, `login-u062.js`) with HttpOnly `xiaoma_session` cookie and Dark Control Room / Light Mode toggle (`axs_theme`).
- **Navigation Shell**: `#417` spring-rail collapsible sidebar (`sidebar-u417.js`) + responsive mobile drawer (`<=768px`).
- **3-Step Cascading ERP Flow**:
  1. **Step 1**: Select Xiaoma Project Workspace.
  2. **Step 2 — Các thiết bị hoạt động**: Displays owned vs active ratio (`X / Y thiết bị hoạt động`) and KPI (`active_devices / total_devices`), with LIVE/LATE/OFFLINE/NO_DATA badges and Lucide category icons (`weather_station`, `soil_sensor`, `water_flow`, `insect_monitor`, `spore_analyzer`, `controller`).
  3. **Step 3**: Live telemetry metrics + split component graphs (single-scale per metric/depth bundle) + 24h series + Google Satellite Leaflet map.
- **Time & Security**: All timestamps converted via `window.ERPTime` to `UTC+7 (Asia/Ho_Chi_Minh)`. Build content-hash (`app-build-version` + `?v=<hash>`) prevents stale browser cache, and `ui-guard.js` restricts casual inspection shortcuts.
