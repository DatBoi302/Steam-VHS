# How the generator works for the end user (proposal for the plugin agent)

Your sketch is right; these are the refinements. Everything marked [engine] already exists in the engine / sidecar protocol, everything marked [plugin] is for the plugin agent.

## Flow
1. **Pick artwork** [plugin]: SteamGridDB browser or the official Steam capsule (existing). The plugin saves the source picture to its own folder (originals are never touched) and also gathers the extra assets the engine can use: **logo** (user's custom logo > SGDB > Steam `logo.png`), **hero** (title-free key art), **icon** (Steam community icon / SGDB icon), store **metadata** (`steamMeta.ts`). All optional: the engine degrades gracefully (typeset title, capsule art, monogram emblem).
2. **Generate** [engine]: one sidecar call with `variants: N` renders a **gallery** (N covers, seeds `seed..seed+N-1`, ~2.5 s each; `progress.json` lets the UI fill the grid as results arrive). A gallery of 8-12 is the right default (your instinct): people choose by looking, not by reading option names.
3. **Pick / tweak / re-roll** [plugin]: click a cover = select; "More like this" = lock that cover's returned `style` (the sidecar echoes the full style actually used) and re-roll only the unlocked parts; "Re-roll all" = new seeds; "Randomise" = empty options + random seed. Because the exact `style` is returned, any cover can be reproduced or tweaked later; store `{seed, style, assets used}` per game.
4. **Apply** [plugin]: `SetCustomArtworkForApp(..., 'png', 0)` (existing path), keep the original so "Reset" works.

## Control model: "unset = random, set = steer" (what you described, formalised)
The engine takes two layers; both optional:
- **`pool`** (soft steering, applied by the art director): allowed `families`, allowed wear `profiles`, `wear` range, allowed `labels`, `labels_max`, `frames`. Random inside the pool.
- **`style`** (hard choices): any `Style` field, e.g. `{ "spine_style": "art", "logo_title": true }`. Wins over the random draw. A UI "lock" simply moves a value from "random" into `style`.
`python vhs_sidecar.exe --options` returns a **schema** (`schema`: group, field, kind = bool | choice | multi | range | color, values, which families it applies to, label) so the settings panel can be generated, not hand-written, and new options appear automatically after engine updates. Fields only matter for some families (`families` key): hide controls that do nothing for the currently allowed cover types.

### The option list (v2: 27 fields, grouped - generated from `--options` -> `schema`)
| Group | Options |
|---|---|
| Cover types | which of the 17 families are allowed (collapsible checklist, as you proposed) |
| Layout | mirror, framed vs full-bleed artwork, stretch artwork to full height, rounded window, sleeve motif (numeral / fan / ring) |
| Spine | colour (dark / **matches artwork** / frosted), thumbnail on/off, emblem (game icon / subject crop / monogram), spine design |
| Title | **use game logo** vs typeset, logo colours (original / one colour / accent / duo), print around the logo (plain / real tagline / studio / plate) |
| Artwork | grade (natural / film / dusk / matte / vivid), source (hero / capsule) |
| Colour | background, stripe palette, accent colour |
| Wear | wear style (mint / rental / sunned / basement), **wear amount**, allow torn edges |
| Print | which stickers (rental, 4-player burst, NEW, rating, studio emblem, score), **sticker count** |
| Data | which store data may be printed (title, subtitle, developer, publisher, year, tags, rating, score, player-count, tagline, runtime): the **"Use metadata" master switch + per-item toggles** you described are `meta_use` in the job [engine] |

### Wear (your question)
Wear is **layered**, not solid items: every effect is its own subtractive layer that removes ink and lets paper show, and the layers stack: edge rim, creases, hinge streak, scuffs, ink cracks, water stain, corner rounding, tears, spine-cap flaking, sticker residue. `profile` picks which layers are strong (mint = barely any, basement = stains + everything), `wear` scales them all. If you want per-layer sliders later it is a small change (`PROFILES` already holds one multiplier per layer); I would start with **Wear style + Wear amount** only and add an "Advanced wear" fold-out if users ask.

### Presets [engine file, plugin UI]
`Resources/presets.json` ships 8 built-ins (Surprise me, Collector's edition, Video-store rental, Mint on the shelf, Beat-up basement tape, 80s graphic, Minimal & moody, Color-match artwork). A preset = `{pool, style}`, so user presets are the same JSON saved by the plugin ("Save current settings as preset"). `vhs_sidecar.exe --presets` prints the built-ins.


### v2: the three preset selectors (owner-approved design, 2026-11-05)
The primary way to steer is three selectors, each with an **All** option, shown as **preview cards** (`preview-cards/`, see its README + `manifest.json`):
| Selector | Values | Card set |
|---|---|---|
| **Wear & tear** | Pristine / Average / Poor / All | `wear/poster/{pristine,average,poor,all}.jpg` (The Invincible, same seed, only wear changes; `all` = the three cut into thirds). `wear/overprint/` is the backup family |
| **Style** | one of 33 families, one of 6 groups, or All | `families/<family>/card.jpg` (2x2 mosaic of 4 games; 7 covers per family inside), `groups/<id>.jpg`; All = `surprise/all.jpg` |
| **Busy-ness** | Clean / Balanced / Loaded / All | `busy/{clean,balanced,loaded,all}.jpg` (Palia, same seed) |
Picking values builds a `pool` (`pool_for` logic in API-REFERENCE section 8; `plugin-ready/presets.ts` is the TS port) that goes into every job; "Generate 12" = `variants: 12`. Behind an **Advanced** fold-out the user can pin individual fields (`style`) from the `schema`; pinned fields always win over the selectors. The older one-click bundles (`--presets`, `resources/presets.json`) remain valid and can sit beside the selectors as "Quick looks".
Suggested layout: a card strip per selector (thumb 300x450 or `*.thumb.jpg`), the selected card outlined; below it the 12-cover gallery; per cover: Apply, Re-roll (seed + n), Lock look (store the returned `style`).

## Things you did not mention that I would add
- **Per-game memory**: store `{seed, style}` per game so the cover is stable across sessions and library re-scans; a "variant counter" for re-rolls.
- **Batch mode**: "Apply a random cover to every game without custom art" using `--batch` + `progress.json` (100 games ~ 4-5 min). Make it a background job with a progress bar and an undo that restores originals.
- **Source choice**: Artwork source toggle (hero vs capsule) and logo choice (Steam / SteamGridDB list with thumbnails / My logo / Typeset); the existing SteamGridDB browser already has a Logo tab.
- **Language / region** for logos and the tagline (curated real taglines are English; allow a per-game text override: Title, Tagline, Studio) since users often rename games.
- **Export**: save the PNG (600x900, optionally 2x later) to disk; useful for sharing and the AIMP idea later.
- **Performance expectations**: 2-3 s per cover on a normal PC, one process per batch (no console window). First run unpacks nothing (onedir); size ~128 MB (52 MB zipped).

## What is NOT possible / limits (so the UI does not promise it)
- Only the 600x900 capsule is generated (wide / hero / logo slots later).
- "Seam tricks" that use the artwork's own geometry (subject leaning on the spine crease) are not generic.
- Taglines are only real when known (curated table, first store sentence, user text); otherwise the tag list is printed.
- Titles without any logo asset fall back to typeset text in a mood-matched font, not the game's real lettering.
