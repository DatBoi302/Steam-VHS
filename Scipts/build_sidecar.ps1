# Freeze the engine into Build\vhs_sidecar\ (onedir: no unpack-on-every-start delay). Run from the project root:  pwsh Scipts\build_sidecar.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
# excludes torch ... tensorflow: dev-only libraries a third-party package imports when present (they took the build from ~200 MB to 1.2 GB)
python -m PyInstaller --noconfirm --clean --onedir --name vhs_sidecar --distpath Build --workpath Build\work --specpath Build `
  --paths Scipts --hidden-import vhs_models --hidden-import constraints --hidden-import presets --hidden-import art_styles --hidden-import stickers --hidden-import onnxruntime --hidden-import wear_decals --collect-submodules engine --exclude-module tkinter --exclude-module matplotlib --exclude-module scipy --exclude-module pandas --exclude-module IPython --exclude-module pytest --exclude-module torch --exclude-module torchvision --exclude-module transformers --exclude-module polars --exclude-module pyarrow --exclude-module numba --exclude-module llvmlite --exclude-module sympy --exclude-module sklearn --exclude-module tensorflow `
  Scipts\vhs_sidecar.py
Copy-Item -Recurse -Force Resources\fonts Build\vhs_sidecar\fonts
New-Item -ItemType Directory -Force Build/vhs_sidecar/Models | Out-Null
# every model in the registry ships (owner, 2026-12-12: the models are part of the Stylizer, not optional downloads); the list comes from
# model_registry.MODELS so a new model ships without touching this script, and a missing file stops the build instead of shipping without it
$models = python -c "import sys; sys.path.insert(0, 'Scipts'); import model_registry as m; print('\n'.join(x.file for x in m.MODELS))"
foreach ($f in $models) { if (-not (Test-Path "Models/$f")) { throw "Model missing: Models/$f" }; Copy-Item -Force "Models/$f" Build/vhs_sidecar/Models/ }
New-Item -ItemType Directory -Force Build/vhs_sidecar/assets | Out-Null
Copy-Item -Force Assets/steam_mark.png Build/vhs_sidecar/assets/
Copy-Item -Recurse -Force Assets/glyphs Build/vhs_sidecar/assets/glyphs      # the pooled logos (Steam, VHS, Hi-Fi, Dolby, format marks): without them the frozen engine silently falls back and no longer matches the Python output
New-Item -ItemType Directory -Force Build/vhs_sidecar/resources | Out-Null
Copy-Item -Force Resources/presets.json, Resources/taglines.json Build/vhs_sidecar/resources/
Copy-Item -Recurse -Force Resources/studios Build/vhs_sidecar/resources/studios
Copy-Item -Recurse -Force Resources/wear Build/vhs_sidecar/resources/wear          # wear plates / sticker ghosts / tear masks (wear_decals.py; without them the frozen engine skips those layers)
# unused weight: opencv's ffmpeg (video only), Pillow avif/webp codecs
Get-ChildItem -Recurse Build/vhs_sidecar/_internal -Include 'opencv_videoio_ffmpeg*.dll','_avif*.pyd','_webp*.pyd' | Remove-Item -Force
"{0:N1} MB" -f ((Get-ChildItem Build\vhs_sidecar -Recurse | Measure-Object Length -Sum).Sum / 1MB)
Pop-Location
