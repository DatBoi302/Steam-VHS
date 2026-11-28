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

