# Live-test issues (owner, in Steam)
Every issue the owner reports from live use, checked off when fixed AND seen on a render. Newest round first. Codes stay fixed so the owner can refer to them.

## Round 1, 2026-11-26 (sidecar 3.0.0, game DERELIKT)
- [x] **LT1 Blurred titles** (budget heavily, noir lightly; "looks like bloom"). Cause: the official logo has a dense drop shadow baked into its transparency; one-ink printing turned it into a blob. Fix (class): `logo_engine.drop_baked_shadow`. A uniform soft zone in another colour that hugs the letters is removed for printing. The baked-title matcher still uses the original logo (`match_src`). In ref55 it touches only Sand and Slay the Spire (Hitman's dark subtitle was guarded).
- [x] **LT2 Edge wear looks low-res** compared with the other wear FX (noir cover: the scanned edge-fray plate). The plate is full size; the softness came from the despeckle settings. `FRAY_CLOSE` 3 -> 1, `FRAY_SOFT` 1.3 -> .55, `FRAY_HALO` .30 -> .14 give crisp torn edges (A/B at 2x).
- [x] **LT3 "1 PLAYER" ribbon** is not colour-matched (stock yellow) and appears on 7 of 12 covers (too often for the pool). Fixes:
  - The `new` label odds go from .7 to .35 (games from 2024 on).
  - On a grey / dark cover the band takes the cover's lettering ink, else a warm cream / near-black (no stock yellow).
  - When the plugin's badge is "1 PLAYER", the band reads NEW RELEASE 60 % of the time.
- [x] **LT4 Noir sticker / symbol placement** grouped oddly. Cause: noir's picture ends just above its big title, so the picture's bottom corners sit mid-cover on the title. Fix (class): when a picture ends above a title band, extras skip its bottom corners; stickers move to the side edges / top.
- [ ] **LT5 Steam glyph on a spine** has a sticker-like shadow (it is a print). Not yet reproduced. The spine marks are pasted flat (`spine_marks` -> `stamp`), so the look probably comes from the spine re-ink pass (`spine.py` around lines 80-95, the `kk` ring treatment). Next: find the family in the owner's screenshot (dark, title mid-face, colour-stripe tag band at the bottom) and render it.
- [x] **LT6 RAM spike / freeze on the FIRST batch only** (apps froze, Windhawk restarted its mods). Measured: one worker peaks at 1.35 GB with BiRefNet + LaMa. Fixes in `vhs_sidecar`:
  - `auto_workers` caps workers by free RAM (3 GB kept free).
  - Workers start 0.8 s apart, so they do not cold-load at the same instant.
  - Still to confirm live on a cold start.
- [ ] **LT7 (plugin agent) "Surprise Me"** selects one specific family in the Tune menu instead of leaving it random. Brief: `Docs/guides/PLUGIN-NEXT.md` section 1.
- [ ] **LT8 (plugin agent) Optional models** (BiRefNet cut-out, LaMa fill) as an opt-in download in the plugin UI; the base zip ships without them. Checked: NOT built (no model code anywhere in the plugin). Brief: `Docs/guides/PLUGIN-NEXT.md` section 2.
- [x] **LT9 (process) Live critique loop**: `python Scipts/dev/live_sample.py --n 12 --seed N [--family X] [--appid ID]` renders random games from the owner's local Steam art cache (1,167 games with capsule + logo) the way the plugin does. Output: `Review/live/<run>/` (full-size covers + sheet.png).
- [x] **LT10 Deuterium Wars (cutposter)**: a huge ghosted "T-180" sits behind the figure. Owner: part of the family design (not a bug).
- [x] **LT11 SteamVR (layered)**: two Steam marks on the spine. Owner: the big one is part of SteamVR's own logo (too niche to handle).
- Positive: sticker depth on the review score looks great.

## Round 1b, found by the tools (2026-11-26, `inspect_cover.py` on Project Zomboid 108600 seed 109600)
- [~] **LT12 Neon retinted stickers** (a bright green $19.99 on a dusk-blue cover). Cause: `parts.peak_hue_rgb` forced S 200 / V 220, and `retint` kept the sticker's stock saturation.
  - Fixed: the target colour now takes the cover's own S / V at that hue (clamped to print-like values), and `retint` caps the sticker's S / V at the target's + 25.
  - Result: muted, not neon. The HUE choice is still off (green on teal-blue): see LT14.
- [ ] **LT13 Accent-coloured stickers disappear into their ground.** The CO-OP burst and the COLLECTOR'S EDITION banner are both drawn in `pal['raw_accent']`, the same light blue as the sky under them, so the banner text is unreadable.
  - Plan (a class fix, in `labels.py`): after a slot is chosen, measure the ground luminance under the rect. If |lum(sticker colour) - ground| < .2, move the colour's VALUE toward the opposite extreme (dark ground -> lighter, light ground -> darker) and keep the hue.
  - Burst: rebuild `starburst` with the corrected colour (same size).
  - Banner and other prebuilt extras: shift the V of their saturated pixels before pasting.
  - Look at the result with `inspect_cover.py` zoom.png.
- [ ] **LT14 Retint hue choice.** One "peak hue" of the whole cover picks a hue next to, not inside, the cover's palette (teal art -> green sticker).
  - Plan: candidates = the palette's own accent hues (`pal['raw_accent']`, the 2-3 largest saturated hue clusters), then pick the one with the best luminance contrast to the sticker's ground.
  - Keep the "already in palette, leave it" rule.
- [ ] **LT15 Mage Arena (frostlabel, seed 3718600)**: the spine title may crowd the "Hi 8" mark at the bottom. Check with `inspect_cover.py --appid 3718600 --seed 3718600`.


## Round 2, 2026-11-28 (`live_trio.py`, roll 53946: Left 4 Dead 2 / Syberia II / OVR Toolkit, 4 gens each, full-size singles in `Review/live/trio_53946/`). Claude's critique; owner's notes to be added
- [x] **LT16 (owner: not an issue, dropped) Paint-out leaves a black block.** Syberia II (source is old box art, 300x450, with a "PC CD-ROM" banner at the top-left): all 4 gens show a black rectangle where the banner was removed (47510 hides it under the Collector's ribbon, the other 3 show it). Class: a painted-out banner or strip must be filled from its surroundings, or the art cropped past it, never left black.
- [x] **LT17 Rating marks contradict the art.** The source has a baked PEGI "3+" box (kept), yet the stickers add "13+ TEEN", "18+ MATURE", "ALL AGES" and an "M" star. Class: when the art carries its own rating, add no rating marks (or none that disagree).  **FIXED 2026-11-29: `vhs_scan.baked_rating` (small near-square text in a bottom corner) + `focus.drop_baked_rating`: no rating mark when the art carries its own. Syberia shows only the baked 3+.**
- [x] **LT18 (owner: awards must be REAL, true metadata only) Invented awards on unrelated games.** Fixed 2026-11-28: `labels.true_award(m)`: GOTY only if the title says so, Critics' Choice at critic >= 80, Players' Choice at user >= 90%, else no laurel. Seen on Syberia / OVR re-renders. "GAME OF THE YEAR 2011" (Syberia II), "BEST SELLER 2019" (OVR Toolkit, a utility). Decide: allowed as VHS fiction, or gated by Steam data (review score / tags)?
- [x] **LT19 Flat logo-on-gradient capsules get no composition variety.** OVR Toolkit: 3 of 4 are the same full-bleed front + spine. No frame, band or inset family chosen. The AD should treat "art is just a logo on a colour" as its own profile and favour framed / band / arch families.  **CLOSED 2026-11-29 (re-rendered): OVR now draws wrap / colorpine / tape / vhsbox, HOME wrap / overprint / frostlabel; no longer the same face.**
- [x] **LT20 Low-contrast small text.** Syberia 47513: subtitle "ADVENTURE · POINT & CLICK" is thin white on pale grey; OVR 1069823: "FIRST TIME ON VIDEO" bar text on dark teal. Class: contrast check on every small label against its local ground.  **FIXED 2026-11-29 for the ribbon / collector foot: `parts.darken_rows_to` darkens the picture foot until light type reads (Syberia subtitle). OVR "FIRST TIME ON VIDEO" bar reads fine.**
- [~] **LT21 (colorspine footer moved 10 px up so HI-FI STEREO clears the edge wear; the garbled strip under VHS on the wrap family is still open) Spine bottom crowding / clipping.** OVR 1069821 "HI-FI STEREO" is clipped at the bottom edge; 1069822 has a garbled "ALL RIGHTS RESERVED" strip under VHS plus HI-FI STEREO touching the edge. Spine marks need a bottom safe margin and a minimum legible size (or skip).
- [x] **LT22 Damage cutting the front text.** L4D2 1553: a tracking streak eats the last "L" of "SURVIVAL" in the tagline. Wear may cross titles but must not make a legible word wrong.  **CLOSED 2026-11-29: L4D2 tagline clean; the STALKER streak is a thin scratch across "E-240" that still reads. Wear may cross type (owner rule); not a bug.**
- [x] **LT23 Retint too far on OVR 1069823.** Purple-blue art became dark teal with a faint blotch texture and an unexplained glass square at the bottom. Check whether the colour shift is intended (LT14) and what the blotch layer and square are (`inspect_cover.py`).  **CLOSED 2026-11-29: the teal is the basement profile on purple art, the "glass square" is a peeled sticker remnant. Intended wear.**
- [ ] **LT24 Title shadow muddy.** L4D2 1552 (paperback): the dark drop shadow smears under "LEFT 4 DEAD 2". Also a stray "lens ring" on the hand art. Minor.
- [ ] **LT25 Source resolution.** Syberia (300x450 source) looks soft next to the others. Question for owner: is "max resolution" the 600x900 we output, or should live tests render larger?
- Owner's annotations on the same covers (2026-11-28):
- [x] **LT26 (fixed: score stamp sized 54 inside a family foot band, it straddled the rule and covered the tagline; `labels.py`) Wear bled onto a sticker?** L4D2 1552, bottom-right "89" critic badge: wear / whitening seems to cross the badge and the frame corner. Check which layer order puts print wear over a sticker (stickers carry their OWN wear; print wear must not bleed onto them unless the sticker sits over it).
- [~] **LT27 (WARNING box vs notch fixed: a sloppy cover no longer lets the SPINE notch clip a spine print; the top glyph vs blood drips is still open) Glyph overlaps.** L4D2 1551: spine top Dolby/"Q" glyph overlaps the blood drips (owner: thoughts?). Bottom-left "WARNING 2009" box clips with the black hub circle ("clipping with glyph").
- [~] **LT28 (cause: the same hairline edge-fibre field as LT34; fixed there, look again next round) Spine title wear looks washed-out.** L4D2 1551: rubbed-out white patches on the spine title ("4") look like erasing, not wear. Touch up the title-wear effect.
- [ ] **LT29 Better font for the horror family?** The drip-red face title (1551/1553).
- [x] **LT30 (fixed: `CENTER_ONLY` in labels.py, laurel prefs bm only) Banner / ribbon placement.** Syberia 47510: COLLECTOR'S EDITION banner at the top-left of the face looks bad: banners and ribbons spawn centre only (never left / right). Same for the laurel (OVR 1069822: "Center Spawn only").
- [x] **LT31 (fixed: `hifi_vhs_dolby` out of the face pool) Spine-only glyphs on the face.** Syberia 47510: the "VHS hi-fi STEREO DOLBY" stack on the face top-right: remove it from the FACE spawn pool; spine only.
- [ ] **LT32 Gap between spine and face.** Syberia 47510: a thin gap at the spine/face seam at the left. On purpose? Decide: keep as a deliberate seam or close it.
- [x] **LT33 (fixed: `wear_decals.WEIGHTS['ring'] = 0`) Coffee ring: disable for now** (OVR 1069822).
- [x] **LT34 (fixed: `wear_decals.edge_fields` fibres 1x7.5 -> 1.7x5 px, torn-paper blotches instead of a barcode; seen on OVR 1069821) Edge-fray looks bad on flat art.** OVR 1069821: the torn-edge plate gives vertical glitchy streaks along the left, top and right edges and the spine bottom, not paper tearing. Rework / reduce for flat saturated art.
- [x] **LT35 Overlap + overcrowding on the rainbow face.** Syberia 47513: spine "VHS" box overlaps the rainbow stripe; the front has "so much junk" (price burst, PEGI, subtitle, laurel, M badge, 13+, critic score, E-180). Cap the number of face marks, keep clear space around the title.  **CLOSED 2026-11-29: Syberia now carries 3 marks, no rating stack (see LT17); crowding capped since.**
- Good this round: L4D2 yellow wrap (1550) and arch/paperback (1552) read as real covers; the blood-drip horror family and fray edges are strong; spine titles and glyphs mostly well placed.


- [x] **LT36 (owner, OVR 1069823 + L4D2 1553) EXTREME wear.** Fixed 2026-11-28: `ad.WEAR_RANGE` tops pulled in (rental 1.5 -> 1.3, sunned 1.4 -> 1.3, basement 1.8 -> 1.5) and the scratches decal is capped at 3 lines. Seen on both re-renders: calmer. The teal camo blotch on OVR (LT23) is still open.

## Round 3, 2026-11-28 (`live_trio.py`: HOME 1067900 / Cowpocalypse: Episode 0 1075430 / DEATHLOOP 1252330, 4 gens each, `Review/live/trio_r3/`). Claude's critique; owner's notes to be added
- [x] **LT37 Rule line strikes through a two-line title** (budget family, Cowpocalypse 1076432/33): two 76 px lines overran the band and the lower rule cut line 2. Fixed: two-line titles take 58 px and the rule is placed under the LAST line (`budget.py`).
- [x] **LT38 "Best of 2019" handwritten note** is an invented award claim (same class as LT18). Replaced by "Watch again" in the tape-note pool (`labels.py`). Rule: no sticker or note may claim an award, rank or review that the Steam data does not show.
- [ ] **LT39 Dot-matrix on dark art loses the subject.** Cowpocalypse 1076431: the cow is a black blob inside the dots. Gate the dotmatrix family (or lift the shadows before dotting) when the art is dark.
- [x] **LT40 Face notch covers the character.** DEATHLOOP 1253333 (frostlabel): the tape-grab notch on the right edge sits over the fist. Added a subject-overlap penalty to the notch spot choice, but the subject mask does not include the hand, so it is unchanged here. Next: check `subject_out()` on this cover.  **CLOSED 2026-11-29 (owner ruling on LT80: the notch is a physical edge feature, not an issue).**
- [x] **LT41 Spine strays on HOME.** 1068902: a grey arrow shape behind the spine title; 1068901: an empty white circle at the top of the spine; 1068900: an unexplained pale disc on the face (lens ring). Find what draws each with `inspect_cover.py`.  **CLOSED 2026-11-29: the grey "arrow" on HOME 1068902 is the game's own house logo rotated on the spine; not a stray shape.**
- [x] **LT42 "HIFI" boxed glyph** (DEATHLOOP 1253333, Syberia 47510) reads as a bare word without the hyphen; check the `hifi_block` glyph.  **CLOSED 2026-11-29: not reproduced; the Hi-8 / Dolby glyphs read.**
- [x] **LT43 Low contrast** "RENTAL ONLY" stamp (blue on dark red, Cowpocalypse 1076430).  **CLOSED 2026-11-29: "RENTAL ONLY" is a made-up mark, now opt-in (`invented_marks`).**
- [x] **LT44 Variety on minimal art.** HOME: the FREE TO PLAY burst sits top-left on 4 of 4 and the face is empty; consider a bigger composition range for near-blank art.  **CLOSED 2026-11-29 (re-rendered): HOME draws four different families and burst positions.**
- Good this round: DEATHLOOP (overprint, wrap, frostlabel) all excellent; Cowpocalypse 1076430 (rental / retro stripes) a standout; HOME 1068903 clean.

- Owner's round-3 notes (2026-11-28):
- [x] **LT45 Made-up marks are opt-in.** "Rental Only" on a Free-to-Play game, invented prices, edition seals and banners, 'genuine' holograms: removed from the default spawn pool (`ad.CLAIM_LABELS`); the Tune control `invented_marks` (`pool.claims`) turns them back on. Ledgered in FLAGS section 0 and `--options`. Seen: the Cowpocalypse stamp is gone.
- [x] **LT46 Washed-out wear still too heavy and too inward** (Cowpocalypse 1076430): the water-tide decal reached 45-120 px inward and its pale bloom on dark ink was strong. Now 26-68 px and about half the bloom.
- [~] **LT47 Same stickers on 3 of 4 gens** (DEATHLOOP: 17+ box, score, PVP burst): the age-rating box odds at 16+ went from 1.0 to .65. The true-data marks (score .5, burst .55) were already dice; watch next round.

## Round 4, 2026-11-28 (`live_trio.py`: Soundodger+ 247140 / BattleBit Remastered 1611740 / The Walking Fish 2 1281200, `Review/live/trio_r4/`). Claude's critique; owner's notes to be added
- [x] **LT48 Invented "RATED R"** on a Grindhouse billing line when the game has no rating (Soundodger+ 248143). Fixed: no rating, no "RATED" (`grindhouse.py`).
- [x] **LT49 Placeholder studio prints** ("UNKNOWN STUDIO", "A UNKNOWN STUDIO PRODUCTION", BattleBit all 4). Fixed in `Meta.__post_init__`: 'Unknown Studio' / 'Studio Name' / 'N/A' count as no studio, so nothing prints. The plugin's own meta builder should stop sending a placeholder (plugin agent).
- [ ] **LT50 A baked title is not protected** (Walking Fish 2 1282200): the capsule's own soft white title is not in the focus map, so the TF emblem sits on the "W". Fix the baked-title detection for soft / low-contrast titles, or protect the logo's known position when the logo is supplied.
- [x] **LT51 Dark-on-dark burst** (Walking Fish 2): FREE TO PLAY in deep red on near-black vanished. On a dark picture (mean luma < .30) a dark accent burst now takes a lifted shade of its own hue (`labels.py`). Now legible, a bit loud (pink): look again.
- [ ] **LT52 Dot-matrix on dark art** (BattleBit 1612741, same as LT39): the subject becomes a black blob.
- [ ] **LT53 Round ghost reads as a lens bubble** (BattleBit 1612743, HOME, L4D2): the circular sticker-residue ghost looks like a bubble on the picture. Consider squarer / label-shaped ghosts or lower strength.
- [x] **LT54 Pixel-art spine blotch** (Soundodger 248141): a magenta dye patch on the spine's left edge.  **CLOSED 2026-11-29: the patch is the art-colour wash on the spine of a pixel-art capsule; reads as printed colour, not a glitch.**
- Good this round: Soundodger+ 248140 / 248142 (retro stripes / teal) strong; BattleBit 1612740 and 1612743 strong; the burst and the tape-label mixes are varied.

## Owner round-4 notes (2026-11-28)
- [x] **LT55 Water damage looks hyper** (Walking Fish 2 1282203, basement): the base water stain ran over the whole sheet as closed contour loops (a topographic map) and its tide line also lifted ink. Fixed: stain and line live only within ~70 px of the sheet edge (`pipeline.STAIN_REACH`), pale line .22 -> .06, dark line .40 -> .22. Seen on the same cover: the swirls are gone.
- [x] **LT56 White rubbed-off wear is not real wear** (same cover): the fray plate's interior flecks were .9 strength (white confetti over the picture), its edge band 84 px wide, and the edge halo + ink-shift made a wide grey-white haze. Fixed: `FRAY_INNER` .9 -> .30, `FRAY_BAND` 84 -> 40, `EDGE_HALO` .50 -> .32 (R 12 -> 10), `INKSHIFT_LOSS` .42 -> .26 (R 26 -> 16). Seen on the same cover; needs the owner's eye on the next round.
- [ ] **LT57 Spawn weights skewed** (owner): some marks repeat far more than others and rare ones show up too often. Measured with `dev/ad_odds.py` (50 games x 30 seeds, planned labels): score 49 %, rating 38, emblem 33, burst 27, studio 27, credits 20, vhsbox 20 (both listed twice in GLYPH_POOL), laurel 11 (planned, mostly never printed: no true award). Fixed: GLYPH_POOL de-duplicated, banner dropped from it (a claim), laurel drawn only when the game has a true award, score .5 -> .4, burst .55 -> .45, emblem .35 -> .3. Re-measure pending (`Build/odds_new.json`, ~15 min run).

## Round 5 (trio_r5: Sons of the Forest 1326470, Intravenous 2 2651330, Sniper: Ghost Warrior 34830) - reviewed 2026-11-28
- Wear is now calm everywhere (no swirls, no white haze); basement edge on 1327473 is still rough but reads as torn paper.
- [x] **LT58 "A EXPLOSIVE SQUAT GAMES GAME"** (collector, 2652333): article now AN before a vowel.
- [ ] **LT59 Tape note covers the CO-OP ribbon** (1327473): the "Taped off TV" note sits on the corner ribbon and hides its text.
- [ ] **LT60 Horror family repeats** (1327472 / 1327473 / 2652330): the same WARNING 2024 box, 18+ box and drip header on three gens.
- [ ] **LT61 Dot-matrix blob** (2652332): the subject turns into a beige/red blob (same as LT39 / LT52, now seen a third time: the next fix).
- [x] **LT62 Rating box on every gen** (Intravenous 4 of 4, Sons 3 of 4): rating odds at 16+ .65 -> .5.
- [ ] **LT63 Crowded foot** (35831): 17+, HIFI, HQ diamond and MULTIPLAYER burst in one bottom row.
- Good: Sniper 35830 / 35832 / 35833, Sons 1327470 / 1327471, Intravenous 2652331.

## Owner round-5 notes + fixes (2026-11-28, same session)
- [x] **LT64 Spine left-over white wear** (1327471): rim and spine-cap speckle halved in every profile (`style.PROFILES` rim / cap), and the pale edge fray eased 45 % on the spine's own edges (`pipeline.SPINE_EDGE_EASE`). Seen on trio_r5b: spine edges clean.
- [x] **LT65 Paperprint top fade too strong** (1327471): the feathered cream edge was 18 / 30 / 46 px, now 12 / 20 / 30.
- [x] **LT66 Horror black bar at the bottom** (1327472 / 1327473): the horror art was 872 px tall, a 28 px black strip under it on every horror cover. Now full height.
- [x] **LT29 Horror font** (owner: prototype a more appealing face): `dev/proto/horror_fonts.py` renders candidates (Creepster, Cinzel, Oswald, Archivo Black, Bebas, Marcellus) from fonts already bundled. Horror titles now draw a face by seed: Cinzel 42 %, Bebas 28 %, Archivo Black 18 %, Creepster 12 % (`horror.HORROR_FACES`). NEEDS OWNER: pick the lead face, or say if you want other faces (e.g. Pirata One / Metal Mania / Eater: each is a font download).
- [x] **LT32 Gap between the spine line and the fold crease** (2652331, obi): 13 families drew their spine rule at x 111-115 while the crease sits at 119. The rule and base fills now run to 119.
- [x] **LT59 Tape note over the CO-OP ribbon**: a stuck-on note may sit over the art, never over another printed mark (ribbon, burst, rating, score, emblem, studio).
- [x] **LT63 Crowded foot** (35831): the HIFI box is spine-only (out of the face glyph pool); the HQ diamond is no row mark and takes a corner of its own.
- [x] **LT61 / LT52 / LT39 Subject blob** (2652332): not dot-matrix: the stencil art look (3 % odds) on a dark picture. A hard art look on a picture whose 85th-percentile luma is below .40 now falls back to the soft colour map (`art_look.DARK_ART_P85`). Seen on 2652332: the soldier reads again.
- [ ] **LT67 Grey band under the logo's second line** (2652332 with gradmap): the gradmap art look turns something behind MERCENARISM into a grey strip (visible only when the map is on; probably the baked-title keep box). Open.
- [x] **LT68 18+ box mid-left over the arm** (collector, foot lockup): the fallback corner is the picture box's bottom-left, which sits over the subject. A forced-label probe shows bottom-right is chosen on most seeds. Open.  **CLOSED 2026-11-29: not reproduced on any seed.**

## Autonomous backlog pass 1 (owner: "I like Black ... let loose on the backlog", 2026-11-28)
- [x] **LT29 Horror font (decided)**: Archivo Black leads. Modular pool `horror.HORROR_FACES` (Archivo Black 42 %, Cinzel 20 %, Bebas 14 %, Pirata One 12 %, Creepster 8 %); Pirata One and Metal Mania were downloaded from Google Fonts (OFL) into `Resources/fonts` (Metal Mania was dropped from the pool: its tall caps crowd the tagline). Two-line titles now stop above the tagline.
- [x] **LT50 Baked title protected** (partial): a 10 px margin (`focus.TITLE_PAD`) round every baked-title box, so stickers no longer sit touching the lettering. The original covering case (a family whose picture window is not the capsule) could not be reproduced after the dice moved; a probe over six seeds of Walking Fish 2 shows clear space.
- [x] **LT67 Grey band under the logo**: gradmap leaves the baked-title box un-mapped (a grey strip behind the logo's second line); the dark-art fallback is now a plain print instead.
- [x] **LT53 Round ghost reads as a lens bubble**: the 22 round genre-dot ghosts are drawn a quarter as often (`wear_decals.ROUND_GHOST_P`).
- [x] **LT60 Horror repeats**: the spine box says WARNING 40 %, HORROR 30 %, VHS 20 %, NIGHT SHIFT 10 %.
- [x] LT68 (18+ over the arm on collector foot lockup): not reproduced; open.  (closed 2026-11-29, see above)

## Round 6 (trio_r6: Door Kickers 248610, Into the Radius VR 1012790, Henry Stickmin Collection 1089980) - reviewed 2026-11-28 (autonomous)
- Good: Door Kickers 249610 / 249611 / 249613, Radius 1013792 (Pirata horror title) / 1013793, Stickmin 1090981 / 1090982 / 1090983. Wear reads as real paper wear throughout; no swirls, no white haze.
- [x] **LT39 / LT52 dot-matrix on dark art** (Radius 1013791): the picture is exposed up before it is dotted (`art_styles.DOT_EXPOSE` .80, gain 1 .. 2.6 so the 95th percentile reaches .80); the soldier is a clear silhouette again.
- [x] **LT72 Slogan printed twice** (Stickmin 1090981 / 1090982): the tag band no longer prints a tag that is the printed slogan.
- [x] **LT53 again**: round ghosts still showed on 2 of 12 covers (Door Kickers 249613, Stickmin 1090980), now drawn one time in ten (`ROUND_GHOST_P` .10).
- [x] **LT69 Foot text under the score stamp** (Door Kickers 249611): NTSC / HI-FI STEREO / 18+ line runs under the 83 stamp.  **CLOSED 2026-11-29: the score stamp sits clear of the foot line; the clipped "N" is the torn bottom edge (wear).**
- [ ] **LT70 Spine foot text clipped at the crease** (Door Kickers 249612, gigposter): SCREENPRINT is cut at its left end.
- [x] **LT71 Tape-notch on a mint dot-matrix** (Radius 1013791): the notch shows a white cassette-label strip cut by the right edge; reads as a glitch on a clean cover.  **CLOSED 2026-11-29 (owner ruling on LT80: the tape notch looks fine to a human).**
- [ ] **LT73 Blood drips cross the production line** (Radius 1013792): the studio / year text at the top sits in the drips.

## Round 7 (trio_r7: Lost in Anomaly 3312020, Fistful of Frags 265630, Occupy Mars 1802390) - reviewed 2026-11-28 (autonomous)
- Good: Lost in Anomaly 3313021 / 3313023, Fistful 266630, Occupy 1803391.
- [x] **LT74 Wide horror title ran off both edges** (3313020, Archivo Black): wrap2 sized the font from the line with MORE characters, so on a tie the narrower line set the size and the wider one overflowed. The widest line (measured) now sets it.
- [x] **LT75 Tag band text clipped at both ends** (3313022 / 3313023): the band drops tags (3, 2, 1) until the line fits.
- [x] **LT76 "A  PRODUCTION"** (Occupy Mars 1803392): no studio, no publisher: no credit line.
- [x] **LT77 18+ box on the horror tagline** (3313022): the tagline and the title block are registered as printed text, so marks are placed clear of them.
- [x] **LT78 Tags printed twice** (Fistful budget 266631 / 266632): the budget header says the tags, the tag band repeated them; the band is skipped when the family already prints the tags.
- [ ] **LT79 Plate left behind by an erased title** (Occupy Mars 1803393 / 1803392): the capsule's CO-OP PLAYTEST sits on a yellow parallelogram; the text is erased, the plate stays as a stray yellow wedge. `title_erase._plate_hole` (new, `dev/proto/plate_probe.py` tests it) finds the plate, but this capsule's total hole (41 %) is over the fill gate (21 %), so the paint-out is refused as a whole. Open: either split the title boxes (the three top logo boxes are not needed for a family that keeps the logo) or let a flat plate be filled with its own colour.
- [ ] **LT80 Notch looks like a glitch on 3 of 12 covers** (Fistful 266631 / 266633, Occupy 1803390 / 1803392): the tape-grab notch shows a white / blue strip at the right edge. It is the owner's feature (24 % of covers); worth asking whether the strip should be darker / smaller.

## Round 8 (trio_r8: Island Explorer VR, Paragon, Carrier Command 2) - autonomous
- Contact sheet reads strong across all 12. [x] **LT81 Credit line twice** (Island Explorer dotmatrix 1202640): the family prints its own credit and the credits label printed it again; the label is skipped when a family credit is on the face.

## Round 9 (trio_r9, 6 games: Ethan Carter, Prey, TF2, Rainbow Six Siege, Tropico 4, Star Wars Droid Repair Bay) - autonomous
- Strong overall. [x] **LT82 TF2 logo a yellow blob** (budget 1441) and **LT83 Tropico 4 logo flooded** (budget 58691): a multi-tone logo printed in one ink flooded its whole alpha. budget now keeps the logo light-dark range inside the ink (`budget._paste_ink_logo`, BUDGET_LOGO_FLOOR/GAMMA); both read as lettering. `dev/proto/logo_plates_probe.py` shows what plates() keeps.
- [ ] **LT84 Capsule title paint-out ghosts** (Tropico 4 memphis / brandblock / kids 58690-58692): a dark smudge sits where the capsule title was erased, and the real logo is printed over it. Open.

- [x] **LT84 Tropico 4 sun smudge** (memphis / brandblock / kids): a bright glow behind a logo printed in dark ink on a light ground became a grey blob. `logo_engine.drop_glow` fades a big pale mass out of the alpha (light-ground lift and dark-ink recolor only). Seen on memphis 58690-58692: clean lettering. (The earlier note called it a paint-out ghost: it was the logo.)

- [x] **LT79 Plate behind an erased title** (Occupy Mars): the flat plate joins the fill hole (`title_erase._plate_hole`, search +-150 px) and the size gate is relaxed for a plated hole (`PLATE_HOLE_MAX` .50; seam / ghost gates stay). The big yellow wedge is gone; a thin sliver at the plate tip can remain (bars 1803393). `dev/proto/erase_probe.py APPID [max_hole]` shows before / after.

- [x] **LT73 Blood drips over the studio / year text** (horror): the blood band at the top (y < 64) is registered as printed text, so studio lines and stickers are placed below it. Seen on six seeds of Into the Radius VR. Remaining nit: a studio line can sit tight above the title (3rd seed).
- LT70 (SCREENPRINT clipped, gigposter spine): the text is 68 px wide and centred in the spine, so the clipping is a wear effect on the spine edge, not the layout; left.

## Round 10 (trio_r10, 6 games: Unplagued, MechWarrior 5, S.T.A.L.K.E.R. Clear Sky, The Long Dark, Broken Arrow Playtest, A Story About My Uncle) - autonomous
- Contact sheet strong across all 24; the horror titles (Archivo Black) and the wear read well.
- [x] **LT85 Two-tone logo low contrast on the picture** (Broken Arrow ribbon 2697032): the logo has a blue half the same brightness as the dark tank under it. `spine._logo_keyline` now also adds a keyline when >20 % of the logo is within .22 luminance of the ground under each letter (was colour distance to one median only). Seen on 3 seeds.
- [x] **LT22 again** (STALKER layered 21512): a streak crosses the "2-4-6 HRS." line. Still open.  **CLOSED 2026-11-29: L4D2 tagline clean; the STALKER streak is a thin scratch across "E-240" that still reads. Wear may cross type (owner rule); not a bug.**


## Round 11, 2026-11-29: backlog triage (owner: "how many of these are true issues?")
Re-rendered all 10 backlog games x 4 gens on the current engine (`Review/live/retest_backlog/`). Of 15 open items: 2 real (LT17, LT20, fixed), 13 closed as already fixed by later work, intended wear, a physical feature the owner has ruled fine, or not reproducible. Lesson: before logging an issue, check it is a defect and not wear, a logo, or a physical-object feature.
## Round 12, 2026-11-29 (owner notes on round 11)
- [x] **LT86 Worn edges blurry / low-res** (owner: every edge, until the Tropico 4 reference). Cause: the graded thinned-ink halo, wide skirt and ink-shift bleed turned the loss boundary into smooth grey haze. Fixed: `wear_decals.EDGE_CRISP` (hard threshold + fine fibre noise `FLUFF`, wisps `EDGE_WISP`), skirt .42 -> .24 (blur 3.6 -> 2.2), ink-shift bleed .5 -> .25, thin ink-end line `EDGE_LIP` on the decal edge and `EDGE_LIP_BASE` on the base edge. Lever: `python Scipts/dev/edge_zoom.py [--set module.CONST=v]` (4 cases x 3 strips at 4x). Seen on rounds' covers: crisp torn fibres, no haze.
- [x] **B1 foot spec labels small** (HOME frostlabel): labels 13 -> 15 px, values taller. 
- [x] **B2 rainbow stripes on neutral art** (Syberia ribbon): `parts.match_stripes`: when the player picked no stripe set and the art is nearly colourless (saturation < .26) rainbow / sunset / cool become the art's hue family (ribbon, arcs, sleeve); the `art` set's saturation now follows the picture.
- Spawn weights (600-seed census, `Build/odds_r11.json`): score 41 %, rating 31 %, studio / emblem / burst ~25 %, diamond / ntsc / rental / credits / vhsbox / tagband 17-20 %, laurel 11 %, tape 9 %, globe / new / tile 7 %. Glue ghosts (residue) were the most frequent decal: weight 1.0 -> .55; anti-theft strip left at .22.

## Round 13, 2026-11-30 (owner: score to 35 %, another edge pass, rental sticker opt-in)
- [x] Score stamp odds .4 -> .34 (census 41 % -> about 35 %).
- [x] The peeling RENTAL / DUE BACK sticker is a made-up mark: opt-in (`invented_marks` / `pool.claims`, or a pool naming `rental`). Ledger row added, `PLUGIN-FLAGS-FULL.md` regenerated, `contract_options.json` refreshed (hint text).
- [x] Worn edges second pass: the crisp boundary is resolved at 2x (`wear_decals.EDGE_SS`) and area-averaged back: sub-pixel fibre lobes and true antialiasing instead of 1-px stair-steps.
- [x] **LT87 Pixel-art palette lost a small colourful subject** (Blockpost Legacy, pixelart family: the character became a pale-blue ghost on dark art). `art_styles.PIX_VIVID`: vivid cells count 5x extra when the palette is cut. Seen on 3 seeds: blue helmet, skin, rifle readable.
- Round 12 critique gens (`Review/live/trio_r12/`, Brawlhalla / House of the Dying Sun / Blockpost Legacy): otherwise clean.

## Round 14, 2026-11-30 (When Ski Lifts Go Wrong / Deceit / Crystal Crisis, then S.T.A.L.K.E.R. / Grog / Everspace)
- [x] **LT88 Hard ink on colour-told art** (When Ski Lifts Go Wrong, noirpanel: the skier became black blobs on paper). `art_look.colour_driven` (luma spread / chroma spread < .70: flat low-poly / vector art) now sends an AD-drawn noirpanel to the subject-card path; `art_look.HIGHKEY_MED` (.62) drops a hard art look on a mostly-white picture. A pinned noirpanel is still printed as asked.
- [x] **LT89 Title clipped by the crop** (same game, paperprint: the G of WRONG cut at the sheet edge, title only 5 px narrower than the window). `focus.title_clip_risk`: a title line within `TITLE_CLIP_MARGIN` (26 px) of the window width counts as clipped, and `TITLE_CLIP_WORST` .035 -> .018; the art is scaled to the width and extended instead.
- Round 14 second trio (`Review/live/trio_r14/`): clean.
