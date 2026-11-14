# SGDB reference dump - findings (pack 1: 191 unique covers, `Docs/Examples/Fan-VHS-Covers/SGDB-pack-1`)

Tags: three Haiku passes over `Build/preview/sgdb_sheets/` (low effort: treat single numbers as +-10%). Raw tags `Fan-VHS-Covers/SGDB_TAGS_part1..3.json` (pack 1 only); index `Fan-VHS-Covers/SGDB_INDEX.json` (all 3 packs; ids `001`.. = pack 1, `2-001`.. = pack 2, `3-001`.. = pack 3). Packs 2 and 3 are not tagged (viewed as sheets only).
## What the fan-made VHS covers actually do
| feature | share |
|---|---|
| spine item: VHS logo | 85% |
| spine title = the game's real logo, vertical | 64% (typeset vertical text 28%) |
| dark strip spine | 59% (colour strip 28%, cream 5%) |
| worn art edges | 38% `art_edge_worn`; edge fray 53%, creases 43%, scuffs 40%, stains 31% |
| wear level | medium 53%, light 37%, heavy 8%, pristine 2% |
| title is the artwork's own logo (not retyped) | 64% (retyped 32%) |
| title placement (counts) | top 59 / bottom 42 / centre 10 |
| tagline on face | 23% (bottom 22, top 16) |
| studio logo on face | 15% (top-left 14, bottom-left 8) |
| VHS logo on face | 7% (always bottom-left) |
| rating box | 9% (bl 8, br 6) |
| other stickers / ribbons / price stickers / barcode | 8% / 5% / 1% / 4% |
| tape-grab cutout / plastic wrap | 0% / 1% |
### Spine contents
| item | n | % |
|---|---|---|
| vhs_logo | 163 | 85% |
| studio_logo | 58 | 30% |
| game_icon | 57 | 30% |
| rating | 32 | 17% |
| emblem | 27 | 14% |
| hifi_dolby | 22 | 12% |
| catalog_no | 15 | 8% |
| platform_logo | 13 | 7% |
| thumbnail | 12 | 6% |
| barcode | 10 | 5% |
| tagline | 6 | 3% |
| stripes | 3 | 2% |
| year | 1 | 1% |
### Face contents
| item | n | % |
|---|---|---|
| title_in_art | 123 | 64% |
| retyped_title | 62 | 32% |
| tagline | 43 | 23% |
| studio_logo | 29 | 15% |
| credits_block | 17 | 9% |
| rating_box | 17 | 9% |
| sticker_other | 16 | 8% |
| vhs_logo | 13 | 7% |
| ribbon | 9 | 5% |
| platform_logo | 9 | 5% |
| text_strip | 7 | 4% |
| barcode | 7 | 4% |
| emblem | 2 | 1% |
| price_sticker | 2 | 1% |
| stripes | 1 | 1% |
| catalog_no | 1 | 1% |
### Tone
| tone | n | % |
|---|---|---|
| retro_80s | 53 | 28% |
| grindhouse | 35 | 18% |
| clean_modern | 30 | 16% |
| rental_beat_up | 25 | 13% |
| minimal | 20 | 10% |
| busy | 14 | 7% |
| premium_collector | 14 | 7% |
## Take-aways for the generator
1. The format is carried by the SPINE (dark strip, VHS logo at the foot, vertical game logo, studio / game mark at the head); the face is mostly art + its own logo. collector / poster / wrap already do this: keep them the backbone.
2. Real fan covers are LIGHT on stickers (8% any, 5% ribbon, 1% price): our extra stickers are our own invention - keep them themed (rental / retail look), the owner wants variety though and says the covers are not too busy.
3. Edge wear is the most common realism cue (white fray at the art edge + creases + scuffs); medium wear dominates. Mint / sealed are the owner's collector variant (~2% pristine in the wild).
4. Face extras that recur: tagline band (23%), studio logo top-left, VHS box bottom-left (added as `vhsbox`), rating box bottom corners, credits strip (added as `credits`).
5. No notch in any of the 191 covers and almost no plastic: both are our additions (real sleeves: 19/31 have a notch; ~17% is right).
6. Missing moods: grindhouse grunge-black (18% of the wild covers) and minimal (thin spaced type, one accent colour, 10%).
