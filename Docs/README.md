# Docs map

**Start with [`CURRENT-STATE.md`](CURRENT-STATE.md)** (what exists, layout, commands, open items). **What assets exist:** [`ASSET-CATALOGUE.md`](ASSET-CATALOGUE.md).

| Folder | Contents |
|---|---|
| `guides/` | live how-tos and specs: **`FLAGS-AND-CONTROLS.md` (every flag, sidecar command, job field, control, env switch, model, dev tool: start here for anything a caller can set)**, `MODELS-HANDOFF.md` (every model as an optional package, for the plugin agent), `CRITIQUE-LOOP.md` (the iterate / critique / verify workflow), `INTEGRATION.md` (sidecar -> plugin), `PLUGIN-UX.md`, `METADATA.md`, `PERF.md`, `PRESETS-AND-PREVIEWS.md`, `CUTOUT-SPEC.md`, `CONSTRAINTS-AUDIT.md` (why the constraint registry exists) |
| `research/` | findings that led to decisions: models (`MODEL-OPTIONS`, `MODEL-RESULTS`), reference studies (`SGDB-FINDINGS`, `REFERENCE-FINDINGS`), audits (`SYMBOL-DUPLICATES`, `WEIGHTS-AUDIT`, `MODELS-TRIED-AND-DELETED`) |
| `history/` | `IDEAS-AND-FEEDBACK.md` (the running round-by-round log of every ruling), `PLAN.md` (v1 plan), the v2 roadmaps (`RoadMapV2_Final.md` owner, `RoadMapV2_Plan.md` mine), the 2026-10-20 handoff, the first-session overlay notes, `REVIEW-WORKFLOW.md` (session-2 rubric) |
| `Examples/` | reference material (see `Examples/README.md`); `Examples/RoadMapRef/` = the owner's v2 reference drop |
| `Reviews/` | the owner's review notes + screenshots |
| `Corpus/` | engine test data (capsules, scans, caches, named games, SGDB) |
| `Proof-of-Concept/` | the original proof of concept |

Live work files in `Docs/`: `ToDo-WearAndModels.md` (current focuses: wear & tear, model work), `Round12-Checklist.md` (pass log + owner rules), `Issues.md` (open bugs only), `ToDo.md` (the critique loop), `Targets.md` (owner's spine/face leads), `v3-ToDo.md` (v3 plan, 65 KB). Agent state: `../.agents/` (`handoff.md`, `notes.md`, `decisions.md`). Old handoff / issue logs: `history/HANDOFF-v3-rounds1-12-archive.md`, `history/Issues-rounds9-12-archive.md`. `temp/` holds the owner's pasted clipboard images. Review sheets: `Reviews/v3-round12/` (`p3`, `p4` latest; `archive-passes1-2`).

Moves of 2026-11-05 are listed in `history/MOVES-2026-11-05.md`.
- Wear map (where / how each wear effect is applied, tuning): `guides/WEAR-MAP.md`
