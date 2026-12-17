# AD-MAP: every decision the Art Director makes, what it reads, and its dice

Section A is GENERATED from the code (`engine/ad.py` tables + the `pick / roll / amount / choose / note` call sites in `art_direct`, `engine/ad_factors.py`, `engine/dice.py`): run `python Scipts/dev/lab.py docs`. Section B (choices made while printing) is still hand-written. To see the decisions for one cover: `python Scipts/dev/lab.py why GAME --seed N` (the AD log: odds after the rules, the roll, then the render stages).

Reading guide: **dice** = the choice's own named random stream (a pin or another choice never moves it). **weighted pick** = odds from a table, multiplied by rules (dice rules, the owner's rule: "rules are dice, not switches"). **hard rule** = forbids; allowed only for a legible, non-doubled title and sleeved = never damaged, and holds under every policy (random included; `decisions.md`). **fixed** = no dice (a pin, a lock, a value read from the artwork). **pin** = the user's value (a Style field, or `pool` key) replaces the draw; `pool.lock` is applied last.

## A. `art_direct`: the Style

<!-- generated:ad -->
### A1. The choices, in the order `art_direct` makes them

| # | choice | how | dice | reads (measured factor / Steam data / earlier choice) | what decides it | at |
|---|---|---|---|---|---|---|
| 1 | logo as title | yes / no chance | `ad.logo_title` | have_logo | the game's logo on ~80 % of covers, a period typeface on the rest (only when a logo is supplied) | ad.py:95 |
| 2 | spine logo treatment | weighted pick | `ad.spine_logo_treatment` | have_logo, logo_title | AFTER is the normal treatment; occasionally print a muted spine-logo variant | ad.py:97 |
| 3 | family suggestion | fixed: no dice |  | tags, plan, logo | store tags (score >= .55) or busy edges + a findable wordmark (budget), else poster | ad.py:100 |
| 4 | keep budget | yes / no chance | `ad.family` |  | choose_family's budget rule fires on many busy capsules: keep it only now and then | ad.py:103 |
| 5 | keep the tag family | yes / no chance | `ad.family` | tags | tag-driven family: theme-leaning, not a lock (Subnautica was 100 % horror) | ad.py:104 |
| 6 | family suggestion | fixed: no dice |  | title_baked, title_erasable, logo_card, title_free_hero | hard rule: it would print its own title over a baked one that cannot be painted out; drawn from the library instead | ad.py:105 |
| 7 | family | weighted pick + rules `FAMILY_RULES` | `ad.family` | title_baked, title_erasable, logo_card, title_free_hero, tags, have_logo, logo, grim, subject, short_art | library draw: FAMILY_WEIGHTS x rules (pool curve flat = equal odds) | ad.py:107 |
| 8 | wear profile | weighted pick | `ad.profile` |  | fixed odds (PROFILE_ODDS), narrowed by pool.profiles | ad.py:110 |
| 9 | wear amount | value in a range | `ad.wear` | profile | uniform in the profile's range (WEAR_RANGE) or pool.wear | ad.py:113 |
| 10 | wear band | weighted pick | `ad.band` |  | preset band '<pool>' (WEAR_BANDS): profile + amount range | ad.py:116 |
| 11 | wear amount (band) | value in a range | `ad.band` |  | uniform in the band's range | ad.py:118 |
| 12 | spine style | weighted pick | `ad.spine` |  | poster family only (SPINE_ODDS) | ad.py:120 |
| 13 | frame | one of a list, equal odds | `ad.frame` |  | 78 % black, 22 % cream (FRAME_DECK) or pool.frames | ad.py:121 |
| 14 | label (each) | yes / no chance | `ad.label.*` | (per label, A3) | see A3 | ad.py:125 |
| 15 | rental sticker | yes / no chance | `ad.rental` |  | rolled for every profile, used on rental only; added after the shuffle, so it never displaces another label | ad.py:126 |
| 16 | label from pool (each) | yes / no chance | `ad.label.*` |  | a label the user allowed but the AD did not draw | ad.py:127 |
| 17 | labels | fixed: no dice |  |  | shuffled, cut to labels_max | ad.py:128 |
| 18 | crowding | fixed: no dice |  | profile, family | busy = .5 + gauss(.22) (glyphs); stickers = BUSY_BASE[profile] + the same gauss; counts x the family face budget (FACE_BASE) | ad.py:139 |
| 19 | frame: dark art -> black | yes / no chance | `ad.frame_fix` | luma | mean brightness < .30 | ad.py:143 |
| 20 | frame: light art -> cream | yes / no chance | `ad.frame_fix` | luma | mean brightness > .62 | ad.py:144 |
| 21 | black ground | yes / no chance | `ad.ground` | luma | dark art (< .30) on ribbon / sleeve / rental | ad.py:145 |
| 22 | cut-out | one roll against thresholds | `ad.cutout` |  | face 17 %, spine 7 %, none 76 %: ~24 % of covers (owner: 'be careful not to overdo their usage') | ad.py:147 |
| 23 | lock | fixed: no dice |  |  | the user's fixed fields override the draws | ad.py:152 |
| 24 | measured | fixed: no dice |  |  | what the AD measured about this artwork | ad.py:153 |

`label` rows come from `LABEL_ODDS` (A3), one roll each. "fixed" rows record a value without rolling (a pin, a lock, a value read off the artwork).

### A2. Rules that change the family odds (`FAMILY_RULES`: multiply `FAMILY_WEIGHTS[family]`, left to right)

| rule | reads (factor) | hard rule? |
|---|---|---|
| hard rule: the family prints its own title over a baked one that cannot be painted out | `title_baked, title_erasable, logo_card, title_free_hero` | yes |
| store tags point at this family | `tags` | no (dice) |
| the family prints the real logo and none was supplied | `have_logo` | no (dice) |
| budget: a clean wordmark was found in the capsule | `logo` | no (dice) |
| tone: grim art / tags favour serious families, mute playful ones | `grim` | no (dice) |
| a cut-out family needs a clean character to cut out (a picked family set prints a looser cut-out instead) | `subject` | no (dice) |
| letterboxed art would leave a black block under the tall poster | `short_art` | no (dice) |

Tag-driven family: kept with chance min(0.4, 0.15 + 0.2 x tag score); budget kept 15 %; else the library draw above.

### A3. Labels (`LABEL_ODDS`, rolled in this order, then shuffled and cut to `labels_max`)

| label | when it can appear | chance | reads | dice |
|---|---|---|---|---|
| `rating` | the game has an age rating (always at 16+) | `.5 if P.age >= 16 else .3` | steam rating, age | `ad.label.rating` |
| `new` | released 2024 or later | `.35` | steam year | `ad.label.new` |
| `burst` | a store badge other than 1 PLAYER | `.45` | steam badge | `ad.label.burst` |
| `burst` | grindhouse's own NOW ON VIDEO burst, when no badge burst | `.5` |  | `ad.label.burst_grind` |
| `score` | the game has a review score | `.34` | steam score | `ad.label.score` |
| `emblem` | any game | `.3` |  | `ad.label.emblem` |
| `tape` | any game | `.12` |  | `ad.label.tape` |
| `studio` | the developer or publisher is known | `.28` | steam dev, steam publisher | `ad.label.studio` |

### A4. Fixed odds tables

| table | values |
|---|---|
| `PROFILE_ODDS` (wear profile) | rental 0.5, mint 0.12, sunned 0.22, basement 0.16, sealed 0.1, nearmint 0.12 |
| `WEAR_RANGE` (wear amount by profile) | mint 0.5-0.9, rental 0.8-1.3, sunned 0.8-1.3, basement 1-1.5, sealed 0.4-0.7, nearmint 0.4-1.2 |
| `WEAR_BANDS` (presets) | pristine: sealed 0.4-0.7 x0.3, mint 0.5-0.9 x0.2, nearmint 0.4-0.8 x0.33, nearmint 1-1.5 x0.17; average: rental 0.6-1.1 x0.5, sunned 0.6-1.1 x0.3, mint 0.9-1.1 x0.2; poor: rental 1.1-1.6 x0.35, basement 1.2-1.8 x0.35, sunned 1.1-1.5 x0.3 |
| `SPINE_ODDS` (poster only) | auto 0.45, classic 0.15, bone 0.15, stripe 0.13, mono 0.12 |
| `FRAME_DECK` | black 78 %, cream 22 % |
| `BUSY_BASE` (sticker crowding) | sealed 0.75, mint 0.65, nearmint 0.6, rental 0.45, sunned 0.4, basement 0.35 |
| `GLYPH_POOL` | ntsc, diamond, laurel, vhsbox, credits, tagband |
| `STICKER_POOL` | mint-like: seal, holo, price, barcode, gridbadge, globe, tile; rental-like: price, lowprice, strip, stamp, barcode, gridbadge, globe, tile |

### A5. What the art director measures (`ArtworkProfile` in `engine/ad_factors.py`: each factor computed once, only if a choice asks for it)

| factor | what it is |
|---|---|
| `plan` | where the picture window would sit for the default Style (band, slot, edge quietness et / eb) |
| `tags` | - |
| `grim` | - |
| `tone` | - |
| `short_art` | a letterboxed / wide capsule (Prototype: 600x280): the tall poster would leave a black block under it |
| `luma` | - |
| `age` | the age rating as a number (0 = none / unreadable) |
| `logo` | a white wordmark found in the capsule's top or bottom third (find_logo), or None |
| `title_frame` | (art, baked-title boxes) in the render's frame: the unletterboxed capsule and its title boxes |
| `title_baked` | the capsule carries a baked title (the job's scan or the in-engine text detector found one) |
| `title_erasable` | the render can paint the baked title out (MI-GAN through vhs_models, gated); True when there is no baked title |
| `logo_card` | the capsule is a logo card (the subject families redraw it rather than paint the title out) |
| `subject` | a clean character can be cut out of the capsule (the cut-out families' own gate, as preflight() measures it) |
| `title_free_hero` | the user chose the hero picture and it is title-free (hero-window families then show it instead of the capsule) |
| `have_logo` | a logo asset was supplied |

### A6. Named dice (`engine/dice.py`; one name per choice, `tests/test_dice.py`)

`ad.band`, `ad.busy`, `ad.cutout`, `ad.family`, `ad.frame`, `ad.frame_fix`, `ad.glyphs`, `ad.ground`, `ad.label.burst`, `ad.label.burst_grind`, `ad.label.emblem`, `ad.label.new`, `ad.label.rating`, `ad.label.score`, `ad.label.studio`, `ad.label.tape`, `ad.labels.order`, `ad.logo_title`, `ad.profile`, `ad.rental`, `ad.spine`, `ad.spine_logo_treatment`, `ad.stickers`, `ad.wear`, `render.cutout`

Render-time builders still use legacy `Random(seed * K + n)` streams, each its own (K, n); see section B.

### A7. Choices made while printing (`render()`; logged as `at=render`, replaced each render)

The art director's choices above are made before any drawing; these are made by the render stages, which see the picture as printed. "dice" is the legacy stream each one rolls (kept for bit-exact parity; renaming to `render.*` would be a separate, logged re-roll).

| choice | how | dice | reads | what decides it | at |
|---|---|---|---|---|---|
| cover type (title) | one of a list, equal odds | `random.Random(seed * 211 + 3)` | title_baked, title_erasable | the baked title can't be painted out: a family whose title IS the artwork's | pipeline.py:106 |
| art look | weighted pick | `random.Random(seed * 131 + 23)` |  | a gig poster always prints its picture in its own inks | pipeline.py:113 |
| tear | yes / no chance | `rng` | profile, wear | profile tear x wear | pipeline.py:192 |
| tear | fixed: no dice |  |  | set by the style | pipeline.py:193 |
| tear | fixed: no dice |  |  | hard rule: a sleeved cover is never damaged (the pinned tear is refused) | pipeline.py:194 |
| cover type (redraw) | weighted pick | `random.Random(seed * 157 + 11)` | subject, logo_card, grim | no clean character to cut out: drawn again among the families that suit the capsule (weights x tone) | subject.py:54 |
| art look | weighted pick | `_r.Random(seed * 131 + 17)` | picture flatness | how the picture is printed (engrave leans away on a mostly flat picture) | art_look.py:66 |
| art look | fixed: no dice |  |  | this family prints the picture as it is | art_look.py:67 |
| art look | fixed: no dice |  |  | set by the style | art_look.py:68 |
| art look | fixed: no dice |  |  | an inpainted capsule: only soft looks (a hard look shows the painted-out seam) | art_look.py:69 |
| art look | fixed: no dice |  |  | a hazy picture has no detail to quantise: the soft colour-map look | art_look.py:70 |
| art look | fixed: no dice |  |  | a dark picture has no highlights to quantise: a hard look (stencil, poster, riso ...) turns the subject into a flat blob (LT61 / LT52); printed plain instead (the colour map leaves the un-mapped baked-title box as a grey band under the logo, LT67) | art_look.py:71 |
| art look | fixed: no dice |  |  | a high-key picture (mostly snow / sky / paper white) has nothing to cut a stencil from: the three inks turn it into black blobs on paper (LT88) | art_look.py:72 |
| spine colour | fixed: no dice |  |  | this family prints a stock spine | spine.py:140 |
| spine colour | fixed: no dice |  |  | this family always matches its spine to the face | spine.py:141 |
| spine colour | yes / no chance | `random.Random(seed * 71 + 5)` |  | match the face colours (else contrast) | spine.py:142 |
| face marks | fixed: no dice |  | family | planned marks with no free spot (each would bury the title, a face, the printed text or another mark), a family that prints the item itself (studio line), or an inset picture that already carries two | labels.py:398 |
| damage kinds | fixed: no dice |  |  | set by the style | wear_decals.py:475 |
| damage kinds | fixed: no dice |  |  | bias by family and cover tone; the count and the pick are render dice | wear_decals.py:477 |
<!-- /generated:ad -->

## B. Decisions made inside `render` (not in `art_direct`)
The dice and fixed outcomes of the rows marked *logged* are generated in A7 (and printed by `lab.py why` under WHILE PRINTING); this table adds the factors and the non-dice stages around them.

| Decision | Where | Factors | Rule | Stream |
|---|---|---|---|---|
| title-safe family swap (*logged*) | `build_ink` / `_subject_redraw` | legible title possible? logo matched? subject present | HARD rule (a legible title must exist): an unpinned family is swapped, `LAYOUT['family']` records it | none |
| title erase vs crop | pipeline.py:63-79 | `FOCUS['title']`, family, pinned, logo card | inpaint when the family allows; else crop; gated by `vhs_models._gate` | none |
| logo found / title box | `logo_title_box` | edge map correlation, `MATCH_ENERGY` gate (flat windows cannot match) | threshold | none |
| art look (*logged*) (stencil / engrave / riso / comic / pop / gradmap / none) | `set_art_fx` -> `fx_weights` | `FX_FAMS` (family allows), `flat_share(art)` | dice: none .80; engrave x`ENGRAVE_FLAT_W` (.25) when one colour covers > 45 % | `seed*131+17`; gigposter `seed*131+23` |
| spine match (*logged*) | `spine_match` | family (`SPINE_STOCK` never, `MATCH_ALWAYS` always), else 80 % match | roll, then seam nudge `SEAM_*` | `seed*71+5` |
| sun fade | pipeline.py:87 | `pf['fade']`, `FADE_CAP[family]` | multiply | none |
| tear (*logged*) | `render` tear stage | `style.tear`, `pf['tear']`, wear | roll `min(.9, pf['tear'] * wear)`; HARD rule: never on a sleeved profile (`fold` 0), a pinned tear included | main `rng` (np; `tear_masks` draws after it) |
| damage kinds (*logged*: the bias and the result) | `WD.pick` + `kind_bias(family, lum)` | damage amount, family, cover luminance, `style.wear_kinds`, `wear_bias` | dice: weights x bias table; none forbidden except by profile `dmg=0` | `default_rng(seed*131+977)` |
| each decal's placement / size | `wear_decals.FUNCS[k]` | `avoid` regions (title, subject), paper colour | per decal | same rng, in order |
| ink shift / exposed paper | pipeline.py:127-133 | edge wear > 0 | strength constants | seed |
| sticker / glyph placement | `build_*`, `stickers.py` | free space, `busy`, family | per builder | per builder |

## C. Legacy streams still shared at render time (found 2026-11-22)
The art director's own streams are all named since 2026-11-24 (A6), which removed its coupling with `build_ribbon` (31, 7); `apply_cutout` now uses `render.cutout` (was shared (59, 3) with `spine_marks`). Still shared by builders that never run on the same cover: (53, 19) kids + dotmatrix, (41, 3) vhs_stack + dotmatrix + pixelart; (7, 3) kids + front_art may co-occur (left as is). The render-time choices in A7 keep their own legacy constants (211, 3) (131, 17) (131, 23) (157, 11) (71, 5), none shared: logged, not yet renamed to `render.*` (a rename is a deliberate, logged re-roll, not a side effect).
