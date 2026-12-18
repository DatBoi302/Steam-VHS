# Package the frozen sidecar for the plugin's first-run download:  pwsh Scipts\dev\package_release.ps1   (from the project root, after build_sidecar.ps1 + exe_parity.py)
# -> Build\release\vhs_sidecar-<version>.zip, the same name + .sha256, and manifest.json {version, file, size, sha256, unpacked}. The user's resources\studios is NOT in the zip (the plugin keeps it).
# The zip MUST carry cards\ (the window's Wear / Busy / Style / option previews, made by the plugin repo's Docs\tools\vhs-package\make_cards.py): the plugin's
# installer replaces the whole vhs folder, so a zip without cards leaves every new user with empty preview cards (found on a fresh PC, 2026-12-12).
#   -Cards <folder holding index.json>   default: Build\cards, else the cards of the Stylizer installed in Steam.
param([string]$Cards = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$build = Join-Path $root 'Build\vhs_sidecar'
$exe = Join-Path $build 'vhs_sidecar.exe'
if (-not (Test-Path $exe)) { throw "No build at $build (run Scipts\build_sidecar.ps1)" }
$ver = (& $exe --version | Out-String).Trim().Trim('"')
$out = Join-Path $root 'Build\release'; New-Item -ItemType Directory -Force $out | Out-Null
$zip = Join-Path $out ("vhs_sidecar-$ver.zip")
if (Test-Path $zip) { Remove-Item -Force $zip }
if (-not $Cards) {
	$Cards = @((Join-Path $root 'Build\cards'), 'C:\Program Files (x86)\Steam\millennium\plugins\dev.hudock.gamepageenhancer\vhs\cards') |
		Where-Object { Test-Path (Join-Path $_ 'index.json') } | Select-Object -First 1
}
if (-not $Cards -or -not (Test-Path (Join-Path $Cards 'index.json'))) { throw 'No preview cards (index.json) found: pass -Cards <folder>. A release without cards shows empty previews.' }
$bcards = Join-Path $build 'cards'
if (Test-Path $bcards) { Remove-Item -Recurse -Force $bcards }
Copy-Item -Recurse $Cards $bcards
"cards: $((Get-ChildItem $bcards -File).Count) files from $Cards"
Compress-Archive -Path (Join-Path $build '*') -DestinationPath $zip -CompressionLevel Optimal
$sha = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
Set-Content -Path ($zip + '.sha256') -Value "$sha  $(Split-Path $zip -Leaf)"
# unpacked = bytes on disk once installed: the plugin and its installer show it next to the download size (no number is typed in anywhere)
$unpacked = (Get-ChildItem -LiteralPath $build -Recurse -File | Measure-Object -Property Length -Sum).Sum
$man = [ordered]@{ version = $ver; file = (Split-Path $zip -Leaf); size = (Get-Item $zip).Length; sha256 = $sha; unpacked = [long]$unpacked }
$man | ConvertTo-Json | Set-Content -Path (Join-Path $out 'manifest.json')
"{0}  {1:N1} MB  sha256 {2}" -f $zip, ((Get-Item $zip).Length / 1MB), $sha
