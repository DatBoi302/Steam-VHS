# Review workflow (session 2, 2026-10-25)

Goal: iterate on covers fast AND judge them critically. Generating is cheap (0.7 s/cover, ~7 s per 24 pooled); judging is the work.

## 1. The loop (one session = many rounds)
1. `python Scipts\preview.py --only <ids> --variants 8 --scale .4` -> `Build\preview\sheet.jpg` (cells captioned `appid sSEED family/profile`). Look at it ONCE per round (token-cheap).
2. **Write the verdict per cover before touching code**: use the rubric below, name covers by caption. Group verdicts by *cause* (a family/helper), not by instance.
3. Fix the cause. Re-render only the affected family (`--style '{"family":"ribbon"}'` over many games, `--variants`), then once per round the full corpus for regressions.
4. After a LOOK change, re-save parity baselines (`bench.py --save Build\baseline`, offsets 0/100/200). After a SPEED-only change, `--compare`.
5. **Escalate to the user when unsure**: show the 2-4 candidate sheets side by side, say which I prefer and why, ask only "A or B?". Never silently ship a taste call (user is supervising presets/design).
6. Batch rounds: aim for 5-10 rounds per session, 24-72 covers each; keep a running `Docs\ROUNDS.md` line per round (what failed, which cause, fixed/not).

## 2. Critique rubric (score each cover pass / flag; any flag in 1-4 is a defect)
| # | Check | Defect examples from the user's own reviews |
|---|---|---|
| 1 | **Clipping**: subject/face/logo cut by a bar, window edge, band, badge or the page edge | faces sliced by the "150 min / E-160" bar; round badge clipped at the sleeve edge |
| 2 | **Covered content**: sticker/label/badge sits on baked title, face, or key subject | sticker in an odd place ("weird positioning for sticker") |
| 3 | **Duplicate text**: baked title AND re-typeset/logo title both visible | horror/retro duplicates |
| 4 | **Overflow/legibility**: text exceeds its box, <4.5:1 contrast, mid-word cut by edge | Portal 2 s627 and Terraria s105603 titles run off the right edge (seen in the first preview sheet; NOT yet fixed) |
| 5 | **Art presence**: art >= ~55% of front area, art has "sway" over the design | "artwork so small, no real sway over the cover" (E-160-HQ yellow); "near zero presence, feels bland despite vibrant colour" (HQ sleeve) |
| 6 | **Sense of placement**: every element has a reason to be where it is (aligned to a grid line/edge/baseline), nothing floating | stickers/ribbons placed arbitrarily |
| 7 | **Hierarchy**: one focal point (art), title second, metadata third; <= 3 type sizes | |
| 8 | **Variety**: 8 variants of one game differ in layout AND damage; neighbours on a shelf don't repeat | preset covers "don't seem THAT different" |
| 9 | **Believability**: wear removes ink, consistent light direction, no dog-ears, no repeated identical damage | |
| 10 | **Print honesty**: would this plausibly exist as a printed VHS sleeve? | |

Rule of thumb: **judge by what is hidden, not by overall look** (a pretty cover can bury the game's title).
Common visual criteria applied: figure/ground contrast, alignment to a few shared axes, consistent margins (>= 4% of width from the trim for any text/badge), rule of thirds / optical centre for the focal subject, limited palette (art palette + <= 2 accents), type pairing (<= 2 families).

## 3. Automated pre-checks (tools built this session)
`Scipts\artscan.py` (`scan(img)` -> baked-title boxes, subject box, saliency map, faces; `python artscan.py` draws them on the corpus).
Measured on the 24 corpus capsules (see `Build\preview\artscan.jpg`):
| Detector | Verdict |
|---|---|
| **Baked title text (RapidOCR, onnxruntime, models bundled in pip wheel)** | **Good**: boxed the title on ~22/24 (misses: Balatro; Undertale/Hollow Knight fine). ~0.4 s/capsule, cache per appid. Directly serves: "remove baked title", "don't cover title", "don't duplicate title". |
| Subject box (saliency, own implementation) | **Mediocre**: right on Elden Ring/Subnautica/Hades; too wide on Portal 2/Cyberpunk; hits the logo's glow on others. Use as a hint with `title` removed; don't gate on it. |
| Faces (OpenCV Haar) | **Useless on stylised art** (false positives on Hotline Miami, none on Persona 5 faces). Superseded by YuNet below. |
| **Faces (YuNet, 0.23 MB, OpenCV `FaceDetectorYN`, ms/img)** | **Good at score >= .7** (see session 3 results below). Recommended model to INTEGRATE. |
| **Depth Anything V2 Small (ONNX fp16 50 MB / int8 27 MB, in `Models/`)** | **Depth MAP is excellent** (clean cut-outs on ~16/24, see `Build/preview/artscan_depth.jpg`); the derived subject BOX is only fair (below). |

## 4. Proposed pre-emptive fixes (ranked by value / effort; none wired into the engine yet)
1. **Title-aware layout (high, small)**: run `artscan.title` once per capsule; (a) forbid stickers/labels/badges on those boxes (engine already has `LAYOUT['box']`, add an avoid-list), (b) if a baked title exists, suppress re-typeset title/logo overlay (fixes duplicate-title class).
2. **Clip lint after layout (high, medium)**: for each family, intersect `subject`/`title` boxes (mapped through the window crop) with each overlay rect (bands, bars, badge discs, window edge); if the cut fraction > 0 move the crop (`crop_window` pan) or shift/shrink the overlay. Lint = list of (element, what it cuts, %) printed by `preview.py` so every sheet is self-checking.
3. **Edge-margin lint (medium, small)**: every text/badge rect >= 4% from trim and not crossing the spine seam; catches the "title off the right edge" and "clipped badge" classes without any vision model.
4. **Title removal (medium, large)**: OCR boxes -> inpaint (cv2.inpaint / the existing `extend_lab` quilt) when the title is on a plain band; for logo-on-busy-art use the title-free `library_hero` the engine already prefers.
5. **Subject/face-aware crop (medium, needs a model)**: depth or face model -> pan `crop_window` so heads stay inside the visible window. Blocked on a model download.
6. **Art-presence floor (medium, small)**: per family a min picture-area fraction; `art_direct` rejects families/layouts under it for the cover (addresses the two "too small / no sway" complaints directly).

## 5. Skills / connectors search result
- Installed/available skills that matter: `worn-retro-print` (this project's own, has `references/critique-loop.md` and the audit checklist), `design:design-critique`, `design:accessibility-review` (contrast), `visual-design-foundations`, `better-typography`, `ui-typography`, `better-colors`, `swiss-design`, `superpowers:verification-before-completion`. None is print-cover specific; use `design:design-critique` for structure, this doc's rubric for the domain.
- Skill search (claude.ai catalog) found nothing cover/poster-specific; only web-typography/image-to-code skills.
- Connector registry: only **Adobe** (Photoshop/Express generative tools; paid account, not needed for deterministic rendering) and **Fourthwall** (`analyze-image`, merch; irrelevant) came up for image/design. No connector beats the local stack (OpenCV + ONNX + torch/transformers on a GTX 1080).
- Local capabilities confirmed: torch 2.13 + transformers 5.5 + onnxruntime 1.20 + GTX 1080 8 GB; no tesseract; `rapidocr-onnxruntime` installed this session (pip, models bundled).

## 6. Decisions needed from the user
- OK to download small ONNX models (YuNet faces ~0.3 MB; Depth Anything V2 Small ~100 MB; optional u2net salient ~170 MB) for subject-aware cropping? (Would also add weight to the plugin sidecar if shipped; could stay a dev-time "pre-scan" that writes a per-appid JSON.)
- Ship-time vs dev-time: run scans in the plugin (heavier) or precompute per game and store boxes in the job (`meta`/`assets`)? Recommended: optional job field `scan: {title:[boxes], subject:[box]}`, computed once by the plugin's front-end or skipped.

## 7. Session 3: model results (2026-10-25, `Models/` + `artscan.py`, 24-capsule corpus)
Models live in `Models/` (see `Models/README.md`; MOVE to your local models folder later, set env `VHS_MODELS`). onnxruntime here is CPU-only (no CUDA provider).
| Model | Speed (CPU) | Result |
|---|---|---|
| YuNet faces | ms | score >= .8: all true faces (Hotline Miami x4, Celeste, Disco Elysium x2, Hades, Persona 5 x2). .5-.65 = false positives (Terraria, Dark Souls, Stardew, Forza...) -> threshold set to .7. Misses non-human/helmeted faces (Dark Souls, Hollow Knight, Among Us) and Cyberpunk profile. |
| Depth Anything V2 Small fp16 | 0.44 s/img | Map is clean; foreground cutouts for Portal 2 robot, Terraria knight, Subnautica diver, Dark Souls, Doom, Among Us, Hades, Persona 5. Fails by design on flat/black art (Undertale), landscapes (Stardew, Forza ground plane) and logo-only covers (Elden Ring). |
| Depth Anything V2 Small int8 | 0.27 s/img | mean abs diff vs fp16 0.006-0.038 (0..1): good enough for subject boxes. |
| Depth -> subject BOX (threshold + ground-plane penalty + centre prior) | - | ~half right, ~quarter partial (Hollow Knight, Lethal Co, Stardew), ~quarter wrong (Portal 2 full frame, Outer Wilds, Helldivers, Elden Ring bottom strip, Tetris). Treat as a hint; the depth MAP/mask is the better primitive (pan crop so the mask's head stays in the window, not box maths). |
Recommendation: integrate **YuNet** (0.23 MB, ms, no new deps: OpenCV already shipped) as the full-fledged model; keep depth dev-time (50 MB + onnxruntime weight) or ship the int8 27 MB later if the crop-pan proves itself.

## 8. Session 3: pre-scan integrated + layout lints (2026-10-25)
**What is in the engine now** (`Scipts/vhs_engine.py` FOCUS block, `Scipts/vhs_scan.py`):
- **YuNet faces run inside `render()`** (OpenCV only, ~5 ms, model `Models/face_detection_yunet_2023mar.onnx`; silently skipped if the file is missing). Depth stays dev-time (`artscan.py`).
- **Baked-title boxes** come in as optional job field `scan: {"title": [[x0,y0,x1,y1],..]}` (normalised 0..1 of the capsule; `python artscan.py --cache` writes `Docs/Corpus/scan/<id>.json`, which bench/preview/lintrun pass automatically). No OCR in the plugin: without the field only faces are protected.
- **Avoidance**: crops (`crop_window`, `fit_extend_raw`) re-pick their offset so faces / baked titles are not cut; if a side crop would still cut a baked title the art is scaled to the width with invented rows instead (`title_clip_risk`: window_art, front_art, fit_window, collector). Stickers / badges / ribbon / tape / studio mark pick the corner that buries the least face / title / earlier print and are dropped when every corner would bury >20%; every sticker keeps 20 px (~4%) off the panel edges; the collector logo moves to the band with fewer faces under it.
- **Lint** (`v.LINT`, returned by the sidecar as `lint`): `covered` (print over face/title), `clip-window` (art window slices face/title), `margin` / `overflow` (element or text <20 px / <10 px / over the trim). Tools: `lintrun.py` (corpus counts, `--focus 0` = avoidance off, `--no-scan`), `lintview.py id:seed` (draws what the lint sees), `preview.py` captions turn red with `!C/W/M`.
**Numbers** (24 games x 8 seeds, two seed sets): findings with avoidance off 48 -> 8 (seed set A) and 31 -> 6 (set B), i.e. ~80% fewer (the "off" arm is the new placement code with avoidance disabled, not the pre-session engine). Faces-only (no OCR boxes): 1 finding left. Render time unchanged (0.74 s/cover).
**Honest limits**: the lint can map faces / titles onto the print for ~91% of covers that have any (167/184); retro, euro, kids, paperprint use art paths that do not go through the shared helpers yet (0 of ~16). Remaining findings are small (ribbon corner over a title fraction, a score stamp over a face edge). Six text lines sit 6-8 px from the right trim (grid80 / bars / obi layout constants): flagged, not changed. Duplicate re-typeset title is NOT suppressed yet (typeset text is registered, so `covered:title by text` would show it; none seen in the corpus).
**Decision for the user**: the `rental` label's peeling "RENTAL / DUE BACK" sticker was **dead code** in the first build (its composite call sat inside a comment), so no cover ever showed it. With the call restored it appears on ~40% of rental-profile covers. It is OFF by default (`VHS_RENTAL_STICKER=1` turns it on; look: `Build/preview/rental_sticker_on.jpg`). Keep it or leave it dead?
**Sidecar**: `scan` job field + `lint` in results added; `build_sidecar.ps1` now copies YuNet next to the exe (`Models/`). The frozen exe is still the old build.

## 9. Session 3b additions (2026-10-25)
In-engine baked-title detection (OpenCV dnn, no OCR), rental sticker on + sloppy stickers by wear profile, family weights rebalanced (`WEIGHTS-AUDIT.md`), duplicate spine/front symbols removed (`SYMBOL-DUPLICATES.md`), depth prototype (`depth_fx.py`), title-inpaint prototype (negative result). Lint reach 92% of covers; 288-cover sweep: 23 findings (14 are tight text lines, 8 title clips, 1 covered title). Details and open items: `IDEAS-AND-FEEDBACK.md` section D.

## 10. Preview sets (rule from the owner, 2026-10-26)
Use calm art for judging stickers / emblems / placement (`preview.py --set clean`: Among Us, Subnautica, Elden Ring, Stardew, Celeste, Hollow Knight; variety sheets default to Among Us) and busy art as the stress test (`--set busy`: Hades, Persona 5, Disco Elysium, Helldivers, Terraria). Report which set a verdict came from.

## 11. Close-up critique mode (owner, 2026-10-27)
Big sheets hide details: review 1-2 covers at a time at scale >= .8 (`python Sciptsef_view.py Cairn DaveTheDiver --style '{"family":"layered"}' --depth`), write the harsh critique per cover (what a collector would reject), fix, re-render the same covers. Use the large sheets only for variety / weights checks. Focus families: full-art (wrap, layered, collector, overprint, full-bleed ribbon/grid80/sunset) and cutposter.
