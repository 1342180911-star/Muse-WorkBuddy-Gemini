param
(
    [string]$ConfigPath = "config.local.json"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Missing $ConfigPath. Run: Copy-Item config.example.json config.local.json"
    exit 1
}

$cfg = Get-Content $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json

# 1. 强校验 CDP 回环绑定
$bindHost = $cfg.coder_cdp.bind_host
if ($bindHost -ne "127.0.0.1" -and $bindHost -ne "localhost") {
    Write-Error "Security block: coder_cdp.bind_host must be 127.0.0.1 (got: $bindHost)"
    exit 1
}

$port = [int]$cfg.coder_cdp.debug_port
$marker = [string]$cfg.coder_cdp.launch_marker
$pidFile = Join-Path $RepoRoot $cfg.runtime_dirs.pid_file
New-Item -ItemType Directory -Force -Path (Split-Path $pidFile -Parent) | Out-Null

$managedPids = @{}

# 2. 检查 WorkBuddy CDP 端口；已开启则复用不接管，未开启则按 127.0.0.1 安全拉起
$cdpListening = $false
try {
    $resp = Invoke-WebRequest -Uri "http://$($bindHost):$port/json" -TimeoutSec 2 -UseBasicParsing
    if ($resp.StatusCode -eq 200) { $cdpListening = $true }
}
catch {
    $cdpListening = $false
}

if ($cdpListening) {
    Write-Host "[start-trio] WorkBuddy CDP already listening on $($bindHost):$port (reusing existing instance)."
}
else {
    $wbExe = $cfg.coder_cdp.executable_path
    if (-not (Test-Path $wbExe)) {
        Write-Warning "[start-trio] WorkBuddy executable not found at $wbExe. Skip auto-launch."
    }
    else {
        $wbArgs = @(
            "--remote-debugging-address=$bindHost",
            "--remote-debugging-port=$port",
            $marker
        )
        $wbProc = Start-Process -FilePath $wbExe -ArgumentList $wbArgs -PassThru
        $managedPids["workbuddy"] = @{
            pid     = $wbProc.Id
            name    = $wbProc.ProcessName
            marker  = $marker
            started = (Get-Date).ToString("o")
        }
        Write-Host "[start-trio] Launched managed WorkBuddy (PID=$($wbProc.Id)) on $($bindHost):$port"
    }
}

# 3. 启动调度器（优先使用 .venv）
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { "python" }
$dispatcherScript = Join-Path $RepoRoot "src\dispatcher.py"
$logDir = Join-Path $RepoRoot $cfg.runtime_dirs.logs
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$dispProc = Start-Process -FilePath $pythonExe `
    -ArgumentList @($dispatcherScript, "--config", $ConfigPath) `
    -RedirectStandardOutput (Join-Path $logDir "dispatcher.out.log") `
    -RedirectStandardError (Join-Path $logDir "dispatcher.err.log") `
    -PassThru

$managedPids["dispatcher"] = @{
    pid     = $dispProc.Id
    name    = $dispProc.ProcessName
    marker  = "dispatcher.py"
    started = (Get-Date).ToString("o")
}

$managedPids | ConvertTo-Json -Depth 5 | Set-Content -Path $pidFile -Encoding UTF8
Write-Host "[start-trio] Dispatcher started (PID=$($dispProc.Id)). PID manifest saved to $pidFile"
