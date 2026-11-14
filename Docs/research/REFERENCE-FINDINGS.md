# Reference findings (user's Docs/Examples drop: 55 game VHS covers + 11 real-tape / template images + 10 template files)

Reviewed 2026-10-20: every game cover on labelled contact sheets, 20 spines at full resolution, all real-tape images. Measurements (55 covers, 600x900): spine seam x median 123 px (p10 97, p90 136); only ~10% of covers have heavy white edge wear (Prototype, Metal Gear Solid, BioShock, Half-Life, Rocket League, Skate), median 1% — most are CLEAN with a thin distressed rim. Wear is the exception, art + logo are the rule.

## 1. What the user-gathered game covers actually are (4 families)
| Family | Seen in | Anatomy |
|---|---|---|
| **A. Black "collector" spine + full-bleed art** (the dominant one, ~25 of 55) | Cairn, Cult of the Lamb, Dave the Diver, Tunic, Zelda TP, Slay the Spire, Mad Max, Ori, Ball x Pit, Hitman, BioShock R., Stalker 2, Battlefield, Doom | Spine top→bottom: round/hex EMBLEM (game icon), the game's real LOGO rotated 90° (huge, fills the spine), small FRAMED THUMBNAIL of the cover art (rounded, gold/thin border), GENRE chip (1-2 outlined boxes: ACTION ADVENTURE / ROGUELIKE DECKBUILDER), DEVELOPER/PUBLISHER logo, then a framed `VHS` box + `HI-FI STEREO`. Front: art full bleed, real logo at top or foot; thin inner frame (gold / double rule / rounded) on ~half. |
| **B. Colour spine from the art** (~10) | House Flipper (blue), Prototype (red), Car Mechanic (orange), Kingdom Come (blue), Palia, Portal 2, Skate | Solid or art-sampled spine, huge white/black vertical title (real logo, usually recoloured one-colour), tiny publisher logo top, VHS bottom, optional ESRB box (E / M 17+ real rating mark), barcode ("COMPACT DISC"). |
| **C. Rental / TSR parchment** (~5) | AimLab, Amnesia, Bokura, No Man's Sky 1, Sand | Aged card or black ground, ruled double border, `TSR VHS` mark top of spine, RENTAL labels (top + bottom, boxed, red/cream), `VHS FORMAT` footer, art in a framed window, serif title. |
| **D. Poster wrap** (~8) | Battlefield 6, Half-Life, Hitman, Portal 2, Twelve Minutes, MGS | Art continues across spine, or a minimalist poster (one symbol + wordmark) with a thin dark spine; very heavy distress on MGS/Prototype/BioShock. |
Plus 3 real-world cover photos and ~120 real tape sleeves (see 3).

## 2. The big levers I was missing
1. **Real LOGOS as the title** (user's call, confirmed): front title, spine title, thumbnail all use the game's official transparent logo. Key-less source verified live: `https://cdn.akamai.steamstatic.com/steam/apps/<appid>/logo.png` (RGBA/LA, 5-140 KB, 5/5 tried; `library_logo.png` 404s). Also SteamGridDB logos (user's key already in the plugin, `sgdb.ts`) and the user's own custom logo override (`steamloopback.host/customimages`, Adjust-Logo feature). Needs: auto-crop to alpha bbox, recolour modes (original | one-colour cream/black/accent | duotone), rotate 90° for the spine with auto-fit, outline/emboss so it survives on busy art, a legibility check against the local background.
2. **Framed thumbnail on the spine** (miniature of the front art, rounded rect + thin gold border): in 15+ of 20 spines. Cheap, instantly "real".
3. **Genre chip boxes + developer logo + HI-FI STEREO box** as a fixed spine stack (family A). Genre text from tags (we already have them), developer "logo" = typeset studio name in a similar font until we have logos; emblem = the game's icon (`library_capsule`/`icon` or first logo glyph) in a ring.
4. **Real fonts matched to the game** (user: From Software spine, Helldivers title). Cheapest honest route: use the logo itself; for typeset text (publisher/studio/tagline) pick from a font bank by tag mood (blackletter/serif for fantasy, DIN-like condensed for military, stencil for sci-fi, rounded for kids, mono for horror/tech) instead of one Bebas for everything. Add ~12 OFL families.
5. **Real taglines / quotes** (user: use real ones, e.g. "PREPARE TO DIE"): Steam `short_description` is marketing copy, not a tagline. Sources to evaluate: store-page "about" first sentence, Wikipedia / PCGamingWiki tagline, a curated table for the top ~500 games, and an optional user-editable field in the plugin. The current invented table (`SLOGAN_BY_TAG`) stays only as a fallback.
6. **Official emblems / developer logos**: not on Steam's CDN except the small `community_icon` (game icon) and publisher pages. Plan: game icon (key-less hash from `GetItems.assets.community_icon`) as the spine emblem; studio logo only when the user provides it or SteamGridDB has a matching "logo" for the studio (later).
7. **Seam tricks** (Hitman against the crease): not generic, skipped as agreed; but a light version is possible: sample the art's left 120 px, mirror/blur it into the spine in `wrap` (done) and let the subject's silhouette touch the seam.
8. **Distress style**: references show white speckle ON the edges + a darker scuffed rim + vertical white streaks along the spine seam, usually thin. We have creases, scuffs, tears; missing: a distinct **edge-rim bevel** (thin lighter strip all round, 3-6 px, noisy), **spine-seam streak** (vertical lighter line with breaks), **top/bottom spine cap wear** (dark flaking at both ends). Add as `rim` layer with intensity ~0.2-0.5 default (most refs are subtle) and keep heavy wear as the profile option.

## 3. Real tape sleeves & templates (Docs/Examples/Real-VHS/Sleeve-Scans-and-Templates/ + reference/sheets/; index: Docs/Examples/INDEX.md)
~120 real brand sleeves (Maxell, TDK, Fuji, JVC, Kodak, BASF, Agfa, Sony, Scotch, Polaroid, Philips, RCA, Hitachi, Recoton...). Recurring vocabulary we do not have yet:
- **Big capacity numerals** (E-180, T-120, 240) as the hero graphic, often with a coloured ring/circle (Hitachi 180) — sleeve family "numeral".
- **Rainbow stripe fans**: diagonal bundles, triangles, stripes that converge (JVC, Fuji, Memorex), stripes inside a circle, stripes on gradient grey (Philips). Our ribbon/bars/sunset cover straight/curved bands only → add `fan` (diagonal bundle) and `ring` (stripes inside a disc).
- **Geometric 80s stamps**: pixel-block mosaics (Fuji "pixels"), 3D cubes, Memphis triangles/squiggles, grids with a drop-shadow.
- **Fixed micro-copy**: `HQ`, `HI-FI`, `SUPER HIGH GRADE`, `VIDEO CASSETTE`, `STUDIO PERFORMANCE`, `120 MIN`, `SP/LP/SLP` (recording-time table already added), copyright block on the BACK (Docs/Examples/Real-VHS/Stock-VHS-Mockups/VHS_1.jpg, formerly RealVHSCovers_10), notch cutouts at the spine/flap (the dark corner notch on most sleeves).
- **Brand colour pairs**: red+white (Agfa/Fuji), yellow+black (Kodak/Maxell), blue+white (BASF), black+rainbow (TDK).
- The American Gigolo photo (11): real rental slipcase = grey board, photo window, dark spine band with title, WHITE tape label with typed text; slightly bent corners, tape-edge fold line, price sticker. Supports `board=True` box-set mode and a future "tape + label" mockup.
- Template files (`Docs/Examples/Real-VHS/Sleeve-Scans-and-Templates/vector-templates/*.ai|eps|jpg` (formerly `VHS Covers/`), fonts: Poppins, Montserrat, Lato, Orbitron) are the flat 80s templates already mined into ribbon/bars/grid80/sunset.

## 4. Roadmap this implies (ordered by realism gain per effort)
1. **Logo engine**: fetch `logo.png`, bbox-crop, recolour modes, rotate, fit-to-box, legibility backing (soft shadow / outline). Use on every family (front title + spine title + thumbnail label). Fallback = typeset title (today).
2. **`collector` family** (type A, the dominant look): black spine stack (emblem / vertical logo / framed thumbnail / genre chips / dev / VHS box), full-bleed art with extension, thin inner frame variants (gold, double, rounded, none), logo placement (top / foot / stacked), real distress rim.
3. **`rental` family** (type C): parchment/black card, ruled double border, TSR-style mark (generic "VIDEO RENTAL"), RENTAL boxes, framed art window, serif title.
4. **Spine-colour family** (type B) using art-sampled solid spine + giant logo + ESRB-style box + barcode.
5. **Edge rim + seam streak + cap wear** layers; lower default wear (median real cover is clean).
6. **Real tagline pipeline** (store text → curated table → user override) and **font bank by mood**.
7. Sleeve additions: `numeral`, `fan`, `ring` families; back-sleeve text.
8. Corpus: add these 55 as a **comparison corpus**: render our covers for the same 55 games (capsules from Steam) and compare side by side (needs the capsules: `library_600x900.jpg` per appid; I can fetch them when we have the appid list).

## 5. Questions for the user (only the ones I cannot answer from the files)
- None blocking. Optional resource that would help most: the appid or exact name for each of the 55 covers is already inferable from filenames; a list of 10-20 games whose logos should look good (dark-on-dark, thin script) to stress-test the logo engine.
