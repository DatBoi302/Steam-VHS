# Delivering the generator inside an app

Match the host's runtime. Decision made for a Lua/TypeScript Steam plugin (no Python on user PCs, backend is Lua):

| Option | Verdict |
|---|---|
| Run Python in the host | no: not available |
| Port the engine to canvas/WebGL | possible long-term (~3 k lines, numpy/opencv model to rewrite); keep the Python engine as the visual "golden" |
| **Frozen sidecar executable** | chosen: PyInstaller onedir, started hidden by the host (`CreateProcessW` + `CREATE_NO_WINDOW`) |

## Sidecar protocol (JSON in/out, no network, no console)
`--version`, `--options` (families, value lists, UI schema, weights, preset catalogue), `--presets` (each also writes `--result f`: a Lua caller cannot capture stdout), `--job job.json [--result r.json]`, `--batch jobs.json --result r.json [--progress p.json]`, `--serve` (JSON lines). Job = `{id, capsule, out, seed, meta, assets:{logo,hero,icon}, pool, style, variants, meta_use}`; result echoes the **style actually used**. Write result/progress files atomically (tmp + replace) so a polling UI never reads half a file.

## Build notes
- onedir (not onefile: no unpack delay, fewer antivirus flags). Exclude tkinter/matplotlib/scipy/pandas; delete opencv's ffmpeg dll and Pillow's avif/webp codecs: 163 MB -> 128 MB (52 MB zipped).
- Fonts ship beside the exe; a frozen build must never download (raises if a font is missing).
- Speed: ~2-3.4 s per cover warm, ~2.9 s cold one-shot; batch in ONE process, poll `progress.json` (plugin RPC is serial).
- Rebuild only at the final greenlit build (the dev loop runs the Python directly).
- Validate that `capsule`/`out` paths lie inside the host's own folders: the sidecar trusts its caller.

## Metadata layer in the host language
Port the pure mapping (`steamMeta.ts`) and keep a **parity test** that runs it against the Python mapper on a cached corpus (0 mismatches required).

## Frozen-build traps (v2)
- **Every file read resolves from one frozen-aware helper** (exe dir when `sys.frozen`, env override otherwise). Two modules used `__file__` and silently fell back (glyph assets missing; sticker fonts replaced by a default font). Nothing crashed, the output just differed. Catch it with a frozen-vs-Python parity run on real jobs, model cache off.
- Ship `assets/` + `Models/` + `fonts/` + `resources/` beside the exe, add them to the build script, list them in the API reference.
- Models run through onnxruntime (CPU) and cache results in a temp folder: let the host move the cache.
- Bundle ~195 MB (94 MB zipped) with four small ONNX models; unsigned exes can trip antivirus.
- In Lua use forward slashes in paths (a backslash-v is a control character).
- Logic mirrored in the host language (the metadata mapper) needs a golden dump + parity test; re-dump on every change.
- A hand-off bundle that worked: exe, source, an API reference *generated from the live dataclasses / schema / presets*, a changelog against the previous hand-off, a wiring checklist with acceptance tests, examples whose expected outputs were rendered by the exe, preview images + manifest.
