# Artworks VHS Stylizer: project rules for every agent

Adds to the global rules (`~/.agents/AGENTS.md`). Start with `.agents/handoff.md`, then `Docs/CURRENT-STATE.md`.

## Owner's standing rules
1. Never judge by code alone. ALWAYS look at the render, several seeds and games, before calling anything fixed or accepting a weak result.
2. Expect compaction after every turn: update `.agents/handoff.md` and the live checklist after each chunk of work.
3. Fix CLASSES of problems for any game, the certain and best way, not the cheap way. Anything needing the owner is collected and asked together.
4. Never `git commit` unless asked. Sub-agents Haiku and read-only. The owner's name and email stay private.
5. Never remove a visual feature without proposing it to the owner first.
6. Sleeved artworks (profiles `sealed` / `mint`, anything under plastic) can NEVER carry damage. The Pristine wear preset is ~50 % sleeved, ~33 % unsleeved but perfect, the rest faint wear (a soft corner); never moderate or sun damage. Any new damage layer must be gated off for sleeved profiles (use the profile key `fold` or its own key set to 0).

## Working process (owner, 2026-11-26)
- `Docs/SCOPE.md` is the one-page map (NOW / NEXT / LATER + the owner's vision). Keep it current; shipping a stable build comes before new features.
- Never sit idle while a sheet or batch renders: start it with `run_in_background`, and meanwhile render ONE cover at full resolution and critique it, or do docs.
- Live testing: owner reports go to `Docs/LiveTest-Issues.md` as LT codes and are ticked only when fixed and seen. Use `Scipts/dev/live_sample.py` (the owner's real Steam library) for the critique loop; look at single covers at full size, not only sheets. `Scipts/dev/inspect_cover.py --appid N|--ref NAME|--job FILE [--seed S] [--family F]` writes annotated.png (every print boxed + labelled), zoom.png (x3 crops of spine / title / each mark) and report.txt (every AD decision): use it to LOCATE and EXPLAIN a problem before touching code.
- Build a tool when a question keeps coming back (examples: `dev/proto/mark_heat.py` for where marks land, `dev/proto/mark_catalogue.py` for mark kinds). Keep such tools in `Scipts/dev/`, not the scratchpad.

## Flag ledger (strict)
Every flag a caller can set (sidecar CLI command, job or result field, player control, env switch, style field) is logged in `Docs/guides/FLAGS-AND-CONTROLS.md` in the SAME change that adds, renames or removes it: one row in section 0 (date, kind, name, default, effect, what the plugin must do) and the full entry in its own section. The plugin agent builds from that file; "I'll document it later" is not allowed. `--options` stays the machine-readable truth; keep the two in step.

## Models: modular, optional, flexible (strict)
- Every model is an optional download unless the owner says otherwise. The engine must render without it, take a documented fallback, and report it in `used.fallbacks`. A missing model is never a crash.
- Look a model up by file name through `vhs_models._find`; no hard-coded paths; report presence in `--options --for-job` -> `facts.models`.
- Give each model role a switch (job field + env) so the plugin and A/B tests can choose, and keep the previous model as the fallback when a better one is added.
- Log every new or changed model in `Docs/guides/MODELS-HANDOFF.md` (file, size, role, source, licence, fallback, switch) and `Docs/research/MODEL-USAGE.md` (how it is fed, what was tested, the render that proves it).
- Bump the cache key in `vhs_models` whenever fill / cut-out code changes, or old results show.
- Size is no concern in dev; never ship a model unlicensed.

## Where things live
Live work: `Docs/ToDo-WearAndModels.md` (current focuses), `Docs/Issues.md` (open bugs), `Docs/Round12-Checklist.md` (pass log), `Docs/ToDo.md` (critique loop). Parity: `python Scipts/rebaseline.py` after a deliberate look change, then `--check` alone. Safety net: `python -m pytest Scipts/tests -q -m "not slow"` (contract, determinism, invariants) before and after every refactor step; `python Scipts/dev/lab.py` is the one dev command (render / why / ab / sweep / parity / consts / docs / tools); `lab.py why GAME --seed N` prints what each render stage saw and chose; after changing a render stage or a style field run `lab.py docs` (a fast test fails on stale generated docs). The refactor plan and its progress log: `Docs/CODEBASE-PASS.md`. Engine code: `Scipts/engine/` (map: `Docs/guides/ENGINE-MAP.md`; AD decisions: `Docs/guides/AD-MAP.md` section A, generated; regenerate both with `python Scipts/dev/lab.py docs`); `vhs_engine.py` is the facade; set engine names only with `vhs_engine.tune(name, value)`.
