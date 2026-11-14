# Wiring checklist - feature-complete integration into Game Page Enhancer (v2.0.0)

Work top to bottom. Every item says what "done" looks like. Reference: `API-REFERENCE.md` (fields), `CHANGES-v1-to-v2.md` (what is new), `INTEGRATION.md` (asset sources, SGDB policy), `PLUGIN-UX.md` (the UI), `plugin-ready/` (code), `preview-cards/` (UI images).

## A. Install the sidecar
- [ ] Copy the whole `vhs/` folder to `<Steam>/millennium/plugins/dev.hudock.gamepageenhancer/vhs/` (NOT under `resources/**`: that is compiled into the plugin). It must contain `vhs_sidecar.exe`, `_internal/`, `fonts/`, `assets/`, `Models/`, `resources/`. ~195 MB (94 MB zipped): ship it as a first-run download / unzip, not inside the plugin bundle.
- [ ] `vhs_sidecar.exe --version` prints `2.0.3`; `--options --result o.json` writes a JSON with `presets` and 27 `schema` controls.
- [ ] Run `examples/run_examples.ps1`: 6 jobs render, `sampled maxdiff 0` against `examples/expected/`. *Done = the exe works on this machine with no console flash.*

## B. Backend (Lua)
- [ ] Add `plugin-ready/vhs_cover.lua` next to `artwork.lua`; it uses your `run_hidden` and forward-slash paths. (Written against `artwork.lua`; **not executed inside Steam by the engine author** - verify the spawn.)
- [ ] RPCs in `rpc_functions.lua` (each returns `json.encode(...)`): `vhs_render(jobs_json)` -> results array; `vhs_progress()` -> `{done,total}` or null; `vhs_options()` -> the options table (call once, cache it in the frontend).
- [ ] Never block the UI on long batches: chunk to <= 12-24 jobs, poll `vhs_progress`. Millennium RPC is serial and caps at 8 MiB (a PNG is 0.6-1.2 MB, results carry only paths).
- [ ] Validate that every `capsule` / `out` / `assets.*` path is inside the plugin's own folders before sending (the sidecar trusts its caller). Put `VHS_MODELS_CACHE=<plugin>/vhs_tmp/model_cache` in the spawn environment if you can (default `%TEMP%/vhs_models_cache`).

## C. Data (frontend)
- [ ] `plugin-ready/steamMeta.ts` -> `frontend/`: store data -> `CoverMeta` (v2 changed the title split rule; the TS is updated and parity-tested: `bun run parity_test.ts` = 70 apps, 0 mismatches). *Done = The Elder Scrolls IV: Oblivion titles as `OBLIVION`, Kingdom Come: Deliverance stays whole.*
- [ ] Source picture: `artwork.ts fetchOfficial('capsule', realAppId)` -> file in `vhs_tmp/`.
- [ ] Optional assets (more of them = better covers): logo (user custom > SteamGridDB policy in INTEGRATION.md > Steam `logo.png`), hero (`library_hero` > SGDB), icon, studio avatar (studio slug helpers in `steamMeta.ts`). Pass paths in `job.assets`; omit what is missing.
- [ ] Taglines: real or absent (`taglines.json`); never invent.

## D. Jobs
- [ ] `seed` = real appid (stable per game); Re-roll = `appid + n`, store `n` per game. Store the result's `style` + the sidecar `--version` per applied cover.
- [ ] Gallery = ONE job with `variants: 8-12` (files `<out>_v1.png` ...) or one batch of jobs; never one process per cover.
- [ ] `meta_use` from the "Use metadata" master switch + per-item toggles (title is always printed).
- [ ] Presets -> `pool` with `plugin-ready/presets.ts` `poolFor(catalogue, {wear, style, busy})`; pinned fields -> `style`.
- [ ] Handle `ok:false` per job (bad path, unreadable image): show a retry, do not abort the batch.

## E. UI (see PLUGIN-UX.md, "v2: the three preset selectors")
- [ ] Three selectors, each with **All**: Wear (Pristine / Average / Poor), Style (33 families in 6 groups), Busy-ness (Clean / Balanced / Loaded). Values and labels come from `--options` -> `presets`; images from `preview-cards/manifest.json` (use `*.thumb.jpg` in lists, full files in the picker).
- [ ] Advanced fold-out generated from `--options` -> `schema` (27 controls; hide a control when none of the allowed families use it). Pins always beat the selectors.
- [ ] Gallery of 12, per cover: Apply, Re-roll, Lock look; "Surprise me" = all `All` + random seed.
- [ ] Per-game memory `{seed, n, style, assets, version, applied}`; Reset restores the original art (keep it before the first apply).
- [ ] Batch mode ("random cover for every game without custom art"): background job, progress bar from `progress.json`, undo.
- [ ] Optional: the 8 legacy bundles from `--presets` as "Quick looks".

## F. Apply
- [ ] `SteamClient.Apps.SetCustomArtworkForApp(appid, base64(png), 'png', 0)`; type 0 = vertical capsule. **Not exercised by the engine author** - test on a throwaway shortcut, including Reset.

## G. Acceptance (all should pass before release)
1. `examples/run_examples.ps1` -> all `maxdiff 0`.
2. Sidecar `--serve` or `--batch` with a deliberately wrong `capsule` path returns `ok:false` and still renders the other jobs.
3. Same job twice -> byte-identical PNG.
4. A job with `pool: {band:'poor'}` yields profile in {rental, basement, sunned} and `wear >= 1.1`; `pristine` yields wear <= 0.9.
5. 12-cover gallery of one game < 15 s on a 6-core PC; no console window appears.
6. Pixel check of the frozen exe against your own output is not needed: parity with the Python engine was verified (24 real jobs, maxdiff 0).

## H. Known limits (do not promise more in the UI)
- Capsule 600x900 only (hero / wide / logo artworks are a later round).
- Two capsules (Tetris Effect, Lethal Company) print their own title as well when an own-title family is *pinned*; unpinned they are never paired. Persona 5 Royal / Celeste lose a background face in narrow windows (accepted framing).
- ~10 % of games have no Steam logo: SGDB or a typeset title.
- Unsigned PyInstaller exes can trip antivirus heuristics (onedir helps; signing is the real fix).
- Python-only dev tools in `engine-source/` (preview, lint, bench, card renderer) are not needed by the plugin.

## I. Rebuilding the sidecar later
`pwsh Scipts/build_sidecar.ps1` (project root) -> `Build/vhs_sidecar/`; verify `python Scipts/exe_parity.py` prints `EXE PARITY OK` (frozen vs Python on 24 jobs, with `VHS_MODELS_CACHE=0` to exercise the models); then `python Scipts/make_delivery.py` refreshes this bundle.
