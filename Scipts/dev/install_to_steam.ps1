# Install the freshly built sidecar (Build\vhs_sidecar) into the Steam plugin's add-on folder, the same way the plugin's own installer does:
# the user's studio logos (resources\studios) and the UI preview cards (cards*) are kept.
# Backups (owner rule 2026-11-26): vhs.keep = the ORIGINAL install, never touched; vhs.bak = the build replaced last (the previous vhs.bak is deleted). One live + one .keep + one .bak.
#   pwsh Scipts\dev\install_to_steam.ps1            (from the project root; Steam may stay open, a running sidecar is stopped)
#   -WithDevModels also copies every Models\*.onnx (the optional BiRefNet cut-out / LaMa fill), so live covers match the dev renders.
#   Rollback: delete <plugin>\vhs, then rename vhs.bak (the last build) to vhs, or copy vhs.keep (the original) to vhs.
param([string]$Build = (Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'Build\vhs_sidecar'), [switch]$WithDevModels)
$ErrorActionPreference = 'Stop'
$steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam').SteamPath -replace '/', '\'
$plugin = Join-Path $steam 'millennium\plugins\dev.hudock.gamepageenhancer'
$vhs = Join-Path $plugin 'vhs'
if (-not (Test-Path (Join-Path $Build 'vhs_sidecar.exe'))) { throw "No build at $Build" }
if (-not (Test-Path $plugin)) { throw "Plugin not installed at $plugin" }
Get-Process vhs_sidecar -ErrorAction SilentlyContinue | Stop-Process -Force
$backup = $null
if (Test-Path $vhs) {
    $keep = Join-Path $plugin 'vhs.keep'; $backup = Join-Path $plugin 'vhs.bak'
    if (-not (Test-Path $keep)) { $backup = $keep } elseif (Test-Path $backup) { Remove-Item -Recurse -Force $backup }
    Move-Item $vhs $backup
}
Copy-Item -Recurse $Build $vhs
if ($backup) {
    $studios = Join-Path $backup 'resources\studios'
    if (Test-Path $studios) { Copy-Item -Path (Join-Path $studios '*') -Destination (Join-Path $vhs 'resources\studios') -Recurse -Force }
    Get-ChildItem $backup -Directory -Filter 'cards*' | ForEach-Object { Copy-Item -Recurse -Force $_.FullName (Join-Path $vhs $_.Name) }
}
if ($WithDevModels) { Copy-Item -Force (Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'Models\*.onnx') (Join-Path $vhs 'Models') }
$exe = Join-Path $vhs 'vhs_sidecar.exe'
$ver = (& $exe --version | Select-Object -First 1)
$bytes = (Get-ChildItem $vhs -Recurse -File | Measure-Object Length -Sum).Sum
[IO.File]::WriteAllText((Join-Path $vhs 'stylizer.json'), (@{ version = [string]$ver; bytes = $bytes; sha = 'local-build'; at = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() } | ConvertTo-Json -Compress))
"installed $ver ({0:N0} MB) -> $vhs ; backup: $backup" -f ($bytes / 1MB)
