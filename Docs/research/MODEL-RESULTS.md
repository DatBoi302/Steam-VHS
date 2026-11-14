# MODEL-RESULTS - downloaded candidates tested on the corpus (2026-10-28)

Setup: onnxruntime 1.20.1 CPU (20 threads, no CUDA), 600x900 capsules from `Docs/Corpus/capsules` (24 corpus games; 12 used for cut-outs, 8 for inpaint, 7 crops for upscale). Seconds = warm, mean over images, excluding load. Scripts (throwaway): `Build/models_cutout_test.py`, `Build/models_inpaint_test.py`, `Build/models_upscale_test.py`. Sheets: `Build/preview/models_cutout_compare.jpg`, `models_inpaint_compare.jpg`, `models_upscale_compare.jpg`.

## Summary
| Model | MB | Licence | sec/img (CPU) | Verdict |
|---|---|---|---|---|
| MI-GAN pipeline v2 (`migan_pipeline_v2.onnx`) | 28.08 | MIT (HF tag + LICENSE-WEIGHTS) | 0.50-0.61 (600x900, whole image in/out) | **Ship candidate #1** (needs ORT). Usable for title removal with a whole-title-box mask on ~6/8 covers; not with a glyph mask. |
| U-2-Netp (`u2netp.onnx`) | 4.57 | Apache-2.0 | 0.13 | Best value per MB. Rough but fast; soft halos, often keeps the baked title. Optional. |
| U-2-Net full (`u2net.onnx`) | 176.00 | Apache-2.0 | 0.23 | Cleanest of the four general segmenters here, but 176 MB: no-ship (dev reference only). |
| IS-Net-Anime (`isnetis.onnx`) | 176.07 | Apache-2.0 | 0.61 | **No-ship.** Excellent on character-on-plain-ground art; empty on landscapes/ornate/pixel art, whole-frame on full-bleed illustrations. 176 MB, 4.7x u2netp time. |
| IS-Net-general-use (`isnet-general-use.onnx`) | 178.65 | Apache-2.0 (DIS repo) | 0.58 | No-ship: not better than U2Net on this art, faint/ghost masks. |
| realesr-general-x4v3 (`realesr-general-x4v3.onnx`) | 4.88 | **Third-party re-export, no licence tag** (upstream BSD-3-Clause) | 0.076 per 128 tile; 300x450 -> 1200x1800 = 1.8 s | **No-ship.** Visibly sharper than Lanczos but over-sharpened/"plastic"; VHS pass blurs it anyway; ONNX licence unclear. |
| `migan.onnx` raw net (extra) | 29.55 | MIT | 0.47 (512 crop) | Same I/O contract as pipeline v2 but no crop/blend; only needed if dnn/own cropping is wanted. Not needed. |
| Depth Anything V2 Small (already shipped dev-time) | 49.6 fp16 / 27.3 int8 | Apache-2.0 | 0.27-0.44 | Baseline for cut-outs. |

Runtime cost shared by all ORT models: about +14.9 MB for onnxruntime in the sidecar (see MODEL-OPTIONS.md). None of the new models loaded in `cv2.dnn` was tested (dynamic crop ops in MI-GAN pipeline; not tried). Memory: the 1024-px IS-Nets need several GB of working set; loading four sessions at once hit an allocation failure on this PC (5 GB free pagefile) - load one at a time.

## 1. Subject cut-out (U2Netp / U2Net / IS-Net-Anime / IS-Net-general vs depth `fg_alpha`)
12 games: Among Us, Subnautica, Portal 2, Terraria, Hollow Knight, Stardew Valley, Celeste, Persona 5, Hades, + 3 more (1003590 Tetris Effect, 1091500 Cyberpunk, 1245620 Elden Ring). Sheet rows: original / depth cut / u2netp / isnet-anime / u2net / isnet-general, composited on magenta.

Preprocessing used: U2Net(p): 320x320 stretch, /max, ImageNet mean/std, first output, min-max. IS-Net-Anime (SkyTNT): /255, letterbox to 1024, no mean/std, output already 0..1. IS-Net-general: 1024 stretch, /max - 0.5, output `output_image` only (the other 11 graph outputs are huge; request one output name).

| | mean fg area | largest-blob share of mask | notes |
|---|---|---|---|
| depth fg_alpha | 0.15 | 1.00 (by construction: one nearest blob) | "Nearest" is not "the character": Hollow Knight = head only, Celeste = tiny girl, Persona 5 = one hand, Tetris = logo fragment, Elden Ring = a ground strip, Stardew = the farm bottom. Whole compact character only on Among Us, Terraria, Subnautica (diver+pod), Portal 2 (plus frame-edge portals). |
| u2netp | 0.21 | 0.89 | Whole subject: Among Us (plus yellow crewmate), Terraria (with title), Celeste (whole group), Persona 5 (face cluster), Cyberpunk, Tetris logo, Elden Ring orb. Misses: Hades (almost empty), Portal 2 (fragmented), Stardew (title + house, not the farm). Baked titles often included (Terraria, Hollow Knight, Stardew). Soft pink halos on busy art. |
| u2net | 0.20 | 0.97 | Same picks, cleaner and more compact: Among Us, Subnautica (diver + pod), Portal 2 (whole figure), Terraria, Hollow Knight (with title), Persona 5 head; Celeste returns the title only. Hades faint. |
| isnet-anime | 0.24 | 0.53 | All-or-nothing: tight character mask on Among Us (+ other crewmates), Terraria (knight WITHOUT the title - a plus), Celeste (characters, whole), Cyberpunk, Subnautica diver. Empty (<0.1% area) on Portal 2, Hollow Knight, Stardew, Tetris, Elden Ring; fills the whole frame on Persona 5 (87%) and Hades (65%). |
| isnet-general | 0.15 | 0.73 | Good on Among Us / Portal 2 / Subnautica / Cyberpunk; ghost-faint (alpha < 0.5) on Terraria, Celeste, Persona 5, Hades. No better than u2net. |

Answer to "is the subject a whole compact character?": depth cut = rarely (a nearest-blob heuristic); u2net(p) = in ~7/12 (with the title attached on 3); IS-Net-Anime = in ~5/12 and a clean cut when it works, but it returns nothing or the whole frame otherwise, so it needs a fallback and a fraction gate (0.03-0.6) exactly like `fg_alpha`. The best cheap combo, if the cut-out family is pursued: u2netp mask AND NOT baked-title boxes (`vhs_scan.title_boxes`), gate on area fraction and largest-blob share (>= 0.85), fall back to depth cut.

Time (CPU, 600x900 in): u2netp 0.13 s (max 0.19), u2net 0.23 s, isnet-anime 0.61 s (max 0.65), isnet-general 0.58 s. Session load: 0.08 / 0.36 / 0.35 / 0.33 s.

## 2. Baked-title inpainting (MI-GAN pipeline v2 vs `cv2.inpaint` TELEA)
8 games: Stardew Valley, Subnautica, Celeste, Hollow Knight, Terraria, Persona 5, Hades, Portal 2. Boxes = `Docs/Corpus/scan/<id>.json` (PP-OCRv4 title boxes). Three masks tried:
- A = tight glyph mask (`vhs_scan.glyph_mask(grow=11, thr=.2)`)
- B = fat glyph mask (grow 27, thr .1, closed with 31 px ellipse)
- C = whole title boxes + 4 px

**Contract of `migan_pipeline_v2.onnx` (verified):** inputs `image` uint8 NCHW RGB 0..255 (any H x W, batch 1) and `mask` uint8 N1HW with **255 = keep, 0 = hole** (inverted vs. cv2.inpaint); output `result` uint8 NCHW RGB. The graph crops around the mask, resizes to 512, runs the net, blends back inside the graph; no -1..1 scaling needed. Pixels far from the hole come back unchanged only approximately (max abs diff 6-26 levels on non-hole pixels, from the in-graph crop/resize round trip), so paste the result back only inside a dilated mask if bit-exactness matters. The raw `migan.onnx` has the same signature (uint8, 255 = keep), works on a 512x512 window (0.47 s), returns non-hole pixels exactly.

Results (sheet `models_inpaint_compare.jpg`; hole = 1.7-6.5% of the capsule for A, 3-20% for C):
- Glyph masks (A, B) FAIL for both methods: the title's outline / glow / anti-aliasing stays and the result is a ghost of the title (TELEA = grey smear, MI-GAN = distorted "SUBN..TICA" letter fragments). The DB prob-map core is too thin for stylised, outlined titles.
- Whole-box mask C + MI-GAN: **usable on Subnautica, Portal 2, Hades, Terraria, Persona 5 (the P5 mark was not in a box and stays), Stardew** - the title region is replaced by plausible water / panel / ink-red / foliage texture, no smear at normal size, mild softness on close zoom. **Not usable**: Celeste (title overlaps the mountain peak: peak is bitten, melted blob), Hollow Knight (ornament below the title stays as a smeared remnant + red blob). Stardew's third box removed a few small sprites (box was too generous).
- TELEA with mask C was not shown (it is a flat smear for any mask this big; `Scipts/title_inpaint.py` remains the negative baseline). TELEA with the fat mask B: 0.03 s but blurred streaks.
- Rule of thumb: works when the background behind the title is smooth or repetitive; fails when the title covers a defined shape (mountain, ornament, face).
- Time: MI-GAN 0.50-0.61 s per 600x900 capsule (max 0.95 first run), TELEA 0.03 s.
Recommendation: ship-candidate, gated: use only when the title box sits on low-detail background (e.g. local edge density / depth variance low, or inpaint-then-check that the filled area has low gradient and the seam delta is small); otherwise keep the title (the engine already has title-aware layouts). Needs ORT (+14.9 MB) so total about +43 MB.

## 3. Upscaling (realesr-general-x4v3 vs Lanczos)
ONNX input is a **fixed 128x128 float NCHW RGB 0..1** tile -> 512x512; larger images need tiling (128 tiles, 16 px margin discarded, reflect padding; implemented in the test script). 0.076 s per tile; 300x450 -> 1200x1800 = 1.8 s; 600x900 -> 2400x3600 would be about 8 s.
Restoration proxy (256 px window, downscaled to 128, upscaled): ESRGAN is much crisper than Lanczos at 2x and 4x (Celeste linework, Hollow Knight ornament, Terraria armour, Stardew bricks) but adds oversharpened "painted/plastic" edges, boosted contrast, and drifts from the source (PSNR vs original 24.6 dB vs Lanczos 37.7 dB, i.e. it is not faithful). For a stylizer that then applies VHS blur / noise / grain, the benefit is low; for a very small user capsule it could rescue detail. Licence: this ONNX is a third-party re-export without a licence tag (upstream BSD-3-Clause) - do not ship it; export our own from the official `.pth` if ever wanted.

## Ship / no-ship with cost reasoning
Value-per-cost ranking (all need ORT +14.9 MB once, except where noted):
1. MI-GAN pipeline v2: 28 MB for a feature nothing else gives (clean title removal on smooth backgrounds). Ship candidate, gated, optional download.
2. U-2-Netp: 4.6 MB, 0.13 s; modest quality, better than the depth blob on about half the covers, adds the "whole character" case when combined with the title-box subtraction and gates. Ship candidate if the cutposter/layered family stays a priority; otherwise leave dev-time.
3. U-2-Net full, IS-Net-Anime, IS-Net-general: 176-179 MB each, no clear win -> no-ship. Revisit IS-Net-Anime only as a download-on-demand "character cut-out" for anime-style art with fp16/int8 conversion (not tested), given it is both the best on clean characters and the worst failure mode elsewhere.
4. realesr-general-x4v3: no-ship (licence on the ONNX, look, 1.8 s+).

All files remain in `Models/` (dev-time, not in the shipping set); move them to the local models folder later (see `Models/README.md`).

## 4. Engine module `Scipts/vhs_models.py` (added 2026-10-30; tests `Build/test_vhs_models.py`, sheet `Build/preview/vhs_models_check.jpg`)
Standalone, lazy-ORT wrapper: `inpaint_title(rgb, boxes_px, pad=4)`, `inpaint_strip(rgb, side, px, extend=False)`, `subject_alpha(rgb, title_boxes)`; every function returns None (never raises) when onnxruntime / a model file is missing or a quality gate says no. Model lookup identical to `vhs_scan` (`VHS_MODELS` > `../Models` > `./Models` > exe dir > bundle). One ORT session alive at a time, lock-protected; results and gate rejections cached in `%TEMP%/vhs_models_cache` (`VHS_MODELS_CACHE=0` disables).
- **Requirement (pip / sidecar build):** `pip install onnxruntime` (tested 1.20.1, CPU wheel, ~15 MB in the frozen exe, MIT) plus the existing numpy + opencv-python. Models to ship next to the exe in `Models/`: `migan_pipeline_v2.onnx` (28 MB, MIT weights) and `u2netp.onnx` (4.6 MB, Apache-2.0). PyInstaller: add `onnxruntime` to hiddenimports and collect its `capi/*.dll`.
- **ORT options that matter:** `enable_cpu_mem_arena=True` and `enable_mem_pattern=True` set explicitly (0.55 s vs 1.3-1.9 s for MI-GAN with them off/default), fixed `intra_op_num_threads` (default min(4, cpus), env `VHS_MODELS_THREADS`) -> bit-identical output run to run and across session reloads.
- **Drift:** with the module's compositing everything beyond hole + 6 px feather is bit-identical to the input (the raw pipeline drifted only 1 level on the Subnautica test mask here, up to 26 on other masks).
- **Gate numbers on the corpus** (hole cap 12%, ring/fill gradient, seam, residual text): 5/11 covers with baked titles pass; of the 8 human-labelled covers 3/6 good pass (the other 3 only fail the size cap: Terraria 19.9%, Hades 16.7%, Stardew 14.8%) and 0/2 bad pass (Celeste = ghost texture, Hollow Knight = busy ring). Known gate holes: Cyberpunk passes although part of the logo lies outside the OCR boxes (the gate cannot see text outside the hole); `pad=20` lets Celeste through.

## 5. v3 re-test for the whole-figure cut-out (2026-11-14)
Set: Selaco + the 50 `ref55` capsules, 600x900, CPU, 4 threads. Sheets: `Docs/Reviews/v3-round3/masks-*.jpg` (capsule | U-2-Netp | old `depth_fx.fg_alpha` | new `vhs_models.subject_depth`).

| Model | Size | Time / capsule | Verdict |
|---|---|---|---|
| U-2-Netp (shipped) | 4.4 MB | 0.12 s | Finds the bright / salient part: Selaco = head + chest, Hades / Doom Eternal = nothing |
| BiRefNet-lite fp16 (onnx-community/BiRefNet_lite-ONNX) | 109 MB | 10 s (fixed 1024x1024 input) | Best mask of all (Selaco whole, clean edge). Rejected on time and size |
| Depth Anything V2 small int8 (onnx-community/depth-anything-v2-small, model_quantized) | 26 MB | 0.30 s at 350x518 | **Shipped from v3.** With `subject_depth` it gives the whole figure on most character art. fp16 variant (47 MB, 0.41 s) is no better |

`subject_depth` gate: `ok` (clean character) = depth step across the outline >= .20, main blob height >= 40 %, area >= 8 %; `layer_ok` (good enough for stripes-behind) = step >= .16. Weak cases (step < .16, fall back to U-2-Netp): 100 Asian Cats, AimLab, Amnesia, Ball x Pit, Google Earth VR, Half-Life, Oblivion, Twelve Minutes: flat or logo-only art, correctly refused.
Not tested: EfficientSAM-Ti (needs a box prompt; the depth blob could supply it if edges ever need to be sharper).
