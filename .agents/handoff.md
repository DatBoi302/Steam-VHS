# Handoff: Artworks VHS Stylizer

## Goal
Engine v3: fix the control logic the owner and the plugin agent complained about (`Docs/v3-ToDo.md`), without removing any visual feature. Anything visual that would be removed must be proposed to the owner first.

## State
- Source = engine 3.0.0 (round 1 done, committed). Shipped exe is still 2.0.3.
- Round 1 summary and the remaining list: `Docs/v3-ToDo.md` section 15.
- Owner decisions (2026-11-13): engine logic first; v2 seeds may break; git with commits after each verified step; plugin edits allowed where the engine needs them.

## Working
- Parity (`python Scipts/rebaseline.py --check`): OK on the rebuilt baselines. Lint: 1 known accepted finding.
- 33 families x 3 games x (capsule / hero / no logo): 297 renders, no failure, no family swap.
- Plugin type-checks and builds; it sends `art_source: "hero"` for a chosen hero and toasts `used.fallbacks`. Both are harmless on the 2.0.3 exe.

## Broken / not verified
- 3.0.0 is not frozen: `--for-job`, `used.fallbacks` and the new behaviour are untested through the exe and in Steam.
- The plugin's settings panel does not read `for_job` yet (controls are still greyed by the old `requires` data, which no longer lists grade / lockup / spine_hue).
- Preview cards and the Delivery bundle are still v2.

## Next
The owner does not want the exe rebuilt until the engine is right: keep working in source.
1. Cut-out model: U-2-Netp is the limit (Selaco: head + chest only). Candidates need the owner's OK to download; test on the 50 reference capsules + `Docs/Reviews/v3-round2/selaco-cutout-mask.jpg`. GrabCut refinement was tried and leaks: do not repeat.
2. Control model (v3-ToDo section 11): Spine and Picture-size merges keep every existing look; labels + effect sentences; `preview_case` chosen with the owner.
3. Crop service + metric; Arcs window shape; Pixel Art prototype.
4. Only then: freeze (`pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py`), install, test live.

Round 2 (done): `layered` uses `FOCUS['fg_soft']` and prints the logo on a title-free capsule; `_po()` pin stability in all builders; Grid80 inks + bigger picture; Arcs grounds + title.

## Key files
- `Scipts/vhs_engine.py`: `render`, `art_direct`, `build_collector`, `front_art`, `_loose_subject`, `_subject_redraw`, `preflight`, `note` / `NOTES`, `title_free`, `STYLE_SCHEMA`.
- `Scipts/vhs_sidecar.py`: `run_job` (`used`), `for_job`.
- Plugin: `frontend/stylizer.ts` (`fallbackNote`, `Session.run`), `frontend/studioState.tsx`, `backend/vhs.lua`.
