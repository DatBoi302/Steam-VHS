# Handoff: Artworks VHS Stylizer

## Goal
Engine v3: fix the control logic the owner and the plugin agent complained about (`Docs/v3-ToDo.md`), without removing any visual feature. Anything visual that would be removed must be proposed to the owner first.

## State
- Source = engine 3.0.0, rounds 1-3 (table: `Docs/v3-ToDo.md` section 15). Shipped exe is still 2.0.3; the owner does not want it rebuilt until the engine is right.
- Owner priorities (2026-11-14): (1) cut-out model, (2) depth + layering, (3) tape label in the notch, (4) Pixel Art family, (5) flags work and assets are fetched for every cover type. "Covers that suck" (Arcs, Grid80) matter less.
- Owner decisions (2026-11-13): v2 seeds may break; git with commits after each verified step; plugin edits allowed where the engine needs them (they stay uncommitted in the plugin repo).
- 34 families (new: `pixelart`). New optional model `Models/depth_anything_v2_small_q.onnx` (26 MB; `Models/` is git-ignored, the file must exist locally; candidates tried are in `Models/_candidates/`).

## Working
- Subject: `_find_subject` uses depth first (`vhs_models.depth_map` + `subject_depth`, `FOCUS['fg_by'] = 'depth'`), U-2-Netp second. 50 reference capsules: depth supplies 37, 14 pass the clean-character gate outright, 14 more after the title is painted out of the figure.
- `layered` / `cutposter` / `atari` / `noirpanel` on Selaco: whole figure, stripes behind it.
- Tape label in the notch runs from under the sleeve to short of the tape edge.
- `used.subject`, `for_job.facts.models` in the sidecar.

## Broken / not verified
- 3.0.0 is not frozen: nothing new is tested through the exe or in Steam. The exe build must include the depth model (`build_sidecar.ps1` copies it) and onnxruntime must load an int8 model in the frozen build (untested).
- Mad Max: "MAD" stays on the cut-out (the OCR boxes miss part of the title). Slay the Spire: paint-out leaves junk. BioShock / Peak / Portal 2: the mask touches both side edges (floor / scenery), reported as "rough cut-out".
- Pixel Art is a first look, not reviewed by the owner. Baked-title capsules with a pinned family can keep a ghost of the title (known v2 limit).
- The plugin's settings panel does not read `for_job` yet; preview cards and Delivery are still v2 and have no `pixelart` card.

## Next
1. Owner review of `Docs/Reviews/v3-round3/` (depth cut-outs, tape label, Pixel Art).
2. Control model (v3-ToDo section 11); crop service + metric; Arcs window shape.
3. Only then: freeze (`pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py`), install, test live.

## Key files
- `Scipts/vhs_engine.py`: `render`, `_find_subject`, `_subject_gate`, `_subject_art`, `_loose_subject`, `build_pixelart`, `notch_label`, `art_direct`, `STYLE_SCHEMA`.
- `Scipts/vhs_models.py`: `depth_map`, `subject_depth`, `subject_alpha`. `Scipts/art_styles.py`: `pixel_art`, `pixel_stamp`.
- `Scipts/vhs_sidecar.py`: `run_job` (`used`), `for_job`.
- Plugin: `frontend/stylizer.ts` (`fallbackNote`, `Session.run`), `frontend/studioState.tsx`, `backend/vhs.lua`.
