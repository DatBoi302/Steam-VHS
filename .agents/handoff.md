# Handoff: Artworks VHS Stylizer

## Goal
Engine v3: fix the control logic the owner and the plugin agent complained about (`Docs/v3-ToDo.md`), without removing any visual feature. Anything visual that would be removed must be proposed to the owner first.

## State
- Source = engine 3.0.0, rounds 1-5 (table: `Docs/v3-ToDo.md` section 15). Shipped exe is still 2.0.3; the owner does not want it rebuilt until the engine is right.
- Owner priorities (2026-11-14): (1) cut-out model, (2) depth + layering, (3) tape label in the notch, (4) Pixel Art family, (5) flags work and assets are fetched for every cover type. "Covers that suck" (Arcs, Grid80) matter less.
- Owner decisions (2026-11-13): v2 seeds may break; git with commits after each verified step; plugin edits allowed where the engine needs them (they stay uncommitted in the plugin repo).
- 34 families (new: `pixelart`). New optional model `Models/depth_anything_v2_small_q.onnx` (26 MB; `Models/` is git-ignored, the file must exist locally; candidates tried are in `Models/_candidates/`).

## Working
- Subject: `_find_subject` uses depth first (`vhs_models.depth_map` + `subject_depth`, `FOCUS['fg_by'] = 'depth'`), U-2-Netp second. 50 reference capsules: depth supplies 37, 14 pass the clean-character gate outright, 14 more after the title is painted out of the figure.
- `layered` / `cutposter` / `atari` / `noirpanel` on Selaco: whole figure, stripes behind it.
- Tape label in the notch runs from under the sleeve to short of the tape edge.
- `used.subject`, `for_job.facts.models` in the sidecar.
- Control model (v3-ToDo section 11) = `Scipts/controls.py`: 31 player controls mapped to engine fields. `--options` -> `controls` (`controls`, `by_family`, `cutout_best_installed`); a job may send `controls: {id: value}` (explicit `style` / `pool` entries win; unknown ids come back as nothing printed, listed by `controls.resolve`). The plugin does not use it yet.
- `pool.curve = 'flat'` (control `variety`): every printable cover type has equal odds; default `director` = taste weights x artwork fit.
- Optional slow cut-out: `Models/birefnet_lite_fp16.onnx` + `job.cutout_model = 'best'` (control `cutout_quality`, or env `VHS_CUTOUT=best`); `used.subject = 'hq'`. Not installed -> a note, standard path. About 13 s extra per cover on CPU, cached.
- Cut-out figures are larger (cutposter .70-.88 of the height, atari .86-.98). Pixel Art: sizes fine / small / medium / large / huge (fine, huge only when picked), no dark plates on the spine, title pixels capped at 4 px.

- Baked title: `logo_title_box` matches the logo asset's outline on the capsule and adds its box to the title boxes (Mad Max's whole title is now painted out of the cut-out). Accepted when the OCR boxes lie inside the match, or alone at score >= .5.
- Atari: real logo as a title variant (half the seeds, `logo_title` pins it); wide figures fill 62-78 % of the height (cutposter 50-62 %). Stacked logos (aspect < 1.9) stay upright on the spine. Light grounds: logos are darkened by multiplying (`logo_engine.lift`), legibility bar .46.
- Stickers (`place_extras`) now also print on inset-window families, two at most.

## Broken / not verified
- Spine marks (`spine_platform` ~22 %, `spine_format` ~26 %) do not follow `busy` yet; Atari's spine is still title + one format stack. Owner wants every family's spine and face to carry marks, scaled by `busy`.
- Inset families at Loaded: stickers land on the small picture (slot() works inside the picture box), crowded on Doom Eternal / arcs.
- 3.0.0 is not frozen: nothing new is tested through the exe or in Steam. The exe build must include the depth model (`build_sidecar.ps1` copies it) and onnxruntime must load an int8 model in the frozen build (untested).
- The slow model is not always better: on Hades it loses the legs under the baked title (title boxes are masked by the depth figure). Battlefield 1: no difference.
- Slay the Spire: paint-out leaves junk. BioShock / Peak / Portal 2: the mask touches both side edges (floor / scenery), reported as "rough cut-out".
- Pixel Art is a first look, not reviewed by the owner. Baked-title capsules with a pinned family can keep a ghost of the title (known v2 limit).
- The plugin's settings panel does not read `for_job` yet; preview cards and Delivery are still v2 and have no `pixelart` card.

## Next
1. Owner review of `Docs/Reviews/v3-round3/` (depth cut-outs, tape label, Pixel Art).
2. Plugin: build the settings panel from `options.controls` and send `job.controls`; offer the slow model as an optional download. Then: find a baked title from the logo asset (Mad Max), crop service + metric, Arcs window shape.
3. Only then: freeze (`pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py`), install, test live.

## Key files
- `Scipts/vhs_engine.py`: `render`, `_find_subject`, `_subject_gate`, `_subject_art`, `_loose_subject`, `build_pixelart`, `notch_label`, `art_direct`, `STYLE_SCHEMA`.
- `Scipts/vhs_models.py`: `depth_map`, `subject_depth`, `subject_alpha`. `Scipts/art_styles.py`: `pixel_art`, `pixel_stamp`.
- `Scipts/vhs_sidecar.py`: `run_job` (`used`), `for_job`. `Scipts/controls.py`: `CONTROLS`, `resolve`, `merge_job`, `catalogue`.
- Plugin: `frontend/stylizer.ts` (`fallbackNote`, `Session.run`), `frontend/studioState.tsx`, `backend/vhs.lua`.
