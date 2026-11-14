# Wear layers, profiles, variety

## The stack (all subtractive unless noted)
| Layer | What it is | Where it lives |
|---|---|---|
| edge | ink rubbed off the outer ~6 px, edge-weighted, threshold on noisy distance | all sides |
| rim | speckled paper-white lip, 2-6.5 px of *noisy width* | all sides; the dominant "handled" cue in references |
| folds | height-map creases + ink cracks + rub along them | per seed (see below) |
| hinge | machine-straight fold (a spine): ~1 px wobble, thin, ink breaks in patches, mostly near head/foot | one fixed line |
| seam streak | broken light line along the hinge | gated noise, never continuous |
| cap wear | flaking at head and foot of a spine | ends only |
| scuffs | sparse, directional (anisotropic noise), edge-weighted | mid-density only |
| corners | card-style ragged ink loss + exposed paper tip + thin lit rim | corners |
| tear | fibre lip then base layer (paper-coloured for thin media; brown board only for thick box-sets) | one edge, optional |
| stain | water: tide-line contour + tint + cockled surface (keep tint <= .3 or blue skies go green) | blob field |
| fade | sun: cyan/magenta ink fades first -> warm, pale; worst on the spine side | gradient |
| grime | darkening near edges | edge falloff |
| stickers / residue | surface objects (rental label, price tag, tape + marker text) | not subtractive |

Do NOT use dog-ears (folded corner flap) on thin-paper-over-plastic media: they read as thin paper. Worn *corners* (like old playing cards) are the right motif.

## Profiles = which layers are strong
`mint`, `rental`, `sunned`, `basement` are multiplier tables over the layers (see `PROFILES` in `scripts/wear.py`). A single `wear` scalar (0.3-2.5) scales all of them. Start UIs with two controls only: *wear style* and *wear amount*; per-layer sliders are an "advanced" fold-out that the multiplier tables already support.

## Fold variety (learned the hard way)
A fixed fold pattern (hinge + one diagonal + one horizontal) put the same "/_" shape on every cover of a 36-cover sheet. Draw the pattern per seed from a distribution: clean, single diagonal, two folds, across, upright, corner, crumple cluster, X, plus 1-6 stray creases. Weight "clean" and "single" highest; real items are mostly clean.

## Calibrating intensity
Measure the references: median white-edge fraction was ~1 %, only ~10 % of items heavily worn. Default wear 0.8-1.5 for rental, 0.5-0.9 for mint. Heavy wear is a profile choice, not the default.

## Plastic film (v2)
Shrink-wrap is its own layer for `sealed` / `mint`: it is *light on a beveled film*, not scratches. A reference photo of a real wrapped sleeve fixed three rounds of guessing. Build it from soft **ribbon / bundle** bands (long diagonal folds with lit and shaded edges), film **rising from corners**, tight tension wrinkles and dust specks; modes (classic / rising / mixed / dusty) chosen per cover. It is additive: the ink beneath is not damaged.

## Wear bands (presets) and profile `sealed`
`sealed` = mint in plastic (no edge wear at all). Preset bands pick a (profile, wear) pair: Pristine (sealed .4-.7, mint .5-.9, near-perfect rental / sunned .3-.55), Average (rental / sunned .6-1.1), Poor (rental 1.1-1.6, basement 1.2-1.8, sunned 1.1-1.5; torn edges allowed). Limit sun fade on dark-ground families (it turns black sleeves brown): scale fade per family.

## Performance of the stack
Accumulate creases / cracks / rub into ROI slices of a shared height map (`crease(..., roi=True)` returns the slice) instead of building full-frame arrays per fold: large saving, bit-identical output. `scripts/wear.py` in this skill is the minimal v1 stack; the reference implementation has the production one.
