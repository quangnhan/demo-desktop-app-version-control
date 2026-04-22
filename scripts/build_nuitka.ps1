# Nuitka Windows build: DemoApp.exe + updater.exe in main.dist
# Requires: pip install -r requirements-build.txt
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

$buildDir = Join-Path $root "build"
if (-not (Test-Path $buildDir)) {
    New-Item -ItemType Directory -Path $buildDir | Out-Null
}

$common = @(
    "-m", "nuitka",
    "--standalone",
    "--assume-yes-for-downloads",
    "--output-dir=$buildDir",
    "--nofollow-import-to=tkinter"
)

Write-Host "==> Nuitka: updater.exe (console)..."
& python @common --windows-console-mode=force --output-filename=updater.exe updater.py

Write-Host "==> Nuitka: DemoApp.exe (PyQt6, no console)..."
& python @common `
    "--enable-plugin=pyqt6" `
    "--windows-console-mode=disable" `
    "--include-data-dir=local_server=local_server" `
    --output-filename=DemoApp.exe `
    main.py

$mainDist = Join-Path $buildDir "main.dist"
$updDist = Join-Path $buildDir "updater.dist"
$updExe = Join-Path $updDist "updater.exe"
$targetExe = Join-Path $mainDist "updater.exe"

if (-not (Test-Path $mainDist)) {
    throw "Missing $mainDist - see Nuitka output above."
}
if (-not (Test-Path $updExe)) {
    throw "Missing $updExe - see Nuitka output above."
}

Copy-Item -Force $updExe $targetExe
Write-Host ""
Write-Host "Done. Run: $mainDist\DemoApp.exe" -ForegroundColor Green
