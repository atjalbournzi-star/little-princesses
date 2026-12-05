# scripts/audit_duplication.ps1 - Deep AST, SQL, SSOT & UI Duplication Scanner (Read-Only)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

$corePy = Join-Path $PSScriptRoot "audit_duplication_core.py"
python $corePy
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$reportPath = Join-Path $env:TEMP "lp_erp_duplication_report.md"
if (Test-Path $reportPath) {
    Get-Content -Path $reportPath -Raw -Encoding UTF8 | Set-Clipboard
    $lines = (Get-Content -Path $reportPath -Encoding UTF8).Count
    Write-Host "Report saved: $reportPath ($lines lines)" -ForegroundColor Cyan
    Write-Host "COPIED_OK - Ready to paste here!" -ForegroundColor Green
}
