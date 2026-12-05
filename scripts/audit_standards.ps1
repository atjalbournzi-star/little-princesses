# ==============================================================================
# scripts/audit_standards.ps1
# Architectural Standards & 4-Component File Length Audit Tool | Little Princesses ERP v2.0
# Reference: PROJECT_STANDARDS.md & MIGRATION_GOVERNANCE.md
# ==============================================================================

param(
    [int]$MaxLines = 220,
    [string[]]$TargetDirs = @(
        "apps/web-erp/src",
        "erp_core",
        "services/measurement-studio",
        "services/marketing-growth"
    )
)

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " Little Princesses ERP v2.0 - 4-Component Standards Audit" -ForegroundColor Cyan
Write-Host " Reference: PROJECT_STANDARDS.md & MIGRATION_GOVERNANCE.md" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host ""

$overLimitFiles = @()
$passedFiles = @()
$totalFiles = 0
$sep = [System.IO.Path]::DirectorySeparatorChar

# 1. Strict File Length Limit Check across the 4 Hybrid Components
Write-Host "[1/3] Checking source file line counts (Max: $MaxLines lines)..." -ForegroundColor Yellow

foreach ($dir in $TargetDirs) {
    if (-not (Test-Path $dir)) {
        Write-Host "  [FAIL] Missing component directory: $dir" -ForegroundColor Red
        continue
    }
    $files = Get-ChildItem -Path $dir -Recurse -File -Include *.js, *.jsx, *.py | Where-Object {
        $_.FullName -notmatch "[\\/](node_modules|__pycache__|dist|vendor|backups)[\\/]|\.min\.js$"
    }
    foreach ($file in $files) {
        $totalFiles++
        $relPath = $file.FullName.Replace((Get-Location).Path + $sep, "")
        $lineCount = (Get-Content -Path $file.FullName | Measure-Object -Line).Lines
        if ($lineCount -gt $MaxLines) {
            $overLimitFiles += [PSCustomObject]@{ Path = $relPath; Lines = $lineCount; Over = ($lineCount - $MaxLines) }
            Write-Host ("  [FAIL] {0,4} lines (+{1,3}) : {2}" -f $lineCount, ($lineCount - $MaxLines), $relPath) -ForegroundColor Red
        } else {
            $passedFiles += [PSCustomObject]@{ Path = $relPath; Lines = $lineCount }
        }
    }
}

if ($overLimitFiles.Count -eq 0) {
    Write-Host "  [OK] All $totalFiles files across 4 components adhere to <= $MaxLines lines!" -ForegroundColor Green
} else {
    Write-Host "  [FAIL] Found $($overLimitFiles.Count) files exceeding $MaxLines lines." -ForegroundColor Red
}

Write-Host ""
# 2. Decoupled Vite SPA & Secret Isolation Check (apps/web-erp)
Write-Host "[2/3] Checking apps/web-erp SPA setup & VITE_* secret isolation..." -ForegroundColor Yellow

$spaOk = (Test-Path "apps/web-erp/package.json") -and (Test-Path "apps/web-erp/vite.config.js")
if ($spaOk) {
    Write-Host "  [OK] apps/web-erp Vite SPA configuration present." -ForegroundColor Green
} else {
    Write-Host "  [FAIL] apps/web-erp configuration missing." -ForegroundColor Red
}

$secretViolations = @()
if (Test-Path "apps/web-erp/.env") {
    $envLines = Get-Content "apps/web-erp/.env" | Where-Object { $_ -match "SECRET|PASSWORD|PRIVATE_KEY|DATABASE_URL|SERVICE_ROLE" }
    if ($envLines) { $secretViolations += $envLines }
}
if ($secretViolations.Count -eq 0) {
    Write-Host "  [OK] Zero forbidden secrets detected in apps/web-erp/.env." -ForegroundColor Green
} else {
    Write-Host "  [FAIL] Forbidden secret keys detected in apps/web-erp/.env!" -ForegroundColor Red
}

Write-Host ""
# 3. 4-Component Runtime Port Check (5000, 5001, 5002, 4173)
Write-Host "[3/3] Checking 4-Component service ports (5000, 5001, 5002, 4173)..." -ForegroundColor Yellow

$services = @(
    @{ Name = "erp-core"; Port = 5000 },
    @{ Name = "measurement-studio"; Port = 5001 },
    @{ Name = "marketing-growth"; Port = 5002 },
    @{ Name = "web-erp (preview)"; Port = 4173 }
)

foreach ($svc in $services) {
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $ar = $tcp.BeginConnect("127.0.0.1", $svc.Port, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne(800, $false) -and $tcp.Connected) {
            $tcp.EndConnect($ar)
            $tcp.Close()
            Write-Host "  [OK] $($svc.Name) listening on port $($svc.Port)." -ForegroundColor Green
        } else {
            Write-Host "  [INFO] $($svc.Name) port $($svc.Port) is idle/offline." -ForegroundColor DarkGray
        }
    } catch {
        Write-Host "  [INFO] $($svc.Name) port $($svc.Port) unreachable." -ForegroundColor DarkGray
    }
}

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " Audit Summary:" -ForegroundColor Cyan
Write-Host "   - Total Files Checked : $totalFiles" -ForegroundColor White
Write-Host "   - Compliant Files     : $($passedFiles.Count)" -ForegroundColor Green
$overColor = if ($overLimitFiles.Count -eq 0) { 'Green' } else { 'Red' }
Write-Host "   - Over-Limit Files    : $($overLimitFiles.Count)" -ForegroundColor $overColor
Write-Host "=================================================================" -ForegroundColor Cyan
if ($overLimitFiles.Count -gt 0 -or $secretViolations.Count -gt 0 -or -not $spaOk) { exit 1 }
exit 0
