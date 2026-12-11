# ==============================================================================
# scripts/audit_governance.ps1
# Automated Governance Gate: SSOT, Search-Before-Write, Layer Boundaries & Cycles
# ==============================================================================

param([switch]$InitBaseline)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"

$repoRoot = Split-Path -Path $PSScriptRoot -Parent
Push-Location $repoRoot
try {
    $checkerPath = Join-Path "scripts" "governance_checker.py"
    $argsList = @($checkerPath)
    if ($InitBaseline) { $argsList += "--init-baseline" }
    & python @argsList
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
