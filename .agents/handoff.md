# Handoff: Artworks VHS Stylizer

(Consolidated 2026-11-25; the full previous text, with every dated entry since round 12, is `Docs/history/handoff-2026-11-25-before-consolidation.md`.)

## Goal
Engine v3 (3.0.0 in source; the shipped exe is still 2.0.3): outputs that VISUALLY look good, with honest controls for the plugin. Current work: the codebase pass (`Docs/CODEBASE-PASS.md`), step 5 (art director), Phase B = tuning the AD's decisions with the owner, one item at a time.

## Owner rules (survive every compaction; also in `AGENTS.md`)
1. Never judge by code. ALWAYS look at the render, several seeds, before calling anything fixed.
2. Expect compaction after every turn: update this file after each chunk. Tell the owner when it is safe to compact (docs saved); stay in-session.
- Fix CLASSES of problems, the certain way. Never remove a visual feature without the owner's OK. Sleeved profiles (sealed / mint) never carry damage.
- Never `git commit` unless asked. Sub-agents Haiku and read-only. Owner's name / email stay private. Rebuild the frozen exe only on the owner's go.
- Flag ledger: every caller flag gets a row in `Docs/guides/FLAGS-AND-CONTROLS.md` section 0 in the same change. Models stay optional (`AGENTS.md`).
- Step 5: each AD choice rolls its own named dice; hard rules hold under every policy (random included); pins win through fallbacks. One paragraph per turn in `Docs/ART-DIRECTOR.md`.
- Review sheets: a per-cover "why it changed" line + ONE stated question (or "safety check only"). Label the PRINTED family. Tool: `python Scipts/dev/ad_ab.py --before engine.NAME=<old JSON> [--seeds 0,1,2] [--max 9] --out Review/X.png`.
- Owner 2026-11-24: small look shifts in step 5 are fine when the system gets better (bit-exact = proof for pure moves, not a law).

## State (everything uncommitted since `8a04372`; `git status`)
- Codebase pass steps 0-4, 6-8 DONE (tests, lab.py, family_specs, model_registry, engine/state.py, the engine split into `Scipts/engine/`, trace, generated docs). Step 5 Phase A DONE (named dice, `ArtworkProfile`, `engine/decide.py`, AD log, render-time choices logged).
- Step 5 Phase B: item 1 AD1 (title hard rule) DONE; item 2 (equal family odds, kids / rental / arcs at half) + AD2 (cut-out families need a character) DONE; item 3 (wear profile: sealed .10 <-> nearmint .12, wear = film sheen on sleeved) DONE. All owner-accepted, rebaselined, PARITY OK.
- Unattended window 2026-11-25: `reads=` on every decision, AD-MAP reads column, process map `Docs/guides/AD-PROCESS-MAP.svg` (`python Scipts/dev/ad_process_map.py`), factor check `Review/Factors_ref55.png`, `lab.py tools` lists `Scipts/dev/`. Owner liked all three outputs (census sheet, map, factors).
- Owner back 2026-11-25: census fixed (frostlabel's card `plate` was counted as a mark; planned 3.84 / printed 2.84). T1 DONE (bench / conftest pass assets to art_direct; corpus parity unchanged; NEW parity set `bench.py --set ref55` -> `Build/baseline_ref55`, offline, in `rebaseline.py`; slow test `test_planned_family_prints_with_logos`). AD4 CLOSED by owner (logo-as-title stays moot on titled capsules; Issues Declined).
- AD3 (item 4) ACCEPTED + rebaselined (PARITY OK, corpus x3 + ref55): `labels.place_extras` two passes (`FACE_HOMES` for leftovers), credits = a studio print, render note `face marks`. Owner follow-up: placements look like a uniform grid; sticker pool does not always suit the art (colour / type); owner will separate glyphs vs stickers himself. Prototype 4b (NOT in the engine, runtime patch): `Scipts/dev/proto/natural_marks.py` (`apply()`: format glyphs join a row next to a printed mark, centred on its middle line; stuck-on stickers tilted 2.5-7 deg and set in from the corner), measured with `Scipts/dev/proto/mark_heat.py TAG [patch_module]` (heat map + renders, run from the module's folder). Sheets `Review/Item4b_placement_prototype.png`, `Review/Item4b_mark_heatmap.png`. Verdict so far (mine): rows good; the set-in jitter mostly reshuffles corners (CoD MW2 +1 barcode jumped, Palia lost its tagband) -> keep tilt as pure look, drop the jitter. Glyph vs sticker split used: GLYPHS = vhsbox hifi ntsc gridbadge globe tile diamond, stuck-on = price holo barcode strip lowprice seal tape (owner will re-sort). Cut-out probe kept at `Scipts/dev/proto/cutout_probe.py`.

## Backup + next move (2026-11-28)
- Code is now in git: repo `DatBoi302/Steam-VHS` (public), branch `master` (commits `80eea26` engine, `cf3ab2c` docs). `.gitignore` keeps `Build/ Delivery/ Models/ Review/ Docs/Corpus` and `*.7z` off GitHub (the pre-refactor 7z is 2.4 GB). The plugin lives in its own repo (not this one). Commit again after each chunk ONLY when the owner asks; `git push` goes to origin.
- Next: the owner and I run the live style test (`python Scipts/dev/live_sample.py --n 12 --seed K`), I look at single covers full size, add findings to `Docs/LiveTest-Issues.md`, then work LT13, LT14, LT5, LT15 in that order.

## Next (with the owner)
**FOCUS = ship a stable build. Follow `Docs/SCOPE.md` "NOW" in order.** Refactor is structurally DONE; what remains is look tuning.
0. **LIVE TESTING. Round 1 + 1b fixes are rebaselined, rebuilt and installed (2026-11-26). Waiting on the owner's next live round.**
   - Checklist: `Docs/LiveTest-Issues.md` (LT codes). The next session (likely Sonnet) should work from it, in this order:
     1. **LT13** accent-sticker contrast.
     2. **LT14** retint hue from the palette.
     3. **LT5** spine Steam glyph shadow.
     4. **LT15** Mage Arena spine.

     Each has a written plan; the design calls are made, so implement, look, and adjust.
   - Loop per fix:
     1. `python Scipts/dev/inspect_cover.py --appid N --seed S` on the cover that shows it.
     2. Edit.
     3. Re-run the same command; compare `zoom.png`.
     4. `python Scipts/dev/live_sample.py --n 12 --seed K` for breadth: scan `sheet.png`, open the odd ones with `inspect_cover`.
     5. Fast tests; `python Scipts/rebaseline.py` then `--check`.
     6. Ship: `pwsh Scipts/build_sidecar.ps1` → `VHS_MODELS=<repo>/Models python Scipts/exe_parity.py --n 12` → `pwsh Scipts/dev/install_to_steam.ps1 -WithDevModels`.
   - Steam add-on folder (`<Steam>/millennium/plugins/dev.hudock.gamepageenhancer/`):
     - `vhs` = live build;
     - `vhs.keep` = the ORIGINAL 2.0.3 install (never touch);
     - `vhs.bak` = the last build (the install script rotates it).
   - Plugin-side work (another agent): `Docs/guides/PLUGIN-NEXT.md` (LT7 Surprise Me, LT8 optional-model download, which is NOT built, the new flags, release info, preview cards last).
   - Rule: owner live feedback outranks the reference sets; the reference sets stay the parity guard.
1. (done: AD3 accepted) Owner verdict on AD3 sheet. Accept -> `python Scipts/rebaseline.py` then `--check`, ART-DIRECTOR paragraph -> "accepted". Open taste calls: credits now nearly never prints (it repeats the studio): keep the dedupe and give its two `GLYPH_POOL` slots to other marks? Should the director plan only what fits (inset cap of 2, credits)? Outer Wilds +0 now prints 0 marks (only credits was planned).
2. Item 5 cut-out gate: `Review/Item5_cutout_gate.png` (27 rejects grouped). Proposed: C (`_flat_ground` / `flat_fg` in `engine/subject.py`) rejects dark silhouettes (CS2, Hitman Absolution): count it only when the mask also touches 2+ edges or fills > 50 % (Stray's logo card does both). B (figure runs off 2+ edges: Hades, BioShock, CS Source, Battlefield 6) is strict for a reason (straight cut edges); possible: allow the bottom + one side when the family bleeds the figure off that side. A mostly right (Project Zomboid / The Invincible near misses). Probe scripts: scratchpad `cutout_probe.py` / `cutout_sheet2.py` (move into `Scipts/dev/` if kept). Then spine / frame items of item 5.
3. Item 6 render-time odds, item 7 optional dice rename, item 8 done as a check.
4. End of step 5: polish `AD-PROCESS-MAP.svg` with the owner. Owner offered (optional): single high-res cover critique loops to tune the AD (one cover at full res, critique, adjust, repeat).
5. Later: title removal / positioning (owner + styler agent), the 21 % hole limit, `fill_model()` fall-back-to-auto.

## Older open threads (from rounds 12 / wear work; verify before acting, owner decisions mostly)
Exposed-paper strength (`EXPOSED_FIBRE`) and ink-shift strength look; fray fibre plate; Obra Dinn paint-out soft band; B2 spine shine (gloss sheen?); tide spine strength; M1b LaMa fill grain / tone match; luminance guard for dark-family-on-dark-capsule (owner undecided); residue / fray colour on light covers. Plugin P1 (controls / for_job wiring) in `Docs/Issues.md`; do not touch the plugin repo without the owner's word. Delivery + preview cards are still v2 (`make_delivery.py`, `make_preview_cards.py`, `API-REFERENCE.md`). Exe: `pwsh Scipts/build_sidecar.ps1`, `python Scipts/exe_parity.py`, `python Scipts/make_delivery.py` (must include the depth model; int8 loading in the frozen build untested).

## How the engine works (just what you need)
- `Scipts/engine/` = everything visual, split by stage + one file per family (`Docs/guides/ENGINE-MAP.md`); `Scipts/vhs_engine.py` = facade only; set engine names only via `vhs_engine.tune(name, value)`. AD: `engine/ad.py` (art_direct + its tables), `engine/ad_factors.py` (`ArtworkProfile`), `engine/decide.py` (pick / roll / amount / choose / split / note, `Rule`, `reads=`). AD decisions: `Docs/guides/AD-MAP.md` (generated), `Docs/guides/AD-PROCESS-MAP.svg` (generated).
- Other modules: `vhs_models.py` (ONNX: depth, cut-out, MI-GAN / LaMa fill; bump the cache key when fill / cut-out code changes), `vhs_scan.py`, `logo_engine.py`, `art_styles.py`, `stickers.py`, `steam_meta.py`, `controls.py`, `vhs_sidecar.py`, `constraints.py` (print registry `PRINT`), `wear_decals.py`. 34 families (`Scipts/family_specs.py`).
- Baked title in `render()`: boxes -> `inpaint_baked` (gated, cached) -> fallbacks `crop_clear_title`, family swap (now pre-empted by the AD's title rule). Cut-out families (`SUBJECT_FAMS`): `_find_subject`, `_subject_gate`, `_logo_card`, `_subject_redraw`.

## Commands
- Safety net: `python -m pytest Scipts/tests -q -m "not slow"` (fast); `-m slow` adds family smoke + plan-matches-print. Parity: `python Scipts/rebaseline.py --check` (re-save with `python Scipts/rebaseline.py` only after an owner-accepted look change).
- `python Scipts/dev/lab.py` (render / why / ab / sweep / parity / consts / docs / tools); after changing a stage, a style field or an AD call run `lab.py docs` (a fast test fails on stale docs).
- AD review: `dev/ad_ab.py` (before / after), `dev/ad_odds.py` (pick shares), `dev/marks_census.py` (face marks), `dev/ad_process_map.py` (the map). Reference set: ref55 (`ref55.load(k, idx[k])`, seed = appid + offset).
- Older review tools (`Scipts/`): `full_sheet.py`, `spine_sheet.py`, `stress_sheet.py <seed>` (prints `ERRORS []`), `family_sweep.py`, `family_sheet.py`, `title_zoom.py`, `review_sheet.py`, `new8.py`.

## Key files for the plugin side
`Plugin-Ready/steamMeta.ts` (kept in step with `steam_meta.py`), plugin `frontend/stylizer.ts`, `frontend/studioState.tsx`, `backend/vhs.lua`. Delivery bundle lives in the plugin repo (`Game Page Enhancer/Docs/Delivery/VHS-Cover-Generator`).

## Live-test round 2 (2026-11-28), uncommitted
- Ritual lever: `python Scipts/dev/live_trio.py` (3 unseen games x 4 gens, full-size singles). Round 2 = L4D2 / Syberia II / OVR Toolkit (`Review/live/trio_53946*`); all notes are LT16-LT35 in `Docs/LiveTest-Issues.md`.
- Fixed (parity rebaselined, 94 tests green): LT18 real awards only (`labels.true_award`), LT30 centre-only banner/laurel, LT31 hifi_vhs_dolby off the face pool, LT33 coffee ring weight 0, LT26 score stamp fits a foot band, LT27 spine notch never clips a spine print, LT34/LT28 edge-fibre field 1.7x5.
- Next: LT17 (rating box vs baked rating in the art; needs a detector), LT19 flat-art composition, LT20 contrast, LT21 spine bottom margin, LT22 streak vs tagline, LT23 retint/blotch, LT35 face crowding cap, LT27 glyph vs drips, LT29 horror font, LT32 seam gap (ask owner).

## Live-test rounds 3-5 (2026-11-28) - state
- Rounds 3, 4, 5 rendered with `dev/live_trio.py` (runs in Review/live/trio_r3.. trio_r5, trio_r5b); all issues in `Docs/LiveTest-Issues.md` (LT37-LT68). Latest fixes: basement water stain confined to the edge, calmer fray / edge haze, spine rim / cap speckle halved, glyph pool de-duplicated (no HIFI / banner; laurel only with a true award), rating odds .5, horror font mix + full-height art, spine rules at the crease (13 families), tape note never over another mark, hard art looks fall back to gradmap on dark art.
- New levers: `dev/probe.py` (one game x one family x N seeds contact sheet), `dev/proto/horror_fonts.py`, `dev/ad_odds.py` (AD frequencies; a 30-seed run takes ~15 min).
- Open: LT17, 19, 20, 22, 23, 35, 40, 41-44, 50 (baked title not protected), 53, 54, 60, 67 (grey band with gradmap), 68 (18+ over the arm). NEEDS OWNER: horror lead font (LT29).
- Not done: sidecar rebuild / Steam install (needs the owner's go), push of the latest commits.

- Update after rounds 6-9: horror font pool (Archivo Black leads), widest-line title sizing, tag band fit, credit/tags not printed twice, dot-matrix exposure lift, title-plate probe (LT79 open), one-ink multi-tone logo (budget). Open now: LT17, 19, 20, 22, 23, 35, 40-44, 54, 68-71, 73, 79, 80, 84 (Tropico sun blob on one-ink memphis / brandblock / kids). Latest commit e8828ff, nothing pushed since bf76b89.

## Rounds 6-11 + plugin hand-off (2026-11-29) - state
- Everything committed and pushed to `DatBoi302/Steam-VHS` master (public since 2026-12-01).
- Owner direction: finish the backlog, THEN release; the owner then turns to the plugin side. Owner rulings: LT80 (tape notch) is NOT an issue; before logging an issue check it is a defect, not wear, a logo, or a physical-object feature.
- Round 11: re-rendered every open backlog game (`Review/live/retest_backlog/`); LT17 (baked PEGI box => no engine rating mark: `vhs_scan.baked_rating`, `focus.drop_baked_rating`) and LT20 (`parts.darken_rows_to`, ribbon + collector foot) fixed; the other 13 closed in `Docs/LiveTest-Issues.md`. The open list is now empty.
- Plugin hand-off: `Docs/guides/PLUGIN-AGENT-START-HERE.md`, generated `PLUGIN-FLAGS-FULL.md` (`python Scipts/dev/plugin_flags.py`), `Scipts/dev/package_release.ps1`. The installed sidecar / `Build/release` zip predate rounds 10-11: rebuild (`build_sidecar.ps1`, `exe_parity.py`, `install_to_steam.ps1`, `package_release.ps1`) before shipping.
- Still unverified: the glyph-pool odds re-measure (`dev/ad_odds.py`, ~15 min).
- Round 12: worn edges crisp again (`wear_decals.EDGE_CRISP`, lever `dev/edge_zoom.py`), foot labels larger, neutral-art stripes hue-matched, glue weight .55. Owner plan: a few more passes, then rebuild exe + package and confirm the plugin agent has everything.
- Round 13-14: score odds .34; rental sticker opt-in (`invented_marks`); worn edges resolved at 2x (`wear_decals.EDGE_SS`, lever `dev/edge_zoom.py`); pixel-art palette keeps vivid subjects; colour-driven art skips the noirpanel ink; title clip margin. Next: rebuild sidecar + package (done after round 14), then wait for the owner.
- Shipped build (2026-11-30): sidecar rebuilt from `b6fa6d6`, EXE PARITY OK, installed to Steam, `Build/release/vhs_sidecar-3.0.0.zip` (sha256 3eab307e...f4d4) + manifest. Backlog empty. Plugin agent: PLUGIN-AGENT-START-HERE.md. Repo is now PUBLIC; the zip is published as GitHub release `v3.0.0` (https://github.com/DatBoi302/Steam-VHS/releases/tag/v3.0.0: zip, manifest.json, .sha256), anonymous download verified. URLs in PLUGIN-AGENT-START-HERE.md section 2. Note: the env `GITHUB_TOKEN` (fine-grained PAT) cannot create releases; the owner ran `gh auth login` in their own shell, so releases are created from there (or fix the PAT: Contents read+write). UPDATE 2026-12-12: the public v3.0.0 zip is now the FULL package: every registry model (LaMa + BiRefNet added) and the pixel-art card (34/34 families; rendered with the current engine, Stalker2 seed 0, rental 0.55). 391 MB download / 569 MB on disk, sha ed15bbec..., manifest carries `unpacked`; zip + manifest in `Build/release/with-models/`. `Scipts/build_sidecar.ps1` now copies every `model_registry.MODELS` file (fails if one is missing) and `Scipts/dev/package_release.ps1` writes `unpacked` and refuses to pack without cards (both uncommitted). The other 33 cards are still engine-2.0.3 previews.
