// Copy this file to init.js and fill in your local Xiaoma credentials.
// init.js is gitignored and is NEVER served to browsers.
module.exports = {
  "xiaoma": {
    "mode": "live",
    "read_only_mode": true,
    "appid": "",
    "app_key": ""
  },
  "security": {
    "encryption_key": "",
    "require_api_key": false,
    "rate_limit_rpm": 300
  },
  "erp": {
    "bridge_port": 8002,
    "erp_port": 8089,
    "sync_interval_sec": 15
  }
};
