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
Copy-Item -Force Models/face_detection_yunet_2023mar.onnx, Models/text_det_ppocrv4.onnx, Models/migan_pipeline_v2.onnx, Models/u2netp.onnx, Models/depth_anything_v2_small_q.onnx Build/vhs_sidecar/Models/      # YuNet faces (0.23 MB) + PP-OCR text detector (4.7 MB, OpenCV dnn): crops / stickers avoid faces and baked titles. Depth models stay dev-time.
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
