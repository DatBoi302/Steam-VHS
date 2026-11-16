# Decisions (settled; one line each)

- v2 seeds may break in v3 (owner, 2026-11-13); plugin edits allowed where the engine needs them, uncommitted in the plugin repo.
- Shipped exe stays 2.0.3 until the owner greenlights a final build (frozen sidecar rebuild rule).
- Players burst, GOTY laurels, sticker phrases: leave as they are (owner, round 12).
- "1-in-4" is only the score-badge tilt chance on rough families, not title variants.
- Baked titles keep a partial look: `EXACT_BLEED` .35 colour + `EXACT_TEX` 1.0 texture (owner's idea; 0% effect stuck out).
- Cut-out families on a logo-only capsule redraw to another family instead of cutting out the black ground.
- Fixes are for CLASSES of problem, never one game's symptom; owner-needed items are collected and asked at the end.
- Baselines are re-saved only after a deliberate look change and verified with `--check` (owner allowed re-baselining freely since pass 3).
- Nothing is committed unless the owner asks.
- Documenting all flags / sidecar CLI / controls / env switches / optional models is mandatory before the plugin handoff.
