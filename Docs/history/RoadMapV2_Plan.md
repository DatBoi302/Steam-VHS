# RoadMap V2 - working plan (mine; the owner's file is `RoadMapV2_Final.md`)

Order = cheapest-to-verify first; every phase ends with lint 0 / `rebaseline.py` / `--check` and a review image. The sidecar exe is rebuilt ONCE, after phase 9 is greenlit.

| # | Phase | What | Needs owner talk? |
|---|---|---|---|
| 1 | Glyph pool | `Scipts/build_glyphs.py`: SVG (resvg) + bitmaps -> trimmed white-on-alpha masks in `Assets/glyphs/` + manifest. Steam x4 (wordmark, circle, glyph-only, tile), VHS x3, Hi-Fi x3 (+ my own No Man's Sky-style stylised Hi-Fi), Dolby x4, video-format marks (Beta, VHS-C, 8, Hi8, MiniDV), shapes from the dot-art / generic glyph sheet. Engine: `glyph(kind, seed)` picker used by the spine VHS box, Hi-Fi badge, Steam mark, extras | no |
| 2 | SGDB sweep (light) | rip label variants (VHS boxes, Hi-Fi / Dolby strips, format stickers) from the dumps, fold into the pool | no |
| 3 | Plastic v2 | Disco Elysium PS3 wrap as the target: long diagonal creases, wide flat panels with lit edges, tight tension wrinkles at corners, dust specks, price sticker under the film; 3-4 variants (tight / loose / crinkled / dusty) | maybe (look pick) |
| 4 | Cutout shadow | the tape notch gets a shadow on one side (`cutout_shadow` variable) | no |
| 5 | New families | (a) `atari`: Arc Raiders retro-space-age rainbow-stripe loops + cut-out character, rebuilt faithfully; (b) a 2nd blurred-art-bleed-spine family (see note) | look pick |
| 6 | PERF PASS (owner, 2026-11-04: 'it's been ages') | profile render / art_direct / inpaint retry / new families; bench vs `Docs/guides/PERF.md`; parity must hold | no |
| 7 | Presets | wear (Pristine / Average / Poor), family (each) + group, busy; all with `All`; engine API + sidecar flag spec | YES (wear bands, groups) |
| 8 | Preview cards | wear x3 (Invincible, same seed), families (1-3 each), groups; folder + naming spec | YES |
| 9 | Docs / skill / ship | workflow doc (the critique loop), skill update, doc cleanup, merge RoadMapRef into Docs, rebuild exe, handoff | no |

Notes
- Blurred art-bleed spines: from a render of The Invincible in all 29 families (`Build/rm2/spines_inv.jpg`) I count wrap (globe icon in the spine foot) and overprint as art-through-spine; to be confirmed against the owner's example before building a second.
- Wear bands: the roadmap's "Pristine ~ upper 75 % wear" reads as wear LOW; I will implement Pristine = wear 0-.25, Average = .25-.6, Poor = .6-1.0 (to be agreed).
- GoogleEarthVR is excluded from every test source (owner, 2026-11-04).

Owner clarifications (2026-11-04)
- Glyphs: use judgement - some face-only, some spine + face (Dolby on both); Steam lockup gets a claw-only version and a claw-over-wordmark stack for the spine. Done: `steam_glyph`, `steam_stack`, `spine_platform` variants (circle / claw / stack / tile), `spine_format` (Dolby / Hi-Fi / VHS on ~26 % of spines), face extras `vhsbox` / `hifi` draw from the pooled logos.
- Plastic: the film rises from the corners and reflects the light (Disco Elysium ref); mix with the current wrap and vary per cover.
- Blurred-bleed spine: one more family. One Atari-style family.
- Perf pass after step 5; presets / preview cards / docs come last.
- Wear presets: Pristine = the top ~25 % of the quality range for the PRESET (anything from sealed-in-plastic mint to exposed but near-perfect); the preview cards will get their own exact specs from the owner.

Progress 2026-11-04: phases 1, 3, 4, 5 done (glyph pool + hookup, plastic v2, notch shadow, atari + frostlabel). Next: perf pass (6), then presets (7), preview cards (8), docs / skill / ship (9). Phase 2 (light SGDB label sweep) still open - folded into docs time unless the owner wants more labels first.
