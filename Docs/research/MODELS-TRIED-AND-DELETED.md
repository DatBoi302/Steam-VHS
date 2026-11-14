# Models tried and deleted (2026-11-05, owner-approved)
Do not re-download these without a new reason; verdicts are from `MODEL-RESULTS.md` / `MODEL-OPTIONS.md`. Re-download sources are in the right-hand column.

| File | Size | Used for | Verdict | Source |
|---|---|---|---|---|
| depth_anything_v2_small_model_fp16.onnx / _quantized.onnx | 47 / 26 MB | depth map -> subject cut-out (`depth_fx.py`, `layered` family) | excellent maps, dev-time only (too heavy to ship); cached maps stay in `Docs/Corpus/scan/*_depth.png`; the shipped U-2-Netp supplies the subject instead | huggingface.co/onnx-community/depth-anything-v2-small |
| u2net.onnx | 168 MB | salient subject | no better than u2netp for this use; too big | rembg release v0.0.0 |
| isnet-general-use.onnx | 170 MB | subject (DIS) | no gain over u2netp | rembg release v0.0.0 |
| isnetis.onnx (IS-Net-Anime) | 168 MB | anime subject | good on anime only, too big | huggingface.co/skytnt/anime-seg |
| migan.onnx | 28 MB | raw MI-GAN | the `migan_pipeline_v2.onnx` (shipped) does crop / resize / blend in-graph | huggingface.co/andraniksargsyan/migan |
| realesr-general-x4v3.onnx | 4.7 MB | upscaling | fixed 128x128 input, no licence tag: test only, never ship | huggingface.co/tamnvcc/Real-ESRGAN-General-x4v3_float |

Kept (shipped): `face_detection_yunet_2023mar.onnx`, `text_det_ppocrv4.onnx`, `migan_pipeline_v2.onnx`, `u2netp.onnx`.

Also deleted today: `Docs/Corpus/ref55/out_*` and `t*` (old per-family test renders; regenerate any with `python Scipts/ref55.py --family <fam>`), `Build/_old/` (earlier scratch, baselines untouched).
