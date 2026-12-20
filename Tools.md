# Tools.md — Common-use / flexible levers in the Artworks VHS Stylizer worktree

> This file documents the **dev** tooling that can be relied on across many tasks. Each entry lists its purpose, primary CLI invocation, and when to use it. New or improved tools are added here as they are built under the *Principle-Build-the-Lever* pattern (deterministic script, rerunnable, safe to commit).

## 1. `Scipts/dev/lab.py`
One command for the common loops:
```
python Scipts/dev/lab.py <subcommand> [options] ...
```
Subcommands:
- `render <game> [--seed N] [--style field=value ...] [--set module.NAME=value ...] [--crop x0,y0,x1,y1] [--zoom Z] [--out file.png]`
- `why <game> [--seed N] ...` → what each render stage saw and chose (trace).
- `ab <game> --set module.NAME=A,B [--seed N] ...` → same cover twice side by side.
- `sweep [--seeds 7,19,41] [--keys a,b,c]` → every new8 game × seeds: errors + timing (no sheets).
- `parity [--save]` → rebaseline.py --check (parity loop).
- `consts [filter]` → list named tunables of engine modules.
- `docs [--check]` → regenerate all docs (ENGINE-MAP, PIPELINE A, style table, VARIABLES-REGISTRY).
- `tools [filter]` → every script in Scipts/, grouped by what it is for with one-line purpose.

**Why it's a lever:** replaces hand-made one-off scripts for the common loops (render, why, ab, sweep). Deterministic, rerunnable, no caller flags.

## 2. `Scipts/dev/live_sample.py`
Live sampler: render covers exactly as the plugin does, from the owner's REAL Steam library (`--n N --variants 1`, seeds 845020 & 239536, runs opencode1/opencode2 under Review/live/). Used for breadth checks before full renders.

## 3. `Scipts/dev/inspect_cover.py`
ONE cover, fully explained: baked title boxes, subject, faces, protected areas, lint, etc. Owner-facing review sheet input. Good for "look closely" critiques where sheets are too small.

## 4. `Scipts/dev/logo_spine_scan.py` / `logo_spine_sheet.py`
Logo spine-separation census over 557 librarycache logos → `Review/live/logo_scan/logos.csv` (wide 380, stack-fail 49, clear-gap 47, headline 27, cluster 16, small-h 13, clear-gap-rej 10, jump 6, unusable 9). Round-1 fixes in `logo_engine.py`: whole-glyph `_cut_parts`, gap recursion, cluster seeding, `_stack_finish` norm-lift, frostlabel label width 77px → vspine_text slot 426x69.

## 5. `Scipts/dev/batch_jobs.py`  *(NEW LEVER)*
Batch job runner lever: read a JSON list of job specs and execute them via `vhs_sidecar.run_job`.
```
python Scipts/dev/batch_jobs.py run --jobs jobs.json [--filter appid=636930 --filter family=colorspine] [--verbose]
python Scipts/dev/batch_jobs.py inspect --jobs jobs.json --appid 636930
```
- Loads a JSON array of job dicts (same shape as `run_job(job)` arguments).
- Filters by `appid` or `family` (repeatable filters).
- Runs each job, prints id / family / seed / out / time; exits 1 on first failure.
- Optional `--workers N` (parallelism limited by RAM/cpu; measured peak ~1400 ms per worker without models, ~650 ms with optional BiRefNet/Lama, up to 6 workers).
- Atomic result dump (`--result path`) so pollers never see half-written output.
- Placeholder stubs for `ab` and `inspect` until wired into `lab.py ab` / `inspect_cover.py`.

**Why it's a lever:** eliminates manual construction of job dictionaries and repeated calls to `S.run_job`. One pass processes every unit in one go; reviewer can rerun and diff against hand-done versions. Safe to commit.

## 6. `Scipts/dev/ad_ab.py` / `ad_odds.py` / `ad_process_map.py`
Art director process maps, odds tables, tag scores — generated from code (`Docs/guides/AD-PROCESS-MAP.svg`, `PROFILE_ODDS`, `LABEL_ODDS`). Updated after each round.

## 7. `Scipts/engine/*` (core engine)
- `engine/ad.py` — art director: family choice, wear profile, spine treatment, labels, crowding, frame, cut-out, lock, measured.
- `engine/spine.py` — spine logo fix, match face colors, stock spine styles, platform marks, glyph masks.
- `engine/focus.py` — crop / sticker must not cut/overlap protected boxes; new `self_grounded(L, a)` detector.
- `engine/style.py` — meta + Style records, PROFILES.
- `engine/pipeline.py` — order of operations of one cover (preflight, render, SPINE_EDGE_EASE, STAIN_REACH...).
- `engine/fit.py` — fit solver (letterbox removal, crop, plan_fit, extend_art).
- `engine/wear.py` — height map / base damage (crease, fold, tear, corner wear).
- `engine/parts.py` — printed parts shared by several families.
- `engine/subject.py` — cut-out subject find/gate/loose/redraw.
- `engine/title_erase.py` — baked-title erase (glyph hole, inpaint_baked, crop_clear_title, trim_logo).
- `engine/vhs_sidecar.py` — sidecar process (long-running Lua backend) invoked via `vhs_sidecar --job job.json`.
- `engine/schema.py` — STYLE_SCHEMA machine-readable truth behind `--options`.

## 8. Diag / trace scripts (uncommitted follow-up)
- `diag_color_stage.py`, `diag_spine_color.py`, `diag_spine_paths.py`, `diag_tail.py`, `diag_gap.py`, `diag_guard.py`, `diag_nfs_engine.py`, `diag_partstats.py`, `diag_round2.py`, `diag_cluster.py`, `diag_cut_sheet.py`, `diag_blobdrop_census.py`, `diag_cluster.py`, `make_spine_color_variants.py`, `build_style_fix_gallery.py`, `build_feedback_gallery.py`, `compare_marks.py`, `mark_heat.py`, `natural_marks.py`, `prestakes`, etc.
- These produce `stages.json` event logs used by `diag_spine_color.py` (color-stage trace) and `make_spine_color_variants.py` (muted ink candidate).

## 9. Make / generator scripts
- `make_api_doc.py` — Docs/guides/API-REFERENCE.md from live code.
- `make_data_table.py` — measured table of store-data changes per family.
- `make_delivery.py` — Delivery/VHS-Cover-Generator bundle.
- `make_option_cards.py`, `make_preview_cards.py`, `make_wear_plates.py`, `make_variable_registry.py`, `make_glyphs.py`, `svg_mark.py`, `ref55.py`, `fetch_ref55.py`, `model_lab.py`, `decal_close.py`, `depth_fx.py`, `family_sheet.py`, `full_sheet.py`, `gallery.py`, `preview.py`, `ref_view.py`, `card_games.py`, `corpus.py`, `stress_sheet.py`, `symbol_audit.py`, `bgp`, etc.

## 10. Existing test suite
- `Scipts/tests/test_ad_log.py`, `test_spine_logo_color.py`, `test_logo_spine_separation.py`, `test_logo_spine_separation.py`, `test_diag_*.py`, `test_bench.py`, `test_lprof.py`, etc.

---

### Token-efficiency notes for this session
- I used `ctx_execute` (Python sandbox) instead of shell for large reads/files (>200 lines), limiting context-mode output.
- Avoided reading entire monorepo files; targeted grep/search within relevant paths.
- Commands were split into focused calls rather than one giant `read`/`grep`.
- Scripts are pure Python, deterministic, and re-runnable for free.
