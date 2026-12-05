# scripts/pre_feature_scan.ps1 - Pre-Feature Reuse & Governance Scanner (Read-Only)
param(
    [Parameter(Mandatory = $true)][string]$Feature,
    [Parameter(Mandatory = $true)][string]$Keywords
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

$terms = $Keywords -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" }
$pattern = ($terms | ForEach-Object { [regex]::Escape($_) }) -join "|"

$scanDirs = @("routes", "services", "shared", "apps\web-erp\src")
$exts = @(".py", ".js", ".jsx", ".json", ".sql")
$files = foreach ($d in $scanDirs) {
    if (Test-Path $d) {
        Get-ChildItem -Path $d -Recurse -File | Where-Object {
            $exts -contains $_.Extension.ToLower() -and
            $_.FullName -notmatch "\\node_modules\\|\\dist\\|\\__pycache__\\"
        }
    }
}

$matchesList = New-Object System.Collections.Generic.List[string]
foreach ($f in $files) {
    $hit = Select-String -Path $f.FullName -Pattern $pattern -ErrorAction SilentlyContinue
    if ($hit) {
        $rel = $f.FullName.Substring($root.Length + 1)
        $lineCount = (Get-Content -Path $f.FullName -Encoding UTF8).Count
        $flag = if ($lineCount -ge 195) { " [NEAR-220]" } else { "" }
        $matchesList.Add(("- {0} ({1}/220 lines, hits={2}){3}" -f $rel, $lineCount, $hit.Count, $flag))
    }
}

$contractsPath = "shared\contracts\erp_contracts.json"
$contractsKeys = "N/A"
if (Test-Path $contractsPath) {
    $cJson = Get-Content $contractsPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $contractsKeys = ($cJson.PSObject.Properties.Name) -join ", "
}

$latestMig = Get-ChildItem -Path "." -Recurse -File |
    Where-Object { $_.Extension -eq ".sql" -and $_.Name -match "^\d{3}_" } |
    Sort-Object Name | Select-Object -Last 3 | ForEach-Object { $_.Name }
$migText = if ($latestMig) { $latestMig -join ", " } else { "None found" }

$out = New-Object System.Collections.Generic.List[string]
$out.Add("أريد تنفيذ الميزة التالية في Little Princesses ERP: $Feature")
$out.Add("")
$out.Add("نتائج فحص منع التكرار المسبق (PowerShell Scan) للكلمات [$Keywords]:")
$out.Add("- مفاتيح العقد المشترك (erp_contracts.json): $contractsKeys")
$out.Add("- آخر الهجرات المسجلة: $migText")
$out.Add("- الملفات المتقاطعة وعدد أسطرها الفعلي (الحد الأقصى 220 سطرا):")
if ($matchesList.Count -gt 0) {
    foreach ($m in ($matchesList | Select-Object -First 35)) { $out.Add("  $m") }
} else {
    $out.Add("  (لا توجد ملفات مطابقة مباشرة - راجع الكلمات المفتاحية)")
}
$out.Add("")
$out.Add("المطلوب قبل كتابة أي كود:")
$out.Add("1. قدم خطة إعادة الاستخدام (استخدام كما هو / توسيع بمعامل اختياري / استخراج مشترك) مع مراعاة الملفات الموسومة [NEAR-220].")
$out.Add("2. تحقق من تضارب الأسماء (Routes, ACTION_HANDLERS, navigationTabs/suiteRegistry/rbac, جداول أكواد حسابات).")
$out.Add("3. التزم بحدود governance_baseline.json (لا SQL في routes/ لا fetch('/api/') في UI لا تكرار _d/_q4/_err/normalize_role و0 دورات استيراد).")
$out.Add("4. انتظر موافقتي قبل تعديل أو إنشاء أي ملف.")

$promptText = $out -join "`r`n"
$reportPath = Join-Path $env:TEMP "lp_erp_pre_feature_prompt.txt"
$promptText | Set-Content -Path $reportPath -Encoding UTF8
$promptText | Set-Clipboard
Write-Host "Matches found: $($matchesList.Count) | Prompt copied to clipboard ($reportPath)" -ForegroundColor Green
