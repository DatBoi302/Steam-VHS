# Post-passes and the glyph pool

Things that must agree across the whole sleeve are done **after** the builder has printed it, by reading the printed result, not inside 30 builders.

## Spine colour match (`spine_match`)
The spine is re-inked from the face's own colourway so the two speak to each other.
- Read the **design ground**, not the picture: a builder that knows its ground registers `LAYOUT['ground']`; otherwise sample the face's outer edge strips row by row (a picture window never reaches them), and fall back to the picture only for neutral grounds.
- Map the spine's own tone order through *dark tint -> ground -> light tint of that ground*; when face and spine grounds differ strongly in lightness, flip the tones so labels stay legible.
- **Keep chromatic pixels** (chroma > ~.12): the spine's own stripe stacks / tubes keep their colour; only the neutral ground is re-inked. (Re-inking everything turned rainbow stacks grey.)
- Use a **mode** (quantised dominant colour), not a median, for the ground: stripe bands drag a median off the real ground.
- Designed-ground families are always matched (`MATCH_ALWAYS`); families whose spine IS a distinct design (Atari, a frost label, a noir panel) opt out. Keep a `contrast` mode for the rest (owner wants both looks).

## Pooled format marks (`vhs_pass`)
A builder draws its own boxed "VHS" mark and registers its rect (`LAYOUT['vhs_rect']`). One pass then swaps it, ~70 % of the time, for a weighted pooled mark (boxed VHS, VHS-C, Hi8, Hi-Fi stereo, Dolby-over-VHS stack), painting the old box out with its own background first. Safeguards: the old mark's own registered text must not block its replacement; the new mark must not overlap any other spine print; if it does not fit, fall back to the single boxed glyph, else keep the original.
Rule learned: **every family draws from the same pool** - the owner explicitly wanted variety everywhere, not one family-locked mark.

## The glyph pool
White-on-alpha PNGs (`Assets/glyphs/*.png` + `manifest.json`), trimmed and padded, built reproducibly from SVGs (resvg) and bitmaps by a build script; engine helpers return an `L` mask or a recoloured RGBA mark at a requested width (`glyph_mask`, `glyph_mark`). Stack combinations (`VHS_COMBOS`: boxed VHS; VHS-C; Hi-Fi stereo; Dolby over VHS; Hi-Fi stack + VHS ...) are weighted tuples, drawn per cover from an own seed stream. When a logo must be hand-traced (the owner's Hi-Fi stack: speech bubble, "Hi-Fi", gradient "Stereo"), trace from the reference, build it as a glyph, and show the owner before wiring it in. Glyph assets must ship with a frozen build (see constraints-and-testing.md).

## Plates, overlays, legibility
- Any text over a halftone / dot-matrix / busy field: lay the crisp lettering over the treated art (overlay mask from the original's own title pixels, or a typeset title with a hard shadow, on a darkened banner). Never dot-matrix a title.
- Marks choose light or dark ink from what is under them (`ink_on`): a fixed ink vanished on dark rainbow bands.
- A logo with inner tonal structure (metallic, shaded) must be *shifted* to the contrasting tone range, not blended flat toward one tone (it turned into a black blob).
- Thin lettering (< ~9 px stroke) gets no keyline; thick lettering a keyline capped by stroke thickness.

## Global grading must not depend on local content (spine / face lesson, 2026-11-06)
A "sun-fade" that (a) added a step at the spine seam and (b) shielded detailed regions (the picture) but not flat ones (grounds, spine) turned every dark ground brown while the picture kept its colour: it read as two different objects. Rules that fixed it:
- One smooth field for every global wear / grade across the whole sheet; no steps at the seam.
- Split it: a **lift** (ink -> paper; near-neutral so a faded black is a warm grey, may be shielded by detail for legibility) and a **drift** (warm cast + slight desaturation; never shielded) so picture, grounds and spine drift together.
- Estimate a design's ground as the **dominant colour of the design pixels** (outside the picture window), not from edge strips that may overlap the picture; re-ink the spine's own ground even when it is chromatic, unless the face wears that colour too.
- Check by rendering "ink stage | final | effect off" side by side per family - the stage that first diverges names the cause.
