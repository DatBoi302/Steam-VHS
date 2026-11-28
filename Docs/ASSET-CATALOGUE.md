# Asset catalogue: everything the project has to work with (2026-11-17)
Written after a full survey so an agent never has to guess what exists. Sizes are approximate. Engine inputs are marked ENGINE; everything else is reference. Update this file whenever assets are added or moved (also `Docs/Examples/MOVES.md`).

## Engine inputs (the program reads these)
| path | what | notes |
|---|---|---|
| `Models/` (579 MB) | ONNX: `lama_fp32`, `migan_pipeline_v2`, `u2netp`, `birefnet_lite_fp16`, `depth_anything_v2_small_q`, `face_detection_yunet`, `text_det_ppocrv4`; `_candidates/` | git-ignored; see `guides/MODELS-HANDOFF.md`, `Models/README.md` |
| `Assets/` | `steam_mark.png`; `glyphs/` (31: Dolby, Hi-Fi, Steam lockups, format marks, decorative glyphs + `manifest.json`) | the glyph pool; symbols dedupe in `research/SYMBOL-DUPLICATES.md` |
| `Resources/` | `VHS-overlay_*` (8 colours x 600x900 / 1200x1800 plus A / B), `presets.json`, `taglines.json`, `fonts/` (19 OFL fonts), `studios/` | overlays = the original stripe frames; fonts here are the ONLY fonts the engine may use (system fonts do not ship) |
| `Docs/Corpus/` (384 MB) | test inputs: `new8` (the 8+ review games, keys like `HollowKnight`), `ref55` (55 reference games), `named`, `sgdb`, `capsules`, `cache`, `scan`, `studios`, `gallery`, `gfx`, `mm`, `out`, `ext`, `wrap` | stress / parity sheets read these; do not move |
| `Build/` (485 MB) | `baseline*`: parity baselines (re-saved by `rebaseline.py`); frozen-exe build output | |
| `Delivery/` (207 MB) | the plugin-delivery bundle (still v2) | refresh before handoff |

## Wear and damage references (judge renders against these)
`Docs/Examples/Wear-References/` (README there has the per-file plan): `Real-Worn-Covers` (11), `Wear-Texture-Sheets` (2 screenshots), `Stickers` (sheet + 31 cut PNGs), **`PSD-Extracted`** (real scanned worn sleeve plates + tape shell pieces from the Bort mockup pack: README there). Also `Shrink-Wrap-References/` (game-case plastic photos, the cat on / off pair, plastic case inserts), `BeforeAfter/TextureDemo.gif`.

## Design references (not wear)
| path | what | use |
|---|---|---|
| `Examples/Design-Reference/Tape-Brand-Labels` | 8 real tape brand covers (Polaroid, JVC, Kodak, Hitachi, Dynarec, Philips, AGFA, BASF) | stripe / label layouts, blank-tape looks (collector 'brand' families) |
| `Examples/Design-Reference/Spines` | row of 9 spines | spine layout, hierarchy, stickers on spines |
| `Examples/Design-Reference/Box-Angles` | Roxrite 3/4 view, Panoramic stack, Tomb Breaker mock | the thickness of a sleeve (dog-ear / corner), notch look from the side |
| `Examples/Design-Reference/Mythic-Legendary_Styles` | wood-carved VHS (Akira, Alita) | OWNER IDEA (future): hidden ultra-rare families unlocked by hyper-specific values (e.g. 1000+ hours played); not a current task |
| `Examples/Real-VHS/` | `Real-Sleeves` (8 scans), `Tapes` (10 shell photos + tape-fit overlay), `Cutout-References` (+ owner traces; spec `guides/CUTOUT-SPEC.md`), `Design-Mockups` (31 stock designs, vector templates, 3D mockups, retro art, logos) | real shapes: cut-out notch, tape position; stock designs = style survey (`Examples/INDEX.md` has the pattern counts) |
| `Examples/Fan-VHS-Covers/` | `SGDB` (519 fan covers + tag JSON), `Reference-55-games`, `Custom-Artwork-Inputs` (26 non-VHS test inputs) | the community look; findings `research/SGDB-FINDINGS.md` |
| `Examples/RoadMapRef/` (41) | upscaled logos / sheets named for referencing (Dolby, Hi-Fi, Steam SVGs, dot-art, plastic Disco Elysium, cut-out examples) | its README: remove once RoadMapV2 is merged; several files exist nowhere else (Steam / Dolby / Hi-Fi SVGs, glyph sheet) |
| `Examples/Our-Outputs/` | golden before / after pairs, overlay tests, PoC keepers, `TheseLookAwesome.png` | the bar to beat |
| `Docs/Images/`, `Docs/Proof-of-Concept/` | 11 owner screenshots (2026-11-13/14 review notes), 2 PoC sheets | history |

## Docs map
Start `../AGENTS.md`, `../.agents/handoff.md`, `CURRENT-STATE.md`. Work: `ToDo-WearAndModels.md`, `Issues.md`, `Round12-Checklist.md`, `ToDo.md`, `ToDo_LongTerm.md`, `v3-ToDo.md`. Guides (`guides/`): flags (`FLAGS-AND-CONTROLS.md`), models, constraints, cut-out spec, per-family data, presets and previews, plugin wiring / integration, metadata, perf. Research (`research/`): models (usage, options, results, tried-and-deleted), reference and SGDB findings, symbol duplicates, weights audit. Review sheets: `Reviews/` (rounds 6-12, model-lab, wear/audit). `Skill/worn-retro-print` = the packaged skill of this project (not for engine use).

## Fonts
Engine fonts: `Resources/fonts/` only (19). Installed globally by the owner on 2026-11-17 (NOT in the project; system fonts do not ship): 35 pixel / VCR faces: `HomeVideo` (4 files), `VCR_OSD_MONO`, `vcr-osd-replayed`, `VcrEas`, `KindlyRewind`, `Teletactile`, `bulletinV1`, `dogica*` (4), `BigPixel*Demo` (3, demo = personal-use), `GomePixel` (2), `Pixel*` (Caps, Chunker, Coleco, Combat, Cowboy, Emulator, Plastique, `PixelSpaceFreePersonalUse`, Sparta, Tandysoft, Panel), `PublicPixel`, `Avenixel`, `Ithaca`. Best fits: `VCR_OSD_MONO` / `vcr-osd-replayed` / `VcrEas` / `HomeVideo` / `KindlyRewind` for on-screen-display style text and rental labels; pixel faces for the Pixel Art family. Licences unknown and several are demo / personal-use: before any goes into `Resources/fonts/`, copy it with its licence text and ask the owner.

## Not useful / junk
`Examples/_Junk/Old-VHS-Mockup` (the 14 PSDs, kept because their layers are exported; the PSDs themselves are only needed to re-export), `Examples/Archive/*` (duplicates, download stubs, superseded PoC), `Docs/temp/`.
