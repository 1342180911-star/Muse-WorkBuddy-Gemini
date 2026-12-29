param
(
    [string]$LocalPatternsFile = "sanitize.local.patterns"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

# 通用高危模式（个人路径、密钥、非回环绑定）
$builtinPatterns = @(
    'C:\\Users\\(?!<your-user>)[A-Za-z0-9._-]+',
    'D:\\Muse\\',
    'ghp_[A-Za-z0-9]{20,}',
    'github_pat_[A-Za-z0-9_]{20,}',
    'sk-[A-Za-z0-9]{20,}',
    '"bind_host"\s*:\s*"0\.0\.0\.0"'
)

$patterns = [System.Collections.Generic.List[string]]::new()
$builtinPatterns | ForEach-Object { $patterns.Add($_) }

if (Test-Path $LocalPatternsFile) {
    Get-Content $LocalPatternsFile -Encoding UTF8 | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#")) {
            $patterns.Add([regex]::Escape($line))
        }
    }
}

# 禁止本地隐私文件出现在待打包目录的跟踪范围
$forbiddenTracked = @("config.local.json", "sanitize.local.patterns")
$hits = 0

if (Test-Path ".git") {
    $tracked = git ls-files
    foreach ($f in $forbiddenTracked) {
        if ($tracked -contains $f) {
            Write-Host "[FAIL] Forbidden local file is tracked by git: $f" -ForegroundColor Red
            $hits++
        }
    }
    $scanFiles = $tracked | Where-Object { Test-Path $_ }
}
else {
    $scanFiles = Get-ChildItem -Recurse -File | Where-Object {
        $_.FullName -notmatch '\\(\.git|\.venv|runtime|__pycache__)\\' -and
        $_.Name -notin @("config.local.json", "sanitize.local.patterns", "sanitize-check.ps1")
    } | ForEach-Object { $_.FullName }
}

foreach ($file in $scanFiles) {
    if ($file -like "*sanitize-check.ps1") { continue }
    foreach ($pat in $patterns) {
        $matches = Select-String -Path $file -Pattern $pat -AllMatches -ErrorAction SilentlyContinue
        foreach ($m in $matches) {
            Write-Host "[FAIL] $($m.Path):$($m.LineNumber) matched '$pat'" -ForegroundColor Red
            $hits++
        }
    }
}

if ($hits -gt 0) {
    Write-Host "`nSanitize check FAILED with $hits issue(s)." -ForegroundColor Red
    exit 1
}

Write-Host "Sanitize check PASSED (0 sensitive matches)." -ForegroundColor Green
exit 0
