---
name: worn-retro-print
description: Turn any picture (cover art, poster, label, packaging, UI panel) into a believable worn, printed object - faded ink, creased and scuffed paper, shrink-wrap, stickers, period typography - by simulating the print instead of overlaying texture. Use when the user wants a vintage / retro / distressed / analog-media look (VHS sleeves, cassette and vinyl covers, rental labels, old game boxes, aged posters), a generator that makes many varied-but-plausible versions of one source image, wear presets (pristine / average / poor), or effects that sit inside the artwork rather than on top of it. Includes the full Steam library artwork pipeline of the Artworks VHS Stylizer project: 33 template families, art director with presets, constraint registry + lint, glyph pool, frozen sidecar exe, Millennium plugin hand-off, and the critique loop used to build it.
---

# Worn retro print

A worn print is believable when **damage removes ink**. Paint a cream speck over art and it reads as an overlay; take ink away so paper shows through and it reads as the same object. Everything below follows from that, and from one more: variety comes from a **grammar** (templates x seed x weights), never from stacking random filters. A third rule from building it: **the weakest template sets the quality bar** - judge the whole matrix, not the favourites.

## Pick the route

| Situation | Go to |
|---|---|
| Just make one picture look aged | run `scripts/wear.py` ([print model](references/print-model.md)); done |
| A full designed object (sleeve, label, case) with type, stickers, spine | [layout system](references/layout-system.md) + the build order below |
| Many different covers from one source, user-steerable, presets | [art direction](references/art-direction.md) |
| Source image has the wrong shape for the layout | [asset fitting](references/asset-fitting.md) |
| Keeping things consistent across the sheet (spine vs face colours, shared format marks, legibility) | [post-passes and glyphs](references/post-passes-and-glyphs.md) |
| Stickers on titles, double titles, regression-proofing, parity, tools | [constraints and testing](references/constraints-and-testing.md) |
| Adding a template | [new-family checklist](references/new-family-checklist.md) |
| Judging and improving the output round after round | [critique loop](references/critique-loop.md) |
| Plastic wrap, wear bands, profiles | [wear layers](references/wear-layers.md) |
| Steam capsules / VHS / Millennium plugin | [steam-vhs/steam-vhs.md](steam-vhs/steam-vhs.md), [steam-vhs/vhs-families.md](steam-vhs/vhs-families.md), [steam-vhs/plugin-integration.md](steam-vhs/plugin-integration.md), [steam-vhs/api-reference.md](steam-vhs/api-reference.md), [steam-vhs/wiring-checklist.md](steam-vhs/wiring-checklist.md) |
| Shipping it inside an app with no Python | [delivery](references/delivery.md) |

## Build order (each step ends on its checkable criterion)

1. **Collect the references first.** Look at 20+ real examples of the target object and measure them (spine width, margins, how much wear a *median* item has). Real items are mostly cleaner than imagination. *Done when* you can name the 3-5 layout families in the references and the default wear level.
2. **Fit the artwork.** Uniform scale only, never warp. Invent missing canvas with the critic-chosen extender, or crop on saliency; keep faces and baked titles whole (detect them; map the boxes through whatever crop was used). *Done when* no edge shows a seam, tile or mirrored lettering at 100 % zoom.
3. **Print the design onto one flat ink sheet** (picture, type, labels, spine) in a pure function `render(source, meta, seed, style) -> image`; register every printed item with one constraint layer. Treat the picture as ink: lift blacks, cap saturation, add grain, misregister channels slightly. *Done when* the unworn sheet already looks like a printed layout.
4. **Wear it subtractively** with the layer stack in [wear layers](references/wear-layers.md); film / plastic is a separate additive layer. *Done when* removing any single layer visibly changes only its own effect.
5. **Vary by grammar**: seeded choice among templates, wear profiles, palettes, label sets, weighted so neighbours differ but stay plausible; separate random streams per concern. *Done when* 24 renders of one source differ in layout AND damage.
6. **Post-passes** read the printed result and make things agree (spine colours follow the face's ground; format marks come from one pooled glyph set). *Done when* no family has a spine or mark that contradicts its face.
7. **Steer it**: `pool` (soft) + `style` (hard, wins) + presets (three selectors with All: wear band, family / group, busy-ness) + preview cards with a manifest. *Done when* every selector value has a card and a pool that visibly changes the output.
8. **Critique by looking** ([critique loop](references/critique-loop.md)): full-matrix sheets, forced-family lint, numeric audits, parity. *Done when* every template has been viewed on 3+ sources, lint is at its known findings, and parity holds.
9. **Ship** ([delivery](references/delivery.md)): frozen sidecar, frozen-vs-source parity (0 pixels), generated API reference, changelog, wiring checklist, examples rendered by the exe.

## Rules that earn their place

- **Look before you pass it.** A render is only "good" after you have viewed it at real size and asked what it *covers* (the source's own title, a face, a logo) and whether every string fits. Overall vibe hides both.
- **Real beats invented.** Real logo, real tagline, real studio when obtainable; typeset stand-ins in a mood-matched font otherwise, and say which fallback fired.
- **Fixed seed, free re-roll.** `seed` = a stable id, so the same item always gets the same cover; re-roll = seed + n. Return the style actually used; store it with the engine version.
- **Unset means random, set means steer.** Options as a schema; the generator fills the rest from weights. Presets are only pools; user pins win.
- **Keep both looks** when the owner likes two directions (dark spine vs colour-matched spine): modes chosen by seed.
- **Fix the cause at the shared layer**, not the instance; a post-pass or registry rule beats 30 patches.
- **Measure what the eye cannot settle**, and keep an experiment log; revert what a render disproves.
- **Frozen builds fail silently.** Anything read relative to `__file__` is missing beside an exe; test the frozen build against the source on real jobs.
- **Ask before destroying** (corpus renders, models); log what was deleted and why so it is not repeated.
- **Keep generic code generic.** Domain bits (Steam, VHS) live in `steam-vhs/`; print model, wear, fitting, grammar, registry and critique loop stay domain-free.

## Files

- `scripts/wear.py` - standalone, tested minimal wear engine (numpy + opencv + pillow). `python scripts/wear.py in.png out.png --profile rental --wear 1.3 --seed 7 [--hinge-x 120]`.
- `assets/wear_demo.jpg` - mint / rental / sunned / basement samples.
- `assets/reference-implementation/` - the full working engine this skill was distilled from (v2.0.0: 33 families, art director + presets, constraint registry, glyph pool, sidecar, tooling, plugin client). Read it for patterns; it is not a library API.
- `references/` - generic method. `steam-vhs/` - domain specifics (asset sources, metadata mapping, family catalogue, plugin integration and API).
