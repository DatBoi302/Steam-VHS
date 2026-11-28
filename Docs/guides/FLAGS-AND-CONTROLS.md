# Flags, sidecar CLI, job format, controls, env switches, models (engine 3.0.0)

The one reference for everything a caller can switch. Authoritative sources, in order: `vhs_sidecar.exe --options` (what the UI is built from), the docstring of `Scipts/vhs_sidecar.py`, `Scipts/controls.py` (player controls), `STYLE_SCHEMA` in `Scipts/vhs_engine.py`. If this file and `--options` disagree, `--options` wins: fix this file.
Older / longer material: `API-REFERENCE.md` (v2, generated), `INTEGRATION.md`, `PLUGIN-UX.md`, `FableLog-v3-rounds1-4.txt` (the v3 round 1-4 reasoning, Fable's own words), plugin-side contract `Game Page Enhancer/Docs/Stylizer-Contract.md`.

## 0. Ledger: every flag / job field / control / env switch / model, newest first (the plugin agent's change list)
RULE (`AGENTS.md`): when ANY flag, CLI command, job or result field, control, env switch or model is added, changed or removed, add a row here in the same change, then put the full description in the section below. A row is not done until it says what the plugin has to do. Models also go in `MODELS-HANDOFF.md`.

| Date | Kind | Name | Default | What it does | Plugin action |
|---|---|---|---|---|---|
| 2026-11-28 | player control + pool key (NEW) | `invented_marks` -> `pool.claims` | off | Made-up marks (price tags, low-price flashes, edition seals, edition banners, 'rental only' / 'promo' stamps, 'genuine' holograms) are no longer drawn by default: the data does not support them. `true` lets the AD draw them again; naming one in `pool.labels` (the `stickers` control) also allows it. Laurels are separate: they print only when the data supports them (GOTY in the title, critic score >= 80, user score >= 90 %) | add an opt-in checkbox 'Made-up marks' in the Tune menu (group Stickers); it is already in `--options` -> `controls` |
| 2026-11-28 | engine odds + constants (no caller flag) | `label.rating` odds, `ad.WEAR_RANGE`, `wear_decals` (coffee ring off, tide reach, edge fibre, scratch cap), laurel text, face-pool glyphs | see `Docs/LiveTest-Issues.md` LT16-LT40 | live-test round 2-3 look fixes: real-data laurels only; ribbons and laurels centre only; rating box odds .65 at 16+ (was 1.0); wear amount tops pulled in (rental 1.3, sunned 1.3, basement 1.5); coffee ring weight 0; the water-tide wash reaches less far inward | none |
| 2026-11-25 | style field (description changed) + engine odds | `wear` (+ `PROFILE_ODDS`) | 1.3 | text only: on a sealed or mint copy the wear amount is the film sheen and the spine-fold depth, never damage (every damage key of those profiles is 0). Odds: sealed .10, nearmint .12 (were swapped; owner) | show the new description; label the slider 'Film sheen' when the profile is Sealed / Mint if the UI can |
| 2026-11-25 | `--options` value (effect changed) | `family_weights` | every family 1.0; kids / rental / arcs 0.5 (was a hand-tuned spread, .17-.47) | the art director's base odds are equal (owner: no 'rare' families for now); its content rules still read the game (baked title, grim tone, logo, tags), so per game the spread comes from the art. Also new: a family that would print its own title over a baked one that cannot be painted out is never drawn (AD1, no flag) | none needed if the UI only lists families; a UI that showed odds from `family_weights` should show them as equal |
| 2026-11-25 | style field (effect changed) | `tear` | `None` | `True` (pinned tear) is now REFUSED on a sleeved profile (`sealed` / `mint`, `fold` 0): hard rule, sleeved covers are never damaged; the refusal is logged (`lab.py why`: tear, "hard rule"). Render-time choices (art look, title swap, redraw, spine colour, tear, damage kinds) are now logged; no look change (parity maxdiff 0) | if the player offers a tear switch, grey it out (or show it as ignored) for Sealed / Mint |
| 2026-11-24 | engine behaviour (no new flag) | named dice (`engine/dice.py`): every art-director choice rolls its own stream; a pin (pool / lock) no longer moves any other choice | n/a | ONE-TIME RE-ROLL: the same seed now gives a different cover (same odds per option, measured over 8,000 draws: `Docs/Reviews/step5-dice/odds.md`); parity baselines re-saved | regenerate any saved preview cards / screenshots made from seeds; after the first public build seeds stay stable (no further re-rolls without a ledger row) |
| 2026-11-23 | docs (no caller flag) | section 2 style-field table + `PIPELINE.md` section A are GENERATED (`python Scipts/dev/lab.py docs`, from `STYLE_SCHEMA` and `engine/pipeline.py` `STAGES`); dev-only per-stage trace `vhs_engine.TRACE` (`lab.py why`) | n/a | the table now lists every schema field with group / kind / values / families / label, plus the Style fields with no schema row; the trace is NOT in the job result | nothing; read the style table from section 2 or `--options` as before |
| 2026-11-23 | job result field (FIX, no new field) | `used.wear` | always present (now true) | the sidecar crashed (`ok:false`, `dict() got multiple values for keyword argument 'wear'`) on EVERY cover that drew damage decals, since the field was added 2026-11-17; and a sleeved cover reported the PREVIOUS job's decals. Fixed: keys exactly as documented `{profile, wear, dmg, s, kinds[], forced, where{}}`; `wear` = the style's wear amount; sleeved / no decals -> `dmg 0, s 0, kinds [], forced false, where {}`. Test: `Scipts/tests/test_sidecar_job.py` | nothing to change; jobs that failed with that error now succeed (the shipped 2.0.3 exe never had the field) |
| 2026-11-23 | dev / Python API (no caller flag) | `vhs_engine.tune(name, value)` | - | the engine code moved into `Scipts/engine/` (codebase pass step 4); `vhs_engine` re-exports every name. Dev switches and monkeypatches (`FORCE_DAMAGE`, `NOTCH_FORCE`, `CUTOUT_MODEL`, any tunable via `lab.py --set engine.X=...`) must be SET with `tune()` (returns the old value); a plain `vhs_engine.X = ...` no longer reaches the code (a test forbids it). Reading is unchanged | nothing (the plugin talks to the sidecar CLI / JSON only) |
| 2026-11-21 | env switch | `VHS_CALM_LAMA` | `0` | `1` = run the `_calm_ghosts` wash on LaMa title fills too (it is always on for MI-GAN); default off because on LaMa it smeared real structure (Hades) | nothing; dev / A-B only. Cache key now `calm8` (old title-fill cache entries are ignored) |
| 2026-11-26 | sidecar behaviour (no caller flag) | batch workers | auto | `auto_workers` now also caps by free RAM (1.4 GB per worker with the optional BiRefNet / LaMa installed, else 0.65 GB; 3 GB kept free); workers start 0.8 s apart | none (the `--workers` override is unchanged) |
| 2026-11-26 | engine constants (no caller flag) | `wear_decals.FRAY_CLOSE / FRAY_SOFT / FRAY_HALO` | 1 / .55 / .14 (were 3 / 1.3 / .30) | live test: the scanned edge fray looked low-res; crisper torn edges | none |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.FRAY_MIN_AREA / FRAY_CLOSE / FRAY_SOFT / FRAY_HALO / FRAY_HALO_S` | 90 / 3 / 1.3 / .30 / 3.2 | speckle control for the scanned-plate `fray` decal (owner: 'I really do not like that speckling style', Sekiro spine): islands under 90 px dropped, pin-holes closed, softened, thin ink-thinning halo | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.EDGEWEAR_HF / EDGEWEAR_STIP / EDGEWEAR_MIN_ISLAND / EDGEWEAR_SKIRT / EDGEWEAR_SKIRT_S` | .24 / 1.0 / 70 / .42 / 3.6 | `edgewear` decal: pixel-scale noise cut (was .5 / x2.4) so the loss boundary is lumpy + fibre-streaked, not confetti; detached islands under 70 px dropped; soft fade skirt (thinned ink drawn into fibre fingers) around every loss | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `vhs_engine.LOGO_CHROMA_MIN / LOGO_LIFT_CR / LOGO_LIFT_MAX` | .30 / 3.0 / .62 | `spine_logo_fix`: a COLOURED shaded logo that is too close to a dark spine (Factorio's orange 3D letters) is lifted by exposure (hue + shaded sides kept) to a 3:1 target, ceiling .62 mean luminance; it used to be moved to a flat cream tone (washed pastel) | nothing |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.PAPER_FIBRE / PAPER_FIBRE_LF / EDGE_LIP / EDGE_LIP_S` | 8 / 3.2 / .085 / 1.3 | exposed board under every decal that shows paper (`_fill`, `fray`): felted fibre texture + slow cloud; thin darker lip where the ink film ends | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.REMNANT_T / REMNANT_W / REMNANT_R / REMNANT_A / EDGEWEAR_ISLAND_EDGE` | .42 / .30 / 6 / .62 / 10 | `edgewear`: leftover-ink streaks pulled along the fibres inside an edge loss (never dots); detached loss pieces must touch the sheet edge (10 px) or be big | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `vhs_engine.EXTENT_HP` | 12 | `_logo_extent_box`: the paint-out box reaches the WHOLE logo asset (emblem + word) over any ground whose high-pass detail is under this (a smooth gradient / starry sky is fine, not only flat grounds); fixes Celeste's mountain left behind and double printed | nothing |
| 2026-11-21 | engine constants (no caller flag) | `vhs_engine.SEAM_MIN / SEAM_MAX / SEAM_TOL` | .015 / .22 / .14 | `spine_match`: the re-inked spine ground is nudged onto the colour of the band that kept its print colour (no hard rectangle round the title: Hotline Miami); letters untouched | nothing |
| 2026-11-21 | engine behaviour (no new flag) | grindhouse spine = family inks | | `grindhouse` joins the families whose spine is never re-inked through the face colourway (`spine_match` 'contrast'): the spot-colour slab + dark type as drawn (Sekiro's cream spine with a white title was the face's colourway applied to a spine drawn in other inks) | nothing; `style.spine_match = 'match'` still forces the old re-ink |
| 2026-11-21 | engine behaviour (no new flag) | coloured logos on near-tone spines | | `spine_logo_fix`: a coloured logo within 1.4:1 of a mid-dark ground (Baldur's Gate bronze) is exposed up with its hue, not flooded to near-black | nothing |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.EDGE_LONG_P / CORNER_LOSS_P / CORNER_R` | .22 / .35 / (20, 46) | `edgewear` variety: chance of a long gentle run along a whole edge; chance of a fibre-fringed corner loss (scaled by severity) and its radius range in px | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.RESIDUE_EDGE_S / RESIDUE_EDGE_K / RESIDUE_SCRAP_DARK` | 1.7 / 2.0 / .35 | `residue` (sticker ghost): softer outline (was a hard disc), cream scraps kept at 35 % strength on dark inks | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `vhs_engine.EXPOSED_TEX`; `wear_decals.EXPOSED_FIBRE`, `EXPOSED_DIRT`, `EXPOSED_REMNANT`, `EXPOSED_REMNANT_R` | True; 2.0; .07; .5; 9 | owner B2: ONE exposed-paper texture for every layer. Base edge fade, crease lines, torn holes and corner tips now carry the felted fibre grain, dirt / yellow patches (many shades of white) and leftover-ink streaks of `edgewear`. `EXPOSED_TEX=False` = old flat paper (A/B). Changes every worn render (rebaselined) | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.INKSHIFT`, `INKSHIFT_R/LOSS/WARP/POOL/BLEED/T/EDGE` | 1; 26 px; .42; 3 px; .20; .5; .56; .05 | ink-shift layer (owner's 3rd edge tier): between the intact print and bare paper the ink is thinned unevenly in soft mottled patches with defined uneven edges, slid and bled sideways, pooled darker at the patch rim; patchy along the edge, capped so a black stays black. `INKSHIFT=0` off. Runs only when the profile has edge wear | nothing; dev tuning only |
| 2026-11-21 | engine constants (no caller flag) | `vhs_engine.FLAT_SHARE_T`, `ENGRAVE_FLAT_W` | .45; .25 | AD lean, a dice roll not a ban: when one colour covers more than 45 % of the picture the `engrave` art look's draw weight is x.25 (about 0.6 % of such covers instead of 2.5 %); also scales the gigposter family's engrave weight. `flat_share(art)` is the factor | nothing |
| 2026-11-21 | engine constant (no caller flag) | `vhs_engine.DOT_SPINE_PLATE` | 0 | dotmatrix spine: opacity of the dark plate behind the spine title (was .78). Owner B1: the crisp cream letters read fine over the dots | nothing |
| 2026-11-22 | result field (`--options --for-job` -> `facts.models.roles`) | `facts.models.roles` | always present | ADDITIVE (the old keys `depth`, `cutout`, `cutout_best`, `fill_lama`, `fill_migan`, `fill_in_use` are unchanged). Generated from `Scipts/model_registry.py`: `{role: {candidates: [{key, file, installed, rank, size_mb}] best first, in_use, fallback}}` for roles `fill`, `cutout`, `depth`, `faces`, `text`. `installed` = the file is there AND its runtime is (onnxruntime for most; OpenCV-only models need just the file). `in_use` is set for `fill` today (the model the next render would use); `fallback` = what the engine does with no model of that role | may show a model picker per role from `candidates` and grey out the uninstalled; nothing breaks if it ignores the field |
| 2026-11-21 | style field | `wear_kinds` (list; STYLE_SCHEMA Wear / advanced, multi) | `null` | Pin WHICH damage kinds the cover gets (`fray edgewear creases scratches residue ring tide strip sharpie chips`; unknown names ignored). `null` = the art director draws them (kind_bias by family + cover tone). Severity stays the cover's own; a sleeved profile (`mint`, `sealed`) still carries NONE | expose as an advanced multi-select; `style.wear_kinds` in the job or `pool.lock` |
| 2026-11-21 | style field | `wear_bias` (bool; STYLE_SCHEMA Wear / advanced) | `null` (= on) | `false` = the art director's say in the wear is off: kinds are drawn from the flat base weights (the 'random' pipeline). `null` / `true` = `kind_bias` table. Replaces the module switch as the per-cover control (`wear_decals.WEAR_BIAS` stays the global A/B switch) | advanced toggle 'Art director picks damage' |
| 2026-11-21 | engine constant (no caller flag) | `vhs_engine.MATCH_ENERGY` | .30 | `logo_title_box` (where the game's logo sits on the capsule): a candidate window must hold >= this share of the logo template's mean edge energy (0 = old behaviour). Fixes phantom matches over flat grounds (Cuphead: .84 on empty yellow put a title box at the top, the art look then printed a ghost title; Undertale had one on black). Side effect: Sekiro's real title is now found | nothing; dev only |
| 2026-11-21 | env switch | `VHS_FILL_GRAIN` | `1` | `0` = do not match the picture's film grain inside a painted-out title (A/B). On: the robust (MAD) high-pass noise of the ring round the hole is measured and the shortfall added inside the fill (`vhs_models.FILL_GRAIN_K` .5, `FILL_GRAIN_MAX` 5 levels); title-fill cache key now `calm9` + these values | nothing; dev / A-B only |
| 2026-11-21 | engine constant (no caller flag) | `wear_decals.WEAR_BIAS` (+ tables `KIND_BIAS_FAMILY`, `KIND_BIAS_TONE`, `LIGHT_LUM`, `DARK_LUM`) | True | Art-director say in the wear: per family and per cover tone, multipliers on the decal-kind weights (grindhouse creases / scratches, horror stains, kids clean, rental ghosts, light covers lean on creases / rings / ghosts). `False` = old flat weights. Printed in WEAR-MAP.md | nothing; a future `style.wear_kinds` could pin kinds (NEEDS OWNER) |
| 2026-11-21 | engine constants (no caller flag) | `wear_decals.EDGE_SOFT`, `EDGEWEAR_SOFT`, `BITE_FIBRE`, `BITE_SOFT`; `vhs_engine.EDGE_STIP_S/K`, `TEAR_JIT`, `CORNER_JIT`, `SPECK_S/W` | .07 / .07 / 16 / 3.5; 1.5 / 2.4; 2.6; 11; 1.7 / .10 | owner B1 (Hades bottom edge: left real, right hard / pixel-stepped): antialiased ink/paper boundary, bigger softer fleck map, fibrous torn rim, corner-loss noise at 1.8 px not .9, spine-cap / rim wear thresholds softened (black pixel confetti on spine ends) | nothing; dev tuning only |
| 2026-11-20 | engine behaviour (no new flag) | sun fade softened: `FADE_LIFT` [.40,.37,.33], `FADE_WARM` [.09,.02,-.25] (were [.50,.46,.41] / [.12,.03,-.34]) | unchanged | applies where the profile's `fade` > 0 (sunned strongest) | nothing |
| 2026-11-20 | engine behaviour (no new flag) | worn edges fade and fray: `wear_decals.edge_grade` / `edge_fields`, constants `EDGE_*`; used by the base edge layer, `edgewear` and the old tear; new generated inventory `Docs/guides/VARIABLES-REGISTRY.md` (`Scipts/make_variable_registry.py`) | unchanged | applies wherever the profile's `edge` > 0 | nothing; every tunable is listed in the registry |
| 2026-11-20 | engine behaviour (no new flag) | `wear_decals.WEIGHTS`: `peel`, `lift`, `nibble` BLOCKED (weight 0, still run when forced); new kinds `edgewear` (more of the base edge wear) and `creases` (extra ink-cracked creases via the engine's own `crease()`, passed in `apply(..., hooks=)`); decal whites matched to the base edge wear (`_soft`, grain, mottle); kinds per cover 0-4 | unchanged (rental / sunned / basement) | same pool, same `dmg` gate | nothing; kind list = `wear_decals.KINDS` |
| 2026-11-17 | engine behaviour (no new flag yet) | shared damage decals `Scipts/wear_decals.py`: kinds `fray` (real scanned-sleeve plate wear, `Resources/wear/plate_a|b.png`), `scratches`, `peel` (edge delamination from REAL torn-edge profiles, `Resources/wear/tears.npz` + `card_tex.png`), `nibble` (many small real-torn edge bites), `lift` (corner delamination; alias `dogear`, the fold was retired), `residue` (sticker-shaped ghost, `Resources/wear/ghosts`), `ring`, `tide`, `strip` (magnetic anti-theft strip, `Resources/wear/antitheft.png`), rare `sharpie`; `chips` is a legacy alias of `fray`; opaque decals are placed in the calmest spot (off faces / titles); the plate PNGs ship with the product (generated by `make_wear_plates.py`) | on for rental / sunned / basement (nearmint: faint scratches only; sealed / mint: none) | one pool for every family; 0-5 kinds per cover from the profile's `dmg` x wear | nothing yet. Planned (W5): a `damage` pool / control to steer kinds; kinds list = `wear_decals.KINDS` |
| 2026-11-17 | job result field | `used.wear` = `{profile, wear, dmg, s, kinds[], forced, where{kind: placement}}` | always present | which wear profile / strength and which shared damage decals the cover got and where (kinds empty = sleeved or none drawn) | show / log it for tuning; nothing to send. Map of every wear effect: `Docs/guides/WEAR-MAP.md` |
| 2026-11-17 | style / job value | `profile` gained `nearmint` (now `mint nearmint rental sunned basement sealed`) | art director picks it | unsleeved but near-perfect copy: crisp factory edge, only a faint soft corner / hairline crease. `sealed` and `mint` (both in plastic) now carry NO damage at all (no creases, scuffs, specks, grime, edge loss, whatever the `wear` amount). Pristine preset = ~50 % sleeved + ~50 % `nearmint`; it never draws rental / sunned damage | none if the profile list is read from `--options` (`profiles`); a hard-coded list needs `nearmint`. The `wear` slider still scales how faint |
| 2026-11-16 | job field | `fill_model` | unset = `auto` | title paint-out model `auto` / `lama` / `migan` | optional; default is right |
| 2026-11-16 | env | `VHS_FILLMODEL` | `auto` | same as `fill_model`, dev / A-B | none |
| 2026-11-16 | model | `lama_fp32.onnx` (208 MB) | optional download | big-hole title fill (LaMa) | add to the "extra models" download package (`MODELS-HANDOFF.md`) |
| 2026-11-16 | options output | `for_job.facts.models` gained `cutout_best`, `fill_lama`, `fill_migan`, `fill_in_use` | n/a | what model files are live | grey out / explain by these |
| v3 rounds 1-12 | all | see the sections below (CLI `--options --for-job`, `used.fallbacks`, `job.controls`, `cutout_model`, `style.art_source`, 32 controls, env switches, `pixelart` family) | | | wire `controls` + `for_job` + `job.controls` (`Docs/Issues.md` P1) |

## 1. Sidecar CLI (`vhs_sidecar.exe`, or `python Scipts/vhs_sidecar.py`)
No network, no console window, no Python needed when frozen. `--result PATH` also writes the output atomically to a file (a Lua caller that cannot capture stdout reads it).

| Command | Does |
|---|---|
| `--version` | prints `3.0.0` (the plugin stores it) |
| `--options [--result o.json]` | JSON: families, profiles, labels, frames, spines, bands, grounds, stripes, wrap_modes, emblems, size, spine_styles, grades, lockups, emblem_srcs, layouts, logo_modes, art_sources, family_weights, `schema` (STYLE_SCHEMA, measured per family), `controls` (v3 player controls + `by_family` + `cutout_best_installed`), `presets` |
| `--options --for-job job.json` | the same plus `for_job`: what THIS game can do, no rendering, a few hundred ms. Per control `{available, reason, values:{v:{available, reason}}}`, per family a reason string when it does not suit the picture, and `facts` (assets present, store data present, models present). The UI greys out by this and never guesses |
| `--presets` | contents of `Resources/presets.json` (old UI presets) |
| `--job job.json [--result r.json]` | one job; result on stdout (+ file). Exit 0 on ok, 1 on a failed job |
| `--batch jobs.json --result r.json [--progress p.json] [--workers N]` | many jobs in a process pool. `jobs.json` = `[job, ...]`, `results.json` = `[result, ...]` in job order. `p.json` = `{"done":n,"total":N}` rewritten after every job (poll it). Workers: default `min(cpu-1, 6)`, 1 for fewer than 3 jobs, `--workers 1` = serial. Stdout: `{"done","failed"}` |
| `--serve` | JSON-lines on stdin (one job per line), one result line per job on stdout; first line `{"ready":true,"version":..}`; ends on EOF or `{"cmd":"quit"}` |
| (no known flag) | prints the docstring, exit 2 |

The plugin's backend (`Plugin-Ready/vhs_cover.lua`) uses `--batch ... --result ... --progress ...`; the plugin UI reads `--options`. The plugin does NOT yet read `controls` / `for_job` or send `job.controls` (it reads `schema`); that is the main wiring left for the plugin agent.

## 2. Job (input)
```
{ "id": "<echoed back>", "capsule": "C:/x/capsule.jpg", "out": "C:/x/out.png",
  "meta": { title, subtitle, dev, publisher, year, tags[], all_tags[], badge, slogan, rating, score "89|CRITIC SCORE", catno, runtime, emblem, appid },
  "seed": 123,                       // default = meta.appid; same inputs + seed = same pixels
  "assets": { hero, logo, icon, studio_avatar, studio_logo, depth },   // file paths, all optional
  "scan": { "title": [[x0,y0,x1,y1], ...] },   // optional baked-title boxes, 0..1 of the capsule; the engine finds them itself when absent
  "style": "auto" | { ...Style fields, partial is fine },
  "pool": { families[], profiles[], wear[lo,hi], band, busy, labels[], labels_max, frames[], lock{} },   // steers the art director
  "controls": { "<control id>": value, ... },  // v3 player controls (section 4); explicit style / pool entries win over controls
  "meta_use": ["title","developer",...],       // which store data may be printed; omitted = all
  "cutout_model": "standard" | "best",         // normally set through controls.cutout_quality
  "fill_model": "auto" | "lama" | "migan",     // title paint-out model; unset = auto (LaMa when installed, else MI-GAN)
  "variants": 12 }                              // N covers, seeds seed..seed+N-1, outputs out_v1.png ...
```
Rules: the cover is made from the capsule; `assets.hero` is used only when `style.art_source = "hero"`. A supplied logo is the title unless `style.logo_title = false`. A family named in `style.family` (or a one-entry `pool.families`) is ALWAYS printed as itself (`pin`): the engine never swaps it; where it cannot honour it, it says so in `used.fallbacks`. The capsule is resized to 600x900 when it is another size.

### Style fields (`style`)
Generated from `STYLE_SCHEMA` (`python Scipts/dev/engine_map.py`; `--options` -> `schema` is the machine-readable truth, with the measured per-family reach). `profile`: sealed / mint = in plastic, never damaged. `wear` default 1.3, control range .3-2.5. `families` = the families a field changes (`*` = all).

<!-- generated:style -->
| field | group | kind | values | default | families | control label |
|---|---|---|---|---|---|---|
| `family` | Layout | multi | families |  | * | Cover types |
| `cutout` | Layout | choice | none face spine |  | * | Tape cutout |
| `mirror` | Layout | bool | True False |  | bars grid80 ribbon sunset | Mirror layout |
| `layout` | Layout | choice | frame full |  | grid80 ribbon sunset | Artwork presence |
| `band` | Layout | choice | tape bleed |  | poster | Poster artwork |
| `round_window` | Layout | bool | True False |  | rental | Rounded picture window |
| `motif` | Layout | choice | numeral fan ring |  | sleeve | Sleeve motif |
| `grind_fx` | Artwork | choice | faint light standard heavy |  | grindhouse | Screen strength |
| `pixel_size` | Layout | choice | fine small medium large huge |  | pixelart | Pixel size |
| `pixel_palette` | Layout | choice | art pico8 c64 gameboy |  | pixelart | Pixel palette |
| `frame` | Layout | choice | black cream |  | atari cutposter dotmatrix frostlabel layered noirpanel poster | Border colour |
| `frame_style` | Layout | choice | gold double rounded ornate none |  | collector | Picture frame |
| `wrap_mode` | Layout | choice | overlay extend |  | wrap | Picture across the spine |
| `strip` | Layout | choice | none dark tint paper |  | overprint | Title strip |
| `spine_style` | Spine | choice | black art glass |  | collector | Spine colour |
| `spine_hue` | Spine | choice | deep soft sky |  | collector colorspine | Spine colour from the artwork |
| `spine_thumb` | Spine | bool | True False |  | collector | Thumbnail on spine |
| `emblem_src` | Spine | choice | auto icon subject monogram |  | collector noir overprint paperprint tsrposter | Spine emblem |
| `spine` | Spine | choice | classic mono tint bone stripe |  | poster | Spine design |
| `spine_match` | Spine | choice | match contrast |  | * | Spine colours |
| `logo_title` | Title | bool | True False |  | arcs atari bars brandblock cutposter pixelart frostlabel grid80 layered memphis overprint poster ribbon sleeve sunset budget collector colorspine noir paperprint rental | Title |
| `logo_mode` | Title | choice | auto orig mono accent duo |  | atari collector colorspine cutposter layered noirpanel rental | Logo colours |
| `lockup` | Title | choice | plain tagline studio plate |  | collector | Print around the logo |
| `grade` | Artwork | choice | natural film dusk matte vivid |  | collector | Artwork grade |
| `art_fx` | Artwork | choice | none gradmap posterize riso pop stencil engrave comic |  | arcs atari bars budget collector colorspine cutposter dotmatrix euro frostlabel gigposter grid80 horror kids layered memphis noir noirpanel obi overprint paperback paperprint poster rental retro ribbon tsrposter typecard wrap | Printed-art look |
| `art_source` | Artwork | choice | capsule hero | capsule | arcs atari bars brandblock budget collector colorspine cutposter gigposter grid80 layered memphis noir noirpanel overprint paperprint rental ribbon sleeve sunset tsrposter typecard | Artwork source |
| `ground` | Colour | choice | grounds |  | rental ribbon sleeve tsrposter | Background |
| `stripes` | Colour | choice | stripes |  | arcs ribbon sleeve sunset | Stripe colours |
| `accent` | Colour | color | None |  | bars brandblock collector colorspine grid80 paperprint | Accent colour |
| `profile` | Wear | multi | profiles |  | * | Wear style |
| `wear` | Wear | range | 0.3 2.5 |  | * | Wear amount |
| `tear` | Wear | bool | True False |  | * | Allow torn edges |
| `wear_kinds` | Wear | multi | fray edgewear creases scratches residue ring tide strip sharpie chips |  | * | Damage kinds |
| `wear_bias` | Wear | bool | True False |  | * | Art director picks damage |
| `labels` | Print | multi | rental burst new rating emblem score tape |  | * | Stickers / marks |
| `labels_max` | Print | range | 0 5 |  | * | Sticker count |
| `busy` | Print | range | 0 1 |  | * | Busy-ness |
| `meta_use` | Data | multi | title subtitle developer publisher year tags rating score badge tagline runtime |  | * | Use store data |
| `invert` | Layout | bool | True False |  | bars | Inverted bars |
| `serif` | Layout | bool | True False |  | wrap | Serif title |
| `grid` | Layout | bool | True False |  | ribbon | Graph-paper grid |
| `duo` | Title | bool | True False |  | budget | Two-colour wordmark |

Style fields with no schema row (no option list; set by the job, a preset or the art director), with their defaults: `pin` = `False`, `corners` = `None`, `board` = `False`, `spine_tone` = `0.34`, `overprint_layout` = `None`, `studio_style` = `None`, `allowed` = `()`, `read_down` = `True`, `depth_fx` = `None`.
<!-- /generated:style -->
Families (34): grindhouse poster budget retro euro kids horror obi wrap ribbon bars grid80 sunset layered cutposter atari frostlabel noirpanel dotmatrix pixelart collector rental colorspine noir sleeve paperprint overprint tsrposter memphis brandblock arcs gigposter paperback typecard.

## 3. Result (output)
`{"id","ok":true,"out","ms","style":{...style actually used...},"used":{...},"lint":[...]}` or `{"id","ok":false,"error","trace"}`.
`used`: `given` (which assets were supplied), `family`, `family_requested`, `family_swapped`, `logo` (`real` / `typeset` / `not supplied`), `logo_panels`, `hero` (`real` / `capsule` / `not chosen` / `not supplied`), `emblem`, `subject` (`depth` / `hq` / `saliency` / `partial` / `none`), `assets_present`, and **`fallbacks`** (which models are installed is in `--options --for-job` -> `for_job.facts.models`) = `[{what, asked, did, why}]`= `[{what, asked, did, why}]`: every place the engine could not do what was asked. Show these to the user; nothing is silent. `lint` = what the layout lint found (`[]` = clean).

## 4. Player controls (`controls.py`, 32 controls; `job.controls = {id: value}`)
One control = one difference a person can see; each maps to engine fields (the `replaces` column) or `pool.x` / `job.x`. `--options` -> `controls.by_family` says which controls and values do anything on which family; `for_job` says what this game can do.

| Group | Control id (kind) -> replaces |
|---|---|
| Cover | `cover_type` (family: one type, a group, or any) -> family; `variety` (director / flat = even odds) -> pool.curve |
| Condition | `condition` (preset: pristine average poor) -> pool band; `wear_amount` (range .3-2.5) -> wear |
| Stickers | `crowding` (preset: clean balanced ...); `sticker_count` (range 0-5); `stickers` (multi of rental burst new rating emblem score tape) |
| Title | `title` (logo / text) -> logo_title; `logo_colour` (original one accent two) -> logo_mode; `print_around_logo` (plain tagline studio plate) -> lockup |
| Artwork | `artwork_source` (capsule / hero) -> art_source; `artwork_look` (plain gradmap posterize riso pop ...) -> art_fx; `colour_grade` -> grade; `cutout_quality` (standard / best; only cutposter atari layered noirpanel) -> job.cutout_model; `grind_strength` (faint light standard heavy) -> grind_fx |
| Layout | `picture_size` (inset full round) -> band / layout / round_window / wrap_mode; `picture_strip` -> strip; `design` (numeral fan ring) -> motif; `pixel_size`; `pixel_palette`; `border` (black cream) -> frame; `picture_frame` (gold double rounded ornate none) -> frame_style; `tape_notch` (none face spine) -> cutout; `flip` -> mirror |
| Spine | `spine` (follow contrast dark artwork frosted ...) -> spine_style / spine; `spine_hue` (deep soft sky); `spine_picture` -> spine_thumb; `spine_emblem` (auto icon character letter) -> emblem_src |
| Colours | `background` -> ground; `stripes`; `accent` (colour) |
| Data | `data` (multi: which store data may be printed) -> job.meta_use |

## 5. Environment switches
Engine behaviour (all optional; defaults shown):
| Variable | Default | Effect |
|---|---|---|
| `VHS_FILLMODEL` | `auto` | title paint-out model: `auto` = LaMa when `Models/lama_fp32.onnx` is installed, else MI-GAN; `lama` / `migan` force one. A job's `fill_model` overrides |
| `VHS_CUTOUT` | `standard` | `best` = optional BiRefNet cut-out (about 10-13 s extra per cover); a job's `cutout_model` overrides |
| `VHS_DEPTHMODEL` | `1` | `0` = do not use `Models/depth_anything_v2_small_q.onnx` even when present (A/B) |
| `VHS_INPAINT` | `1` | `0` = never paint baked titles out (family swap / crop fallback only) |
| `VHS_SUBJECT` | `1` | `0` = no subject (cut-out) model steering crops |
| `VHS_FOCUS` | `1` | `0` = lint only, no face / title avoidance (A/B) |
| `VHS_TITLE_DETECT` | `1` | `0` = do not find baked titles in-engine (a job's `scan.title` still works) |
| `VHS_RENTAL_STICKER` | `1` | `0` = no peeling rental sticker |
| `VHS_EXACT_BLEED` / `VHS_EXACT_TEX` | `.35` / `1.0` | how much of the art look's colour / texture reaches a baked title whose exact glyph mask is known |
| `VHS_EXACT_SOFT` / `VHS_EXACT_KEEP` | `.6` / `1.0` | feather (px) and keep strength of that exact mask |
| `VHS_STENCIL_LOCAL` | `.4` | share of the stencil look's tone judged locally (0 = old global thresholds) |
Locations / performance: `VHS_RES_DIR` (resources: studios, presets.json, taglines), `VHS_ASSET_DIR` (steam mark, glyphs), `VHS_FONT_DIR` (fonts), `VHS_MODELS` (model folder, default `Models/`), `VHS_MODELS_THREADS` (default `min(4, cpus)`; fixed for determinism), `VHS_MODELS_CACHE` (title-fill cache dir, default `%TEMP%/vhs_models_cache`; `0` disables; 14-day prune, 600 entries), `VHS_SCAN_CACHE` (baked-title box cache).
Dev / test only: `VHS_LINT_FAMILY` (force one family corpus-wide), `VHS_LINT_LABELS`, `VHS_OCRSCAN=1` (feed the RapidOCR cache instead of the in-engine detector), `VHS_DEPTH=1` (bench uses cached depth maps), `VHS_DELIVERY_DIR` (where `make_delivery.py` / `make_preview_cards.py` write), `SGDB_API_KEY` / `SGDB_KEY` (SteamGridDB, corpus fetch scripts only).
Cache note: the title paint-out is cached on disk; a change to fill code must bump the key in `vhs_models._with_cache` or the old result shows.

## 6. Models (`Models/`, git-ignored; every one is optional except where noted: a missing model is a `fallbacks` note, never a crash)
| File | Size | Used for | Shipped |
|---|---|---|---|
| `face_detection_yunet_2023mar.onnx` | 0.23 MB | faces (avoid covering them, protect in crops) | yes |
| `text_det_ppocrv4.onnx` | 4.7 MB | baked-title boxes and glyph mask | yes |
| `migan_pipeline_v2.onnx` | 28 MB | painting a baked title out (MI-GAN) | yes |
| `u2netp.onnx` | 4.6 MB | standard subject cut-out | yes |
| `depth_anything_v2_small_q.onnx` | 27 MB | whole-figure cut-out and layering (`used.subject = depth`) | optional; the exe build must copy it (`build_sidecar.ps1`); int8 loading in the frozen build is untested |
| `lama_fp32.onnx` | 208 MB | big-hole title paint-out (LaMa); `used` / `for_job.facts.models.fill_in_use` = `lama`; absent = MI-GAN | optional download |
| `birefnet_lite_fp16.onnx` | 115 MB | best cut-out (`cutout_quality = best`, `used.subject = hq`); not always better (loses Hades' legs under the title) | optional download; absent = a note and the standard path |
`Models/README.md` has sources; rejected candidates are in `Models/_candidates/` and `Docs/research/MODELS-TRIED-AND-DELETED.md`.

## 7. Developer tools (`Scipts/`, run from the project root)
| Tool | Use |
|---|---|
| `dev/lab.py render / why / ab / sweep / parity / consts / docs / tools` | the one dev command: one cover, the per-stage trace (`why`), an A-B of a constant (`--set module.NAME=A,B`), regenerate the docs made from code (`docs`, `--check`), and `tools [filter]`: every script below grouped by purpose with its one-line docstring |
| `full_sheet.py out.jpg seed Game[:family[:opt=val]] ...` | full-size sheet (new8 corpus keys like `HollowKnight`); the daily driver |
| `stress_sheet.py <seed>` | 42 games, auto family -> `Docs/Reviews/v3-round8/stress/`; prints `ERRORS []` |
| `spine_sheet.py out.jpg seed Game[@seed][:family]` / `family_sweep.py <seed>` / `family_sheet.py` / `title_zoom.py` | spines, every family x games, one family, title close-ups |
| `review_sheet.py items.json out.jpg --cols N --scale S` | contact sheet from an items file (`src` = ref corp new ...) |
| `rebaseline.py` / `rebaseline.py --check` | save parity baselines after a deliberate look change / verify (run `--check` ALONE; it prints `PARITY OK`; tolerance 1) |
| `decal_sheet.py out.jpg [Game] [seed]` | every damage decal forced alone on one cover, plus a random combination (`vhs_engine.tune('FORCE_DAMAGE', [kinds])` is the dev switch) |
| `decal_close.py out.jpg KIND [Game:seed ...]` | closeups of one forced damage kind cropped around where it landed (reads `wear_decals.LAST['where']`) |
| `tide_spine_ab.py out.jpg [Game] [N]` | the same cover with the tide forced, three spine strengths side by side (OLD / NOW / NONE); tunes `wear_decals.TIDE_SPINE` |
| `fade_regress.py out.tsv PROFILE WEAR PART NPARTS [seeds]` | corpus regression: same design wear off vs on; colour shift, luminance, title-band contrast, worst title rect (tunes `FADE_COOL_KEEP`, `FADE_*`) |
| `wear_ab.py out PROFILE WEAR N [Games]` | same art direction rendered wear off vs on, two sheets to flip between |
| `wear_lab.py out.jpg BAND N [Game ...]` | N covers drawn by the art director from a wear preset band (`pristine` / `average` / `poor` / `none`), each labelled with the profile and wear it drew |
| `bench.py [--only IDS] [--seed-offset N] [--profile] [--save] [--compare DIR] [--tol T] [--workers N]` | timing and parity |
| `lintrun.py [--only IDS] [--variants N] [--seed-offset N] [--focus 0] [--labels] [--no-scan] [--ocr] [--show N] [--workers N]` | layout lint over the corpus |
| `preview.py`, `make_preview_cards.py`, `make_option_cards.py`, `make_data_table.py`, `make_api_doc.py`, `make_delivery.py` | preview cards and the delivery bundle (v2: not yet refreshed for v3) |
| `build_sidecar.ps1` then `exe_parity.py [--exe PATH --n N]` | freeze the exe, then prove 0 px diff against Python (`EXE PARITY OK`); only on the owner's go |
| `new8.py`, `sgdb_assets.py`, `ref55.py`, `fetch_ref55.py`, `game_assets.py` | fetch corpus capsules / heroes / logos (needs `SGDB_API_KEY`) |
| `artscan.py --cache` | write baked-title scans `Docs/Corpus/scan/<id>.json` (corpus only) |
| `steam_meta.py` (and `Plugin-Ready/steamMeta.ts`, kept in step) | Steam store data -> job `meta` |

## 8. The "Fable go-between" (v2) check
Checked 2026-11-16: the plugin reaches the engine only through the sidecar CLI above (`--version`, `--options`, `--batch`/`--job`); the v3 additions (`--options --for-job`, `used.fallbacks`, `job.controls`, `job.cutout_model`, `job.meta_use`, `style.art_source`) were added by Fable in v3 rounds 1-4 (see the FableLog). The Fable log is `Docs/guides/FableLog-v3-rounds1-4.txt` (rounds 3-4 text). It says of the control model: "The plugin does not use this yet", and that the plugin edits from round 1 are uncommitted in the plugin repo. Plugin source (`frontend/stylizer.ts`, `backend/vhs.lua`, checked 2026-11-16): it runs `--options`, builds its UI from `schema` + `presets`, sends `{pool, style}` jobs and shows `used.fallbacks`. It does not read the `controls` catalogue or `for_job`, and never sends `job.controls`, `job.cutout_model` or `style.art_source`, so its panel can offer options a given cover cannot honour.
Open plugin work (`Docs/Issues.md` P1): wire `controls` + `for_job` + `job.controls`, the optional-model download / "Best (slow)" switch, a `pixelart` preview card, the Delivery refresh. Preview cards wait until v3 is declared packed (owner).

### facts.models.roles (2026-11-22)

Generated from the model registry (`Scipts/model_registry.py`). Per role the candidates are listed best first; `auto` uses the highest-ranked INSTALLED one; the registry's resolver (`model_registry.resolve`) would make a named-but-missing candidate fall back to auto and report it, but that rule is NOT active yet: `fill_model()` keeps its historic behaviour until the owner and the plugin agent agree to the change (codebase-pass 2b, proposed). Existing per-role switches are unchanged: fill `job.fill_model` / `VHS_FILLMODEL`; cut-out `job.cutout_model` / `VHS_CUTOUT` / `VHS_SUBJECT`; depth `VHS_DEPTHMODEL`; title detect `VHS_TITLE_DETECT`.

### Control: invented_marks (2026-11-28)
Kind: bool control, target `pool.claims` (also accepted directly in a job's `pool`). Default: off.
- Off: `CLAIM_LABELS` = price, lowprice, seal, banner, stamp, holo are removed from the AD's sticker draw (after the draw, so no other die moves). The owner's rule: only marks the Steam data supports are drawn by default; the rest is opt-in flavour.
- On, or the label named in `pool.labels`: the AD may draw them as before.
- Laurel (not a claim label) has its own rule: `labels.true_award`: GAME OF THE YEAR only if the title says so, CRITICS' CHOICE at critic score >= 80, PLAYERS' CHOICE at user score >= 90 %, else none.
