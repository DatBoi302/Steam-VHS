# Flags, sidecar CLI, job format, controls, env switches, models (engine 3.0.0)

The one reference for everything a caller can switch. Authoritative sources, in order: `vhs_sidecar.exe --options` (what the UI is built from), the docstring of `Scipts/vhs_sidecar.py`, `Scipts/controls.py` (player controls), `STYLE_SCHEMA` in `Scipts/vhs_engine.py`. If this file and `--options` disagree, `--options` wins: fix this file.
Older / longer material: `API-REFERENCE.md` (v2, generated), `INTEGRATION.md`, `PLUGIN-UX.md`, `FableLog-v3-rounds1-4.txt` (the v3 round 1-4 reasoning, Fable's own words), plugin-side contract `Game Page Enhancer/Docs/Stylizer-Contract.md`.

## 1. Sidecar CLI (`vhs_sidecar.exe`, or `python Scipts/vhs_sidecar.py`)
No network, no console window, no Python needed when frozen. `--result PATH` also writes the output atomically to a file (a Lua caller that cannot capture stdout reads it).

| Command | Does |
|---|---|
| `--version` | prints `3.0.0` (the plugin stores it) |
| `--options [--result o.json]` | JSON: families, profiles, labels, frames, spines, bands, grounds, stripes, wrap_modes, emblems, size, spine_styles, grades, lockups, emblem_srcs, layouts, logo_modes, art_sources, family_weights, `schema` (STYLE_SCHEMA, measured per family), `controls` (v3 player controls + `by_family` + `cutout_best_installed`), `presets` |
| `--options --for-job job.json` | the same plus `for_job`: what THIS game can do, no rendering, a few hundred ms. Per control `{available, reason, values:{v:{available, reason}}}`, per family a reason string when it does not suit the picture, and `facts` (assets present, store data present, models present). The UI greys out by this and never guesses |
| `--presets` | contents of `Resources/presets.json` (old UI presets) |
| `--job job.json [--result r.json]` | one job; result on stdout (+ file). Exit 0 on ok, 1 on a failed job |
| `--batch jobs.json --result r.json [--progress p.json] [--workers N]` | many jobs in a process pool. `jobs.json` = `[job, ...]`, `results.json` = `[result, ...]` in job order. `p.json` = `{"done":n,"total":N}` rewritten after every job (poll it). Workers: default `min(cpu-1, 6)`, 1 for fewer than 3 jobs, `--workers 1` = serial. Stdout: `{"done","failed"}` |
| `--serve` | JSON-lines on stdin (one job per line), one result line per job on stdout; first line `{"ready":true,"version":..}`; ends on EOF or `{"cmd":"quit"}` |
| (no known flag) | prints the docstring, exit 2 |

The plugin's backend (`Plugin-Ready/vhs_cover.lua`) uses `--batch ... --result ... --progress ...`; the plugin UI reads `--options`. The plugin does NOT yet read `controls` / `for_job` or send `job.controls` (it reads `schema`); that is the main wiring left for the plugin agent.

## 2. Job (input)
```
{ "id": "<echoed back>", "capsule": "C:/x/capsule.jpg", "out": "C:/x/out.png",
  "meta": { title, subtitle, dev, publisher, year, tags[], all_tags[], badge, slogan, rating, score "89|CRITIC SCORE", catno, runtime, emblem, appid },
  "seed": 123,                       // default = meta.appid; same inputs + seed = same pixels
  "assets": { hero, logo, icon, studio_avatar, studio_logo, depth },   // file paths, all optional
  "scan": { "title": [[x0,y0,x1,y1], ...] },   // optional baked-title boxes, 0..1 of the capsule; the engine finds them itself when absent
  "style": "auto" | { ...Style fields, partial is fine },
  "pool": { families[], profiles[], wear[lo,hi], band, busy, labels[], labels_max, frames[], lock{} },   // steers the art director
  "controls": { "<control id>": value, ... },  // v3 player controls (section 4); explicit style / pool entries win over controls
  "meta_use": ["title","developer",...],       // which store data may be printed; omitted = all
  "cutout_model": "standard" | "best",         // normally set through controls.cutout_quality
  "variants": 12 }                              // N covers, seeds seed..seed+N-1, outputs out_v1.png ...
```
Rules: the cover is made from the capsule; `assets.hero` is used only when `style.art_source = "hero"`. A supplied logo is the title unless `style.logo_title = false`. A family named in `style.family` (or a one-entry `pool.families`) is ALWAYS printed as itself (`pin`): the engine never swaps it; where it cannot honour it, it says so in `used.fallbacks`. The capsule is resized to 600x900 when it is another size.

### Style fields (`style`)
Fields: `family` (auto or one of 34), `profile` (mint rental sunned basement sealed), `wear` (default 1.3; control range .3-2.5), `frame` (black cream), `spine`, `band` (auto tape bleed), `labels[]`, `board`, `wrap_mode` (overlay extend), `serif`, `spine_tone`, `mirror`, `layout` (frame full), `art_source` (capsule hero), `logo_title`, `overprint_layout`, `strip`, `studio_style`, `spine_hue`, `frame_style`, `spine_style` (black art glass), `spine_match`, `art_fx` (plain gradmap posterize riso pop stencil engrave comic ...), `grade` (natural film dusk matte vivid ...), `lockup` (plain tagline studio plate), `emblem_src` (auto icon subject monogram), `spine_thumb`, `motif`, `round_window`, `logo_mode` (auto orig mono accent duo), `ground`, `stripes` (+ `art`), `grid`, `accent` [r,g,b], `invert`, `tear`, `corners`, `read_down`, `duo`, `cutout`, `depth_fx`, `pixel_size` (fine small medium large huge), `pixel_palette` (art pico8 c64 gameboy), `grind_fx` (faint light standard heavy), `busy`. Which fields do anything on which family is measured in `--options` -> `schema`.
Families (34): grindhouse poster budget retro euro kids horror obi wrap ribbon bars grid80 sunset layered cutposter atari frostlabel noirpanel dotmatrix pixelart collector rental colorspine noir sleeve paperprint overprint tsrposter memphis brandblock arcs gigposter paperback typecard.

## 3. Result (output)
`{"id","ok":true,"out","ms","style":{...style actually used...},"used":{...},"lint":[...]}` or `{"id","ok":false,"error","trace"}`.
`used`: `given` (which assets were supplied), `family`, `family_requested`, `family_swapped`, `logo` (`real` / `typeset` / `not supplied`), `logo_panels`, `hero` (`real` / `capsule` / `not chosen` / `not supplied`), `emblem`, `subject` (`depth` / `hq` / `saliency` / `partial` / `none`), `assets_present`, and **`fallbacks`** (which models are installed is in `--options --for-job` -> `for_job.facts.models`) = `[{what, asked, did, why}]`= `[{what, asked, did, why}]`: every place the engine could not do what was asked. Show these to the user; nothing is silent. `lint` = what the layout lint found (`[]` = clean).

## 4. Player controls (`controls.py`, 32 controls; `job.controls = {id: value}`)
One control = one difference a person can see; each maps to engine fields (the `replaces` column) or `pool.x` / `job.x`. `--options` -> `controls.by_family` says which controls and values do anything on which family; `for_job` says what this game can do.

| Group | Control id (kind) -> replaces |
|---|---|
| Cover | `cover_type` (family: one type, a group, or any) -> family; `variety` (director / flat = even odds) -> pool.curve |
| Condition | `condition` (preset: pristine average poor) -> pool band; `wear_amount` (range .3-2.5) -> wear |
| Stickers | `crowding` (preset: clean balanced ...); `sticker_count` (range 0-5); `stickers` (multi of rental burst new rating emblem score tape) |
| Title | `title` (logo / text) -> logo_title; `logo_colour` (original one accent two) -> logo_mode; `print_around_logo` (plain tagline studio plate) -> lockup |
| Artwork | `artwork_source` (capsule / hero) -> art_source; `artwork_look` (plain gradmap posterize riso pop ...) -> art_fx; `colour_grade` -> grade; `cutout_quality` (standard / best; only cutposter atari layered noirpanel) -> job.cutout_model; `grind_strength` (faint light standard heavy) -> grind_fx |
| Layout | `picture_size` (inset full round) -> band / layout / round_window / wrap_mode; `picture_strip` -> strip; `design` (numeral fan ring) -> motif; `pixel_size`; `pixel_palette`; `border` (black cream) -> frame; `picture_frame` (gold double rounded ornate none) -> frame_style; `tape_notch` (none face spine) -> cutout; `flip` -> mirror |
| Spine | `spine` (follow contrast dark artwork frosted ...) -> spine_style / spine; `spine_hue` (deep soft sky); `spine_picture` -> spine_thumb; `spine_emblem` (auto icon character letter) -> emblem_src |
| Colours | `background` -> ground; `stripes`; `accent` (colour) |
| Data | `data` (multi: which store data may be printed) -> job.meta_use |

## 5. Environment switches
Engine behaviour (all optional; defaults shown):
| Variable | Default | Effect |
|---|---|---|
| `VHS_CUTOUT` | `standard` | `best` = optional BiRefNet cut-out (about 10-13 s extra per cover); a job's `cutout_model` overrides |
| `VHS_DEPTHMODEL` | `1` | `0` = do not use `Models/depth_anything_v2_small_q.onnx` even when present (A/B) |
| `VHS_INPAINT` | `1` | `0` = never paint baked titles out (family swap / crop fallback only) |
| `VHS_SUBJECT` | `1` | `0` = no subject (cut-out) model steering crops |
| `VHS_FOCUS` | `1` | `0` = lint only, no face / title avoidance (A/B) |
| `VHS_TITLE_DETECT` | `1` | `0` = do not find baked titles in-engine (a job's `scan.title` still works) |
| `VHS_RENTAL_STICKER` | `1` | `0` = no peeling rental sticker |
| `VHS_EXACT_BLEED` / `VHS_EXACT_TEX` | `.35` / `1.0` | how much of the art look's colour / texture reaches a baked title whose exact glyph mask is known |
| `VHS_EXACT_SOFT` / `VHS_EXACT_KEEP` | `.6` / `1.0` | feather (px) and keep strength of that exact mask |
| `VHS_STENCIL_LOCAL` | `.4` | share of the stencil look's tone judged locally (0 = old global thresholds) |
Locations / performance: `VHS_RES_DIR` (resources: studios, presets.json, taglines), `VHS_ASSET_DIR` (steam mark, glyphs), `VHS_FONT_DIR` (fonts), `VHS_MODELS` (model folder, default `Models/`), `VHS_MODELS_THREADS` (default `min(4, cpus)`; fixed for determinism), `VHS_MODELS_CACHE` (title-fill cache dir, default `%TEMP%/vhs_models_cache`; `0` disables; 14-day prune, 600 entries), `VHS_SCAN_CACHE` (baked-title box cache).
Dev / test only: `VHS_LINT_FAMILY` (force one family corpus-wide), `VHS_LINT_LABELS`, `VHS_OCRSCAN=1` (feed the RapidOCR cache instead of the in-engine detector), `VHS_DEPTH=1` (bench uses cached depth maps), `VHS_DELIVERY_DIR` (where `make_delivery.py` / `make_preview_cards.py` write), `SGDB_API_KEY` / `SGDB_KEY` (SteamGridDB, corpus fetch scripts only).
Cache note: the title paint-out is cached on disk; a change to fill code must bump the key in `vhs_models._with_cache` or the old result shows.

## 6. Models (`Models/`, git-ignored; every one is optional except where noted: a missing model is a `fallbacks` note, never a crash)
| File | Size | Used for | Shipped |
|---|---|---|---|
| `face_detection_yunet_2023mar.onnx` | 0.23 MB | faces (avoid covering them, protect in crops) | yes |
| `text_det_ppocrv4.onnx` | 4.7 MB | baked-title boxes and glyph mask | yes |
| `migan_pipeline_v2.onnx` | 28 MB | painting a baked title out (MI-GAN) | yes |
| `u2netp.onnx` | 4.6 MB | standard subject cut-out | yes |
| `depth_anything_v2_small_q.onnx` | 27 MB | whole-figure cut-out and layering (`used.subject = depth`) | optional; the exe build must copy it (`build_sidecar.ps1`); int8 loading in the frozen build is untested |
| `birefnet_lite_fp16.onnx` | 115 MB | best cut-out (`cutout_quality = best`, `used.subject = hq`); not always better (loses Hades' legs under the title) | optional download; absent = a note and the standard path |
`Models/README.md` has sources; rejected candidates are in `Models/_candidates/` and `Docs/research/MODELS-TRIED-AND-DELETED.md`.

## 7. Developer tools (`Scipts/`, run from the project root)
| Tool | Use |
|---|---|
| `full_sheet.py out.jpg seed Game[:family[:opt=val]] ...` | full-size sheet (new8 corpus keys like `HollowKnight`); the daily driver |
| `stress_sheet.py <seed>` | 42 games, auto family -> `Docs/Reviews/v3-round8/stress/`; prints `ERRORS []` |
| `spine_sheet.py out.jpg seed Game[@seed][:family]` / `family_sweep.py <seed>` / `family_sheet.py` / `title_zoom.py` | spines, every family x games, one family, title close-ups |
| `review_sheet.py items.json out.jpg --cols N --scale S` | contact sheet from an items file (`src` = ref corp new ...) |
| `rebaseline.py` / `rebaseline.py --check` | save parity baselines after a deliberate look change / verify (run `--check` ALONE; it prints `PARITY OK`; tolerance 1) |
| `bench.py [--only IDS] [--seed-offset N] [--profile] [--save] [--compare DIR] [--tol T] [--workers N]` | timing and parity |
| `lintrun.py [--only IDS] [--variants N] [--seed-offset N] [--focus 0] [--labels] [--no-scan] [--ocr] [--show N] [--workers N]` | layout lint over the corpus |
| `preview.py`, `make_preview_cards.py`, `make_option_cards.py`, `make_data_table.py`, `make_api_doc.py`, `make_delivery.py` | preview cards and the delivery bundle (v2: not yet refreshed for v3) |
| `build_sidecar.ps1` then `exe_parity.py [--exe PATH --n N]` | freeze the exe, then prove 0 px diff against Python (`EXE PARITY OK`); only on the owner's go |
| `new8.py`, `sgdb_assets.py`, `ref55.py`, `fetch_ref55.py`, `game_assets.py` | fetch corpus capsules / heroes / logos (needs `SGDB_API_KEY`) |
| `artscan.py --cache` | write baked-title scans `Docs/Corpus/scan/<id>.json` (corpus only) |
| `steam_meta.py` (and `Plugin-Ready/steamMeta.ts`, kept in step) | Steam store data -> job `meta` |

## 8. The "Fable go-between" (v2) check
Checked 2026-11-16: the plugin reaches the engine only through the sidecar CLI above (`--version`, `--options`, `--batch`/`--job`); the v3 additions (`--options --for-job`, `used.fallbacks`, `job.controls`, `job.cutout_model`, `job.meta_use`, `style.art_source`) were added by Fable in v3 rounds 1-4 (see the FableLog). The original v2 "--XYZ flags" log has not been supplied to this agent; nothing in the code contradicts the list above, but if the owner has flags in mind that are not in section 1, they do not exist in the engine.
Open plugin work: read `controls` / `for_job`, send `job.controls`, show `used.fallbacks`, add a `pixelart` preview card, refresh Delivery for v3.
