param(
    [int]$BridgePort = 8002,
    [int]$ErpPort = 8089,
    [string]$InitFile = ""
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BridgeDir = Join-Path $RootDir "services\xiaoma-bridge"
$ErpDir = Join-Path $RootDir "services\erp-platform"
$PyExe = Join-Path $BridgeDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    $FallbackPy = Join-Path (Split-Path -Parent $RootDir) "axisstream_erp_platform\services\axisstream-bridge\.venv\Scripts\python.exe"
    if (Test-Path $FallbackPy) {
        $PyExe = $FallbackPy
    }
}
$ErpExe = Join-Path $ErpDir "erp-server.exe"

if (-not (Test-Path $PyExe)) {
    throw "Python venv not found at $PyExe"
}
if (-not (Test-Path $ErpExe)) {
    Write-Host "[0/3] erp-server.exe not found -> building Go ISO ERP binary..." -ForegroundColor Yellow
    if (-not (Get-Command go -ErrorAction SilentlyContinue)) {
        throw "ERP binary not found at $ErpExe and 'go' CLI is not available"
    }
    $sharedGopath = Join-Path (Split-Path -Parent $RootDir) "axisstream_erp_platform\services\erp-platform\.gopath"
    if (-not $env:GOPATH -and (Test-Path $sharedGopath)) {
        $env:GOPATH = $sharedGopath
    }
    Push-Location $ErpDir
    try {
        go build -o erp-server.exe ./cmd/erp-server
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $ErpExe)) {
            throw "Failed to build $ErpExe"
        }
    } finally {
        Pop-Location
    }
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  Xiaoma IoT ISO ERP Platform Launcher (Read-Only + Encrypted)" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

$resolvedInit = if ($InitFile) { $InitFile } else { Join-Path $RootDir "init.js" }
$syncInterval = "15"
$xmMode = "live"
$xmReadOnly = "true"
$rateLimitRpm = "300"
$requireApiKey = "false"

if (Test-Path $resolvedInit) {
    $rawInit = Get-Content -Path $resolvedInit -Raw -Encoding UTF8
    $cleanLines = ($rawInit -split "`r?`n" | Where-Object { $_ -notmatch '^\s*//' }) -join "`n"
    $firstBrace = $cleanLines.IndexOf('{')
    $lastBrace = $cleanLines.LastIndexOf('}')
    if ($firstBrace -lt 0 -or $lastBrace -le $firstBrace) {
        throw "Invalid init config format in $resolvedInit"
    }
    $jsonBody = $cleanLines.Substring($firstBrace, $lastBrace - $firstBrace + 1)
    $cfg = $jsonBody | ConvertFrom-Json

    if ($cfg.xiaoma) {
        if (-not $env:XIAOMA_APPID -and $cfg.xiaoma.appid) { $env:XIAOMA_APPID = [string]$cfg.xiaoma.appid }
        if (-not $env:XIAOMA_APP_KEY -and $cfg.xiaoma.app_key) { $env:XIAOMA_APP_KEY = [string]$cfg.xiaoma.app_key }
        if ($cfg.xiaoma.mode) { $xmMode = [string]$cfg.xiaoma.mode }
        if ($null -ne $cfg.xiaoma.read_only_mode) {
            $xmReadOnly = if ($cfg.xiaoma.read_only_mode) { "true" } else { "false" }
        }
    }
    if ($cfg.security) {
        if (-not $env:XIAOMA_ENCRYPTION_KEY -and $cfg.security.encryption_key) {
            $env:XIAOMA_ENCRYPTION_KEY = [string]$cfg.security.encryption_key
        }
        if (-not $env:ERP_ENCRYPTION_KEY -and $cfg.security.encryption_key) {
            $env:ERP_ENCRYPTION_KEY = [string]$cfg.security.encryption_key
        }
        if ($null -ne $cfg.security.require_api_key) {
            $requireApiKey = if ($cfg.security.require_api_key) { "true" } else { "false" }
        }
        if ($cfg.security.rate_limit_rpm) {
            $rateLimitRpm = [string]$cfg.security.rate_limit_rpm
        }
    }
    if ($cfg.erp) {
        if (-not $PSBoundParameters.ContainsKey("BridgePort") -and $cfg.erp.bridge_port) { $BridgePort = [int]$cfg.erp.bridge_port }
        if (-not $PSBoundParameters.ContainsKey("ErpPort") -and $cfg.erp.erp_port) { $ErpPort = [int]$cfg.erp.erp_port }
        if ($cfg.erp.sync_interval_sec) { $syncInterval = [string]$cfg.erp.sync_interval_sec }
    }
    Write-Host "Loaded Xiaoma & ISO 27001 config from init.js (secrets redacted)" -ForegroundColor Green
}

if (-not $env:XIAOMA_MODE) { $env:XIAOMA_MODE = $xmMode }
if ($env:XIAOMA_MODE -eq "live") {
    if (-not $env:XIAOMA_APPID) {
        $env:XIAOMA_APPID = Read-Host "Xiaoma AppID"
    }
    if (-not $env:XIAOMA_APP_KEY) {
        $secKey = Read-Host "Xiaoma AppKey" -AsSecureString
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secKey)
        try {
            $env:XIAOMA_APP_KEY = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
        } finally {
            [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        }
    }
}

$DataDir = Join-Path $RootDir "data"
if (-not (Test-Path $DataDir)) {
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
}
if (-not $env:XIAOMA_SQLITE_PATH) { $env:XIAOMA_SQLITE_PATH = Join-Path $DataDir "bridge_state.db" }
if (-not $env:ERP_DATA_FILE_PATH) { $env:ERP_DATA_FILE_PATH = Join-Path $DataDir "erp_state.json" }

if (-not $env:XIAOMA_ENCRYPTION_KEY) {
    $env:XIAOMA_ENCRYPTION_KEY = [Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Minimum 0 -Maximum 256 }))
}
if (-not $env:ERP_ENCRYPTION_KEY) {
    $env:ERP_ENCRYPTION_KEY = $env:XIAOMA_ENCRYPTION_KEY
}
if (-not $env:ERP_REQUIRE_API_KEY) { $env:ERP_REQUIRE_API_KEY = $requireApiKey }
if (-not $env:ERP_RATE_LIMIT_RPM) { $env:ERP_RATE_LIMIT_RPM = $rateLimitRpm }
if (-not $env:XIAOMA_READ_ONLY_MODE) { $env:XIAOMA_READ_ONLY_MODE = $xmReadOnly }

$bridgeKey = if ($env:XIAOMA_INBOUND_API_KEY) { $env:XIAOMA_INBOUND_API_KEY } else { "local-live-bridge-key" }
$env:XIAOMA_INBOUND_API_KEY = $bridgeKey
$env:PYTHONPATH = Join-Path $BridgeDir "src"
$env:ERP_PORT = "$ErpPort"
$env:BRIDGE_BASE_URL = "http://127.0.0.1:$BridgePort"
$env:BRIDGE_API_KEY = $bridgeKey
$env:SYNC_INTERVAL_SEC = $syncInterval

Write-Host "`n[1/3] Starting Python Xiaoma Bridge (Encrypted Outbox, mode=$($env:XIAOMA_MODE)) on port $BridgePort..."
$bridgeProc = Start-Process -FilePath $PyExe `
    -ArgumentList "-m", "uvicorn", "xiaoma_bridge.interfaces.api.app:app", "--host", "127.0.0.1", "--port", "$BridgePort" `
    -WorkingDirectory $BridgeDir -PassThru

try {
    Write-Host "[2/3] Waiting for Xiaoma workspace sync..."
    $synced = $false
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        if ($bridgeProc.HasExited) {
            throw "Python Bridge exited unexpectedly with code $($bridgeProc.ExitCode)"
        }
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$BridgePort/api/v1/projects" -Headers @{ "X-API-Key" = $bridgeKey } -TimeoutSec 3
            if ($resp.last_error) {
                throw "Xiaoma sync failed: $($resp.last_error)"
            }
            if ($resp.count -ge 1) {
                Write-Host "      -> Synced $($resp.count) Xiaoma workspace(s)!" -ForegroundColor Green
                $synced = $true
                break
            }
        } catch {
            if ($_.Exception.Message -like "Xiaoma sync failed:*") {
                throw $_
            }
        }
    }
    if (-not $synced) {
        throw "Timed out waiting for Python Bridge sync on port $BridgePort"
    }

    Write-Host "[3/3] Starting Golang Xiaoma ISO ERP (AES-256-GCM) on http://127.0.0.1:$ErpPort/ ..." -ForegroundColor Green
    Write-Host "      Press Ctrl+C to stop both services.`n"
    & $ErpExe
}
finally {
    Remove-Item Env:XIAOMA_APP_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:XIAOMA_ENCRYPTION_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:ERP_ENCRYPTION_KEY -ErrorAction SilentlyContinue
    if ($bridgeProc -and -not $bridgeProc.HasExited) {
        Stop-Process -Id $bridgeProc.Id -Force -ErrorAction SilentlyContinue
    }
}
