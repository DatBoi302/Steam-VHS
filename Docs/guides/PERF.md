# Engine performance (2026-10-25)

| Measure (24 corpus covers, this PC: 12C/20T) | Before | After |
|---|---|---|
| single process, per cover (art_direct + render) | 1.7 s | **0.73 s** |
| `vhs_sidecar --batch` 24 jobs, serial (`--workers 1`) | ~41 s | 18 s |
| `vhs_sidecar --batch` 24 jobs, auto workers (6) | n/a | **7 s** |
| `corpus.py` (24 covers + sheets, 8 workers) | ~45 s | **8.5 s** |

Output is pixel-identical up to float32 rounding (max 1/255 on ~10 pixels per cover; checked on 3 seed sets x 24 covers = 72 covers).
Caveat: `ext_quilt`'s matmul SSD is a *reformulated* computation feeding a discrete `argmin`; a near-tie could pick a different source block (a visible texture change, not rounding). Not seen in 72 covers, but it is the first suspect for any unexplained change in an extended edge.

## What changed (all in `Scipts/`)
- `crease` (52% of old render time): evaluates only the segment's bounding box + `CREASE_MARGIN` (96 px), slicing the same cached noise arrays. `crease_full` keeps the reference version.
- `corner_wear`: works on a `CORNER_ROI` (96 px) square per corner. `ss_layer`: resizes only the drawn bbox (+4 px LANCZOS support).
- `ext_quilt`: SSD search over all shifts/candidates as one float64 matmul instead of `np.roll` of the candidate stack per shift.
- `Noise.lf/hf`: in-place min/max normalisation (`cv2.minMaxLoc`).
- Sidecar: `--workers N` (default auto = min(cpu-1, 6), serial below 3 jobs), `compress_level=3` PNG (same size, ~25% faster). `variants` jobs run in the pool too.
- Pool = spawn processes with `cv2.setNumThreads(1)`. Not threads: `ASSETS`/`LAYOUT` are module globals.
- Scaling is ~3x, not 6x (memory-bound numpy, hybrid cores, Defender). More workers than ~8 gain nothing.

## Tools
| Script | Use |
|---|---|
| `bench.py` | per-cover timing; `--profile`; `--save DIR` / `--compare DIR --seed-offset N` parity (tol 1); `--workers N` |
| `lprof.py render corner_wear` | line-level profile (needs `pip install line_profiler`) |
| `preview.py` | pooled render -> ONE labelled downscaled JPG sheet (`--only`, `--variants`, `--style '{"family":"ribbon"}'`, `--scale`) in `Build/preview/` |
| `corpus_jobs.py` | corpus -> sidecar `--batch` jobs file (end-to-end sidecar test) |
| `corpus.py --workers N` | full corpus + sheets, pooled |

Baselines `Build/baseline*` are the PRE-optimisation engine. After any deliberate look change re-save them (`bench.py --save`).

## Not done / next
- Frozen sidecar not rebuilt (per v10 rule): test `--workers` in the PyInstaller build (`multiprocessing.freeze_support()` is in place) before shipping. `--serve` (persistent process, no ~0.6 s import per launch) exists but `vhs_cover.lua` doesn't use it.
- Remaining single-thread cost (~0.73 s): noise field generation ~25% (full-frame by design: min/max normalisation is global), `build_ink` ~25%, render body full-frame float32 ops ~30%. Further gains need approximations (not bit-faithful) or a draft-resolution mode.

## Perf pass 2026-11-04 (roadmap step 6)
Measured with `bench.py` on the same 24 covers: engine v2 had drifted to **2.9 s / cover single process** (was 0.73 s on 2026-10-25, but that engine had no inpaint / subject cut-out / glyph masks / film v2). Two regressions of mine found by `cProfile` and fixed:
- `apply_film.ridge()` (edge crinkles + pleats, ~280 calls per sealed cover) ran full-frame passes (zeros, 2 blurs, 2 rolls on 600x900): now works on the crease's bounding box + blur reach. 3.3 s -> ~.15 s per sealed cover.
- the tape-notch spot search (`st.cutout == 'face'`, 14 tries since the Balatro fix) built a 3x-supersampled morphology mask per try (~90 ms): `cutout_geom(..., rect_only=True)` ranks spots from the polygon's own extent, only the winner's mask is built. 
Result: **1.29 s / cover single, 463 ms / cover wall with 6 workers** (was 744 ms with 6 workers earlier today). Remaining profile: `render()` body full-frame float ops ~21 %, `crease` ~16 %, noise fields ~9 %, extension (`extend_side` quilt) ~13 %, models (YuNet / U2-Net / MI-GAN) ~4 % + cached. Parity re-baselined (notch spots and film edge wrap differ slightly). Not touched: speed of the inpaint 2x/3x retry (only runs on busy rings), frozen sidecar not rebuilt.

## Perf pass, 2026-11-05 (after roadmap families 6-8)
Corpus (24 covers): single process 1311 -> ~1170 ms/cover, pooled (6 workers) 463 -> 433 ms/cover. All changes bit-identical (parity maxdiff 0) except where stated.
- `crease()` returns ROI slices (`roi=True`); render accumulates them in place (Hm / crack / rub) instead of building 3 full-frame arrays per crease and summing them.
- `extend_lab.choose_mode`: `lowfreq_extrapolation` + `quiet_depth` are memoised per call (shared by all candidate modes and the critic); a candidate whose prior alone is >= the best score so far is never rendered (score = critic >= 0 + prior, strict `<`, so it cannot win).
- `dot_matrix` (dotmatrix family) rewritten with a 48-radius lookup table: 0.47 s -> 0.03 s per call.
- Tried and rejected: `argpartition` instead of `argsort` in `spine_match` (maxdiff 1, no measurable gain); float32 `hf()` noise (changes every grain stream, ~4 % gain).
- What remains (cProfile, 24 covers): render() own time ~5.7 s (full-frame float ops), `crease` own ~2 s (the exps on each 150x900 ROI), `cv2.dnn` forward ~1.9 s (face / subject models), noise generation ~2.5 s.
