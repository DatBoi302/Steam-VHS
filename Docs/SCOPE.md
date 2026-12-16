# Project scope: one page, read this first

## What this is
A Steam plugin that turns each game's library artwork into a VHS sleeve. An "Art Director" (AD) reads the artwork, decides on a look, and the engine renders it.

## Where we are (2026-11-26)
| Area | State |
|---|---|
| Looks good | Yes. The owner is happy with the current output. |
| Refactor (code structure) | **Done.** Steps 0-4 and 6-8 are complete, and step 5 phase A (every AD choice runs through `decide()` with named dice) is complete. What remains under "step 5 phase B" is tuning the look, not refactoring. |
| Safety net | Parity baselines (corpus at 3 seed offsets, plus ref55 with real logos) and fast tests. `python Scipts/rebaseline.py --check` should print PARITY OK. |
| Build | Sidecar 3.0.0 is built and installed in Steam for live testing (2026-11-26). |

**Current focused work (2026-12-16):** owner-reviewed logo/spine separation fixes are in the separate OpenCode worktree and remain uncommitted. The current gallery is `Review/live/logo-compare/feedback.html`; latest changes restore BPM readability, split Comedy Night around its mic connector, and keep Soundscape VR's ring intact. Shared `fit_spine` behavior was rendered across six families at two seeds. Rebaseline in the main checkout after owner review/merge; no sidecar rebuild yet.

## NOW: ship a stable build (in this order)
1. ~~Owner sorts glyphs and stickers~~ done; applied in the engine.
2. ~~Sort + rows + hand-applied stickers~~ done, accepted, rebaselined. Open: the emblem's look (owner: "visually sucks").
3. ~~Final checks~~ done: 164 tests, parity, exe parity 0.
4. ~~Rebuild the exe~~ done, and it is installed into the Steam plugin (`Scipts/dev/install_to_steam.ps1`).
5. The owner runs live tests in Steam and sends feedback; I fix what turns up.

## NEXT: after the build (look tuning, open items)
- Cut-out gate: let dark silhouettes through (CS2, Hitman); see `Review/Item5_cutout_gate.png`.
- Render-time odds (item 6); optional dice rename (item 7).
- Per-cover mark layout chosen by the AD (format strip / corner cluster / scattered / minimal).
- Stickers that match the cover: colour and era (see Vision).

## LATER: the full vision (owner's words, condensed)
- **A modular canvas driven by weighted factors.** The AD reads everything about the artwork: themes, colours, vibe, what it shows (person, place, thing), and Steam data (genre, tags). Each factor pushes or pulls every choice. The result is weighted, but no option is weighted so hard that it never spawns.
- **Every output is one of a kind**, apart from the seed the owner chooses on purpose.
- **Layered randomness:**
  - *Meaningful choices.* The AD makes these, weighted by the factors above.
  - *Mini-modifiers.* Pure dice that no factor would change: each item gets a small placement offset (about 0-10 px horizontal and vertical) and a tilt of a few degrees.
- **Modular additives.** Stickers and other items inherit the cover's colours and wear. Each item has a few wear pools that can stack in different combinations, so no sticker clashes with the cover (no stray blue banner on a red cover).
- **Spine glyphs show the model to copy.** Printed items stay uniform, but WHAT spawns is modular.

## How we work (so the owner is never overloaded)
- Every review sheet asks ONE question and gives a "why" line per cover.
- Messages put the decision first; detail goes in the docs.
- This file is the map. When the plan changes, this page changes.
