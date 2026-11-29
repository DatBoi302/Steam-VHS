# PIPELINE: the order of operations of one cover (today's code, 2026-11-22)

Written by hand from `vhs_engine.py` (step 1 of `Docs/CODEBASE-PASS.md`); since step 4 the code lives in `Scipts/engine/` and the Anchor column is `module:line` (in `Scipts/engine/`, converted 2026-11-23 from the old single-file lines, which had already drifted by a few lines; section A is generated since step 6 (`python Scipts/dev/engine_map.py`); the anchors in sections B-C are hand-written and drift with edits). `render()` is `engine/pipeline.py`.

Two entry points: `art_direct(capsule, meta, seed, assets, pool)` decides the Style (see `AD-MAP.md`); `render(capsule, meta, seed, style, assets)` turns capsule + Style into pixels. The sidecar calls both; the seed is `appid + offset`.

## A. `render()` stages (generated from `STAGES` in `engine/pipeline.py`; each stage has one `trace()` call, and `python Scipts/dev/lab.py why GAME SEED` prints what each one saw and chose)

<!-- generated:stages -->
| # | stage | what it does | reads | writes | trace() at |
|---|---|---|---|---|---|
| 1 | `ingest` | copy `assets` into `ASSETS`, trim the logo, drop the hero unless `art_source=hero`, drop the logo for a plain-text title; `unletterbox` the capsule, find the baked title boxes, seed `Noise` and `rng` | assets, style.art_source, style.logo_title | `ASSETS`, `NOTES` | pipeline.py:73 |
| 2 | `depth` | depth print effect: the supplied depth picture, else the optional depth model (fallback: none, noted) | style.depth_fx, `DEPTH_ON` | art | pipeline.py:81 |
| 3 | `focus` | `focus_reset` refills `FOCUS` (title boxes, faces, subject maps); a supplied depth picture gives the foreground masks | art, title boxes | `FOCUS` | pipeline.py:88 |
| 4 | `plan` | `palette`, `plan_fit` (where the picture window sits), `choose_family` resolves `family=auto`; white-ground key art may be zoomed to its subject (`surround_crop`) | art, style | style.family, plan | pipeline.py:98 |
| 5 | `title_erase` | a family that prints its own title paints the baked one out (optional fill model, gated), else swaps to a title-safe family, else (pinned) crops the title off | `FOCUS[title]`, `INPAINT_ON` | art, `FOCUS[inpainted]`, style.family | pipeline.py:110 |
| 6 | `subject` | `_find_subject`: saliency / optional cut-out model | art | `FOCUS[fg*]` | pipeline.py:112 |
| 7 | `art_look` | `set_art_fx`: draw the printed-art look (stencil / engrave / riso / comic / pop / gradmap / none); gigposter draws its own | style.art_fx, art | `ART_FX` | pipeline.py:115 |
| 8 | `build` | `build_ink` runs ONE of the family builders (title, spine, stickers, labels inside) and returns the ink sheet `T`; a redrawn family (`_subject_redraw`) becomes `style.family` | everything above | `LAYOUT`, T, style.family | pipeline.py:118 |
| 9 | `spine_match` | re-ink the spine in the face colourway (match / contrast, drawn when unset), then a soft print-density grain | T, style.spine_match | T | pipeline.py:120 |
| 10 | `sun_fade` | sun profiles: cyan / magenta inks fade first, one smooth field over spine + face, detail keeps its contrast | `pf['fade']`, `FADE_*` | T | pipeline.py:128 |
| 11 | `base_wear` | paper colour, creases and folds, water stain, height map + light, then edge fade, cracks, scuffs, rub, rim, seam, spine cap, corner loss into the ink-loss mask `Lm` | profile `pf`, wear | paper, shade, `Lm`, board, outside | pipeline.py:164 |
| 12 | `exposed_paper` | one exposed-paper texture for every lost-ink layer: leftover-ink streaks in `Lm`, `ink_shift` blotches in `T` | seed, `pf['edge']` | `Lm`, T | pipeline.py:172 |
| 13 | `composite` | subtractive print `paper * grime * (Lm + (1-Lm) * T) * shade + spec`, exposed fibre + dirt, water tint, light sweep, dust, grain, factory bevel for pristine | all of the above | out | pipeline.py:189 |
| 14 | `tear_corners` | torn hole (card + fibre lip), corner tips (board + lit rim), outside-corner cut | style.tear, `pf['tear']`, `pf['corner']` | out | pipeline.py:205 |
| 15 | `decals` | `WD.apply`: the shared damage pool (kinds by profile x wear, `kind_bias` per family), placed off titles and faces; sleeved profiles have `dmg = 0` | pf, wear, family, style.wear_kinds, `FORCE_DAMAGE` | out, `WD.LAST` | pipeline.py:208 |
| 16 | `logo_fix` | `spine_logo_fix`; cut-out figures over the face / spine | `LAYOUT`, style.cutout | out | pipeline.py:210 |
| 17 | `film` | plastic wrap sheen (sleeved profiles) | `pf['film']` | out | pipeline.py:213 |
| 18 | `sticker` | rental sticker (not on a small picture window); the tape-label sticker rides on top of the wrap | style.labels, `LAYOUT[box]` | out | pipeline.py:221 |
| 19 | `lint` | `lint_findings()`: checks read back off the finished layout (e.g. a missing title) | `LAYOUT` | `LINT` | pipeline.py:223 |
<!-- /generated:stages -->

Sleeved profiles (`sealed`, `mint`) skip the wear stages (`base_wear` to `decals`) by having every damage key at 0 and `pf['dmg']=0` (the decal pool runs only when `pf['dmg'] > 0`, or the dev switch `FORCE_DAMAGE`).

## B. Hidden state the stages talk through (one file: `Scipts/engine/state.py`, each container documented there)
Per-render state (in `engine/state.py`, imported by name into `vhs_engine`): `ASSETS`, `NOTES`, `FOCUS`, `LINT`, `ART_FX`, `LAYOUT`. Cross-render caches (`_LTB`, `_RAW`, `_LOGO_GM`, `_GLY`, `_STEAM`) and debug sinks (`LAYOUT_DBG`, `SLAT_DBG`) stay in `vhs_engine.py` on purpose. Who reads what:
`ASSETS` (set 1, read 3 to 9, 25) | `FOCUS` (set 4 and 6 and 7, read 6, 7, 8, 9, 22) | `LAYOUT` (set inside 9, read 10, 23, 25, 26) | `ART_FX` (set 8, read inside 9) | `NOTES` (any stage; returned by the sidecar as `used.fallbacks`) | `PRINT`, `LAYOUT_DBG`, `_LTB`, `_LOGO_GM` (builder-internal caches). A stage's result depends on which of these an earlier stage wrote: the Cuphead ghost title was a wrong `FOCUS['title']` written at 4 and read at 8.

## C. What decides what, in one line each
Style (`art_direct`) -> family, profile, wear amount, frame, labels, busy, cut-out, logo-title (AD-MAP.md). Inside `render`: the title box and the logo match (`logo_title_box`, `MATCH_ENERGY`), the art look (`fx_weights`), the damage kinds (`kind_bias`), whether a tear happens (`rng.random() < min(.9, pf['tear'] ...)`), each builder's own `random.Random(seed * K + n)` streams.
