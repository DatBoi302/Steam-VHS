# Changes since the v1.0.0 hand-off (2026-10-22) -> v2.0.3 (2026-11-06)

## v2.0.2 -> v2.0.3 (2026-11-06): second follow-up round
**No pixel change** for existing jobs (parity 0 diff). Details: `ANSWERS-2026-11-06.md`, round 2.
- **A one-entry `pool.families` now pins the family** (it used to be swapped for a title-safe family on ~30 % of capsules with a baked title: 3 of 10 per own-title family). A group pool swaps only inside the group. All-zero weights on a pinned / one-entry family no longer raise.
- **Result `used.family`** = the family actually printed; `family_requested`, `family_swapped` added.
- **Schema:** `frame_style` (collector) added (it was promised in 2.0.2 and missing); `requires` / `needs_assets` / `value_needs` on controls that depend on another control or a picture (measured).
- **Option cards:** 28 options / 100 images now: + `profile tear labels logo_title mirror round_window spine_thumb art_source band frame_style accent` (the plugin's 6 swatches) + `emblem_src=icon` (real game icon).

## v2.0.1 -> v2.0.2 (2026-11-06): answers to the plugin's question list
**No pixel change** (parity: 0 diff against 2.0.1). Protocol unchanged; the result gains `used`. Full reasoning: `ANSWERS-2026-11-06.md`.
- **`style.busy` now works** (it was never read at render time): the sidecar copies it into `pool.busy`.
- **Wear band narrowed by `pool.profiles` / `pool.wear`** instead of ignoring them; `style.profile` / `style.wear` still win over everything.
- **Result `used`**: `given`, `logo` (`real` / `typeset` / `not supplied`, `logo_panels`), `hero` (`real` / `capsule` / `not supplied`), `emblem`, `family`.
- **Schema rebuilt from measurement**: real family ids per control (`logo_title` was `graphic`), `labels_max` 0..5, new controls `art_fx`, `frame`, `frame_style`, `spine_hue`, `wrap_mode`, `strip` (+ advanced `invert serif grid duo`), each entry has `label` (short) / `hint` / `value_labels` / `tier`.
- `accent` as one RGB no longer crashes `brandblock`.
- New: `docs/DATA-PER-FAMILY.md`, `preview-cards/options/` + `options-manifest.json`.


## v2.0.0 -> v2.0.1 (2026-11-06): spine / face colour fix
No protocol change (same flags, same job / result JSON, same `--options`). **Pixels change**: stored v2.0.0 covers will not reproduce; use `--version` as the cache-buster.
- **Sun-fade is one field now.** It used to add a hard +30 % step at the seam (spine fades more than face) and shield only the detailed picture, so flat grounds and the spine browned while the picture kept its colour (visible on Bars, Arcs, Grid80, Memphis, Budget, Typecard, Overprint ...). Now ink *lift* is near-neutral and a *colour drift* (warm cast, slight desaturation) applies equally to picture, grounds and spine.
- **Spine ground = the face's dominant design colour** (`dom_ground`) for families that do not register one: Bars / Memphis / Gigposter / Retro had read a mix of picture pixels from the edge strips (grey-lavender spine beside a black face); Arcs / Brandblock found nothing. A spine whose own ground is chromatic (Arcs' brown) is re-inked too, unless the face wears that colour (Brandblock's yellow frame).

For the plugin agent: what is new, changed or different, flag by flag. Nothing was removed from the protocol: **v1 jobs keep working**, but the covers they produce look different (see "Pixels").

## Version
`--version` -> `2.0.1` (was `1.0.0`). Use it as a cache-buster for stored covers.

## CLI flags
| Flag | v1 | v2 |
|---|---|---|
| `--version`, `--presets`, `--options` | stdout only | **new:** also write the file given by `--result` (a Lua caller that cannot capture stdout reads the file) |
| `--options` | families, values, schema (24 controls) | **new keys** `presets` (wear / busy / groups / families catalogue) and `focus`; `schema` has **27** controls; `families` 23 -> **33**; `profiles` + `sealed` |
| `--job`, `--batch`, `--serve`, `--workers`, `--progress` | - | unchanged |

## Job fields
| Field | Status |
|---|---|
| `id`, `capsule`, `out`, `seed`, `meta`, `meta_use`, `assets`, `scan`, `style`, `variants` | unchanged |
| `pool.families`, `pool.profiles`, `pool.wear`, `pool.labels`, `pool.labels_max`, `pool.frames`, `pool.lock` | unchanged |
| `pool.band` (`pristine` / `average` / `poor`) | **new** - wear-band preset |
| `pool.busy` (number or `[lo, hi]`) | **new** (engine knob existed as `style.busy`; as a pool range it is the Busy-ness preset) |
| `pool.extras_mult` | **new** - scales how many extras a busy level yields |

## Style fields (result `style` echo, `style` pin)
Added: `busy`, `pin` (the caller fixed the family: never swapped for a title-safe one), `spine_match` (`match` / `contrast`), `art_fx`, `cutout` (tape-grab notch: `none` / `face` / `spine`), `depth_fx` (dev-only). All others unchanged. Always read `--options`, never hard-code.

## UI schema (24 -> 27)
New controls: `cutout` (Layout), `busy` (Print, range 0..1), `spine_match` (Spine).

## Families (23 -> 33)
New: `grindhouse`, `layered`, `cutposter`, `atari`, `frostlabel`, `noirpanel`, `dotmatrix`, `gigposter`, `paperback`, `typecard`. Existing families were redesigned in places (Arcs and Sleeve rebuilt; spines colour-match their faces; format-mark glyphs pooled in every family). `family_weights` were rebalanced; do not copy the old table.

## Wear
New profile `sealed` (mint in plastic). Plastic film v3 (rising corners, ribbons, dust) on sealed / mint. Wear bands (preset): see API-REFERENCE section 8.

## Metadata mapping (`steamMeta.ts`)
`split_title` changed in Python (short "Franchise: Name" pairs stay whole - "Kingdom Come: Deliverance"; numbered franchise prefixes with a one-word name are titled by the name - "The Elder Scrolls IV: Oblivion"; edition suffixes dropped). **`plugin-ready/steamMeta.ts` was updated to match and re-verified: 70 cached apps, 0 field mismatches** (`bun run plugin-ready/parity_test.ts`). If you keep your own copy of the old file, replace it.

## Files beside the exe (new requirements)
`assets/` (steam_mark.png + glyphs/) - **required**, the pooled logos; without it the marks silently fall back and covers no longer match the dev engine. `Models/` is **new**: the v1 bundle shipped no models at all. It now holds four ONNX models (YuNet faces, PP-OCR text detector, MI-GAN pipeline for painting out baked titles, U-2-Netp subject cut-out) and the exe bundles onnxruntime. With them the engine finds faces and baked titles itself and keeps stickers, crops and its own typeset title off them (no `scan` input needed). Without the folder it still runs, but those protections silently turn off. Size 129 MB -> ~195 MB on disk (52 -> ~94 MB zipped). `fonts/` and `resources/` as before.

## Pixels and determinism
- Same job, same sidecar version = same pixels (verified: frozen exe vs the Python engine, 24 real jobs, max pixel diff 0, with and without the model cache).
- **v2 renders differ from v1 for the same `appid` seed** (family weights, new families, redesigns). Covers rendered by v1 and stored on disk are still valid pictures, but do not mix v1 and v2 covers in one library if a consistent look matters: re-render (or let the user opt in). Keep the `style` echo plus the `--version` you rendered with.
- A stored `style` replays the same *choices* on v2; it does not reproduce v1 pixels.

## Behaviour worth knowing
- A pinned family never swaps itself: if the capsule has a baked title the engine paints it out (MI-GAN) or crops it away; two capsules (Tetris Effect, Lethal Company) still show their own title behind a pinned own-title family (the paint-out gate rejects them). The art director never pairs them.
- Presets only steer the art director; the user's pinned `style` fields always win.
- `lint` is richer (constraint layer); treat it as logging.
- Stickers use the shipped fonts now (a v1 exe path bug rendered some sticker text in a fallback font - fixed in 2.0.0).
