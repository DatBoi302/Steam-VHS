# Tools map (Artworks VHS Stylizer)

Commands are PowerShell 7, run from the project root. The scripts folder is spelled `Scipts`. Rules first: `AGENTS.md`.

Full, self-updating list of every script with its one-line purpose (this file covers usage and what that list omits):

```powershell
python Scipts/dev/lab.py tools [filter]
```

## Most used

| Need | Command |
|---|---|
| Render one cover | `python Scipts/dev/lab.py render <game> [--seed N]` |
| Why does it look like that | `python Scipts/dev/lab.py why <game> --seed N [--full]` |
| A/B a constant | `python Scipts/dev/lab.py ab <game> --set wear.NAME=A,B` |
| Explain one cover (boxes, zooms, decisions) | `python Scipts/dev/inspect_cover.py --appid N` |
| Fresh games, full-size covers | `python Scipts/dev/live_trio.py --games 3 --gens 4` |
| Tests before and after a refactor | `python -m pytest Scipts/tests -q -m "not slow"` |
| Pixel parity | `python Scipts/dev/lab.py parity` (`--save` after a deliberate look change) |
| Regenerate code-derived docs | `python Scipts/dev/lab.py docs [--check]` |
| Freeze the sidecar | `pwsh Scipts\build_sidecar.ps1` |
| Put that build into Steam | `pwsh Scipts\dev\install_to_steam.ps1` |

`<game>` = a `new8` key (e.g. `Cuphead`), a corpus appid (`620`) or a `ref55` key.

## Look closely (render and judge)

| Tool | Command | When |
|---|---|---|
| `dev/lab.py` | `render` / `why` / `ab` / `sweep [--seeds 7,19,41]` / `consts [filter]`; `--style field=value`, `--set module.NAME=value`, `--crop x0,y0,x1,y1`, `--zoom Z`, `--out F` | default entry point |
| `dev/inspect_cover.py` | `--appid N \| --ref NAME \| --job FILE [--seed S] [--family F]` -> `Review/inspect/<name>/` | locate a print problem before touching code |
| `dev/probe.py` | `--appid N --family F [--labels a,b] [--profile P] [--seeds 1,2,3] [--name X]` | does a fix hold across seeds |
| `dev/live_sample.py` | `[--n N] [--variants V]` (uses the real Steam library) | critique loop on real games |
| `dev/live_trio.py` | `[--games 3] [--gens 4] [--roll 7] [--run NAME]` | unseen games only |
| `dev/edge_zoom.py` | `[--set wear_decals.EDGE_HALO=.1 ...] [--name X]` | worn-edge look |

## Review sheets

Run as `python Scipts/<name>.py`. Most write under `Build/preview/` or to the `out` argument.

| Tool | Arguments | Shows |
|---|---|---|
| `preview.py` | `[--only ID ...] [--variants N] [--seed-offset N] [--style JSON] [--cols N] [--scale S] [--out F]` | cheap contact sheet |
| `corpus.py` | `[--only ID ...] [--per-sheet 4] [--seed-offset N] [--workers N] [--out DIR]` | capsule corpus |
| `ref55.py` | `[--family F] [--only NAME ...] [--per-sheet 4] [--out DIR]` | reference vs ours |
| `ref_view.py` | `NAME ... [--style JSON] [--depth] [--seed N] [--scale S] [--out F]` | 1-2 covers close up |
| `review_sheet.py` | `items.json out.jpg [--cols 5] [--scale .6]` | captioned sheet for the owner |
| `gallery.py` | `Game N` | N seeds of one game |
| `full_sheet.py` | `out.jpg seed Game[:family] ...` | full-resolution 3-up |
| `spine_sheet.py` | `out.jpg seed Game[:family\|@seed] ...` | spines side by side |
| `title_zoom.py` | `Game seed,seed out.png [x0,y0,x1,y1] ...` | title crops |
| `family_sheet.py` | `[seed]` | one per family |
| `family_sweep.py` | `seed [per_row] [fam_per_sheet] [scale]` | every family, 4 games |
| `stress_sheet.py` | `[seed_offset] [per_sheet] [scale]` | new8 games, auto family |
| `decal_sheet.py` | `out.jpg [Game] [seed]` | every damage kind |
| `decal_close.py` | `out.jpg KIND [Game:seed ...]` | one damage kind, cropped |
| `cutout_sheet.py` | `[--games A,B] [--per 1] [--seed 3] [--out F]` | cut-out notch types |
| `depth_sheet.py`, `extend_sheet.py` | `[--games ...] [--out F]` plus `--effects` / `--modes` | depth effects / edge extension |
| `lintview.py` | `appid:seed ... [--scale .6] [--out F]` | what the lint sees |
| `artscan.py` | `[--only ID ...] [--out F] [--no-depth] [--cache]` | baked text, subject, faces |

## Experiments, wear and measurement

| Tool | Arguments | Use |
|---|---|---|
| `wear_ab.py` | `out_prefix PROFILE WEAR N [Game ...]` | same design, wear off/on |
| `wear_lab.py` | `out.jpg pristine\|average\|poor\|none N [Game ...]` | what a wear preset produces |
| `fade_regress.py` | `out.tsv PROFILE WEAR PART NPARTS [seeds_per_game]` | sun-fade regression |
| `tide_spine_ab.py` | `out.jpg [Game] [N]` | tide on the spine |
| `model_lab.py` | `capture seed Game[:family] ...` then `fill Game[:family] ...` | compare inpaint fills |
| `bench.py` | `[--only ID] [--profile] [--save DIR] [--compare DIR --tol T] [--workers N]` | timing and pixel parity |
| `lprof.py` | `fn_name ... [--only ID ...]` | line profile |
| `symbol_audit.py` | `--static` or `--sweep natural\|family\|emblem --seeds N` | duplicate symbols |
| `lintrun.py` | `[--only ID] [--variants N] [--focus ...] [--show] [--workers N]` | corpus lint |
| `dev/ad_ab.py` | `--before engine.NAME=value ... [--seeds 0,1,2] [--max 12] [--out F]` | art-director before/after |
| `dev/ad_odds.py` | `save out.json [--seeds 40]`, `compare old.json new.json [--md F]`, `pins [--seeds N]` | dice odds unchanged |
| `dev/marks_census.py` | `[--seeds 0,1] [--out F]` | planned vs printed face marks |

## Audits (`Scipts/audit/`, output in `Build/audit/`; docstrings still say `Build/rm2`)

| Tool | Command | Measures |
|---|---|---|
| `applic_sweep.py` | `python Scipts/audit/applic_sweep.py [--games ID ...] [--workers 6]` | which control applies to which family |
| `asset_sweep.py` | `python Scipts/audit/asset_sweep.py [--workers 6]` | which assets each family uses |
| `dep_sweep.py` | `python Scipts/audit/dep_sweep.py [--workers 6]` | control dependencies |
| `crop_sheet.py`, `twins_sheet.py` | no arguments | crop sheet; near-twin families |

## Prototypes (`Scipts/dev/proto/`, probes and runtime patches only)

| Tool | Arguments | Question |
|---|---|---|
| `mark_heat.py` | `TAG [patch_module]` | where face marks land (hard-codes the repo path) |
| `mark_catalogue.py` | `HEAT_JSON RENDER_DIR OUT_PNG` | every mark kind, sorted |
| `compare_marks.py` | `DIR BEFORE AFTER OUT_PNG TITLE QUESTION [MAX]` | what a placement change moved |
| `cutout_probe.py` | none | why a capsule fails the cut-out gate |
| `erase_probe.py` | `APPID [max_hole]` | baked title paint-out |
| `plate_probe.py` | `APPID` | flat plate behind a title |
| `rating_probe.py` | `[APPID ...]` | baked age-rating box detection |
| `logo_plates_probe.py` | `APPID` | what logo plates keep |
| `horror_fonts.py` | `[--appid N] [--seed N] [--fonts a,b]` | horror title faces |
| `natural_marks.py` | patch module for `mark_heat.py` | hand-applied sticker placement |

## Tests and parity

| Tool | Command | When |
|---|---|---|
| pytest, fast | `python -m pytest Scipts/tests -q -m "not slow"` | contract, determinism, invariants |
| pytest, slow | `python -m pytest Scipts/tests -q -m slow` | every family smoke test |
| `tests/make_contract.py` | `python Scipts/tests/make_contract.py` | only after a deliberate interface change; review the diff |
| `rebaseline.py` | `python Scipts/rebaseline.py [--check]` | without `--check` it overwrites the baseline |
| `exe_parity.py` | `python Scipts/exe_parity.py [--exe PATH] [--n 12]` | frozen exe equals Python |

## Docs and asset generators (`python Scipts/<name>.py`)

| Tool | Writes |
|---|---|
| `dev/lab.py docs` (runs `dev/engine_map.py`) | `ENGINE-MAP.md`, `PIPELINE.md` section A, style table in `FLAGS-AND-CONTROLS.md`, others |
| `dev/plugin_flags.py` | `Docs/guides/PLUGIN-FLAGS-FULL.md` (run after any flag change; `lab.py docs` does not) |
| `dev/ad_process_map.py [--seeds ..] [--out F]` | `Docs/guides/AD-PROCESS-MAP.svg` |
| `make_api_doc.py` | `Docs/guides/API-REFERENCE.md` |
| `make_variable_registry.py` | `Docs/guides/VARIABLES-REGISTRY.md` |
| `make_data_table.py [--workers N]` | which metadata changes each family |
| `make_preview_cards.py [--only ..] [--force] [--out DIR]` | plugin preview cards under `Delivery/` |
| `make_option_cards.py [--only ..] [--workers N]` | Tune tab option cards |
| `make_delivery.py [--skip-exe] [--skip-examples]` | `Delivery/VHS-Cover-Generator/` hand-off bundle |
| `build_glyphs.py [--src DIR]`, `build_glyphs_extra.py` | glyph pool |
| `make_tear_plates.py`, `make_wear_plates.py` | wear textures (run once, commit the PNGs) |
| `sgdb_catalog.py [--per N] [--sheet-dir DIR]` | catalogue of the SGDB reference pack |
| `fetch_ref55.py`, `steam_meta.py APPID ... [--cache DIR]`, `sgdb_assets.py APPID ...`, `game_assets.py --names ...`, `depth_fx.py --cache` | fill `Docs/Corpus` caches |

Importable modules (engine, `wear_decals`, `vhs_models`, `presets`, `controls`, ...) are not tools: see `Docs/guides/ENGINE-MAP.md`.

## Sidecar CLI (`Scipts/vhs_sidecar.py`, same for the frozen exe)

`--version` | `--presets` | `--options [--for-job F]` | `--job F [--result P]` | `--batch F [--workers N] [--progress P]` | `--serve` (JSON lines on stdin, `{"cmd":"quit"}` ends).
Flags and env switches: `Docs/guides/FLAGS-AND-CONTROLS.md`.

## Build, install, release

| Tool | Command | Notes |
|---|---|---|
| `build_sidecar.ps1` | `pwsh Scipts\build_sidecar.ps1` | onedir build into `Build\vhs_sidecar\` |
| `dev/install_to_steam.ps1` | `pwsh Scipts\dev\install_to_steam.ps1 [-Build DIR] [-WithDevModels]` | CHANGES the installed Stylizer; stops a running sidecar; keeps `vhs.keep` / `vhs.bak` |
| `dev/package_release.ps1` | `pwsh Scipts\dev\package_release.ps1 [-Cards DIR]` | zip + sha256 + manifest in `Build\release\`; run after build and `exe_parity.py`; cards come from the plugin repo's `Docs\tools\vhs-package\make_cards.py` |

## Plugin side and live UI tools

| Tool | Command | State |
|---|---|---|
| `dump_meta_parity.py` + `Plugin-Ready/parity_test.ts` | `python Scipts/dump_meta_parity.py` then `bun run Plugin-Ready/parity_test.ts` | BROKEN path: the dump writes to `Delivery/.../plugin-ready/` (folder absent now), the test reads `Plugin-Ready/py_dump.json` |
| `Plugin-Ready/` (`coverClient.ts`, `steamMeta.ts`, `vhs_cover.lua`) | hand-off samples | likely stale; the live integration is in the plugin repo |

Live window testing and CDP tools are in the plugin repo's `Docs/Tools.md`. Its `Docs/tools/vhs-mockup/css_to_plugin.py` is stale: running it would undo hand edits to `studioV2Css.ts`.

## Old copies (do not run or edit)

- `Skill/worn-retro-print/assets/reference-implementation/`: frozen 2026-11-06 copy of the old monolith and tools.
- `Docs/history/vhs_engine-monolith-2026-11-23.py`, `Scipts/_archive/`, `Scipts/dev/archive/`: superseded one-offs.
