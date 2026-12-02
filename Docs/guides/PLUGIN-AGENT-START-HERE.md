# Plugin agent: start here

One page that points at everything. The three jobs: (1) rebuild the options menu, (2) get the engine module into the plugin, (3) offer the optional models. Details live in the linked files; this page says which to read and gives the rough steps.

## 0. What to read, in this order
| File | For |
|---|---|
| `PLUGIN-FLAGS-FULL.md` | **every `--flag`, env switch, job field, pool field, player control (id / group / label / kind / values / which cover types honour it), style field and enum.** Generated from the sidecar itself (`python Scipts/dev/plugin_flags.py`), so it matches the build. The menu is built from this. |
| `FLAGS-AND-CONTROLS.md` | the dated change log of every flag: what changed, what the plugin must do. Section 0, newest first. Read it for anything added since you last built. |
| `INTEGRATION.md` | the render flow for one game, the sidecar protocol, `steamMeta.ts`, SteamGridDB logo / hero policy |
| `MODELS-HANDOFF.md` | the model table (sizes, licences, fallbacks, switches) |
| `API-REFERENCE.md`, `PLUGIN-UX.md`, `WIRING-CHECKLIST.md` | job schema detail, UX intent, checklist |

## 1. Rebuild the options menu
1. Call `vhs_sidecar.exe --options --result options.json` at startup (cache by `version`). Build the menu from `controls.controls` (a list: `id`, `group`, `label`, `hint`, `kind`, `values`, `range`, `replaces`). Group by `group`. Kinds: `choice` (pick one of `values`), `preset` (Condition / Crowding), `range` (slider), `bool`, `multi` (checkbox list; `values_from` names the enum), `family` (cover type, one / several / any), `color`.
2. Grey out by cover type: `controls.by_family[family][control_id]` is `true` or a list of honoured values; absent = this control does nothing on that cover type.
3. Per game: write the job (without rendering) and call `--options --for-job job.json`. `for_job` says which controls / values are unavailable for THIS game and gives a plain-English `reason` (no logo, no hero, no clear character, dark art ...). Show it as the tooltip. It also reports `facts.models` (see section 3).
4. Send the player's choices as `job.controls = {control_id: value}`. The engine folds them into `pool` / `style` / `meta_use` / `cutout_model`; explicit `job.style` and `job.pool` win. Unknown ids come back in `controls_unknown`.
5. Things added recently that need UI: **`invented_marks`** (bool, group Stickers: "Made-up marks": off by default; add-on flavour that the game's data does not support, such as price tags, edition seals, "rental only" stamps, the peeling RENTAL / DUE BACK sticker, holograms); `sticker_count`, `crowding`, `condition`, `wear_amount`, `tape_notch`. Do NOT send placeholder metadata (an "Unknown Studio" developer, invented ratings): send only real store data; empty fields are fine.
6. Determinism: `seed` = the real appid. Same game, same options, same cover. Re-roll = `appid + n`. Store the returned `style` per game to reproduce a cover exactly after engine updates.

## 2. Get the module into the plugin (rough notes)
**What the module is:** `Build/vhs_sidecar/` (onedir PyInstaller build, ~259 MB on disk, ~129 MB zipped (engine 3.0.0, build of 2026-11-30: `vhs_sidecar-3.0.0.zip`, 135 530 601 bytes, sha256 `3eab307ecd00a5f8f1755ecd1619040cffd2585f16768694ab965ea75ecaf4d4`; `Build/release/manifest.json` carries the same)): `vhs_sidecar.exe`, `_internal/`, `fonts/`, `Models/` (the bundled models), `assets/`, `resources/`. It is NOT part of the plugin's `resources/**` (compiled into the plugin on every build).
**Where it lives at runtime:** `<Steam>\millennium\plugins\dev.hudock.gamepageenhancer\vhs\` (`vhs\vhs_sidecar.exe`). Keep the user's `vhs\resources\studios` and `cards*` across updates.

Build it (dev machine, project root):
```
pwsh Scipts\build_sidecar.ps1                 # -> Build\vhs_sidecar\
python Scipts\exe_parity.py                   # the frozen exe must render the same as the source engine
pwsh Scipts\dev\install_to_steam.ps1 [-WithDevModels]   # dev install into the Steam plugin folder
pwsh Scipts\dev\package_release.ps1           # -> Build\release\vhs_sidecar-<version>.zip + .sha256 + manifest.json
```
Plugin first-run download / update (what to implement):
1. **Host (settled 2026-12-01): GitHub Releases of the public repo `DatBoi302/Steam-VHS`, no login needed.** Release `v3.0.0` carries three assets, verified by an anonymous download (size and sha256 match):
   - manifest (always the newest release): `https://github.com/DatBoi302/Steam-VHS/releases/latest/download/manifest.json`
   - zip, pinned: `https://github.com/DatBoi302/Steam-VHS/releases/download/v3.0.0/vhs_sidecar-3.0.0.zip`
   - zip for any version: `https://github.com/DatBoi302/Steam-VHS/releases/download/v<version>/<manifest.file>` (tag = `v` + `manifest.version`).
   `manifest.json` has `version`, `file`, `size`, `sha256` (no URL field: build the zip URL from the pattern above). A new build is a new release (`Scipts/dev/package_release.ps1`, then `gh release create v<version> <zip> manifest.json`); `latest` then moves on its own.
2. Fetch `manifest.json` (version, file, size, sha256). If the installed `vhs_sidecar.exe --version` differs, download the zip to a temp file, verify size + sha256, stop any running `vhs_sidecar.exe`, unzip over `vhs\` keeping `vhs\resources\studios` and `cards*`, run `--version` to confirm. Keep one previous copy for rollback (`vhs.bak`), as `install_to_steam.ps1` does.
3. Render through the Lua side: `vhs_sidecar.exe --batch jobs.json --result results.json --progress progress.json` (hidden process, one per batch; poll `progress.json`; never block the serial RPC on a large batch). Protocol and job fields: `PLUGIN-FLAGS-FULL.md` sections 1 to 4, flow: `INTEGRATION.md`.

## 3. Optional models (rough notes)
Bundled in the zip (no download): face detector, text detector, U-2-Netp cut-out, MI-GAN fill, Depth Anything v2 small (quantised). Optional downloads, save into `<plugin data>/Models/` (or `vhs\Models\`) and point the sidecar at the folder with env `VHS_MODELS` if it is not beside the exe. Verify size AND sha256 after download; resume a partial download rather than restart; allow delete.

| File | Size (bytes) | What it adds | Direct URL | SHA-256 |
|---|---|---|---|---|
| `lama_fp32.onnx` | 208 044 816 | better title paint-out on large holes (`job.fill_model` auto / lama / migan) | `https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx` | `1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6` |
| `birefnet_lite_fp16.onnx` | 114 538 221 | the "Best (slow)" character cut-out, control `cutout_quality = best`, about 10 s more per cover | `https://huggingface.co/onnx-community/BiRefNet_lite-ONNX/resolve/main/onnx/model_fp16.onnx` (save it as `birefnet_lite_fp16.onnx`) | `d39b897ceb16ae654c1731f3dba0cf9b368d9cae74b5a57459b455cc8bfec402` |

(Both URLs were checked on 2026-11-29 and the sizes match the files the engine was tuned with. `depth_anything_v2_small_q.onnx`, 27 258 801 bytes, sha256 `fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d`, ships inside the zip; its source is `https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model_quantized.onnx` if it is ever moved out of the zip.)

After every download or delete: call `--options --for-job job.json` again. `facts.models` lists what is live; the Best cut-out control and the LaMa fill report `available: false` with a reason until the file is present. A missing model is never an error: the engine takes a documented fallback and lists it in `used.fallbacks`. Licences: LaMa Apache-2.0, BiRefNet MIT, Depth Anything v2 small Apache-2.0 (details in `MODELS-HANDOFF.md`).

## 4. Keep it current
Whenever a flag, control or style field changes: update `FLAGS-AND-CONTROLS.md` (dated row), then run `python Scipts/dev/plugin_flags.py` and commit the regenerated `PLUGIN-FLAGS-FULL.md` in the same change.
