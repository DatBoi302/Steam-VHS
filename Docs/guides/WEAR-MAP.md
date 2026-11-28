# Wear map: where and how every wear effect is applied (tuning reference)
Owner rule (2026-11-17): keep track of WHERE and HOW wear is enacted so it can be tuned by wear level or other factors. Update this file in the same change as any wear change (also the flag ledger if a flag moves). Code: `Scipts/vhs_engine.py` (`render()`, lines ~4390-4460), `Scipts/wear_decals.py`.

## 1. The dials (who decides how worn a cover is)
| dial | where it lives | what it does |
|---|---|---|
| `style.profile` | `PROFILES` in `vhs_engine.py` | the per-layer multipliers below: `mint` / `sealed` all zero (under plastic, NEVER damaged), `nearmint` faint, `rental`, `sunned`, `basement` |
| `style.wear` (`wr`) | job / art director | global strength, nearly every layer is `profile_key x wr` (often `min(wr, 2.2)`) |
| wear preset band | `WEAR_BANDS` (`pristine` / `average` / `poor`) | which (profile, wear range, weight) the art director draws; Pristine = 50 % sleeved, 33 % nearmint perfect, rest faint (never rental / sunned) |
| `pf['dmg']` | `PROFILES[*]['dmg']`: sealed 0, mint 0, nearmint .25, rental 1, sunned .8, basement 1.2 | strength / count of the shared damage decals (section 3) |
| `pf['fold']` | `PROFILES` (default 1; mint / sealed 0, nearmint .18) | big folds, stray creases, dust specks |
| `style.tear` | style field (None = chance `tear x wr`) | torn edge pass |
| future | W5 | presets / fine slider / art director per-kind weights / pure-random mode / 'based on stats' (playtime, tags, art colours only) |

## 2. Base wear layers in `render()` (all multiplicative on `wr`; profile key in brackets)
| layer | key | formula / notes |
|---|---|---|
| sun fade | `fade` | `fade x min(wr,2.2) x .55 x sw x FADE_CAP[family]`; ONE smooth field across spine and face; the warm drift is spared on cool (blue > red) inks by `FADE_COOL_KEEP` (.8) so blue / teal / violet covers pale instead of turning olive (2026-11-19) |
| paper yellowing | `paper` | `paper x (0, .04, .14)` channel shift |
| stains (water) | `stain` | stain field + ring `x .22 x stain` |
| folds / creases | `fold` | hinge crease always; the rest only if `fold > 0`; dust specks `x fold` |
| edge wear (white core) | `edge` | threshold `.62 - .10 x (wr x edge - 1)`, strength `min(1, .4 + edge)`; zero if `edge = 0` |
| cracks, rub, scuff | `crack`, `rub`, `scuff` | `.6 x wr x crack`, `.30 x min(1.3, wr) x rub`, scuff `x wr x (.35 cream / .6)` weighted by distance to the edge |
| rim, spine seam, cap | `rim`, `seam`, `cap` | `min(1, rim x wr)`, `min(.9, seam x wr x .75)`, `min(1, cap x wr)` |
| corner wear | `corner` | `corner_wear(n, rng, corner, wr)` |
| grime | `grime` | `1 - .16 x wr x grime x exp(-edge distance / 30)` |
| torn edge | `tear` | chance `min(.9, tear x wr)` unless `style.tear` set |
| shrink film | `film` | `apply_film` (sealed 1.0, mint .7) |

## 3. Shared damage decals (`wear_decals.py`, one pool, every family)
Called once near the end of `render()` (before the spine logo fix): `WD.apply(out, seed, pf, wr, card_colour, FORCE_DAMAGE)`. Own RNG (`seed*131 + 977`), so no other draw moves.
* Gate: `pf['dmg'] == 0` -> nothing (sleeved). `dmg < .5` (nearmint) -> only faint scratches, 55 % chance.
* Severity `s = dmg x min(wr, 2.2)`; count `k = round(N(1.0 + 0.8 s, .7))` clipped 0..4 kinds (eased 2026-11-20: it was going overboard), drawn WEIGHTED without repeats from `WEIGHTS`.
* Opaque decals are placed by `_calm()`: the calmest of 22 candidate boxes (lowest local edge energy of the finished cover) = off faces / titles / logos. Edge / corner decals (`fray`, `peel`, `lift`, `tide`) are placed by design.
* The audit trail of the last call is `wear_decals.LAST` = `{dmg, wear, s, kinds, forced, where{kind: placement}}`; `wear_lab.py` prints the kinds on every cell label.

| kind | weight | where it lands | how it scales | look source |
|---|---|---|---|---|
| `fray` | 1.6 | whole cover (edges, scratches, scuffs from the plate) | threshold `.66 - .24 s` (clip .12-.62); strength `x (.55 + .45 x ink darkness)`; plate a / b, random flips | REAL scanned sleeve: `Resources/wear/plate_a/b.png` (`make_wear_plates.py`) |
| `scratches` | 1.3 | anywhere, one scuff direction per cover | count `1 + 2.2 s`; abrasion patch chance `.55 x min(1, s)` | procedural |
| `edgewear` | 2.2 | one to three stretches of the top / bottom / right / spine-outer edge, 30 % at a corner, plus the odd ragged bite | same formula as the base `edge` layer (`exp(-d/6k)` x lumpy noise > .60) with `k` swelling to 2.4-4.6 x sev along a 90-340 px stretch; bites r 12-30 px x sev | the base edge wear itself; exposed = `_fill` (engine paper x grime x shade + grain), NO layer step / shadow / bevel |
| `creases` | 1.3 | anywhere (`fold_plan` pattern: diagonal / two / across / corner / upright / crumple / x + stray creases), 2-5 of them | amp x (.7 + .3 min(s,1.6)); crack alpha `.6 wr crack`, rub `.30 wr rub` | the engine's OWN `crease()` through `hooks` passed by `render()`: dotted ink-crack line + shaded valley and shoulder; identical look to the base folds |
| `peel` | 0 (BLOCKED) | ONE edge (top 30 %, bottom 25 %, right 30 %, spine side 15 %) | depth `9-20 x (.7 + .3 min(s,1.6))` px, length `80-240 x same`; 2nd (board-core) tear if `s > .9` (55 %) | REAL torn-edge profiles + fibre fuzz sampled from the owner's torn paper / cardstock photos (`Resources/wear/tears.npz`, built by `make_tear_plates.py`); exposed layer = engine paper x real card fibres (`card_tex.png`), contact shadow, narrow bevel rim |
| `nibble` | 0 (BLOCKED) | all four edges (same edge odds as `peel`), 35 % at the ends / corners | `5-10 x (.55 + .4 min(s,1.6))` small bites, depth `2.5-7.0` px, length `14-62` px | same real-torn-edge machinery (`_segment`, ROI-limited); the correct replacement of the retired blob `chips`: thin edge fray bites |
| `lift` (alias `dogear`) | 0 (BLOCKED) | like `peel` but the strip starts AT a corner and dies away along the edge | depth `12-24 x ...`, length `45-110 x ...` | same machinery. RETIRED: the folded dog-ear (clean triangle, flap, diagonal shadow): owner 2026-11-17, this material (paperboard / cardstock layers) does not fold into a clean corner; wrong look and the shadow bug |
| `residue` | 1.0 | calmest spot, mid / upper face | adhesive `x min(s,1.5)`; dust specks `25 + 45 min(s,1.5)` | real sticker silhouettes `Resources/wear/ghosts/*.png`, ragged outline + bites; glue traps hair, lint, dust, grit (`_debris`) |
| `ring` | .6 | calmest spot | `x min(s,1.6)`; radius 38-66 px | procedural: wobbly elliptical ring, pigment thick on one side, broken on the other, faint echo ring + inner stain + splash specks; multiply tint on light inks, warm bloom on dark |
| `tide` | .5 | one edge, depth `80-190 x (.8 + .2 min(s,1.6))`; depth now 45-120 px; also stains the spine at `TIDE_SPINE = [1, .6]` (stain, bloom), one field across the hinge. `fray` skips the hinge column, uses the engine paper colour and rolls the plate interior by a random offset; `peel` / `lift` expose one layer (second tear only at s > 1.3, 20 %) | `x min(s,1.5)` | procedural; multiply stain + pale bloom on dark ink + foxing |
| `strip` | .22 | owner's 3 vertical spots on the hinge side of the face (top / mid / bottom, `STRIP_ZONES`), the one with the lowest avoidance cost (title / logo / faces, then character) | none (fixed look) | real strip `Resources/wear/antitheft.png` |
| `sharpie` | .05 | calmest spot lower face | none | procedural doodle |

Exposed layers take the engine's own `paper x grime` and `shade` (`WD.apply(..., paper=, shade=)`), so decals match the old wear.
Rules: peel / lift / any lifted layer expose LAYERS (cream card, grey board core, frayed), never nothing: a VHS box is many layers.
`FORCE_DAMAGE` (dev) = list of kinds; `chips` = alias of `fray`.

Owner 2026-11-20: `peel` / `lift` / `nibble` are blocked from the pool (weight 0; they still run when forced via `FORCE_DAMAGE` / `force=`): a VHS sleeve is ONE thick board (particle-board like), so a torn top shows more of the same worn board, never a clean second sheet. Lean into the base-edge look (`edgewear`, `fray`, `creases`).

## Edge fade and fibre fuzz (2026-11-20)
The base `edge` layer in `render()` and the `edgewear` decal share `wear_decals.edge_grade` / `edge_fields` and the constants `EDGE_HALO`, `EDGE_INK_KEEP`, `EDGE_STREAK`, `EDGE_HALO_R`, `EDGE_HALO_T`, `EDGE_HALO_W`: a core that keeps a trace of ink, a wide halo where ink only thins (ink flecks), perpendicular fibre streaks. The old `tear_masks` hole fades out the same way. Base vs decal: the dotted ink-cracks (`crease()` + `fold_plan()`), edge wear, sun fade, stains, grime and the old tear are BASE layers (they appear with decals off); `wear_decals` kinds are fray, edgewear, creases, scratches, residue, ring, tide, strip, sharpie (+ blocked peel / lift / nibble). All tunables: `Docs/guides/VARIABLES-REGISTRY.md` (generated).

## 4. How to tune
* How often wear shows: `PROFILES[*]['dmg']`, `WEIGHTS`, the count formula in `pick()`.
* How strong: the profile multipliers (section 2), `wr` from the band, severity thresholds above.
* Per game / per art: not wired yet (art director inputs allowed for damage: art colours, playtime, tags only; W5).
* To see what happened on a cover: `wear_lab.py` labels; `decal_sheet.py`; `decal_close.py out.jpg KIND Game:seed ...`.

## Randomness independence (2026-11-18)
`art_direct` must not let the wear profile move non-wear choices: glyph extras, `busy`, cut-out and family each use their own random stream; only stickers that belong to a profile (rental label, price, seal, holo, barcode, strip, stamp) vary with it. Check with `Scipts/wear_ab.py` (same design, wear off / on) after touching `art_direct`.

### 2026-11-21 speckle control
- `fray` (scanned plates) now runs `_despeckle` (drop islands < `FRAY_MIN_AREA`, close pin-holes, soften, faint halo): no confetti. `edgewear`: `EDGEWEAR_HF` (pixel noise) cut, `_islands` drops detached specks, `EDGEWEAR_SKIRT` adds a soft fade skirt drawn into fibre fingers. The BASE edge layer (`edge_grade`) is unchanged.

### 2026-11-21 (b) exposed paper + leftover ink
- `_fill` / `fray` colour now carry `_fibre` (crossed hair fibres + slow cloud) and edgewear draws a thin `EDGE_LIP` where the ink film ends; leftover-ink STREAKS (`REMNANT_*`) stay inside an edge loss; detached pieces must touch the sheet edge. No dots anywhere (owner: speckling never looks real).

### 2026-11-21 (c) edge variety
- `edgewear` now also draws (a) a LONG gentle run along a whole edge (`EDGE_LONG_P`) and (b) a fibre-fringed corner loss (`CORNER_LOSS_P`, `CORNER_R`). `residue` outline softened, cream scraps quieter on dark inks. On a light cover an edge loss is mostly invisible (paper-white on paper-white): light covers show edge wear through the base grime / ragged cut, not through decals.

### 2026-11-21 (d) AD say in the wear: kind bias (generated from `wear_decals.KIND_BIAS_*`)

Multipliers on the decal-kind weights (base weights: fray 1.6, edgewear 2.2, creases 1.3, scratches 1, residue 1, ring 0.6, tide 0.5, strip 0.22, sharpie 0.05). Tone: light cover (mean lum > 0.62) {'edgewear': 0.6, 'fray': 0.6, 'creases': 1.3, 'ring': 1.3, 'residue': 1.2}; dark (< 0.30) {'edgewear': 1.1, 'fray': 1.1}.

| family | multipliers |
|---|---|
| grindhouse | creases x1.6, scratches x1.5, residue x1.3, tide x0.5, ring x0.5 |
| horror | tide x1.8, scratches x1.4, ring x1.3, edgewear x1.2 |
| noir | scratches x1.4, edgewear x1.2, residue x0.7 |
| wrap | scratches x1.3, edgewear x1.2 |
| sleeve | scratches x1.3, edgewear x1.2, residue x0.7 |
| collector | residue x1.6, ring x1.2, strip x1.3 |
| rental | residue x1.7, ring x1.2, strip x1.4 |
| kids | creases x0.8, tide x0.35, ring x0.4, scratches x0.7 |
| memphis | tide x0.4, ring x0.5 |
| brandblock | tide x0.4, ring x0.5 |
| arcs | tide x0.5, ring x0.6 |
| euro | creases x1.4, fray x0.8, edgewear x1.2 |
| paperprint | creases x1.4, edgewear x1.2 |
| paperback | creases x1.4, edgewear x1.2 |
| gigposter | creases x1.4, edgewear x1.2 |
| sunset | edgewear x1.2, tide x0.8 |
| retro | edgewear x1.2, creases x1.1 |
| ribbon | edgewear x1.2 |
| bars | edgewear x1.2 |

Edge boundary (owner B1, Hades bottom): `EDGE_SOFT` antialiases the ink / paper threshold, `EDGE_STIP_*` makes the halo flecks larger, `TEAR_JIT` fibres the torn rim, `CORNER_JIT` / `SPECK_*` soften the corner loss and spine-end cap wear (these were pixel-level noise = speckle).

### 2026-11-21 (e) OWNER BENCHMARK: the best-looking edge so far (image: `Docs/research/img/owner-edge-wear-reference-2026-11-21.webp`)

The owner marked three spots on the Hades bottom edge as the standard to reach on every edge. Left to right:

1. **Overlap fade (corner)**: the very corner keeps just enough colour to show it was the top layer; the long side has faded until the layer has lost its personality. (Base edge fade + `corner_wear`.)
2. **Clean-cut deeper layer (torn bump)**: a bright white tear line along the edge, torn paper fibres clearly visible underneath, and the exposed paper speckled with many shades of white: ink from the old top layer that bled through, plus years of dirt and grime discolouring the once pure white. (`edgewear` exposed paper: `_fibre`, `REMNANT_*`, `EDGE_LIP`.) Keep the SHADE VARIATION of the whites; flat white reads fake.
3. **In-between layer (blotchy ink)**: not yet faded to nothing, still clearly black, but its damaged face is blotchy like water damage: the ink has shifted and bled into uneven shapes against the once even face. (Not built as its own pass yet: today it only emerges from `tide` and the edge-halo flecks. Candidate next step: ink-shift blotches in the in-between band, large soft shapes, never dots.)

Rule of thumb from this image: every worn edge should show a PROGRESSION (intact -> thinning blotchy ink -> faded -> torn white with fibres), not one mechanism along its whole length.

### 2026-11-21 (f) one exposed paper + ink shift

- `wear_decals.exposed_paper(seed)` -> (fibre grey levels, dirt / yellow tone multiplier, leftover-ink streak weight). Used by the base layers in `render()`: edge fade, crease lines, torn hole fill + lip, corner tips. Same `_fibre` the `edgewear` decal fills with, so base wear and decals blend (owner B2). Streaks follow the same fibre field as the edge fuzz.
- `wear_decals.ink_shift(T, seed, de, k)`: the owner's tier 3 (blotchy in-between layer). Soft mottled thin-ink patches near the sheet edge with defined uneven edges (two noise scales + fibre streaks, thresholded and antialiased), slid + bled ink, a darker pooled rim, capped loss so black stays black. Runs only on profiles with edge wear.
- Both are named constants (see FLAGS row); `EXPOSED_TEX` and `INKSHIFT` switch them off for A/B (`edge_ab.py`-style three-up: old flat / fibre / fibre + ink shift).
