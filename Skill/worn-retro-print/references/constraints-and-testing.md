# Constraints, lint, determinism and test tooling

## The constraint registry (why the same bug classes stopped coming back)
Every printed item goes through one layer: `stamp(ink, image, xy, kind, mask, panel=)` and `reg('text', rect)` register it (`kind`, box, panel face / spine). The registry gives you, for free: duplicate gate (one rating box / studio mark per cover), safe-margin clamp, **overlap penalties** (`obstacle_pen(rect)` for placing a sticker on the emptiest corner), and a lint of the finished layout. Per-render state lives in two dicts: `LAYOUT` (the picture window `box`, `vhs_rect`, `ground`, `own_title`, `hero_used` ...) and `FOCUS` (protected boxes: faces, baked title, subject mask; maps from capsule coordinates into whatever crop / fit the builder used).

Protected content comes from models: a face detector (YuNet), a text detector for baked titles (PP-OCR), a subject cut-out (U-2-Netp), a title paint-out (MI-GAN, gated). Every model call returns None instead of raising; the engine is pure numpy when a model is missing, so the frozen build must ship them.

Lint types: `covered` (something sits on a face / title), `clip-window` (a crop cuts protected content), `overflow` (text out of its box), `double-title` (the family prints its own title over a baked one), `margin`, `seam`, `duplicate`. Log them; they are informational at runtime.

## Determinism and parity
- `render(source, meta, seed, style)` is a pure function; seed = a stable id (appid), re-roll = id + n. Separate random streams per concern (art director, wear band, VHS pass, ...) so adding a feature never reshuffles the other choices of a seed.
- **Baselines**: render a fixed corpus at three seed offsets and save PNGs. After a *look* change re-save; after a *speed* change compare (tolerance 1 level; aim for 0). Run the check alone.
- **Perf rules that kept parity**: accumulate into ROI slices instead of full-frame arrays; memoise pure helpers per call; prune candidates by a cheap prior; never swap an argsort for argpartition (ties), never change an RNG call order.
- **Frozen-build parity** (`exe_parity.py`): render the same real jobs through the exe and through Python; max pixel diff must be 0 - once with the model cache on, once off. It caught two real bugs in v2: assets (glyph pool) and fonts (stickers) resolved from `__file__`, which does not exist beside a frozen exe. Rule: every module that reads a file resolves its path from one frozen-aware helper (exe dir when `sys.frozen`), with an env override.
- **Port parity**: any logic mirrored in another language (the TypeScript metadata mapper) gets a golden dump + a test; re-dump after every change (v2's title-split rule had drifted).

## Tooling worth having from day one
| Tool | Purpose |
|---|---|
| `review_sheet.py items.json out.jpg --cols N --scale S` | the daily driver: any list of (source, seed, style overrides, caption) -> one labelled sheet |
| `lintrun.py --variants N [--labels]` + env `VHS_LINT_FAMILY=<fam>` | corpus lint; forced single-family stress |
| `rebaseline.py [--check]` | parity loop in one command |
| `bench.py [--workers N] [--profile]`, `lprof.py` | timing / line profile |
| `spine_audit`-style numeric audits | turn a visual complaint into a number |
| `make_preview_cards.py`, `make_delivery.py` | reproducible hand-off artefacts |

## Measure control applicability, do not guess it (2026-11-06)
A UI schema that lists which templates each control affects drifts from the code (one list named a family id that did not exist; another omitted 10 templates; a "busy" pin was dead because nothing read it). Generate the table: render every value of every control on every template at a fixed seed and record whether the pixels change (`applic_sweep.py`, ~30 min on 7 cores, background it). Do the same for "which data field does each template print" (blank the field, diff). Read the dead controls off the same table (no template reacts -> do not ship a control). Ship the result in the schema (`families`) and a generated doc, and re-run it when a template or control changes.

Two more rules from the same round: (1) also measure **control dependencies** (control A inert unless control B has certain values: `dep_sweep.py`) and ship them as `requires` in the schema so a UI can dim; (2) a restriction passed to the generator (an allowed-family list) must be honoured by **every fallback path**, and a list of one means *pinned*: the title-safe swap used to leave a one-entry pool on ~30 % of covers. Test restrictions across the corpus and report, in the result, what was actually produced versus requested (`used.family`, `family_swapped`).
