# Handoff: Artworks VHS Stylizer

## Goal
Engine v3 (3.0.0 in source; the shipped exe is still 2.0.3): outputs that VISUALLY look good, with honest controls for the plugin. Never remove a visual feature without proposing it to the owner first.

## Owner rules (survive every compaction)
1. Never judge by code. ALWAYS look at the render, several seeds, before calling anything fixed.
2. Expect compaction after every turn: update `Docs/Round12-Checklist.md` and this file after each chunk.
- Fix CLASSES of problems for any game, the certain and best way, not the cheap way. Anything needing the owner goes under "NEEDS OWNER" in the checklist and is asked together at the end.
- Never `git commit` unless asked. Sub-agents Haiku and read-only. Owner's name/email stay private.
- Decisions: players burst, GOTY laurels, sticker phrases stay as they are; "1-in-4" is only the score-badge tilt chance.

## State
- Round-12 list (owner's review of the s11 stress sheets) is DONE through pass 4, eye-checked, stress sheets at seeds 11/23/41 error-free, REBASELINED, `rebaseline.py --check` = PARITY OK. Everything is uncommitted (see `git status`).
- Work list and full pass log: `Docs/Round12-Checklist.md`. Open bug log: `Docs/Issues.md`. Older handoff / issues text: `Docs/history/HANDOFF-v3-rounds1-12-archive.md`, `Docs/history/Issues-rounds9-12-archive.md`. Plan and 37-control audit: `Docs/v3-ToDo.md`.
- Known accepted smears: a big baked title over painted figures leaves a soft patch when a cut-out family is pinned (Disco Elysium cutposter, Hades hips); Obra Dinn paint-out reads as a soft mist band; Hades on Grid 80 has a faint halo.

## Next
1. Anything new from the owner; then the NEEDS OWNER questions (checklist bottom).
2. FUTURE (owner): more wear and tear variety (rips, worn edges).
3. DONE 2026-11-16: all flags / sidecar CLI / job + result format / 32 controls / env switches / models / dev tools are in `Docs/guides/FLAGS-AND-CONTROLS.md` (keep it in step with `--options`). Remaining before plugin handoff: refresh Delivery + preview cards for v3 (`make_delivery.py`, `make_preview_cards.py`, `API-REFERENCE.md` is still v2), and the owner's v2 Fable log if there are flags he expects that are not in that file.
4. Freeze the exe only on the owner's go: `pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py`. The exe build must include the depth model; int8 loading in the frozen build is untested. Plugin settings panel does not read `for_job` yet; preview cards and Delivery are still v2 (no `pixelart` card).

## How the engine works (just what you need)
- `Scipts/vhs_engine.py` (everything visual, ~540 KB, very long lines: grep the function, read a narrow range), `vhs_models.py` (ONNX: depth, cut-out, MI-GAN title fill, dither fill), `vhs_scan.py` (text detector, `glyph_mask`), `logo_engine.py` (logo/spine fitting), `art_styles.py`, `stickers.py`, `steam_meta.py`, `controls.py` (31 player controls), `vhs_sidecar.py` (CLI/jobs). 34 families.
- Baked-title pipeline in `render()`: boxes (`title_boxes_art`, `logo_title_box`, `_logo_extent_box`) -> `inpaint_baked` (glyph-shaped hole, MI-GAN, dither fill for 1-bit art, gate, 2x/3x retries, on-disk cache keyed in `vhs_models._with_cache`: BUMP the key when changing fill code) -> fallbacks `crop_clear_title`, family swap. Title keep mask: `window_gmask` + `_merge_logo_gm` + `_glyph_contrast`, applied in `ink_treat`.
- Cut-out families (`SUBJECT_FAMS` cutposter / atari / noirpanel): `_find_subject`, `_subject_gate`, `_loose_subject`, `_logo_card` (logo-only capsules redraw to another family).
- Spine: `spine_match`, `spine_logo_fix`, logos registered through `stamp(kind='spine logo')`.

## Review tools (`Scipts/`)
`full_sheet.py out.jpg seed Game[:family[:opt=val]]...` (full-size 3-up), `spine_sheet.py`, `stress_sheet.py <seed>` (42 games to `Docs/Reviews/v3-round8/stress/`, prints `ERRORS []`), `family_sweep.py`, `family_sheet.py`, `title_zoom.py`, `review_sheet.py`, `new8.py` (corpus `Docs/Corpus/new8/`, keys like `HollowKnight`, `ObraDinn`). Parity: `rebaseline.py` after a deliberate look change, then `rebaseline.py --check` ALONE. Review sheets of the latest passes: `Docs/Reviews/v3-round12/p3`, `p4`; older ones in `archive-passes1-2`.

## Key files for the plugin side
`Plugin-Ready/steamMeta.ts` (kept in step with `steam_meta.py`), plugin `frontend/stylizer.ts`, `frontend/studioState.tsx`, `backend/vhs.lua`. Delivery bundle lives in the plugin repo (`Game Page Enhancer/Docs/Delivery/VHS-Cover-Generator`).
