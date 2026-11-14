# Presets + Preview Cards (BUILT 2026-11-05 - owner-approved; this doc keeps the design + what changed from the proposal)

Source for the discussion: `RoadMapV2_Final.md` (owner) + `RoadMapV2_Plan.md` (mine). Reference renders: `Build/rm2/pf_all.jpg` (The Invincible in all 33 families, seed 1), `Build/rm2/pf_wear.jpg` (wear ladder, 3 families).

## 1. How presets plug in (no new machinery)

`art_direct(..., pool=...)` already accepts `families`, `profiles`, `wear:[lo,hi]`, `busy`, `labels`, `labels_max`. A preset = a named `pool` fragment; the user's three picks (wear x style x busy) are merged, `All` = key left out. Only two small engine additions:
- `pool['band']` = `pristine|average|poor` -> picks (profile, wear) from the band table below (instead of the profile-first draw);
- `groups` live in the sidecar `--options` JSON (plugin never hard-codes family lists).

## 2. Wear bands (wear = the engine's `wear` scalar; profile = the engine's wear style)

| Band | Share of the quality range | Draw (profile weight : wear range) | Look |
|---|---|---|---|
| **Pristine** | top ~25 % | sealed .30 : .4-.7 / mint .25 : .5-.9 / rental .30 : .30-.55 / sunned .15 : .30-.55 | in plastic and mint, or out of the plastic but near-perfect (faint edge rim) |
| **Average** | middle ~35 % | rental .50 : .6-1.1 / sunned .30 : .6-1.1 / mint .20 : .9-1.1 | shelf-worn: edge rim, light creases, a little fade |
| **Poor** | bottom ~40 % | rental .35 : 1.1-1.6 / basement .35 : 1.2-1.8 / sunned .30 : 1.1-1.5 | beat up: torn edges, stains, heavy creasing, sun-bleached |
| **All** | - | the art director's normal draw | as today |

(Checked on `pf_wear.jpg`: rental .45 reads "exposed but near-perfect", .9 average, 1.4+ poor, basement 1.8 the floor.)

## 3. Busy-ness (3rd sub-preset - I recommend keeping it: stickers / extras are the single biggest look driver and it is already a `busy` 0-1 knob)

| Level | `busy` | What you get |
|---|---|---|
| **Clean** | 0.00-0.25 | 0-1 label or glyph, nothing else |
| **Balanced** | 0.25-0.60 | 1-2 stickers + spine marks |
| **Loaded** | 0.60-1.00 | 3+ items: burst, price, banner, seal, extras |
| **All** | - | art director's draw |

## 4. Families -> Groups (each family in exactly one group; group card = members' own cards)

| Group | Families | Character |
|---|---|---|
| **Retail Classic** | collector, rental, poster, wrap, colorspine, overprint, tsrposter (7) | what a shop shelf actually held: studio art + spine + chips |
| **Art-Forward** | cutposter, layered, paperprint, frostlabel (4) | the picture is the cover; cut-outs / depth / minimal chrome |
| **Graphic 80s** | arcs, bars, sunset, ribbon, memphis, kids, brandblock (7) | flat colour, stripes and geometry, generic-VHS template look |
| **Paper & Print** | paperback, typecard, gigposter, euro, obi, sleeve (6) | typographic / editorial / printed-matter |
| **Pulp & Dark** | grindhouse, horror, noir, noirpanel, budget (5) | grit, ink, horror, exploitation |
| **Screen & Tech** | dotmatrix, retro, grid80, atari (4) | synthwave, LED dots, arcade / Atari-logo looks |

## 5. Preview cards

All cards: native 600x900 JPG q90 + a 300x450 thumb, no baked captions (the UI labels them). Same seed everywhere a comparison is the point.

| Card set | Game | Family | Seed | Output |
|---|---|---|---|---|
| **Wear** (Pristine / Average / Poor) | The Invincible | `poster` (proposal; wear reads cleanly on flat art; alternates `overprint`, `collector`) | identical, 1 | 3 covers, `labels=()` (no stickers; glyphs/spine marks stay) at band centres: Pristine = mint .6 (plastic visible), Average = rental .85, Poor = rental 1.5 |
| Wear **All** | The Invincible | `poster` | 1 | the three above sliced into three vertical thirds on one canvas (left Pristine, mid Average, right Poor) - same layout so the seams line up |
| **Busy** (Clean / Balanced / Loaded) | Hades | `collector` (stickers show best here) | 1 | 3 covers, only `busy` differs, wear fixed at Average; + `All` triptych |
| **Family** x 33 | Hades, Stalker 2, Palia, Cult of the Lamb (varied art: illustrated character, dark photoreal, bright cosy, flat cartoon) | each | game appid | 4 covers per family (132) + a 2x2 mosaic `card.jpg` |
| **Group** x 6 | Hades | members | 1 | built from the family cards (zero extra renders): 4-up of the group's most representative families |
| **Surprise / All** | a mixed 6 | auto | - | a 3x2 mosaic of normal art-director output |

## 6. Delivery layout (`Delivery/VHS-Cover-Generator/preview-cards/`)

```
preview-cards/
  manifest.json            # every card: id, kind, label, files, game, family, seed, and the exact `pool`/`style` JSON the plugin sends to the sidecar
  wear/        pristine.jpg average.jpg poor.jpg all.jpg   (+ @thumb)
  busy/        clean.jpg balanced.jpg loaded.jpg all.jpg
  families/    <family>/ card.jpg + <game>.jpg x4
  groups/      <group-id>.jpg
  README.md    # what each folder is for, naming rules, how presets map to the sidecar pool
```
Naming: lowercase, hyphens, ids identical to the sidecar `--options` ids so the plugin can look files up by preset id with no mapping table.

## 7. Decisions needed from the owner
1. Group split in section 4 (move any family you disagree with).
2. Keep the 3rd sub-preset (busy) with 3 levels + All?
3. Wear-card family: `poster` OK? Pristine card shows plastic (mint) - or exposed near-perfect?
4. The four family-card games.
5. Pristine band includes "exposed near-perfect" (as you said) - fine at the weights above?


## 8. As built (2026-11-05)
- Engine: `WEAR_BANDS` + `pool['band']` in `art_direct` (own seed stream), `pool['busy']` accepts `[lo, hi]`, `pool['extras_mult']` scales the extras count. Catalogue + `pool_for()` in `Scipts/presets.py`, exposed through `vhs_sidecar --options` -> `presets`.
- Busy levels (owner: not Hades): Clean 0-.2 / <=1 label / extras x.4, Balanced .35-.55 / <=2 / x1, Loaded .85-1 / <=5 / x2.2. Card game = Palia, family `poster` (collector hid the difference).
- Wear cards: Pristine = sealed .55, Average = rental 1.0, Poor = basement 2.0 + torn edge; The Invincible, seed appid+1, no labels; poster primary, overprint backup; `all` = three vertical thirds.
- Family cards: Stalker 2, The Finals, Kingdom Come, Fallout NV, Helldivers 2 (owner capsule), Palia, Portal 2 at light wear (rental .55); mosaic = first four.
- Delivered to `Delivery/VHS-Cover-Generator/preview-cards/` (README + manifest.json inside).
