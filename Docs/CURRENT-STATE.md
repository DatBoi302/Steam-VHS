# Current state (engine v3.0.0 in source, exe still v2.0.3; refreshed 2026-11-16)

**Live work files:** `ToDo-WearAndModels.md` (current focuses), `../AGENTS.md` (project rules: flag ledger, optional models), `../.agents/handoff.md` (state + next), `Round12-Checklist.md` (pass log, owner rules), `Issues.md` (open bugs), `ToDo.md` (the critique loop), `v3-ToDo.md` (v3 plan). The "v2" sections below still describe the shipped engine accurately except where marked v3.

Start here. Everything else in `Docs/` is either a guide for one topic (`guides/`), research that led to a decision (`research/`), or history (`history/`).

## What this is
A deterministic Python engine that turns a Steam library capsule (600x900) + store metadata into a worn VHS-sleeve cover (600x900 PNG). Same inputs + seed (default = appid) = same pixels. It ships to the Game Page Enhancer Millennium plugin (`D:\Code Projects\Steam Plugins\Game Page Enhancer`) as a frozen one-folder exe (`vhs_sidecar`, see `guides/INTEGRATION.md`); the plugin never imports Python.

## Layout
| Folder | What |
|---|---|
| `Scipts/` | all code (folder name is the original typo - kept, paths depend on it). Shipped modules: `vhs_engine.py` (everything visual), `vhs_sidecar.py` (CLI the plugin calls), `presets.py`, `constraints.py`, `art_styles.py`, `logo_engine.py`, `stickers.py`, `extend_lab.py`, `depth_fx.py`, `vhs_models.py`, `vhs_scan.py`. Everything else is a dev tool. `_archive/` = superseded one-offs |
| `Assets/glyphs/` | the glyph pool (white-on-alpha PNGs + `manifest.json`): Steam, VHS, Hi-Fi, Dolby, video-format marks, dot-art shapes. Rebuild with `Scipts/build_glyphs.py` (needs resvg, dev-only) |
| `Resources/` | fonts, studio marks, `presets.json` (old UI presets), `taglines.json` |
| `Models/` | ONNX models. The four shipped models only: YuNet (faces), PP-OCR text detector, MI-GAN pipeline (title paint-out), U-2-Netp (subject). Rejected candidates: `research/MODELS-TRIED-AND-DELETED.md` |
| `Docs/Corpus/` | test data: 24 numbered capsules (`capsules/`, `scan/`, `cache/`), `ref55/` (50 named reference games: capsule + hero + logo), `named/` (name -> appid assets), `sgdb/` |
| `Docs/Examples/` | reference material: real tapes, fan covers (SGDB), shrink-wrap, `RoadMapRef/` (the owner's v2 reference drop: glyph sources, cutout / plastic / dot-art refs, Helldivers 2 capsule) |
| `Build/` | `baseline*` = parity baselines, `vhs_sidecar/` = frozen exe work dir, `rm2/` = v2 review sheets + one-off patch scripts, `_old/` = earlier scratch |
| `Delivery/VHS-Cover-Generator/` | the hand-off bundle for the plugin agent, **refreshed 2026-11-05 for v2.0.0** (exe, `plugin-ready/` TS + Lua, docs incl. generated API reference, examples with expected outputs, `preview-cards/`, skill). Regenerate: `python Scipts/make_api_doc.py` then `python Scipts/make_delivery.py` |
| `Skill/` | the project's Claude skill (`worn-retro-print`, updated to v2; installed copy in `~/.agents/skills`, zipped copy in `~/.agents/.skill`) |
| `Plugin-Ready/` | early TS/Lua client samples (superseded by `Delivery/.../plugin-ready`) |

## The engine in one page
- **Pipeline** (`render`): detect baked title (OCR boxes) + faces (YuNet) + subject -> `art_direct` picks family / wear profile / labels / extras (weighted, seeded, steerable through `pool`) -> `build_ink` (a family builder paints the flat printed sleeve) -> spine colour match -> `vhs_pass` (pooled format marks) -> film (plastic) -> wear layers (creases, scuffs, cracks, grime, stains, tears; each subtracts ink) -> cutout notch -> lint.
- **34 families (v3 added `pixelart`)** in 6 groups (see `presets.py` `GROUPS`): Retail Classic, Art-Forward, Graphic 80s, Paper & Print, Pulp & Dark, Screen & Tech. Registration sites for a new family: `BUILDERS`, `FAMILY_WEIGHTS`, `OWN_TITLE_FAMS` (if it typesets its own title), `spine_match` exclusion / `MATCH_ALWAYS`, CLI choices, `presets.GROUPS` + `FAMILY_LABELS`.
- **Constraint registry** (`constraints.py`): every printed item is registered (`stamp`, `reg`) so overlaps, margins and duplicate marks are caught; `LAYOUT` / `FOCUS` carry per-render state (picture window, protected boxes: faces, baked title, subject).
- **Wear**: profiles `mint / sealed / rental / sunned / basement` x `wear` amount; presets map to bands (`WEAR_BANDS`). Plastic film v3 (rising corners, ribbons, dust) applies to sealed / mint.
- **Glyph pool**: `glyph_mark`, `VHS_COMBOS` (stacks), `vhs_pass` swaps the hand-drawn VHS box on ~70 % of covers for a pooled mark in every family that registers `LAYOUT['vhs_rect']`.
- **Presets** (`presets.py`, exposed by `vhs_sidecar --options` -> `presets`): wear (pristine / average / poor), style (family or group), busy (clean / balanced / loaded), each with `all`. They only build a `pool` for the art director; pinned fields still win. Preview cards for the UI: `Delivery/VHS-Cover-Generator/preview-cards/` (`guides/PRESETS-AND-PREVIEWS.md`).

## Everyday commands (from the project root)
| Task | Command |
|---|---|
| contact sheet of items (the daily driver) | `python Scipts/review_sheet.py items.json out.jpg --cols N --scale S` (items: `src` = `ref` / `corp` / `game`, `key`, `seed`, `style`, `cap`, `label`) |
| corpus sheet | `python Scipts/preview.py --only <ids> --variants 8 --scale .4` |
| layout lint | `python Scipts/lintrun.py --variants 4 [--labels]`; `VHS_LINT_FAMILY=<fam>` forces one family corpus-wide |
| parity (after any change) | `python Scipts/rebaseline.py` (deliberate look change) then `python Scipts/rebaseline.py --check` (run ALONE; expects maxdiff <= 1, speed-only work should be 0) |
| timing | `python Scipts/bench.py [--workers N] [--profile]` (`guides/PERF.md`) |
| preview cards | `python Scipts/make_preview_cards.py [--only wear busy families groups surprise] [--force]` |
| freeze the exe | `pwsh Scipts/build_sidecar.ps1` (greenlit; v2.0.0 built 2026-11-05) then `python Scipts/exe_parity.py` (must print `EXE PARITY OK`) and `python Scipts/make_delivery.py` |
| v3 review: full-size sheet | `python Scipts/full_sheet.py out.jpg seed Game[:family[:opt=val]] ...` (3-up, 608x900 each) |
| v3 review: 42-game stress | `python Scipts/stress_sheet.py <seed>` -> `Docs/Reviews/v3-round8/stress/`, prints `ERRORS []` |
| v3 review: spines / families | `spine_sheet.py out.jpg seed Game[@seed][:family]`, `family_sweep.py <seed>`, `family_sheet.py`, `title_zoom.py` |
Env switches: `VHS_LINT_FAMILY`, `VHS_OCRSCAN`, `VHS_DEPTH`, `VHS_INPAINT`, `VHS_MODELS`, `VHS_FOCUS`, `VHS_SUBJECT`; v3 additions `VHS_CUTOUT` (`best` = BiRefNet), `VHS_DEPTHMODEL` (0 = off), `VHS_EXACT_BLEED`, `VHS_EXACT_TEX`, `VHS_EXACT_SOFT`, `VHS_EXACT_KEEP`, `VHS_STENCIL_LOCAL`. The full flag / sidecar / controls / env / model reference is `guides/FLAGS-AND-CONTROLS.md`.

## How we work
`guides/CRITIQUE-LOOP.md` (generate, look, write the verdict, fix the cause, lint, parity, log) and `history/IDEAS-AND-FEEDBACK.md` (the round-by-round log of every ruling).

## Known limits / open items
- 2026-11-13: **v3 round 1 in source (engine 3.0.0, exe still 2.0.3)**: hero is an explicit override (`art_source = "hero"`), Collector has one front pipeline, picked families always print as themselves, `used.fallbacks`, `--options --for-job`, flatter family draw. Table and what is left: `Docs/v3-ToDo.md` section 15. The folder is now a git repo (Corpus / Build / Models / Delivery ignored). Next step before the plugin can use it: `pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py`.
- **Pinned family + mid-picture baked title**: Tetris Effect and Lethal Company print a second title when a family is pinned (the paint-out gate rejects the fill). The art director never pairs them.
- Persona 5 Royal / Celeste: secondary background faces are clipped in narrow windows (`paperprint`, `ribbon`, `sunset`, `arcs`); judged acceptable framing.
- 2026-11-12: **v3 planning**: `Docs/v3-ToDo.md` (owner + plugin complaints, root causes, issue catalogue C-01..C-31, 37-control audit, measured asset matrix, crop review, proposed v3 contract and control model). Audit scripts: `Scipts/audit/`. Source is one reporting fix ahead of the shipped exe 2.0.3 (`used.family` reports `layered` when cutposter / atari / noirpanel fall back); it ships with the next build.
- Done 2026-11-06 (later): **v2.0.2** - plugin question list answered (`Docs/guides/ANSWERS-2026-11-06.md`): measured schema, `used` in results, style.busy fix, band narrowing, option cards, DATA-PER-FAMILY; scripts `Scipts/make_option_cards.py`, `make_data_table.py`; sweep tool `Build/rm2/applic_sweep.py`.
- Done 2026-11-06: **v2.0.1** - sun-fade made one uniform field + spine ground from the face's dominant design colour (owner: spine / face mismatch on Bars, Arcs, Grid80 ...); exe rebuilt, Delivery refreshed in `Game Page Enhancer/Docs/Delivery`.
- Done 2026-11-05: sidecar v2.0.0 rebuilt (frozen exe = Python, 0 pixel diff on 24 jobs), Delivery refreshed, hand-off written (`Delivery/.../HANDOFF.md`, `docs/WIRING-CHECKLIST.md`), skill updated and installed. Frozen-build fixes found on the way: glyph assets and sticker fonts were resolved from `__file__`; the TS metadata mapper had drifted from `split_title`.
- Wide / hero artworks and further styles are a future round (owner, 2026-11).
- Deleted 2026-11-05 (owner-approved, ~1.8 GB): old `ref55` render folders, non-shipping models (`research/MODELS-TRIED-AND-DELETED.md`), `Build/_old`.
