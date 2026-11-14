# Constraints audit: why the same bug classes keep coming back (2026-10-30)

Source of the complaints: `Docs/Reviews/Artwork-Reviews.md` (+ 16 screenshots in `Docs/Reviews/Images/`). Engine = `Scipts/vhs_engine.py` (2444 lines when audited; **line numbers drift, re-grep the function name**).
Nothing in the engine was changed. Repro / detector / examples:

| file | what |
|---|---|
| `Build/constraint_probe.py` | monkeypatching detector (text / logo / sticker / ribbon / thumb boxes, `fit_font` + `ellipsize` calls) + sweep driver. `python Build/constraint_probe.py --ref-seeds 4 --na-seeds 3 --corpus-seeds 5 --workers 8` (4 min) -> `Build/constraint_sweep.json` |
| `Build/constraint_examples.py` | re-renders the worst offender per class -> `Build/preview/constraint_examples.jpg` (12 crops; cyan = spine edge x=119, magenta = 14 px trim margin, yellow = ribbon, red = sticker, green = protected logo/title) |
| `Build/constraint_capacity.py` | character capacity of every spine label box vs the 82 real dev/publisher names of the ref + corpus sets |

Sweep = **470 covers**: 200 reference games with real hero+logo assets (`ref`, 50 games x 4 seeds), the same 50 with assets stripped = the user's "Custom" capsule art with the title baked in (`refna`, 150), the 24-capsule corpus (`corpus`, 120).
"Per 100" = per 100 covers (all 470) unless the denominator is named.

## 1. Result table

| # | bug class (owner words) | per 100 covers | worst families (hits / covers of that family) | root cause (one line) | fix (section 4) |
|---|---|---|---|---|---|
| 1 | Ribbon ("1 PLAYER", "CO-OP", "NEW RELEASE") does not line up with spine edge | **13.6 covers carry a ribbon (64); 63/64 start >6 px right of the seam (41/64 >10 px; gap 7-76 px, median 12) and 35/64 hang >14 px below the top trim** (none is flush on both edges). 5.3 per 100 covers have a sticker colliding with another sticker/ribbon | layered 9/46, retro 7/18, sunset 6/23, poster 5/27, ribbon 4/24, wrap 4/40, cutposter 4/28 | the ribbon is clipped by `LAYOUT['box']` (the *art window*, a different constant in every builder: 126 / 131 / 135 / 139 / ...), never by the spine edge; registered footprint is an 80x80 probe that misses ~28 % of the real band | `corner_ribbon()` anchored to a declared corner; box -> `GEO` |
| 2 | Printed sticker covers game name / logo | **3.2** (logo or typeset title). 7.0 on `ref`; 2.5 even with sloppy off. **4.7** over the *baked* capsule title (7.3 / 8.3 on custom art) | paperprint 5/14, layered 3/46, cutposter 2/28, sunset 2/23, collector 2/24 ; baked: budget 3/21, tsrposter 3/14, euro, bars, kids, sleeve | (a) `build_ink` sets `LAYOUT['sloppy']` for 45 % of "rental", 30 % "basement", 12 % "sunned" covers and `obstacle_pen` then returns 0 for **every** label, not only the physical rental/tape stickers; (b) 57 of 92 face logos are never `reg()`ed (only `overlay_logo` does); (c) builders print their own bursts outside `slot()` (kids, grid80 badge); (d) baked titles are only known when OCR finds them | one registry + `can_place`, `sloppy` limited to physical stickers |
| 3 | Name/logo/label twice (spine AND face, tiny on spine) | title on both panels 45.3 (design, see note); **own title/logo on top of art that still shows its baked title 19.1 (4.0 `ref`, 28.7 `refna`, 32.5 corpus)**; **studio/dev name >= 2x on the same panel 14.3** (2-line wraps merged); studio on both panels 13.8; **tiny art thumbnail (carries the title) on the collector spine: 11 of 24 collector covers = 2.3/100** (duplicate typeset title on spine 0.6); rating twice 0.4; badge twice 0.2 | baked: horror 14/23, tsrposter 9/14, euro 8/13, kids 8/10, obi 8/11 ; studio same panel: poster 10/27, tsrposter 7/14, budget 7/21, grid80 6/29, rental 5/11 ; both panels: wrap 13/40, rental 10/11, cutposter 9/28 | the only de-dup is the hand-written `DUP` dict in `apply_labels` (6 entries); the registry (`reg`) only ever sees `spaced()` text with x > 127 (front panel), so nothing printed on the spine is known; no "title already drawn / art already has title" notion at all | registry tags + `once()` |
| 4 | Game name/logo bleeds into the spine | face print crossing the seam: **0.0** over all 470 (`text_shadow` / wrap text included after patching the probe; wrap prints no face text, its title and publisher are spine-only). What the owner sees is the **baked** title cut by the seam: `baked_cut_by_spine` 1.1 (custom art 2.7), lint `clip-window` 2.8 (custom 5.3) | colorspine, collector, noir, tsrposter, budget | crops are chosen by saliency + `title_clip_risk` (OCR boxes, threshold .08); when OCR misses a stylised title the crop slides under the 119..123 seam. In the screenshots "ACCOMPLISHED" -> "CCOMPLISHED" is baked text | face box + title-aware crop gate |
| 5 | Spine dev-name too long for label box | **2.8** truncated with "..." (colorspine 7/17, poster 4/27); **fit/trim limits disagree**: `colorspine` fits at 88 px but ellipsizes at 82 px (L1622 vs chip draw) so a name that fits at 14 px (PILLBUGGAMES = 83 px) is cut to "PILLBUGGAM..."; rental spine L1596 is the mirror case (fit 90 / ell 92) | colorspine, poster ("DESIGNED BY ..." L363), retro | two independent gates (`fit_font` hi/lo + `ell`) with different widths on the same line, and no shared "label box" constant | `fit_text()` + `DEV_LIMITS` |
| 6 | Labels / "Hi-Fi Stereo" / dev name too close to trim | **40.9** covers have >= 1 printed element < 14 px from a canvas edge (30.4 if the 12 px spine-logo inset is ignored; 25.5 face-only). Existing lint reports **0** of them | wrap 40/40 (emblem 4 px from bottom, L877; publisher text x=13), grid80 25/29 (text 6-10 px from right/bottom), retro 18/18 (`VHS` 11 px from top, L579), obi (text 12 px right), poster/layered/rental (spine label x=13), kids 10/10 (burst 10 px, L622), every spine logo 12 px from left trim | `MARGIN=20` is only applied inside `slot()`/`_corners()` (stickers); text is registered only when drawn with `spaced()` on the front, lint margin test needs < 6 px, spine is never linted; `HI-FI STEREO` is hard-coded at y=872-880 in 5 spines (bottom of glyphs ~885 = 14-15 px) | `GEO.safe` enforced in `text()/stamp()/logo()` |
| 7 | Seam crossing / spine text overflow | 0.0 / 0.0 detected (dev names are ellipsized or fitted; widest real names overflow only in classic/mono/tint/bone/stripe spines when the fit fails: `GSC GAME WORLD (WORLDWIDE)`, `UNKNOWN WORLDS ENTERTAINMENT`, `SINGULARITY 6 CORPORATION`) | - | latent: those five spine builders call `fit_font(...)` and draw the result even when `ok` is False (L352, 360, 370, 391, 403) | `fit_text()` never returns an over-wide string |

Not a bug but explains item 3: 45.3 % of covers print the title on spine **and** face; real VHS sleeves do too. The owner's complaint is the *extra* repeats (items 3, 1st and 2nd column), so the policy below allows exactly one title per panel.

### Existing lint vs reality (same 470 covers)
`lint_findings()` reports `covered` 1.1, `clip-window` 2.8, `margin` 0.0, `overflow` 0.0. The probe finds sticker-over-logo/title 3.2, sticker-over-baked 4.7, sticker-over-sticker 5.3, margin 40.9. The lint is blind because it only knows what `reg()` was told (front-panel `spaced()` text, slot stickers, `overlay_logo`).

## 2. Root causes with references (names stable, lines approximate)

| id | where | what is wrong |
|---|---|---|
| R1 | `apply_labels` L707-727 (`'new'` branch), `new_ribbon` L654 | ribbon centre = `(x0+46, y0+46)` of `LAYOUT['box']`, then `ImageDraw.rectangle([x0,y0,x1,y1])` mask. `x0` is whatever the builder stored (AX0=126 L31, wrap 126 L878, grid80 131 L1142, collector FX0+16=139 L1506, colorspine 135 L1633, rental FX0+28 L1566, poster/windows 190+). Seam = 119 (`SPW`), print starts `FRONT0`=123 (L35). The ribbon stops at the art window, leaving a visible gap/overhang against the spine. Registered as `probe=(x0,y0,x0+80,y0+80)` L719-720 while the real band reaches ~110 px -> later labels (`slot`) land on it. `lint_findings` L118 skips `ribbon` entirely. |
| R2 | `build_ink` L2134-2139, `obstacle_pen` L103-106, `lint_findings` L114 | `LAYOUT['sloppy']` (`SLOP`, L37) turns **all** avoidance off. Intended for the physical "rental"/"tape" stickers; it also unleashes printed burst / ribbon / rating / score / emblem / studio. 131 of 470 covers are sloppy; 10 of them overlap title/logo (7.6 %) vs 5/339 (1.5 %) non-sloppy. |
| R3 | `reg` L99 / `spaced` L233-236 / `LG.composite` call sites | registry only receives: `spaced()` on the front panel, `overlay_logo` (L1538), stickers from `slot()`, `rental sticker`, `cutout`. Missing: spine everything; `d.text()` direct draws; `text_shadow`; `vtext`/`vspine_text`; `LG.composite` in `build_collector` (L1471, L1488), `build_paperprint`, `build_noir`, `build_memphis`, `build_brandblock`, `build_arcs`, `logo_title` (L936) = 57 of 92 face logos; all emblem/rating/thumb pastes made by builders. So `obstacle_pen` and `lint` cannot see them. |
| R4 | `apply_labels` DUP L710 | symbol-duplicate guard is a literal dict of six (label -> family) pairs (see `Docs/research/SYMBOL-DUPLICATES.md`). Studio name is printed by spine builders (`spine_classic` L352 `DEVELOPER`+name, `spine_mono` L360+363, `spine_bone`, `colorspine` L1622, `rental` L1596, `studio_mark` L1500) AND `credit()` L336 face line AND the `studio` label AND `lockup_extras` `A X GAME` L1407 with no shared knowledge. |
| R5 | `title_boxes_art` L42-52, builders using capsule art | baked-title boxes steer crops and `slot()` only. A builder still draws its own title/logo over the same picture (horror, tsrposter, euro, kids, obi, ribbon, budget). If hero+logo are supplied the detector is skipped (L46) - correct for hero art, but nothing records "the picture itself already shows the title" for the custom-capsule path. |
| R6 | `fit_font` L239 + `ellipsize` L243 + `ell` L898 | `fit_font` returns `(font(lo), False)` when nothing fits and callers ignore `ok` (5 spine builders) or pair it with `ell(.., W2)` where `W2 != max_w` (colorspine 88/82, rental 90/92, mono 90/90 OK). Truncation is char-level ("PILLBUGGAM...") not word-level. |
| R7 | `MARGIN=20` L35, `_corners` L668, `lint_findings` L121-124 | 14-20 px margin exists only for slot-placed stickers; builders hard-code positions: wrap emblem `ink.paste(e,(26,832))` size 64 -> 4 px to bottom (L877), kids burst `594-w-4` (L622), retro VHS `(58,18)` (L579), spine stack `HI-FI STEREO` y=864-880 (L389, L812, L1504, L1632), spine logos 92 px thick centred at x=58-60 (12-14 px). Lint only fires for registered rects < 17 px, text < 6 px, never left, never spine. |
| R8 | 119 / 120 / 121 / 123 / 125 / 126 / 131 / 137 / 139 hard-coded across ~40 sites | no single geometry source: `render` crease/seam L2288/2297, `SPW=119` x6, `FX0=123` x12, `AX0=126` L31, `FRONT0=123` L35, `W-FRONT0` ... |

Per-family accounting of R1-R3 (hits per family cover count) is in the table of section 1; raw per-cover flags are in `Build/constraint_sweep.json` (`flags`, `ev`).

## 3. Spine dev-name capacity (measured)

Spine = 119 px; content frame 14 px in each side leaves **91 px**; builders already use 90-92 px boxes, so the shared constant is `GEO.spine_label_w = 91`. Capacity at the smallest allowed font, uppercase, average real name width (82 real names), `Build/constraint_capacity.py`:

| site | font / lo px | box px | chars avg | chars worst-10 % | real names fitting @lo | overflow handling today |
|---|---|---|---|---|---|---|
| `spine_classic` dev (L352) | semi 9 | 90 | 23 | 21 | 96 % | none (overflows seam) |
| `spine_mono` pub/dev (L360) | semi 9 | 92 | 23 | 22 | 98 % | none |
| `spine_mono` `DESIGNED BY` + dev (L363) | med 9 | 90 | 23 (11 for the name) | 21 | 51 % | ellipsis |
| `spine_tint` (L370, anchored x=10) | semi 9 | 100 | 25 | 24 | 98 % | none |
| `spine_bone` (L391) | semi 9 | 92 | 23 | 22 | 98 % | none |
| `spine_stripe` (L403) | med 8 | 92 | 26 | 25 | 99 % | none |
| **`colorspine` chip (L1622, text box 82)** | semi 9 | 82 | **17** | 16 | 83 % | ellipsis |
| `rental` spine (L1596) | semi 9 | 92 (fit 90) | 17 | 16 | 83 % | ellipsis |
| `collector` `studio_mark` wrap2 | semi 9 | 90x34 | 18 / line | 18 | 88 % | 2 lines, then smallest font |

Readable-size view for the 82 px colorspine chip (the Drop Command case): 12 px = 13 chars (58 % of real names fit), 10 px = 15 chars (73 %), 9 px = 17 chars (82 %). With the suffix-stripping below: 86 % / 93 % / 96 %.
Drop Command: `PILLBUGGAMES` is 83 px at 14 px (fit_font accepts it inside 88) and is then cut by `ell(.., 82)`; at 13 px it is 77 px and would have fitted whole.

### Proposed rule `dev_label(name, box_w, key, hi, lo, sp)` -> `(text, font)` or `None`
1. Hard limit = what fits at `lo` (never draw wider than `box_w`; `ok=False` is an error, not a fallback). Soft limit for "readable" = 10 px (about 15 chars in 82 px, 20 in 91 px).
2. Try in order, take the first that fits at >= readable size, else the first that fits at `lo`:
   a. as is; b. drop parentheticals `( ... )`, then whole-word tokens `INC LLC LTD CO GMBH S.A CORP CORPORATION ENTERTAINMENT INTERACTIVE PUBLISHING STUDIO(S) GAME(S) WORLDWIDE THE` (whitespace-delimited only, so `IO-INTERACTIVE` is untouched); c. publisher instead of developer (or vice versa); d. initialism of the stripped name if it has >= 2 words (`GSC GAME WORLD` -> `GSC`); e. first word; f. cut at a word boundary + `...`; g. `None` -> builder omits the label (the year/catno/VHS stack closes the gap).
3. One length source for both stages: the same `box_w` feeds the fitter and the truncator (fixes colorspine 88/82 and rental 90/92).
4. A label that is a *repeat* (studio already registered anywhere on the cover, section 4) returns `None` before 1-3 are tried.

## 4. Proposed constraint layer (one module, `Scipts/constraints.py`; engine imports it)

### 4.1 Geometry (replaces every literal 119/123/126/20/14)
```python
GEO = dict(
    W=600, H=900,
    spine_w=119,           # SPW: spine width in px (= spine_x1)
    spine_x1=119,          # last spine pixel; seam/crease/frame line = 119..123
    face_x0=123,           # FRONT0: first face pixel
    art_x0=126,            # AX0: default art window left edge
    safe=14,               # HARD trim margin (parallax zoom ~3 % = 13 px); nothing printed closer, ribbons excepted
    safe_pref=20,          # old MARGIN; used for default placement / text
    spine_label_w=91,      # 119 - 2*14
    spine_box=(14, 14, 105, 886),
    face_box=(137, 14, 586, 886),      # (face_x0 + safe, safe, W - safe, H - safe) for floating labels
    seam_gap=6,            # spine items end <= spine_x1 - 6; face items start >= face_x0 + 6 unless tagged 'flush'
)
```
`LAYOUT['box']` stays (art window) but a builder must also declare `LAYOUT['corner_tl'] = (x, y)` / `corner_tr` = where the print really starts (default `(GEO.face_x0, 0)` for full-bleed fronts, `(box.x0, box.y0)` for windowed ones). Ribbons hang off that corner, not off the box centre.

### 4.2 Registry of what is printed (semantic)
```python
TAGS = {'title','logo','baked_title','face','studio','dev','rating','players','ribbon','sticker','emblem',
        'score','vhs','year','catno','barcode','thumb','tagline','credit'}
class Reg:                                    # one per render, replaces LAYOUT['rects'] + reg()
    def add(self, kind, box, *, panel, tags=(), owner='', text=None, hard=True)   # panel: 'spine'|'face'
    def count(self, tag, panel=None) -> int
    def boxes(self, tags, panel=None) -> list
    def once(self, tag, panel='any') -> bool  # True if nothing with this tag is registered yet
    def audit(self) -> list[dict]             # same shape as lint_findings + new types
PRINT = Reg()                                 # reset in render() next to focus_reset()
```
Protected entries are added automatically: baked-title boxes and faces (from `FOCUS`) as `kind='baked_title'|'face'`, `panel='face'`, `hard=True`.

### 4.3 Gates (every builder / label function must call one)
```python
def can_place(kind, box, *, panel='face', tags=(), physical=False, allow=()) -> (bool, [reasons])
   # checks, in order: inside panel box; >= GEO.safe from trim (except tags 'flush'); seam_gap;
   #   no overlap > 5 % with {title, logo, baked_title, face} unless physical (rental/tape sticker may, only when profile sloppy);
   #   no overlap with another sticker/ribbon; per-panel/per-cover caps from DUP_RULES
DUP_RULES = {'studio': dict(cover=1), 'rating': dict(cover=1), 'players': dict(cover=1),      # burst XOR ribbon
             'emblem': dict(cover=1), 'title': dict(panel=1), 'logo': dict(panel=1), 'score': dict(cover=1)}
def place(kind, w, h, prefs, *, panel='face', tags=(), physical=False, drop_at=.05)   # slot(): same corner search, built on can_place
def fit_text(text, key, box_w, hi, lo, sp=0, *, name=False) -> (text, font) | None   # section 3 rule, never wider than box_w
def corner_ribbon(ink, text, corner='tl', *, col, ink_col)                              # polygon flush to both edges that meet at GEO/LAYOUT corner; registers its REAL polygon bbox
# thin wrappers that register as they draw (so a builder cannot forget):
def text(d, xy, text, f, fill, *, tags, panel=None, anchor='l', sp=0)      # replaces spaced()/d.text/text_shadow for printed text
def vtext(ink, text, f, fill, cx, cy, *, tags=('title',), panel='spine')    # replaces vtext/vspine_text
def logo(ink, lg, cx, cy, *, tags=('logo','title'), panel='face', **kw)     # replaces LG.composite(...) at all 9 sites
def stamp(ink, img, xy, kind, *, tags=(), panel='face')                      # rating/emblem/studio/starburst/score/thumb pastes
```
Behaviour rules the gates enforce (each maps to an owner complaint):
1. **Ribbon**: drawn only by `corner_ribbon`; its long edges end exactly on the face edge (`corner_tl.x`) and the top trim; for fronts with a spine it is the seam (x=123 face edge, the 4 px 119..123 seam stays visible). Registered with its real polygon.
2. **Printed vs physical**: only `kind in ('rental sticker','tape')` may ignore overlaps (`LAYOUT['sloppy']`), and even then never over `logo`/`title` of the cover's own printed title (a rental label over a face is ok, over the name is the user's "idiot made the cover" case).
3. **Title once per panel; baked counts**: if `baked_title` boxes are visible in the window (or the art is a hero-less capsule that `title_boxes_art` flagged), builders must not add a second title/logo on the face: `can_place('title', ..)` fails, the builder falls back to `title_free` art (hero / extension / MI-GAN inpaint) or leaves the face title out. Spine title stays (one per panel).
4. **Studio once per cover** (dev/publisher/studio_mark/credit/lockup 'A X GAME'): first registrant wins (spine builders run first); later calls get `None` and draw nothing. This subsumes the `DUP` dict (R4).
5. **Players/badge once**: `burst` or `ribbon`, not both and never twice with the same text (kids' own burst L622 goes through `stamp`).
6. **Margins**: `text()/logo()/stamp()` clamp-or-fail against `GEO.safe`; spine stack positions come from `GEO.spine_box` (bottom text bottom <= 886 -> `HI-FI STEREO` at y <= 874).
7. **Spine labels**: only `fit_text(.., GEO.spine_label_w)`; no `fit_font` result used without its `ok`.

### 4.4 Call sites to change (names stable; lines as audited)
| area | sites | change |
|---|---|---|
| infra | `reg` L99, `obstacle_pen` L103, `lint_findings` L109, `focus_reset` L54, `render` L2269-2341 | `PRINT = Reg()`; `reg()`/`obstacle_pen` become shims over `PRINT`; `lint_findings = PRINT.audit()`; call `PRINT.reset()` beside `focus_reset`; register baked boxes + faces once |
| geometry | `W,H` L17, `AX0..` L31, `FRONT0, MARGIN` L35, all `SPW = 119` / `FX0 = 123` (collector L1420, rental L1559, colorspine L1611, noir L1645, sleeve L1681, paperprint L1739, tsrposter L1823, memphis L1881, brandblock L1907, arcs L1930, layered L1972, cutposter L2024), `crease(..(119,0)..)` L2288, seam L2297 | read `GEO` |
| primitives | `spaced` L233, `vtext` L329, `vspine_text` L929, `text_shadow` L840, `logo_title` L936, `overlay_logo` L1520, `LG.composite` sites (collector L1471/L1488, colorspine, paperprint, noir, memphis, brandblock, arcs), `credit` L336, `lockup_extras` L1399, `studio_mark` L1268, `fit_font` L239, `ellipsize` L243, `ell` L898 | route through `text/vtext/logo/stamp/fit_text`; keep old names as deprecated shims |
| labels | `_corners` L668, `slot` L673, `apply_labels` L707-752 (burst L715, `new` ribbon L716-727, tape, studio L733, rating L740, emblem L743, score L750), `DUP` L710 | `place()` + `corner_ribbon()`; delete `DUP`; keep the cap rules in `DUP_RULES`; `new_ribbon` L654 becomes the polygon renderer |
| spine builders | `spine_classic` L344, `spine_mono` L356, `spine_tint` L365, `spine_bone` L384, `spine_stripe` L395, `build_colorspine` L1622-1632, `build_rental` L1596, `build_collector` studio/thumb L1490-1500, `build_wrap` pub/emblem L871-877, `build_paperprint` / `noir` / `tsrposter` / `overprint` spines | `fit_text(..)` for dev/publisher, `None` -> omit; `HI-FI STEREO` y from `GEO`; `thumb` only when the art has no baked title; emblem y from `GEO.spine_box` |
| stray stickers | `build_kids` burst L622, `build_grid80_full` badge L1166-1168, `tail_row` L997, `build_ribbon`/`bars` badge boxes, `build_retro` `VHS` L579, `rental_sticker` L2246-2268 (x-range, `pick()`), `render` L2334-2336, `apply_cutout` / `cutout_geom` L2080-2133 | use `place()/stamp()`; rental sticker uses `can_place(physical=True)` |
| wear gate | `build_ink` L2134 (`LAYOUT['sloppy']`) | `sloppy` only forwarded to `physical=True` calls |
| tests | `lintrun.py`, `bench.py` | add `--constraints` (runs `PRINT.audit()` on every cover; CI target = 0 hits for classes 1-7); port `Build/constraint_probe.py` flags as assertions |

### 4.5 Migration order (cheapest first)
1. `GEO` + `corner_ribbon` + ribbon `reg` with the real polygon (class 1, one function, 3 call sites).
2. `PRINT` registry shims + register every `LG.composite` and spine text (R3) - turns the existing `slot()`/lint into the gate with no behaviour change; class 2 drops to the non-sloppy residual (~1.5/100), then restrict `sloppy` (class 2 -> ~0).
3. `fit_text` for the 7 spine dev sites (classes 5, 7).
4. `DUP_RULES` (class 3 studio/rating/badge), then the baked-title policy (class 3 largest part, 19/100; needs title-free art or inpaint for the face).
5. margin clamp (class 6): wrap emblem, kids burst, retro `VHS`, spine stack, grid80 text.

## 5. Limits of this audit
* Detection is geometric (text/logo/paste boxes from monkeypatches, baked titles from the in-engine OCR); two prints of the same name that go through none of the patched primitives (`d.text` on a temp layer later composited) are invisible, so duplicate counts are lower bounds.
* "Title on both panels" is counted but not called a bug. Studio duplicates count name tokens (>= 4 letters) of developer + publisher.
* `sticker_over_sticker` includes the real ribbon polygon vs rect labels; wrap 9/40 is mostly the spine emblem vs `emblem` label pair (see `SYMBOL-DUPLICATES.md`).
* Margin figures use glyph bboxes; `HI-FI STEREO` sits at 14-16 px so it is at the limit, not under it. Real parallax scale was not measured (3 % zoom ~ 13 px vertical); `safe=14` hard / `20` preferred is the owner's ">= ~14 px" rule with headroom.
* Seeds: the user report says some UI seeds repeat; this sweep uses `appid + k*37 / +k*53+5 / +k*41` (all distinct).

## 6. Results of the constraint layer (2026-10-30)
Build: `Scipts/constraints.py` (GEO, tagged registry `PRINT`, `gate` / `can_place` / `place` / `fit_text` / ribbon geometry) + `Build/patch_constraints.py` (wires it into `vhs_engine.py`, apply once) + `Build/test_constraints.py` (23 unit tests + a render-every-family wiring test).
Sweep: `Build/constraint_probe_v2.py`, 372 covers (50 ref games x 3 seeds, same 50 with hero/logo stripped x 3, 24 corpus capsules x 3), identical seeds before/after. Raw: `Build/constraints_sweep_before.json` / `_after.json`. Visual: `Build/preview/constraints_before_after.jpg` (8 covers, row 1 before, row 2 after).
Probe v2 changes (applied to BOTH runs): ribbon geometry read from the registered footprint (the engine clips to the picture's real corner, no longer `LAYOUT['box']`); a ribbon at x=123 is not "crossing the seam"; a text that is the game title is not a studio print; the 2 lines of one wrapped publisher name count once; guarded draws report their final (shifted / suppressed) position. "Before" = the engine at the start of the session (it already contained flush ribbons, `fit_name`, `phys`-only sloppy).

| class | before /100 | after /100 |
|---|---|---|
| margin < 14 px from a canvas edge (text, logo, stamps; spine and face) | 42.5 | **0.0** |
| studio/dev name more than once on the cover | 17.7 | **0.3** |
| ... same panel / both panels | 8.3 / 10.8 | 0.0 / 0.3 |
| rating twice / badge twice | 0.5 / 0.3 | 0.0 / 0.0 |
| tiny art thumbnail + title on collector spine (dup title spine) | 2.2 | 0.0 |
| printed sticker over logo / typeset title (non-sloppy) | 1.1 | 0.0 |
| sticker over logo/title incl. physical tape on sloppy covers (by design) | 1.9 | 0.5 |
| sticker over baked title | 1.1 | 0.5 |
| sticker over sticker | 3.0 | 0.3 |
| face print crossing the seam | 0.0 | 0.0 |
| dev name truncated "..." / fit_font failed | 0.8 / 1.1 | 0.3 / 0.8 |
| ribbon not flush with spine seam AND top trim | 4.6 | 4.0 |

Not fixed: (1) ribbons on covers with an inset picture window (sunset, grid80, retro, budget, euro) hang off the picture's corner by design of the existing `apply_labels` 'new' branch, so 15/372 still start >4 px from the seam or >6 px below the trim; making them hug the sleeve corner is a design decision. (2) Baked title cut by the seam (1.3) and lint `clip-window` (2.4) come from crop choice, not from printing; the layer only exposes them. (3) Remaining sticker-over-baked 2 = baked boxes the OCR places partly under the spine (mapping artefact) and a sloppy-cover tape. (4) `lint_covered` rose 1.1 -> 1.6 because `PRINT.audit()` now sees spine/stamp prints the old lint could not.
Cost: 24-cover bench, 1205/1184 ms/cover before vs 1200/1192 after (no measurable change). Behaviour changes by design: the second of studio / rating / badge (burst XOR ribbon) / emblem / score is not drawn (spine wins; colorspine's foot band now prints after its spine), printed stickers tolerate only 6 % overlap with a protected box (was 20 %), spine logos are max 91 px wide, collector skips the spine thumbnail when the art still shows its baked title.
