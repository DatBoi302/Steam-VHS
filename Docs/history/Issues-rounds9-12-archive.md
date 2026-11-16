# Issues log (round 9, fresh corpus `Docs/Corpus/new8/`)
Rule: fix the CLASS of problem for any game, never one game's symptom. Remove an entry when fixed. Games named are only where it was seen.
Sheets: `b0-1.jpg` (16 more games from SteamGridDB/Steam, Docs/Corpus/new8), `Docs/Reviews/v3-round8/auto0-2.jpg` (26 games, auto family, seed 0). Owner has NOT yet reviewed the fixes below; baselines NOT re-saved after them.

## Open
- A1. Baked footer / credit line on the art is cut by the crop (Ultrakill "A NEW BLOOD PRODUCTION"). The detector (`vhs_scan.text_boxes`) finds the title and part of the footer, but the engine's baked-title boxes were empty for this cover in the review run. Experiment wanted: footer-aware crop or paint-out. NOT started.
- B2. Squashed spine titles from logo art with a heavy outline (Obra Dinn on atari: small, muddy; Disco Elysium logo is a tilted sticker with a grey slab). NOT started; needs a logo-on-spine pass (outline-aware recolour, min size).
- E2. Cuphead collector spine: owner says the red blotch is the character's blurred foot (artwork, fine); only the small dark RECTANGLE over the CARTOON chip is unexplained. Not traced.
- F2. Celeste credit line (tiny, over the stencil art) is still faint; the keyline helps but the text is ~9 px.

- A3 (fixed r10, see below). Baked title under an engrave/duotone look (Dave the Diver, poster family): yellow letters on sky end up a ghost (hatch + a teal band). glyph_mask is only a thin band on gradient skies. Tried relaxing glyph_mask's flat-ground gate and keeping glyphs at 1.0: no change; reverted. Needs a glyph-level mask.
- B3 (fixed r10). Katana Zero spine: thin outlined script logo turns into squiggles. Idea: thicken strokes of low-ink outline logos at spine scale.
- G1. Control (budget family): face is a black void, the capsule is title-on-black. Not locked down (user picks art).

## Fixed in round 10 (awaiting owner look; baselines NOT re-saved: blood + credit fonts + title mask change the parity set)
- Blood (horror): thickness-field render: dark core / clearer red thin edges, translucent edges, glints, cast shadow, uneven streams, teardrop ends, hair runs, spatter.
- Baked-title glyph mask from the game page's logo (logo_title_box match -> logo alpha resized into the box): exact mask for the art look's keep step (full keep). Dave the Diver ghost gone on engrave.
- stack_line no longer cuts through a glyph: on the clear-gap path a big connected shape running >25% of the height above AND below the cut rejects it (Katana ZERO). Celeste/Doom Eternal/Bokura/Slay the Spire/Stalker still re-laid.
- Baked-title keep mask now also reaches every family that calls ink_treat directly (frostlabel, wrap, noirpanel/layered redraws ...) through window_gmask(); before, only treat_art families had it (Dave seed 6 gradmap: title vanished into the sky).
- plates() ignores a 'dark region' that is not dark in absolute terms (Dave's orange half of the E was dropped on light spines).
- spine_match: the kept-coloured-band row test ignores the spine's own logo pixels (saturated logo spanning the label made black bars across the spine, Dave seed 6).
- FrostLabel frost strip: darkened bright yellow no longer goes olive (chroma + hue drift in frosted_spine, frostlabel only; wrap / collector glass still use the plain version).
- Logo-based title mask is the SOLID glyph body only (alpha > .88) and replaces the text-net band when a logo matched: the soft glow / shadow haze kept at the original filled D, A, V counters with unfiltered sky (Dave seeds 0 and 6).
- Exact title mask tightened (no dilation, 0.6 px feather; env VHS_EXACT_SOFT) and strength switchable (env VHS_EXACT_KEEP, default 1.0). Experiment: 0.5 washes Dave's title into the ground (rejected), 0.75 is a slight blend. The logo mask replaces the text-net band only INSIDE the logo's box; a baked line the logo lacks keeps the band.
- OPEN: Cult of the Lamb seed 5 (colorspine stencil look): pale 'UNHOLY ALLIANCE' stays dim on the olive ground. A luma-contrast push fixed nothing there and turned Dave's yellow title brown (reverted).
- Small font bumps: credit() +1 px, credits_block 11->12, spec-strip labels 10->11 (values untouched).

## Fixed round 9
- B2a Disco Elysium spine title: its logo is a black tile with cream letters; lift() blended the tile to grey and spine_logo_fix shifted the whole tonal range. Logos that carry their own tile (`has_slab`: solid, outermost layer, contrasting lettering) are now left alone by both. Only Disco matched across 42 logos.
- B4 Coloured logo on a ground of its own colour (yellow on gold): hard keyline added by put_logo when >22% of its pixels sit near the ground colour.
- A2/B2 Celeste spine: stacked-logo re-lay now also splits an emblem sitting on its wordmark (mountain over CELESTE) by the sharp ink jump, so the wordmark gets twice the size. (The Doom Eternal tool only cut where an empty row existed; the mountain touches the letters.) Also keeps 100 Asian Cats, Palia, Project Zomboid as before.
- B1 Spine titles centred: noir title was parked at x=46 and wider; vtext now centres the ink, not the line box (caps sat ~4 px off); noir logo limit 70 -> 84 px.
- C1 Collector spine bottom stack (Hollow Knight): studio mark no longer touches the VHS box; "HI-FI STEREO" caption gets room.
- C2 Spine tape-notch arch ranked against spine prints (14 tries, none if all collide).
- C3 Hi-Fi/VHS glyph replacing a boxed VHS mark grew out of its box and vanished (grindhouse): ground now grows with the mark.
- C4 Hi-Fi cassette sticker: 96 -> 74 px on the face, finer reels, hairline frame, smaller NTSC.
- D1/D2 Grindhouse "NOW ON VIDEO" burst is now its look of the optional `burst` label (one badge per cover, registered, face-aware, inside the safe margin); it no longer stacks with the badge burst (Stardew) or sits on the character (Sekiro).
- D3 Horror blood: starts at the sleeve edge (was 8 px lower), redrawn (wavy clot, tapered streams, bulb ends, wet highlight, droplets).
- E1 Tape notch on near-black covers: shell lifted by up to 16 levels so the hole reads (Stray).
- F1 Stencil art look: ink linework on strong tone/colour edges keeps figures drawn (Celeste); credit/laurel ink now judged by the pixels it covers, with a keyline when neither ink reads everywhere.

## Declined / not bugs
- Stray empty capsule: SteamGridDB lacks the capsule; users pick art first. Inscryption title at frame: leave. Factorio sticker readability: too niche.

## Stress test, round 11 (visual; `Scipts/stress_sheet.py <seed>`, `family_sweep.py <seed>`, `full_sheet.py out seed Game[:family[:opt=val]]`)
Sheets: `Docs/Reviews/v3-round8/stress/` (s11_*, s23_* = 42 games auto; fam_s7_* = every pinned family x 4 games). No crashes in 42+42 auto renders. `ink`, `sunset_full`, `grid80_full` are not stand-alone families (KeyError in the sweep is expected, not a bug).
Fixed (seen, fixed, re-rendered):
- Ultrakill (and any capsule whose logo match scores .28-.4): the exact logo mask was skipped when the text detector already covered the title; gate lowered to score >= .28, so the logo shape protects the glyphs (title was washed on the poster/overprint looks).
- Budget family: the wordmark was never registered as a printed element, so a CO-OP burst could sit on the end of the title (Dark Souls 3). Now reg('logo' / 'title').
- Pixel Art family: a dark logo (Cult of the Lamb) on a dark pixel ground vanished; the logo now takes the light / dark ink when its tone is within .3 of the ground. (Tried 16-24 palette colours: no visible gain, reverted.)
Open (seen, NOT fixed):
- S1. Sleeve family, Undertale: the white pixel-font logo with a black outline prints as one cream slab on the spine (letters merge, unreadable). Same class as B2 (heavy-outline logo on the spine). Tried a final legibility lift in spine_ready: no effect (mean-tone test passes because of the outline); reverted.
- S2. Pinned cutposter / ribbon / layered with a capsule whose baked title sits mid-picture (Return of the Obra Dinn): the logo is printed on top of the baked title, so the title appears twice. Auto-family mode swaps these out; only pinned families show it.
- S3. Pixel Art with a baked title (Cuphead): the redrawn baked title is a black blob and the subtitle is garbled; large empty ground above the figures.
- S4. Atari, Stray: the logo is cropped by the face edge and sits huge in the foot.
- S5. Cult of the Lamb seed 5 subtitle (see above) and Undertale spine on seed 11 (dull grey, minor).

## Round 12 (owner review of s11; details and ticks in Docs/Round12-Checklist.md)
Fixed + eye-checked: S1 Undertale spine, S3 Cuphead pixelart, E1 Cyberpunk spine, pixelart spine title, title partial bleed, Dave spine overlay, rating glyph, score badge, VHS square, FrostLabel text, Euro size, Sleeve ring, Grindhouse strength option, Spelunky fringe, Doom melted stencil, Portal blotch, NoirPanel spine title colour, Cuphead headline on spines, de-slop (article, ellipsis, tags, hype lines).
Still open: S2, S4, S5, S6 (Stray pixelart crops the capsule 2.3x into a giant crop), S7 (Gris pixelart ghost smear under the stamped logo), S8 (Firewatch collector spine logo low contrast, pre-existing), S9 (pixelart price sticker over credit / title foot), A5 (Disco sleeve title dark), cut-out edge quality beyond the plate colour (GrabCut refine rejected: it ate thin parts), owner-only: players badges, award laurels, sticker phrases.
