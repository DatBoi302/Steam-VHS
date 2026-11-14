# Artworks VHS Stylizer: PLAN v1 (capsule-only)

Scope: Steam library capsule (600x900) in -> convincing VHS box art out. Heroes/logos/wide capsules are OUT of scope until the capsule look is proven.
Success: output reads as ONE printed, worn object. Not an overlay. Golden targets: Docs\Examples\Game-Cover-References\golden-pairs (OverTheHill, Helldivers, DarkSoulsIII Before/After).

## 1. Diagnosis of the old overlay stack (Scipts\vhs2.py)
- Wear drawn ON TOP as opaque cream specks; looks fake on pale art. Real wear removes ink and exposes paper.
- Art cropped ~20% (480px slot); titles clipped.
- Art untreated (no print look). Fixed wear seeds: every output has identical scuffs.
- Spine/bands/labels/art never interact (no shared lighting, no shadows). Text clips at edges.

## 2. Architecture: print-sheet pipeline (pure fn: capsule, metadata, seed, style -> PNG)
1. FIT art (section 3). 2. INK sheet: art + spine + bands + text on one flat sheet; art treated as ink (section 4).
3. PAPER layer (cream, fibre, aged) over cardboard layer. 4. PRINT MODEL: result = paper * ink_transmittance; ink loss => transmittance -> 1.
5. HEIGHT MAP: hinge fold, creases, dents, warp, cassette ring wear, edge roll. 6. LIGHT from height map (one light dir): shade + specular.
7. DAMAGE from same height map: ink cracks at crease crests, edge rub (edge-weighted), sparse directional scuffs, scratches, corner chips, tears (bright fibre lip -> cardboard), dog-ears with shadow.
8. SURFACE: dust, stains, residue, rental label WITH drop shadow. 9. GRADE: yellowing, edge darkening, gloss (art > spine), grain.

## 3. Fit solver (uniform scale only, never warp)
Slot is 480x900 (0.533) vs capsule 0.667. Real VHS front panel ~0.567 => margins/bands are authentic.
- A crop-fill only if crop < ~8%, panned off saliency (title/logo blobs). B inset window in margin. C inset + top/bottom bands (safe default).
- D extend canvas (edge-stretch + blur + grain, or mirror-blur) when art edges are low-variance (sky, grass). No AI outpaint in PoC.
- Score: saliency loss, edge uniformity, upscale factor. Pick best; user can override.

## 4. Art-as-ink treatment
Lift blacks (~0.06), compress whites to paper, desat 10-20%, tone-match mids (avoid colour shift: keep paper near-neutral), S-curve fade, 0.5-1.5px CMYK misregistration, ink bleed, grain/halftone at 2x supersample, gloss. Palette (k-means) drives spine/band colours; text contrast >= 4.5:1.

## 5. Variation = parametric templates, not overlays
Template = fit mode + spine style + band style + label slots + type style + colour roles + wear-profile range. Seed (appid) => deterministic; reroll allowed.
Families: 80s studio (cream+rainbow), black budget one-colour (Helldivers), 90s sci-fi/action, horror, kids/family, euro minimal, retrowave, obi strip (later).
Wear profiles: mint, rental-worn, shelf-sunned, basement/water. Wear density must be edge/hinge-weighted; interior light.
Labels from Steam appdetails (dev, publisher, year, tags as tagline, players, age rating). Bundled OFL fonts (Oswald, League Gothic, Barlow Condensed, Michroma, Jost). Procedural barcode/catalogue no/runtime. No trademarked logos.

## 6. Findings from print-model test (Scipts\printmodel_test.py, 3 capsules)
PROVEN: subtractive paper*ink model puts damage INSIDE the art; art-as-ink treatment reads as printed; edge wear + hinge crack convincing.
FIXED: scuffs were far too dense (now sparse, directional, edge-weighted); paper tint skewed colour (sky cyan->teal): neutral paper + tone-match still needed.
OPEN: (a) fold creases look like drawn dashed lines: must be soft shade/highlight from the height map, wobble + taper + varying strength, ink cracks only spotty at crest.
(b) black frame heavy/generic. Layout + typography are now the weakest link vs references (spine data blocks, bands, taglines, one-colour logo treatment). Give type/labels equal effort to wear.

## 7. Phases
- P0 Teardown: measure refs (spine width, margins, paper tone, grain, type scale) -> token sheet.
- P1 PoC (Python: Pillow/numpy/OpenCV): fit solver, art treatment, print model, height-map wear v2, 3 spines, 2 bands, label set. Golden test: reproduce the 3 After images from their Befores. Corpus ~20 diverse capsules on contact sheets (dark, bright, flat, text-heavy, pixel-art, photo).
- P2 Grammar: palette extraction, template library, seeds, metadata labels, wear profiles.
- P3 Delivery: decide (a) Python CLI bakes grid PNGs outside Steam [simplest] vs (b) client-side canvas/WebGL in Millennium frontend. Verify Millennium backend options in docs first.
- P4 Later: wide/hero/logo formats (e.g. Helldivers BoxSetWide), @2x, review UI.
Reuse vhs2.py spine/band/label generators as raw material; rebuild compositor around the sheet model.

## 8. Risks
Faked lighting on flat art = main realism failure (mitigation: height-map lighting). Baked-in logos can't be re-typeset capsule-only. Over-variety looks chaotic: art-direct each family. Keep wear relative to local ink, never constant-colour paint.

## 9. Next experiment
Soft-fold creases from height map + one real spine/band layout (real font, data blocks) judged against OverTheHill_After.

## 10. Findings from v2 test (CLI script, real fonts: Bebas Neue + Barlow Condensed, OFL)
PROVEN: with a real spine data block, VHS box, bars, band + tagline, the output is already close to OverTheHill_After in structure.
FIX LIST (v3): (1) tagline overflows band: auto-fit/clip text to its box. (2) fade too strong: sky went cyan->teal; cap desat ~8%, preserve saturation, add grain instead of wash. (3) art too small: margin <= ~6px; reference is near full-bleed. (4) cream margin + heavy wear = washed out/glare. Reference uses a BLACK printed frame so edge chips are high-contrast white-on-black; make frame colour a template parameter (black frame vs cream margin) and tune wear per frame. (5) crease cracks still read as thin crisp dashes: need fibre/jagged micro-structure + stronger soft shade. (6) add torn-edge white lip + corner chips/dog-ear. (7) title parsing from filename (fixed). (8) wear is a single knob (--wear 0.5..2.5); profiles later.
Run: python printmodel_test.py <capsule.png> [more...] -o out --wear 1.3 --seed 4 --title "..." --dev "..." --tag "..."

## 11. STATUS: proof of concept ACCEPTED (user sign-off)
v2 of Scipts\printmodel_test.py (print-sheet model: subtractive paper*ink, height-map wear, real type) approved as the visual baseline. Planning/PoC phase complete; hand-off to building agent.
Start here: P1 in section 7 + fix list in section 10. Keep the pure-function engine shape: (capsule, metadata, seed, style) -> PNG.
Suggested file layout: Scipts\printmodel_test.py (baseline, do not delete), Docs\Examples\Archive\poc-superseded\ (v2 outputs: contact_sheet.png, OverTheHill_Before_vhs.png).
Golden targets: Docs\Examples\Game-Cover-References\golden-pairs Before/After pairs. Capsule-only scope still holds.

## 12. STATUS: v3 engine built (Scipts\vhs_engine.py)
Pure fn `render(capsule, Meta, seed, Style) -> PIL.Image` (RGBA only when a dog-ear removes a corner). Baseline printmodel_test.py untouched. Fonts: Resources\fonts (OFL, auto-download).
DONE (fix list s10): (1) tagline/title auto-fit + ellipsize + drop-tags fallback; (2) desat capped ~7%, grain instead of wash; (3) art margin 6px; (4) frame = black|cream template param, wear tuned per frame; (5) jagged/broken ink cracks + soft fold shoulder + crest specular; (6) torn edge (fibre lip -> cardboard) + dog-ear (flap, shadow, transparent cut); (7) title from filename; (8) wear still one knob.
ALSO: fit solver v1 (tape band + inset, or strip band + edge-extended art when top/bottom edges are quiet), palette k-means -> accent (>=4.5:1), 3 spines (classic|mono|tint, auto-picked), 2 bands (tape|strip), procedural barcode/cat no, spine reads top->bottom.
Outputs: Docs\Examples\Archive\poc-superseded\v3\ (contact_sheet.png defaults; variants\ = cream frame, wear 1.9, forced tear+dog-ear, long title/5 tags).
NEXT: judge v3 vs Examples After images; Steam appdetails metadata loader (dev/publisher/year/tags); wear profiles (mint/rental/sunned/water); template families beyond spines; corpus of ~20 capsules; wide/hero later; P3 delivery decision (Python CLI bake vs Millennium frontend).
KNOWN: tape-band tagline can crowd the stripe motif on long tag sets; tint spine is the least tested; dog-ear transparent corner needs confirming Steam accepts alpha capsules.
Run: python Scipts\vhs_engine.py capsule.png [...] -o out --wear 1.3 --seed 4 --frame black|cream --spine auto|classic|mono|tint --band auto|tape|strip --tags "A,B,C" [--tear on|off] [--dogear on|off]

## 13. v4 (user direction: no dog-ears; more variation; canvas extension)
DECISION: dog-ears VETOED (read as thin paper, wrong for thick VHS board). Removed from engine. Replaced by WORN CORNERS (card-style: ragged ink loss, exposed board tip, thin lit rim, slight rounding). Metadata ripping deferred.
Engine (Scipts\vhs_engine.py) additions:
- Canvas extension ("bleed" band mode, auto-selected): capsule scaled to slot width, missing rows invented above/below via reflected detail (seam-exact) + decaying gradient continuation of the edge colour + decorrelated tiles; grain/misregistration applied AFTER so the seam vanishes. Allocation by edge quietness (Sobel energy of outer 6%, QUIET=14, max invent 30%). Over the Hill: sky +116 / grass +54 rows, no warp. Helldivers/DS3 edges are busy -> auto falls back to inset "tape" mode. `--band bleed` forces it.
- Wear PROFILES (kind) x --wear (amount): mint | rental | sunned (cyan/magenta fade -> warm, spine worst, yellowed paper) | basement (tide-line water stain, cockled board, mold specks, heavy grime).
- Labels: `rental` (peeling sticker, SURFACE layer w/ drop shadow + fold shading), `burst` (printed starburst badge from Meta.badge / first tag).
- Spines: classic | mono | tint | bone (cream, dark type) | stripe (80s rainbow bands). auto = palette-driven among classic/mono/tint.
Outputs: Docs\Examples\Archive\poc-superseded\v4\ (contact_sheet, profiles_OverTheHill, profiles_others, fix_check).
OPEN: extension only vertical; art with busy top AND bottom edges stays inset (idea: AI-free "content-aware" fill or per-art manual crop of the safe band); more spine/band families (horror, kids, euro, retrowave, obi); sticker/label library; logo-heavy art with extra-wide extension untested.

## 14. v5: busy-edge extension + template FAMILIES (+ Helldivers-After style)
Busy-edge extension ("soft"): when an edge is busy (Sobel energy >= QUIET=14) the invented rows are reflected content that blurs with distance, drifts to a LOW-PERCENTILE edge colour (bright logos must not tint it) and vignettes. Quiet edges still use "detail" mode. Bleed layout is now auto whenever room <= 30% of art height. Verified: Helldivers x2, Dark Souls III.
FAMILIES (`Style.family` / `--family`, auto-chosen by `choose_family`: tag map -> retro/kids/euro; busy edges + extractable wordmark -> budget; else poster):
- poster: v4 layouts (tape inset | bleed). Spines classic|mono|tint|bone|stripe.
- budget: one-colour black release modelled on Helldivers_After_1/2. Slogan header (Archivo Black), window crop panned by saliency (no warp), duotone window when art is one hue (hue concentration > .8) else colour + accent frame, WORDMARK EXTRACTION (`find_logo`: near-white compact blob in top/bottom third -> alpha -> re-inked in the single print colour; window crop excludes it), typeset fallback title, emblem + vertical title + VHS box + barcode spine. Print colour from art hue (`one_colour_ink`).
- retro: violet-black, neon double frame, sunset-bar spine, perspective grid floor, skewed Michroma title.
- euro: bare paper, hairline, one accent square, spaced small caps.
- kids: saturated card, rounded white window, outlined Lilita One title, confetti spine, starburst badge.
Fonts added (OFL, Resources\fonts): Archivo Black, Michroma, Lilita One.
Outputs: Docs\Examples\Archive\poc-superseded\v5\ (budget.png, families.png, busy_extension.png, auto\ = default auto pick).
OPEN: more per-family wear tuning; horror + obi families; label library (rating box, "NEW RELEASE", studio emblem variants); wordmark extraction fails on dark-on-light titles (Over the Hill) -> typeset fallback used; seed-driven sub-variants inside each family for uniqueness; corpus of ~20 capsules; Steam metadata loader; P3 delivery.

## 15. v6: horror + obi families, label library
New families (7 total: poster, budget, retro, euro, kids, horror, obi). auto-pick via tag map (horror: Horror/Gore/Zombies...; obi: Anime/JRPG/Visual Novel...).
- horror: full-height art (fit_extend: detail/soft), desaturate + harsh contrast + cold-red cast + vignette + bottom fade, procedural blood drips (top of art and spine), Creepster title w/ dark outline, Special Elite tagline, WARNING box.
- obi: cream card, vermilion vertical strip with title, art right, caption band with double rule, tagline, barcode.
LABEL LIBRARY (post-pass `apply_labels`, family-agnostic via `LAYOUT['box']` = visible art box): `new` (diagonal NEW RELEASE ribbon, auto-contrast vs art, clipped to art), `rating` (generic age box, Meta.rating, not a trademarked scheme), `emblem` (procedural studio emblems ring|shield|hex|star|globe, picked by hash of developer, on dark disc), `burst` (starburst from Meta.badge), `rental` (surface sticker). CLI: --labels new,rating,emblem,burst,rental --rating 18+ --emblem hex.
Helpers: fit_extend (any width, quiet/busy aware), blood(), emblem(), rating_box(), new_ribbon(). Fonts added: Creepster (OFL), Special Elite (Apache).
Outputs: Docs\Examples\Our-Outputs\poc-keep\ (v6_horror_obi.png, v6_labels.png; also kept there: v5_families.png, v4_profiles_OverTheHill.png).
KNOWN: obi/horror untested on text-heavy art; baked capsule logo + re-typeset title can duplicate (DS3 horror) -> `find_logo` could suppress retypeset when a wordmark exists; titles with spaces collapse in CLI test titles only (filename parsing); label positions are fixed corners (collide with baked art text rarely).
NEXT: corpus (~20 capsules) + contact sheets; seed-driven sub-variants per family; Steam metadata loader; P3 delivery decision.

## 16. v7: paper not board, hinge fix, metadata, art director, corpus
- DONE `Style.board` (default False): VHS sleeves are thick PAPER, so tears/corner tips now expose pale paper fibre. Brown board path kept behind `board=True` / `--board` for box sets / wide capsules (verified side by side).
- DONE spine hinge crease: was a wavy, continuous, jagged white "lightning" seam. Now machine-straight (~1px wobble), thin, ink breaks only in patches and mostly at head/foot (`crease(..., hinge=True)`). Checked on 6 spine styles.
- DONE metadata: `Scipts\steam_meta.py` (see Docs\guides\METADATA.md) + engine fields subtitle/score/catno/runtime/appid/all_tags; labels: `score` stamp, rating caption by age band, publisher credit line, catalogue numbers, runtime header; label row layout (rating, emblem bottom-left, score bottom-right, ribbon top-left, burst top-right).
- DONE `art_direct(capsule, meta, seed)`: weighted, seed(appid)-deterministic choice of family, profile, wear, frame, spine, up to 3 labels. `choose_family` is now tag-SCORE based (vote-rank weighted), not any-tag-hit.
- DONE corpus: 24 real capsules (Docs\Corpus\capsules, cache, out\sheet_01..06). `python Scipts\corpus.py`.
Self-critique fixes found on the corpus: mirrored title ghosts at extended top edges (detail mode now reflects a 26px strip only); `find_logo` false positives (Hotline Miami, Celeste, Doom, Hollow Knight) -> stricter (h<=26% H, w/h>=1.8, >=3 glyph blobs, dark ground) and falls back to typeset; tagline overflow (horror/retro) -> ellipsis; obi barcode clipped; rental sticker covering baked titles -> top band; spine_mono dev line overflow.
STILL OPEN: budget-family window crop can cut subjects; wordmark extraction only handles light type (dark/colour wordmarks fall back to typeset title, so the baked title can appear twice in horror/retro/kids); sticker/labels are fixed corners and can still meet baked art text; horror title duplicates baked logo; box-set wide capsule (board=True) not built; P3 delivery (Lua backend => bake offline or port to canvas); wear profiles are single-intensity (no per-edge sun-fade gradient control).

## 17. v8: extension critic, wrap family, 4 graphic families, sidecar for the plugin
- Canvas extension (`Scipts\extend_lab.py`): three modes per edge (detail / quilt = patch synthesis, never mirrored / soft haze) and a CRITIC that renders all and scores seam jump, stray edges, texture mismatch (+ prior); lowest wins. Works on any side (`extend_side` flips/transposes). Verified: Over the Hill, Stardew (stars), Forza, Portal 2 (Docs\Corpus\ext\final_bleed.png).
- `wrap` family (Dark Souls III After idea): picture runs across the spine. `extend` (default: art scaled to the front panel, picture INVENTED leftwards under the spine, nothing lost) or `overlay` (full-size art, frosted blur of its own left edge under the type, loses 120px; opt-in). Spine type = white with soft shadow, serif/sans by hash, publisher top, emblem bottom, subtitle line.
- New graphic families from the user's template assets (Docs\Examples\Real-VHS\Sleeve-Scans-and-Templates\vector-templates): `ribbon` (concentric stripe ribbon curling round a rounded picture panel + stripe tube on the spine, grids, 4 stripe sets x 4 grounds), `bars` (split-colour title, bar bundle, VHS/HQ chips, spine colour flip), `grid80` (graph-paper, black wedge, offset pop frame, rotated badge), `sunset` (charcoal, outlined title with colour offset, stair stripes, minutes box). Variable Montserrat / Orbitron / Marcellus / Lato added; `ss_layer` = 3x supersampled vector layer helper.
- `art_direct` now draws from the whole library by weight when tags don't decide; labels shrink to rating/score/emblem on small windows.
- In-plugin delivery: frozen sidecar (`Scipts\vhs_sidecar.py`, `build_sidecar.ps1`; 127.6 MB, 51.9 MB zipped; 2-3 s/cover), TS metadata mapper (`Plugin-Ready\steamMeta.ts`, parity 24/24), Lua + TS glue sketches. See Docs\guides\INTEGRATION.md. NOT wired into the plugin (the plugin agent does that).
Self-critique fixes this round: text overflow in bars/grid80/sunset (ellipsis helper `ell`), sunset spine clutter, sticker on small windows, tag that fits the sunset column.
OPEN: recording-time table label + HQ/ULTRA COLOR chips from the templates; ribbon/bars/grid80/sunset have no per-seed sub-variants beyond colour; spine title crossing the colour split in `bars` can land mid-word; wrap spine legibility on very busy left edges; numpy-only replacement of cv2 to halve the sidecar; TS/WebGL port; box-set board look; wide/hero.

## 18. v9: template chips + sub-variants
- New chips (from the user's template assets): `rec_table` (SP/LP/EP recording times = runtime x1/x2/x3, grid or pill style), `ultra_chip` (gradient ULTRA COLOR), `hq_chip` (notched HQ + HIGH QUALITY), `tail_row` helper. Used by ribbon, bars, grid80 (hq/ultra), sunset (minutes box | table | chips).
- Per-seed sub-variants: ribbon (stripe width, panel height 660-730, corner radius 30-104, spine tube vs stripe bands, code chip side, tail row badges/table/pills/chips), bars (4 bar bundles, frame solid/thin/none, split half/word, accent block low/high, tail), grid80 (wedge height, 2-4 stripes, shadow direction, grid on/off, picture size/position, chip), sunset (stripe scheme sunset/cool/art, stair direction, scanlines, tail minutes/table/chips).
- FIXED: bars spine title no longer crosses the colour split (title sits wholly in one colour block; barcode in the other). Ribbon table/title overlap, grid80 badge landing on the art, cropping now cuts from the quieter edge.
- Sidecar rebuilt (127.6 MB) and smoke-tested on all four families via --batch.
OPEN: grid80 still the least varied (one wedge layout, mirror/flip not yet); sunset/bars never mirror; tag text sometimes ellipsised in the narrow tag bars.

## 19. v10: mirrored + art-dominant ("full") layouts
- `Style.mirror` / `Style.layout` ('frame' | 'full'), CLI `--mirror on|off --layout frame|full`, both seed-chosen when unset (`layout_flags`). Ribbon: mirror = ribbon curls round the RIGHT, full = tall panel (790-812px) with the title printed on the darkened foot of the picture. Grid80: mirror = wedge rises to the left, picture/title on the right; full = picture bleeds over the whole front, slanted accent title plate on top, small corner wedge, frame (`build_grid80_full`). Sunset: mirror = picture left / text column right; full = scanlined picture bleeds, outlined title floats on it, stair stripes form the foot with the code + minutes labels sitting on them (`build_sunset_full`). Bars: mirror = title + tag bar hang from the right, tail block moves left.
- Panels now extend up to 46% (was 30%) so tall picture windows keep the whole capsule instead of cropping baked logos; the critic picks the extension mode per edge.
- Fixed from critique: bars mirror tail clipped by the spine, grid80 badge/chip positions, rental sticker no longer placed on small picture windows, sunset-full labels moved off the baked title.
- Sidecar NOT rebuilt this session (user: only for the final greenlit build). The shipped build in Build\ is v9 and lacks mirror/full.

### Combination estimate (rough, discrete choices only; weights are non-uniform)
Structural layouts: ribbon ~123k (ground 4 x stripes 5 x width 3 x height 4 x radius 4 x tube 2 x chip side 2 x tail 4 x grid 2 x mirror 2 x full 2), bars ~3.1k, grid80 ~2.9k, sunset ~220, wrap 16, poster ~24, budget ~10, retro/euro/kids/horror/obi ~2 each  =>  about 130,000 layouts.
Surface: 4 wear profiles x ~8 perceptible wear levels = 32, label subsets (0-3 of 6) = 42  =>  x1,344  =>  about 170 MILLION discrete combinations.
On top: every cover is built from the game's own art (palette, accent, extension, crop pan), its own metadata text, and a seed-driven damage pattern (creases, scuffs, tears, stains, corner wear are continuous), so two different games never collide; the same game + same seed is intentionally identical.

## 20. v11: logo engine + `collector` family (from the user's 55-cover reference drop)
- `Scipts\logo_engine.py`: load (alpha-glow removal, bbox trim, rejects opaque pictures), stats, recolour modes (orig | mono | accent | duo | auto), `lift` (keeps hues, pushes lightness away from the background until legible), `fit_spine` (rotates 90deg when that is bigger, upright for square/stacked logos), `composite` (soft shadow / outline), `bg_luminance`. Source verified key-less: `cdn.akamai.steamstatic.com/steam/apps/<id>/logo.png` (42/50 games; missing: Ball x Pit, BF6, Google Earth VR, Peak, Prototype, Skate, Stalker1, plus Steam's hash-folder games need GetItems assets) -> typeset fallback `title_logo`.
- `build_collector` (type A of REFERENCE-FINDINGS): black spine with gold inner border, emblem (circle crop of the art), vertical real logo, framed thumbnail of the capsule, 1-2 genre chips, studio, VHS/HI-FI box; front = key art (Steam `library_hero`, which carries NO title) + the real logo on the quietest band (top/foot), art darkened under it, frame variants (gold / double / rounded / none). Hero quality gate `hero_ok` (contrast, edge energy, brightness, washed-out) -> else saliency-cropped capsule with its baked title. Mood-based font bank (serif Cinzel / Oswald / Rajdhani / Special Elite / Lilita).
- Engine API: `render(capsule, meta, seed, style, assets={'hero':PIL,'logo':PIL})`; `art_direct(..., assets)` weights collector .34 when a logo exists; sidecar job takes `"assets":{"hero","logo"}` (sidecar NOT rebuilt, per user).
- Tooling: `Scipts\fetch_ref55.py` (appids for the 50 games, capsule/hero/logo -> Docs\Corpus\ref55), `Scipts\ref55.py` (side-by-side sheets: reference | ours -> Docs\Corpus\ref55\out_collector\sheet_NN.png).
- Critique loop fixes: recolouring multi-tone logos to one colour erased inner detail (100 Asian Cats) -> keep + lift/backing; backing plate had the wrong direction (light plate under a light logo) -> follows logo luminance; pale/flat/empty heroes (Cult of the Lamb, Dave the Diver, Oblivion, Finals...) rejected by `hero_ok`; tiled blocks when inventing rows on flat posters -> crop for capsule fallback; logo covering a face (Palia) -> quietest band.
- KNOWN: Steam's auto-generated capsules (a header image blurred into letterbox bars, e.g. Prototype) need letterbox detection; some heroes carry a baked logo (Metal Gear Solid Master Collection) -> rejected only if bright/pale; Bioshock/Remastered share art; collector spine emblem is a crop of the art, not the game icon; no distress rim yet; thumbnails/genre chips use fixed positions.
- NEXT (REFERENCE-FINDINGS s4): rental/TSR family, colour-spine family, edge-rim + seam-streak wear, real tagline pipeline, logo use in the other families.

## 21. v12: `rental` (TSR-style) and `colorspine` families
- `build_rental` (type C): aged parchment (mottled, vignetted) or black card; ruled double border; RENTAL / VIDEOCASSETTE label boxes top + bottom; `VHS FORMAT | VIDEOCASSETTE | HI-FI STEREO` footer box; picture in a ruled window (hero crop + real logo overlay, else capsule) OR 'badge' variant (big logo + round crop of the title-free hero); spine: red `TSR VHS` / `VHS` mark, vertical logo in ink colour, studio, red RENTAL box, year + catalogue number, red VHS box.
- `build_colorspine` (type B): spine colour taken from the art (saturated, mid-dark), giant vertical logo in contrast colour, publisher chip, rating box, optional barcode (+ `COMPACT DISC`), VHS box; front = full-bleed key art + real logo, optional foot band (credit + rating).
- Shared helpers: `front_art` (hero gate -> capsule fallback), `overlay_logo` (quietest band, darkening, backing), `label_box`, `paper_ground`, `LG.spine_ready` (single-tone logos take the spine ink colour; sticker-style / multi-tone logos keep their colours — 100 Asian Cats' logo turned into a blob before).
- Critique fixes this round: badge variant used the capsule (title twice) -> hero only, else window variant; blob spine logos; rental `art_direct` weights (rental .12, colorspine .12 when a logo exists).
- Reviewed all 49 x 2 sheets by sampling (rental 01/05/08, colorspine 01/05/10): layouts hold across wide/tall/square logos; dark-on-dark logos stay readable via backing/lift.
- KNOWN: letterboxed auto-capsules (Prototype, Google Earth VR: header image + blurred bars) show the blurred bars because there is no hero; needs letterbox detection -> sharp-band crop. Pale heroes (Cult of the Lamb) pass the gate but look washed out; colorspine has no frame/rim wear yet.
- Sidecar still not rebuilt (user: only at the final greenlit build).

## 22. v13: wear layers, real taglines, logos in the graphic families
- Wear (`render`): three new subtractive layers per profile (`rim`, `seam`, `cap` in PROFILES): speckled paper-white lip all round (2-6.5 px, noisy width), broken light streak along the spine hinge (gated, not continuous), flaking at head/foot of the spine. `art_direct` wear ranges lowered (rental .8-1.5, mint .5-.9) because the user's references are mostly CLEAN (median white-edge 1%). Checked on 4 covers at wear .8-1.8.
- Taglines: `steam_meta.make_slogan` priority = override > `Resources\taglines.json` (curated REAL lines by appid: PREPARE TO DIE, GO BACK TO HELL, RISE TARNISHED, NO GODS OR KINGS ONLY MAN ...) > first short store sentence (heuristics reject descriptions) > '' (invented tag table only with `invent=True`). 10/68 cached apps get a real line automatically; the table is where the user/plugin adds more. TS twin updated (`steamMeta.ts`, parity 68 apps / 0 mismatches). `tagline()` prefers the real slogan on ~2 of 3 covers.
- Logos in graphic families: `logo_title` (front title) and logo-aware `vspine_text` (spine) in ribbon, bars, grid80 (frame + full), sunset (frame + full), ribbon-full; `Style.logo_title` (None = ~60% by seed when a logo exists). When on, `window_art` switches to the title-free `library_hero` (if `hero_ok`), so the name never prints twice. Single-tone logos take the family ink colour; multi-tone / sticker logos keep their colours (`LG.spine_ready`).
- `art_direct` over the 49 references: collector 2, rental 2, colorspine 4, bars 5, grid80 6, ribbon 5, sunset 3, budget 8, wrap 4, horror 2, poster 8 (Docs\Corpus\ref55\out_auto).
- KNOWN: games without a logo.png fall back to typeset titles (Peak, Skate, Prototype...), letterboxed auto-capsules still show blurred bars, baked titles remain on capsule-art windows when no hero, bars spine title is always typeset, poster-family spines (vtext) don't use logos yet.

## 23. v14: letterbox repair, logo spines in the poster families, hero gate audit
- `unletterbox(img)` (called at the top of `render`): finds Steam's auto-capsules (small header image centred on a blurred copy) by the row-sharpness profile and returns only the sharp band; flagged exactly 2 of the 49 reference capsules (Prototype, Google Earth VR), false positives 0.
- `wide_art` / `is_wide`: a wide picture in a tall window is shown at full width in the middle with graded depth-of-field haze above/below (`ext_soft`, which now settles on the picture's ground colour for very tall inventions). Used by collector / front_art / window_art fallbacks. Google Earth VR now fills the front; Prototype (only a 600x242 source exists) is serviceable but its seam shows: a true fix needs a better source (hero / SteamGridDB).
- Poster-family spines (classic, mono, tint, bone, stripe, budget, retro, euro, horror, obi) now go through the logo-aware `vspine_text` (real logo when `ASSETS['_lt']`, else typeset); checked on 6 covers.
- Hero gate audited on all 47 heroes (p95-p5 contrast, mean, bright fraction, saturation): the pale/washed ones (Cult of the Lamb, Bokura, Dave the Diver) and the near-black ones (Oblivion, Finals, Twelve Minutes) are already rejected, the rest pass; no new rule needed.
- Sidecar not rebuilt.

## 24. v15: SteamGridDB assets
`Scipts\sgdb_assets.py` (key from env `SGDB_KEY` or the user's key file): list/pick/download logo + hero per Steam appid, disk-cached in Docs\Corpus\sgdb, language/style/notes/score policy (documented in INTEGRATION.md). `ref55.py` falls back to it when Steam has no logo.png / hero. 7/7 games without a Steam logo now render with a real logo. Custom-logo override designed (user logo > SGDB > Steam > typeset) in INTEGRATION.md. Collector logo placement no longer uses the centre (weight 0). Sidecar not rebuilt.

## 25. v16: hero styling, art-coloured spine, logo lockups (collector)
- `Style.spine_style` = black | art | glass (None = seed: black 25% / art 50% / glass 25%). `art`: spine colour = hue of the art's left edge blended 50/50 with the picture's overall colour, saturation lifted (x1.45 + .10), brightness set to a mid-dark tone (lum .27) so cream type reads, grain + cylindrical sheen, accent colours (borders, ring, chips, thumbnail frame) derived from the spine hue. `glass`: frosted blur of the art edge. This is the "Peak look" the user liked in the reference (spine matching the artwork).
- `Style.grade` = natural | film | dusk | matte | vivid via `grade_hero` (S-curve, teal shadows / warm highlights, highlight bloom; dusk = warm cast + deep vignette; matte = lifted blacks / softened colour; vivid) + vignette; also applied to heroes in rental / colorspine (`front_art`).
- `Style.lockup` = plain | tagline (real slogan flanked by rules) | studio (A <DEV> GAME / <DEV> PRESENTS) | plate (translucent dark band with hairlines behind the logo).
- Re-rendered all 49 (auto) and 8 collector references (Docs\Corpus\ref55\out_collector_v2). Peak's art spine comes out maroon-pink (picture is pink/purple/yellow), the user's reference was lavender: hue sampling is the knob (`art_spine_panel`).
- Sidecar not rebuilt.

## 26. v17: smart emblem, noir + sleeve families, rounded rental windows, steerable art director, gallery/variants
- User feedback: the round spine emblem showed a crop of the capsule (a logo) = "dumb". Now `make_emblem`: game ICON (Steam community icon `_full.jpg` 184px when available, else best SGDB png icon via `sgdb_assets.fetch_icon`; transparent icons sit on a contrasting plate; flat icons rejected) > SUBJECT crop of the title-free hero (saliency window away from the logo bands) > monogram. `Style.emblem_src`. Spine thumbnail (duplicate art) is now optional (`spine_thumb`, ~65% by seed).
- New families: `noir` (Portal 2 reference: black sleeve, art full bleed, warm light leak at the spine seam, big logo bottom-left/right, plain black spine) and `sleeve` (real-tape language: Recoton striped numeral / JVC fan / Hitachi ring motif + title band + rounded picture window, `Style.motif`). Rental gained rounded picture windows (`round_window`, Bokura / No Man's Sky look).
- `art_direct(..., pool)` steerable: families / profiles / wear range / labels / labels_max / frames / lock{Style fields}; `FAMILY_WEIGHTS` (17 families); families that need a logo + hero are down-weighted when assets are missing; budget rule throttled.
- Sidecar: `pool`, `variants` (gallery, seeds seed..seed+N-1), `meta_use` (user switches store data off), `--presets`, `--options` now returns a UI SCHEMA (24 fields with group/kind/values/applicable families) + family weights. `Resources\presets.json` (8 built-ins). Docs\guides\PLUGIN-UX.md answers the user's UX proposal.
- Checked: gallery of 8 variants (Cairn) renders clean; 49 references in auto mode render with no errors.
- Sidecar not rebuilt.

## 27. v18: spine hue modes, ornate frame, paperprint
- Collector art-spine now has THREE hue modes (`Style.spine_hue`, seed-chosen so both looks stay in the library, per the user): `deep` (vivid dark, from edge + global colour), `soft` (pastel from the LARGEST coloured area of the capsule, dark type on light spines), `sky` (pastel from the TOP band: Peak -> lavender (128,94,209) like the user's reference). `colorspine` family uses the same modes. Logo on a light spine is recoloured to the dark type colour.
- `frame_style` 'ornate' (double rule + corner brackets + diamonds, Zelda-box look) joins gold / double / rounded / none.
- New family `paperprint` (Metal Gear / Prototype references): art feathered onto bright paper (no frame), real logo outlined at the foot, bold colour spine (accent from the art) with a giant outlined vertical logo, emblem, VHS box, barcode + COMPACT DISC. 18 families total.
- Sidecar not rebuilt; 49 references re-rendered in auto mode (errors: see run).

## 28. v19: overprint, tsrposter, tape label, fixes after the user's critique
- User critique: (1) the new `overprint` strip hid the capsule's own title (Mini Motorways) - I had judged it by looks and missed what it covered; (2) the sunset spine playtime text ("118 min") overflowed its box.
- Fixes: `overprint` default layout is now `inset` (the WHOLE artwork scaled into the right 480 px with vertical room invented, a real strip beside it: dark | tint | paper | glass); `bleed` (type printed on the art edge) is used only when `left_content()` says the left 120 px carry no design, and is refused otherwise even if requested. Playtime box text is fitted (`fit_font`) to the box. Kids tagline overflow fixed (ell). Rental sticker moves off the logo band (`LAYOUT['logo_band']`).
- New `tsrposter` family (No Man's Sky / Bokura references): cream / kraft / white sleeve, red VHS VIDEOCASSETTE header + Rental, rounded poster window with double red border, heavy title banner + caption, red Rental band with a round minutes badge, spine red or light with TSR / Hi-Fi blocks. New label `tape` (masking tape + handwriting, Caveat font). Budget family now uses hero + official logo when available.
- Rule learned (also for me): for every new family, check what it COVERS (picture lettering, logos) and whether every text fits its container, not just the overall look.
- Gallery: `Scipts\gallery.py <game> <N>` renders N art-directed variants of one game; Docs\Corpus\gallery\Hades\ (36 covers, OVERVIEW_1/2.png). 19 families now.

## 29. v20: fold variety, studio marks, 3 more families (23 total)
- User critique: the same "/_" crease sat in the same place on every cover of the Hades sheet. Cause: `render()` always built the same three folds (hinge + one diagonal edge-to-edge + one horizontal) with only the end points jittering. Fix: `fold_plan(rng, wr, pf)` draws one of 10 patterns per cover (clean, diagonal, two folds, across, upright, corner, crumple cluster, X, ...) + 1-6 stray creases; the spine hinge stays. Verified on a 12-cover Cairn sheet (Docs\Corpus\gallery\crease_variety.png): angles/positions differ, some covers nearly clean.
- Studio / publisher marks: Steam's CDN has NO studio logos (probed developer/publisher pages: only avatars/share images). `studio_mark(m, col, w, h)` prints a REAL logo when `Resources\studios\<slug>.png` exists (or `ASSETS['studio_logo']` is passed), else a typeset wordmark (plain | bar | box, font by mood). Used on the collector / noir / paperprint spines and the new `studio` sticker (artwork lower corner, shadowed). The plugin should let the user attach a logo per studio (README in Resources\studios).
- New families: `memphis` (80s geometric stamps on a pale/dark ground, offset-shadow picture window), `brandblock` (Kodak/Agfa/BASF/TDK-style colour block + wedge, HQ chip, recording table), `arcs` (Philips/JVC grey + rainbow arc fan, round / rounded window). Layout bugs found and fixed on render (picture overlapping the table, tagline clipping, memphis clutter on the credit line).
- Collector lockup text now has a drop shadow; recording-table text fits its cells; crash test over all 23 families x 4 games x 2 seeds with labels studio+tape: 0 failures (it caught one bug of mine: a local `spaced` shadowing the global).
- Sidecar not rebuilt.

## 30. Skill: worn-retro-print
Generic skill (print model, wear stack, layout/template system, asset fitting, art direction, critique loop, delivery) with `steam-vhs/` extras (Steam sources, SGDB policy, metadata mapping, 26-family catalogue, plugin wiring) + `assets/reference-implementation/` (full engine) + tested `scripts/wear.py`. Source: `Skill\worn-retro-print\`; packaged `Skill\worn-retro-print.skill`; installed to `~\.agents\skills\worn-retro-print` and `~\.agents\.skill\worn-retro-print.skill` (+ junction in `~\.claude\skills`). Built with writing-great-skills + skill-creator guidance; description optimisation and subagent eval runs NOT done (judgement-based skill; offered).
Also this session: artwork windows enlarged in memphis / brandblock / arcs / tsrposter ("more presence").

## 31. Studio avatars (user pushed back on "no studio logos")
Correct: the developer / publisher store pages DO carry an avatar (og:image, 184x184, usually the logo mark). Slugs come from the links on the game's store page (`/developer/<slug>`), e.g. GSC, supergiantgames, arrowhead, Activision, dinopoloclub (guessing slugs from names fails: GSCGameWorld returned a search page). `steam_meta.fetch_studio_avatar` + TS `studioSlugs` / `studioAvatarUrl`; engine `studio_roundel` (round badge, ring) used by `studio_mark` after a supplied `Resources/studios/<slug>.png` and before the typeset wordmark; sidecar `assets.studio_avatar` / `studio_logo` / `icon`. Verified on Stalker 2 (GSC), Hades, Half-Life (Valve), Cult of the Lamb, Peak; Palia's studio page had no avatar -> text fallback. Avatars are JPG (no alpha): roundels, not cutout logos.

## 32. DELIVERED (v1.0.0, 2026-10-22)
Final sidecar built (129 MB, 66.5 MB zipped with everything), tested end to end on the frozen exe (batch, variants, pool, assets, meta_use, pinned style, --options 23 families / 24 schema fields, --presets). Final crash test: 23 families x 5 sources x 2 seeds + art_direct, 0 failures. Package: `Delivery\VHS-Cover-Generator\` (+ `_v1.0.0.zip`) with HANDOFF.md; pointer doc `Game Page Enhancer\Docs\VHS-Handoff.md` (no plugin code touched). Sidecar now reads presets / studios beside the exe (`RES_DIR`).
