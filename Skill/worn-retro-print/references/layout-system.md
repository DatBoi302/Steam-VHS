# Layout system: templates, not overlays

A **template** (called a *family*) = layout geometry + type style + palette roles + label slots + wear-profile range. A render is `render(source, meta, seed, style)`; `style` picks a template and its sub-options; unset options are drawn from the seed.

## Anatomy of a family builder
`build_<family>(art, meta, style, palette, plan, noise, seed) -> flat ink sheet (RGB)`. It draws everything printed: the picture window, title, tagline, studio mark, spine, chips. It also sets `LAYOUT['box']` = the visible picture rectangle so the shared label pass (stickers, ribbons, score stamps) can sit labels on any family without knowing its geometry. Wear is applied afterwards, identically for all families.

## Ingredients that made 20+ families cheap
- **Vector layers at 3x supersample** (`ss_layer(fn, k=3)`): rounded rectangles, rings, wedges drawn at 3x and downsampled stay clean. Text is drawn with PIL at 1x with spaced-letter helper; vertical titles are rotated RGBA text layers.
- **Fit-or-ellipsize text**: every string goes through `fit_font` (largest size that fits its container) or `ell` (ellipsis). Overflow is the most common bug; see [critique loop](critique-loop.md).
- **Mood font bank**: tag -> mood (fantasy serif, military condensed, tech geometric, horror typewriter, cozy rounded) -> font pair. One display face on everything looks generated.
- **Shared widgets**: starburst badge, rating box, score stamp, procedural studio emblem, masking-tape handwritten label, rental sticker, recording-time table, HQ chip, gradient chip, barcode, stripe sets, grids, tubes.
- **Palette roles, not colours**: accent from k-means of the art (area-weighted), ground, ink, soft. Legibility check (>= 4.5:1) pushes text colour.
- **Mirror / frame-vs-full flags** per family double the library cheaply: swap sides; or let the picture bleed over the whole sleeve while graphics shrink around it.
- **Spine modes kept side by side**: dark spine, art-coloured spine (deep / soft pastel / sky-band pastel), frosted-glass spine. Offer all as seed-chosen modes.

## Adding a family from a reference
1. Describe it in 5 lines: grounds, picture shape, title treatment, fixed micro-copy, spine stack.
2. Write the builder reusing widgets; place the picture first, then everything else around it, then labels.
3. Render on 6 different sources including a dark, a pale and a text-heavy one.
4. Audit: what does it cover (source lettering, faces)? does every string fit? does the picture have enough presence (users asked for more; windows of ~75-80 % of the panel width work)?
5. Register in `BUILDERS`, `FAMILY_WEIGHTS`, `eff_frame`, the style schema - the full v2 checklist is [new-family-checklist.md](new-family-checklist.md).

## Family catalogue and what each is for
See [steam-vhs/vhs-families.md](../steam-vhs/vhs-families.md).

## Registry, post-passes, glyphs
Every printed item is registered so overlap / margin / duplicate rules are enforced centrally ([constraints-and-testing.md](constraints-and-testing.md)); spine colour match and pooled format marks run as post-passes ([post-passes-and-glyphs.md](post-passes-and-glyphs.md)). 33 families in 6 groups today; the quality bar is the **weakest** family on a full-matrix sheet, so rebuild the laggards (Arcs, Sleeve were) rather than adding more.
