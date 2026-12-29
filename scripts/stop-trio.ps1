param
(
    [string]$ConfigPath = "config.local.json"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$cfg = Get-Content $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$pidFile = Join-Path $RepoRoot $cfg.runtime_dirs.pid_file

if (-not (Test-Path $pidFile)) {
    Write-Host "[stop-trio] No managed PID file found. Nothing to stop."
    exit 0
}

$manifest = Get-Content $pidFile -Raw -Encoding UTF8 | ConvertFrom-Json

foreach ($prop in $manifest.PSObject.Properties) {
    $entry = $prop.Value
    $targetPid = [int]$entry.pid
    $expectedName = [string]$entry.name
    $expectedMarker = [string]$entry.marker

    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $targetPid" -ErrorAction SilentlyContinue
    if (-not $cim) {
        Write-Host "[stop-trio] $($prop.Name) (PID=$targetPid) already exited."
        continue
    }

    $cmdLine = [string]$cim.CommandLine
    $procName = [System.IO.Path]::GetFileNameWithoutExtension($cim.Name)

    if ($procName -ne $expectedName -or ($expectedMarker -and $cmdLine -notlike "*$expectedMarker*")) {
        Write-Warning "[stop-trio] Refusing to stop PID=$targetPid ($procName): identity/marker mismatch."
        continue
    }

    Stop-Process -Id $targetPid -ErrorAction SilentlyContinue
    Write-Host "[stop-trio] Safely stopped $($prop.Name) (PID=$targetPid)."
}

Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
