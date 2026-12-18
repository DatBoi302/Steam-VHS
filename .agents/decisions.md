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
- Every model is an optional download unless the owner says otherwise (engine falls back, reports in `used.fallbacks`); every flag is logged in the flag ledger when added (owner, 2026-11-16; rules in `AGENTS.md`).
- LaMa is the default title filler when installed, MI-GAN the fallback (MI-GAN crop / scale / tile tricks did not help).
- Documenting all flags / sidecar CLI / controls / env switches / optional models is mandatory before the plugin handoff.
- Seeds: quality comes first; seed stability is a bonus (owner 2026-11-24). Prefer stable seeds after the first public build (never rename a named stream in `engine/dice.py` casually; a new choice gets a NEW name), but a re-roll that makes the stylizer better is allowed: log it as a ledger row.
- Hard rules (legible, non-doubled title; sleeved = never damaged) hold under EVERY policy, random included. Random drops the AD's taste (dice rules), never hard rules. A user pin wins through a fallback that keeps the rule's intent (pinned family on an un-erasable title -> crop the title; damage kinds pinned on a sealed tape -> ignored); add fallbacks so pins almost always work; a pin fails only when no output avoids breaking a hard rule (owner 2026-11-24).
- A pinned tear on a sleeved profile is refused (hard rule beats a pin; 2026-11-25). `FORCE_DAMAGE` (dev `tune` switch for decal sheets, never reachable by a caller) is exempt.
- Title hard rule lives in the AD's family draw (AD1, 2026-11-25): own-title / logo-print families get weight 0 when the baked title cannot be painted out (`engine/ad.py: title_doubles`, mirrors the render). The render's swap stays as a logged safety net; pins still take the crop / bigger-fill path.
- Models ship inside the Stylizer package (owner, 2026-12-12): most users want them and the size was the only reason they were optional. The engine still renders without any model (fallbacks stay); "optional" now means optional to the code, not a separate download.
