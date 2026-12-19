#requires -Version 7.0
# Build docs/export/GITHUB_MANUAL.{html,pdf,docx} from docs/GITHUB_MANUAL.md.
# pandoc converts; the PDF goes through Edge/Chrome headless print (no LaTeX needed).
[CmdletBinding()]
param([switch]$SkipInstall)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$manual = Join-Path $root 'docs/GITHUB_MANUAL.md'
$outDir = Join-Path $root 'docs/export'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

if (-not (Get-Command pandoc -ErrorAction SilentlyContinue)) {
    if ($SkipInstall) { throw 'pandoc required. Rerun without -SkipInstall or install JohnMacFarlane.Pandoc.' }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'pandoc missing and WinGet unavailable; install pandoc manually.' }
    & winget install --id JohnMacFarlane.Pandoc --exact --source winget --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { throw "pandoc installation failed: $LASTEXITCODE" }
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

# 1) HTML (styled, also the PDF source)
$html = Join-Path $outDir 'GITHUB_MANUAL.html'
& pandoc (Join-Path $root 'docs/GITHUB_MANUAL.md') `
    --from gfm --standalone --metadata title='GitHub 使用手册' `
    -o $html
if ($LASTEXITCODE -ne 0) { throw "pandoc html failed: $LASTEXITCODE" }
# Inline a readable stylesheet for standalone viewing and consistent PDF output.
$htmlText = Get-Content -LiteralPath $html -Raw
$style = @'
<style>
body { font-family: "Segoe UI", "Microsoft YaHei", sans-serif; max-width: 900px; margin: 2rem auto; line-height: 1.65; padding: 0 1rem; }
pre { background: #f6f8fa; padding: .8rem; border-radius: 6px; overflow-x: auto; }
code { background: #f6f8fa; padding: .1rem .3rem; border-radius: 4px; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #d0d7de; padding: .4rem .6rem; text-align: left; }
th { background: #f6f8fa; }
blockquote { border-left: 4px solid #d0d7de; margin: 0; padding-left: 1rem; color: #57606a; }
h2 { border-bottom: 1px solid #d0d7de; padding-bottom: .3rem; }
</style>
'@
$htmlText = $htmlText -replace '</head>', ($style + '</head>')
Set-Content -LiteralPath $html -Value $htmlText -Encoding UTF8
Write-Host "OK  $html"

# 2) PDF via Edge/Chromium headless printing of the HTML
$edgeCandidates = @(
    (Join-Path ${env:ProgramFiles(x86)} 'Microsoft/Edge/Application/msedge.exe'),
    (Join-Path $env:ProgramFiles 'Microsoft/Edge/Application/msedge.exe'),
    (Join-Path ${env:ProgramFiles} 'Google/Chrome/Application/chrome.exe')
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
if (-not $edgeCandidates) { Write-Warning 'Edge/Chrome not found; PDF skipped. Open the HTML and print to PDF manually.' }
else {
    $pdf = Join-Path $outDir 'GITHUB_MANUAL.pdf'
    & $edgeCandidates[0] --headless --disable-gpu "--print-to-pdf=$pdf" --no-pdf-header-footer "file:///$($html -replace '\\', '/')" 2>$null | Out-Null
    if ((Test-Path -LiteralPath $pdf) -and (Get-Item -LiteralPath $pdf).Length -gt 10KB) { Write-Host "OK  $pdf" }
    else { Write-Warning "PDF was not produced ($pdf)." }
}

# 3) DOCX
$docx = Join-Path $outDir 'GITHUB_MANUAL.docx'
& pandoc (Join-Path $root 'docs/GITHUB_MANUAL.md') --from gfm -o $docx
if ($LASTEXITCODE -ne 0) { throw "pandoc docx failed: $LASTEXITCODE" }
Write-Host "OK  $docx"

Write-Host 'Manuals built. ghhelp pdf / ghhelp docx / ghhelp html will open these copies.' -ForegroundColor Green
