# Models: handoff for the plugin agent (optional downloadable packages)

Owner rule (2026-11-16): **every model is an optional download unless the owner says otherwise.** The engine must render without any of them (a missing model = a documented fallback, never a crash) and must say so in `used.fallbacks`. Keep this file current whenever a model is added, swapped, or changes its role (see `AGENTS.md`).

Owner permission (2026-12-16): agents may source and download new models, test candidates, and integrate them when render evidence is favorable. Dev model size is not a constraint; shipped models must be licensed, optional, and have a documented fallback/switch per the project rules. No new model was needed for the current logo-separation work.

## How the engine finds and reports models
- Folder search order: `VHS_MODELS` env > `../Models` > `./Models` > `<exe dir>/Models` > `<bundle>/Models` (`vhs_models._find`). File name = the key. Drop the file in, no config.
- Needs `onnxruntime` (bundled in the exe, about +15 MB) except YuNet and the PP-OCR detector, which run on OpenCV dnn.
- What is installed: `vhs_sidecar --options --for-job job.json` -> `for_job.facts.models` = `{depth, cutout, cutout_best, fill_lama, fill_migan, fill_in_use}`.
- One ORT session is alive at a time; models load on first use, results are cached on disk (`VHS_MODELS_CACHE`).

## Packages
| Package (file) | Size | Role | Tier today | When absent | Switch (job field / env) | Source, licence |
|---|---|---|---|---|---|---|
| `face_detection_yunet_2023mar.onnx` | 0.2 MB | face boxes | bundled | no face protection | none | opencv_zoo, MIT |
| `text_det_ppocrv4.onnx` | 4.7 MB | baked-title boxes, glyph mask | bundled | titles not found in-engine | `VHS_TITLE_DETECT` | PaddleOCR PP-OCRv4 det, Apache-2.0 |
| `u2netp.onnx` | 4.6 MB | standard subject cut-out | bundled | no cut-out families; saliency crops | `VHS_SUBJECT` | rembg release / U-2-Net, Apache-2.0 |
| `migan_pipeline_v2.onnx` | 28 MB | title paint-out, small holes and the fallback filler | bundled for now; **candidate to become optional** | title fill falls back to crop / family swap | `job.fill_model = migan` / `VHS_FILLMODEL` | andraniksargsyan/migan, MIT (training data research-licensed) |
| `lama_fp32.onnx` | 208 MB | **title paint-out, large holes** (continues figures instead of inventing objects) | **optional download** | MI-GAN is used (`for_job.facts.models.fill_in_use = migan`) | `job.fill_model = auto / lama / migan` / `VHS_FILLMODEL` | huggingface.co/Carve/LaMa-ONNX (`lama_fp32.onnx`), Apache-2.0; Places2-trained |
| `depth_anything_v2_small_q.onnx` | 27 MB | whole-figure cut-out, layering | optional (Fable proposed bundling; owner: treat as optional) | U-2-Netp alone | `VHS_DEPTHMODEL=0` | onnx-community/depth-anything-v2-small, Apache-2.0 |
| `birefnet_lite_fp16.onnx` | 115 MB | "Best (slow)" cut-out (+10-13 s a cover); not better than standard on every game | optional download | a `fallbacks` note, standard cut-out | `job.cutout_model = best` / control `cutout_quality` / `VHS_CUTOUT` | BiRefNet lite ONNX, MIT |

## What the plugin needs to build (extra downloadable package)
1. A "Download extra models" panel that lists the optional rows above with size, purpose and what changes. Host the files (or point at the source URLs above); verify by file size or SHA-256 (record hashes here when hosting is decided).
2. Save into `<plugin data>/Models/` and run the sidecar with `VHS_MODELS` pointing at it (or place beside the exe).
3. After a download or delete, call `--options --for-job` again: `facts.models` shows what is live; grey out the Best cut-out control when `cutout_best` is false (the catalogue already reports availability per control value).
4. Optionally expose `job.fill_model` (default auto is right for almost everyone).
5. Show `used.fallbacks` when a model was missing or rejected.

## Open model work
See `Docs/ToDo-WearAndModels.md`, focus 2 (usage audit of each model against its own docs, test-time tricks, catalogue of new candidates).

## Registry (2026-11-22)

All models are now described in ONE table, `Scipts/model_registry.py` (file, role, rank, size, licence, source, runtime; per role: fallback, job field, env switch). To add a model: a `ModelSpec` row there, the file in `Models/`, a row in the table above and in `Docs/research/MODEL-USAGE.md`, and a runner in `vhs_models.py` for the role. `tests/test_model_registry.py` fails if a file in `Models/` has no row. `--options --for-job` reports presence per role from this table (`facts.models.roles`, see FLAGS-AND-CONTROLS).
