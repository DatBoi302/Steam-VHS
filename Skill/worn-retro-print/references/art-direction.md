# Art direction: variety that stays plausible, steerable by a UI

## The art director
`art_direct(source, meta, seed, assets, pool) -> Style`. Deterministic per seed. Weighted (not uniform) picks of family, wear profile + amount, frame, spine, label set. Tag evidence first (`FAMILY_TAGS`: horror/obi/retro/kids/euro scored by tag-vote rank), then a weighted draw from the family library. Families that need a logo + hero are down-weighted when those assets are missing. Rules: `labels` pool built from available data (rating if mature, NEW if recent, player-count burst, score stamp, emblem, rental, tape, studio), shuffled, capped at 3.

## Two steering layers
- **`pool`** (soft): allowed `families`, `profiles`, `wear` range, allowed `labels`, `labels_max`, `frames`. Random inside the pool.
- **`style`** (hard): any style field, applied last (`lock`). A UI "lock" moves one value from "random" to "fixed".

## Schema-driven UI
Ship `STYLE_SCHEMA`: group, field, kind (bool | choice | multi | range | color), values, which families it applies to, label. The settings panel is generated from it; hide controls that do nothing for the allowed families. New options then appear without UI work.

## Gallery workflow
One job with `variants: N` renders seeds `seed..seed+N-1`; the UI shows a grid (8-12 is right: people choose by looking). "More like this" locks the chosen result's returned style and re-rolls only the unlocked fields. "Randomise" = empty options + random seed. Store `{seed, style, asset sources}` per item.

## Presets
Two kinds, both just a `pool` (+ optional `style`):
- **Bundles** `{pool, style}` as JSON (Surprise me, Collector's edition, Rental, Mint, Basement tape, 80s graphic, Minimal & moody, Colour-match); user presets are the same shape.
- **Three selectors, each with `all`** (v2, the main UI): *Wear* (Pristine / Average / Poor) -> `pool.band`; *Style* (one family, or a **group** of similar families) -> `pool.families`; *Busy-ness* (Clean / Balanced / Loaded) -> `pool.busy` range + `labels_max` + `extras_mult`. `all` leaves the key out. The catalogue (ids, labels, group members) is data the engine prints, so the UI hard-codes nothing.
- **Wear bands** = share of the quality range: Pristine = the top ~25 % (sealed / mint in plastic, or exposed but near-perfect), Average the middle, Poor the bottom ~40 %. Each band is a weighted table of (profile, wear range); draw it from its **own random stream** so the rest of a seed's choices do not change when a band is picked.
- **Busy-ness** must visibly change the cover: a `busy` range alone barely moved some families, so the level also caps stickers and scales the number of extras. Judge the preset on a family where stickers show (a poster), not on one that hides them.
- **Preview cards**: one image per selector value, same seed wherever the point is comparison (wear: one game, only wear changes, no stickers; busy: one game, only busy changes; families: 4 varied games per family at light wear so the *design* shows). Ship a manifest where every card carries the preset it stands for and the exact `pool`.

## Combinatorics (to answer "how many")
Count discrete choices per family (e.g. ribbon: ground x stripes x widths x heights x radii x tube x chip side x tail x grid x mirror x full ~ 123 k), multiply by wear profiles x levels x label subsets. Continuous damage (folds, scuffs, stains) makes collisions practically impossible; say so, and note the estimate assumes equal weights.

## Data switches
Let the user disable individual data fields (title kept) before printing: `meta_use`. Blank the field in the metadata object so no family prints it.
