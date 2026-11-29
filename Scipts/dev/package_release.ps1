# Package the frozen sidecar for the plugin's first-run download:  pwsh Scipts\dev\package_release.ps1   (from the project root, after build_sidecar.ps1 + exe_parity.py)
# -> Build\release\vhs_sidecar-<version>.zip, the same name + .sha256, and manifest.json {version, file, size, sha256}. The user's resources\studios and cards* are NOT in the zip (the plugin keeps them).
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$build = Join-Path $root 'Build\vhs_sidecar'
$exe = Join-Path $build 'vhs_sidecar.exe'
if (-not (Test-Path $exe)) { throw "No build at $build (run Scipts\build_sidecar.ps1)" }
$ver = (& $exe --version | Out-String).Trim().Trim('"')
$out = Join-Path $root 'Build\release'; New-Item -ItemType Directory -Force $out | Out-Null
$zip = Join-Path $out ("vhs_sidecar-$ver.zip")
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $build '*') -DestinationPath $zip -CompressionLevel Optimal
$sha = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
Set-Content -Path ($zip + '.sha256') -Value "$sha  $(Split-Path $zip -Leaf)"
$man = [ordered]@{ version = $ver; file = (Split-Path $zip -Leaf); size = (Get-Item $zip).Length; sha256 = $sha }
$man | ConvertTo-Json | Set-Content -Path (Join-Path $out 'manifest.json')
"{0}  {1:N1} MB  sha256 {2}" -f $zip, ((Get-Item $zip).Length / 1MB), $sha
