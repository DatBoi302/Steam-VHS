# Changes since the v1.0.0 hand-off (2026-10-22) -> v2.0.0 (2026-11-05)

For the plugin agent: what is new, changed or different, flag by flag. Nothing was removed from the protocol: **v1 jobs keep working**, but the covers they produce look different (see "Pixels").

## Version
`--version` -> `2.0.0` (was `1.0.0`). Use it as a cache-buster for stored covers.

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
