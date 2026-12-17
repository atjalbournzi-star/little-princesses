param(
    [ValidateSet('Working','Staged','LastCommit','Branch')]
    [string]$Target = 'Working',
    [ValidateSet('Fast','Full')]
    [string]$Mode = 'Fast',
    [int]$MaxDiffLines = 600,
    [switch]$NoClipboard
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONIOENCODING = 'utf-8'

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$OutFile  = Join-Path $env:TEMP 'lp_review_packet.txt'

function Find-PythonExe {
    $cands = @(
        (Join-Path $RepoRoot '.venv\Scripts\python.exe'),
        (Join-Path $RepoRoot 'venv\Scripts\python.exe'),
        ((Get-Command python -ErrorAction SilentlyContinue).Source)
    ) | Where-Object { $_ -and (Test-Path $_) }
    if (-not $cands) { throw 'python.exe not found in .venv or PATH.' }
    return ($cands | Select-Object -First 1)
}

function Run-Gate([string]$Name, [scriptblock]$Action) {
    Write-Host ("[{0}] >>> {1}" -f (Get-Date -Format 'HH:mm:ss'), $Name) -ForegroundColor Cyan
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $global:LASTEXITCODE = 0
    $out = & $Action 2>&1 | Out-String
    $rc = $LASTEXITCODE
    $sw.Stop()
    $ok = ($rc -eq 0)
    $st = if ($ok) { 'PASS' } else { "FAIL(rc=$rc)" }
    $clr = if ($ok) { 'Green' } else { 'Red' }
    Write-Host ("[{0}] <<< {1}: {2} ({3:N1}s)" -f (Get-Date -Format 'HH:mm:ss'), $Name, $st, $sw.Elapsed.TotalSeconds) -ForegroundColor $clr
    $tail = (($out -split "`r?`n") | Where-Object { $_.Trim() } | Select-Object -Last 8) -join "`n"
    return [pscustomobject]@{ Name=$Name; Ok=$ok; Rc=$rc; Sec=[math]::Round($sw.Elapsed.TotalSeconds,1); Tail=$tail }
}

Push-Location $RepoRoot
try {
    $Py = Find-PythonExe
    $Branch = (git rev-parse --abbrev-ref HEAD 2>$null).Trim()
    $Head   = (git rev-parse --short HEAD 2>$null).Trim()

    $EffectiveTarget = $Target
    if ($Target -eq 'Working') {
        $dirty = (git -c core.quotepath=false status --porcelain 2>$null)
        if (-not $dirty) { $EffectiveTarget = 'LastCommit' }
    }

    $diffArgs = switch ($EffectiveTarget) {
        'Staged'     { @('diff','-M','--cached') }
        'LastCommit' { @('diff','-M','HEAD~1..HEAD') }
        'Branch'     { @('diff','-M','origin/main..HEAD') }
        default      { @('diff','-M','HEAD') }
    }
    $pathExcl = @('--','.',':!backups/*',':!apps/web-erp/dist/*',':!apps/web-erp/package-lock.json')

    $ChangedFiles = @((git -c core.quotepath=false $diffArgs --name-only $pathExcl 2>$null) | Where-Object { $_ -and $_.Trim() })
    $Untracked = @()
    if ($EffectiveTarget -eq 'Working') {
        $Untracked = @((git -c core.quotepath=false ls-files --others --exclude-standard 2>$null) | Where-Object { $_ -and $_ -notmatch '^(backups/|apps/web-erp/dist/)' })
    }
    $AllTouched   = @($ChangedFiles + $Untracked | Where-Object { $_ } | Select-Object -Unique)
    $DiffStat     = (git -c core.quotepath=false $diffArgs --stat $pathExcl 2>$null) -join "`n"
    $RawDiffLines = New-Object System.Collections.Generic.List[string]
    foreach ($dln in @((git -c core.quotepath=false $diffArgs -U3 $pathExcl 2>$null))) { $RawDiffLines.Add([string]$dln) }
    foreach ($uf in $Untracked) {
        $ufp = Join-Path $RepoRoot ($uf -replace '/','\')
        if (-not (Test-Path $ufp -PathType Leaf)) { continue }
        if ($uf -notmatch '\.(py|js|jsx|ps1|sql|json)$') { continue }
        $RawDiffLines.Add("diff --git a/$uf b/$uf")
        $RawDiffLines.Add("new file: $uf")
        $RawDiffLines.Add("+++ b/$uf")
        foreach ($ul in [System.IO.File]::ReadAllLines($ufp, [System.Text.Encoding]::UTF8)) { $RawDiffLines.Add("+$ul") }
    }

    $Findings = New-Object System.Collections.Generic.List[string]
    foreach ($rel in $AllTouched) {
        $fp = Join-Path $RepoRoot ($rel -replace '/','\')
        if (-not (Test-Path $fp -PathType Leaf)) { continue }
        $bytes = [System.IO.File]::ReadAllBytes($fp)
        if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
            $Findings.Add("[BOM] $rel contains UTF-8 BOM")
        }
        if ($rel -match '\.(py|js|jsx|ps1)$' -and $rel -notmatch '^(backups/|migrations/)') {
            $lc = ([System.IO.File]::ReadAllLines($fp)).Length
            if ($lc -gt 220) { $Findings.Add("[>220L] $rel has $lc lines (max 220)") }
        }
    }

    $curFile = ''
    foreach ($ln in $RawDiffLines) {
        if ($ln -match '^\+\+\+ b/(.+)$') { $curFile = $Matches[1]; continue }
        if ($ln -notmatch '^\+[^+]') { continue }
        $code = $ln.Substring(1)
        if ($curFile -match '^(services|erp_core|routes)/.*\.py$' -and $code -match '\bfloat\s*\(') {
            $Findings.Add("[ZERO-FLOAT] ${curFile}: added float() -> $($code.Trim())")
        }
        if ($curFile -match '^apps/web-erp/src/' -and $curFile -notmatch '(AppModal|AppLayout)\.jsx$' -and $code -match 'fixed inset-0') {
            $Findings.Add("[UI-MODAL] ${curFile}: raw fixed inset-0 (use AppModal)")
        }
        if ($curFile -match '^apps/web-erp/src/' -and $curFile -notmatch '(DataTable|Template|Expenses|PayoutVoucher)\.jsx$' -and $code -match '<table\b') {
            $Findings.Add("[UI-TABLE] ${curFile}: raw <table> (use DataTable)")
        }
        if ($curFile -match '^apps/web-erp/src/' -and $curFile -notmatch 'services/api/' -and $code -match 'fetch\s*\(\s*[''"]/api/') {
            $Findings.Add("[UI-FETCH] ${curFile}: direct fetch('/api/...') outside services/api/")
        }
        if ($curFile -match '^services/measurement-studio/' -and $code -match '(?i)UPDATE\s+production_orders') {
            $Findings.Add("[ISOLATION] ${curFile}: forbidden UPDATE production_orders")
        }
        if ($curFile -match '^services/marketing-growth/' -and $code -match '(?i)LEFT\s+JOIN\s+(products|customers)') {
            $Findings.Add("[ISOLATION] ${curFile}: forbidden LEFT JOIN products/customers")
        }
        if ($curFile -match '^apps/web-erp/' -and $code -match '(SUPABASE_SERVICE_ROLE|JWT_SECRET|DATABASE_URL)') {
            $Findings.Add("[SECRET] ${curFile}: forbidden backend secret reference in web-erp")
        }
    }

    $Gates = New-Object System.Collections.Generic.List[object]
    $Gates.Add((Run-Gate 'audit_duplication_core.py' { & $Py -u 'scripts\audit_duplication_core.py' }))
    $Gates.Add((Run-Gate 'audit_standards.ps1'       { powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'scripts\audit_standards.ps1' }))
    $Gates.Add((Run-Gate 'audit_governance.ps1'      { powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'scripts\audit_governance.ps1' }))
    $Gates.Add((Run-Gate 'audit_regression_guard.py' { & $Py -X utf8 -u 'scripts\audit_regression_guard.py' }))
    if ($Mode -eq 'Full') {
        $Gates.Add((Run-Gate 'web-erp npm run build'          { Push-Location 'apps\web-erp'; try { cmd.exe /c npm run build } finally { Pop-Location } }))
        $Gates.Add((Run-Gate 'test_domain_architecture.py'    { & $Py -u 'tests\test_domain_architecture.py' }))
        $Gates.Add((Run-Gate 'test_phase3_satellites_jwt.py'  { & $Py -u 'tests\test_phase3_satellites_and_jwt.py' }))
        $Gates.Add((Run-Gate 'tests/audit/run_audit_suite.py' { & $Py -u 'tests\audit\run_audit_suite.py' }))
    }

    $AllGatesOk = (@($Gates | Where-Object { -not $_.Ok }).Count -eq 0) -and ($Findings.Count -eq 0)
    $PreStatus  = if ($AllGatesOk) { 'PASS' } else { 'FAIL' }

    $UiPrims = @(Get-ChildItem 'apps\web-erp\src\components\ui' -File -EA SilentlyContinue | ForEach-Object { $_.Name }) -join ', '
    $UiUtils = @(Get-ChildItem 'apps\web-erp\src\utils' -File -EA SilentlyContinue | ForEach-Object { $_.Name }) -join ', '
    $ApiMods = @(Get-ChildItem 'apps\web-erp\src\services\api' -File -EA SilentlyContinue | ForEach-Object { $_.Name }) -join ', '

    $DiffBody = if ($RawDiffLines.Count -gt $MaxDiffLines) {
        (($RawDiffLines | Select-Object -First $MaxDiffLines) -join "`n") + "`n... [TRUNCATED: $($RawDiffLines.Count - $MaxDiffLines) more lines]"
    } else {
        $RawDiffLines -join "`n"
    }

    $ModeRule = if ($Mode -eq 'Fast') {
        'Verdict tokens (Fast Mode): APPROVE (FAST PRE-COMMIT) if Criteria 1-4 & all 3 Fast Gates pass (remind user to run -Mode Full before push), or REQUEST CHANGES.'
    } else {
        'Verdict tokens (Full Mode): APPROVE (PRODUCTION) ONLY if all 5 Criteria, Build, Tests & ZERO_POLLUTION=True pass, else REQUEST CHANGES.'
    }

    $sb = New-Object System.Text.StringBuilder
    [void]$sb.AppendLine('Act as a Strict Code Reviewer & ERP Governance Gatekeeper for Little Princesses ERP.')
    [void]$sb.AppendLine("Respond in Arabic (keep verdict token in English). $ModeRule")
    [void]$sb.AppendLine('Evaluate ONLY against these 5 mandatory gates:')
    [void]$sb.AppendLine('1. DRY & UI Primitives: No duplicate helpers/components; reuse AppModal, DataTable, KpiCard, services/api/*, utils/*; zero raw fixed inset-0, interactive <table>, or direct fetch("/api/").')
    [void]$sb.AppendLine('2. SSOT & Ratchet: No duplicated business logic or role/status constants outside shared/contracts/erp_contracts.json; never raise scripts/governance_baseline.json ceilings.')
    [void]$sb.AppendLine('3. Contracts, Zero-Float & IFRS: Exact API/schema alignment; Decimal/NUMERIC(18,4) only (zero float in finance/inventory); posted immutability, double-entry balance, SoD, Idempotency/HMAC.')
    [void]$sb.AppendLine('4. DAG, 4-Service Isolation & Hygiene: Zero SQL in routes/, zero Python or JS/JSX cycles, zero cross-schema violations (studio/marketing), <=220 lines/file, UTF-8 no-BOM, RBAC on all routes.')
    [void]$sb.AppendLine('5. Tests & Zero Pollution: Automated gates green, tests compatible, ZERO_POLLUTION=True (verified in Full Mode).')
    [void]$sb.AppendLine('Rule: Never flatter. Any violation => REQUEST CHANGES with [Criterion#] [File:Line] [Exact Reason] [Existing Project Alternative].')
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('=== REVIEW PACKET METADATA ===')
    [void]$sb.AppendLine("Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | Branch: $Branch | HEAD: $Head | Scope: $EffectiveTarget | Mode: $Mode")
    [void]$sb.AppendLine("Mechanical Pre-Check: $PreStatus | Changed: $($ChangedFiles.Count) | Untracked: $($Untracked.Count) | Static Findings: $($Findings.Count) | Excluded: backups/, dist/")
    [void]$sb.AppendLine("Existing UI Primitives: $UiPrims")
    [void]$sb.AppendLine("Existing UI Utils: $UiUtils")
    [void]$sb.AppendLine("Existing API Modules: $ApiMods")
    if ($Untracked.Count -gt 0) { [void]$sb.AppendLine("Untracked Files: $($Untracked -join ', ')") }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('=== AUTOMATED GATES ===')
    foreach ($g in $Gates) {
        $gst = if ($g.Ok) { 'PASS' } else { "FAIL(rc=$($g.Rc))" }
        [void]$sb.AppendLine("- [$gst] $($g.Name) ($($g.Sec)s)")
        if (-not $g.Ok -and $g.Tail) { [void]$sb.AppendLine($g.Tail) }
    }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('=== STATIC DIFF FINDINGS ===')
    if ($Findings.Count -eq 0) { [void]$sb.AppendLine('NONE (0 findings)') } else { foreach ($f in $Findings) { [void]$sb.AppendLine("- $f") } }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('=== GIT DIFF STAT ===')
    [void]$sb.AppendLine($(if ($DiffStat) { $DiffStat } else { '(no diff)' }))
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('=== GIT DIFF ===')
    [void]$sb.AppendLine($(if ($DiffBody) { $DiffBody } else { '(empty diff)' }))

    $Packet = $sb.ToString()
    [System.IO.File]::WriteAllText($OutFile, $Packet, (New-Object System.Text.UTF8Encoding($false)))
    if (-not $NoClipboard) { Set-Clipboard -Value $Packet }

    Write-Host ''
    $vColor = if ($AllGatesOk) { 'Green' } else { 'Red' }
    $vLabel = if ($AllGatesOk) { 'PASS - READY FOR AI REVIEW' } else { 'FAIL - FIX FINDINGS FIRST' }
    Write-Host ("Review Packet: {0} ({1} chars) | Pre-Check: {2}" -f $OutFile, $Packet.Length, $vLabel) -ForegroundColor $vColor
    if (-not $NoClipboard) { Write-Host 'Copied to clipboard -> Paste (Ctrl+V) in Gemini for strict verdict.' -ForegroundColor Cyan }
    exit $(if ($AllGatesOk) { 0 } else { 1 })
} finally {
    Pop-Location
}
