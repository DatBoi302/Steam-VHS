# Family-weight audit (why some covers repeat, some never show)

> 2026-11-24: `weights_audit.py` is archived (`Scipts/dev/archive/`); it no longer ran once the family odds moved. Measure the odds today with `python Scipts/dev/ad_odds.py`, see one cover's decisions with `python Scipts/dev/lab.py why GAME`, and read the rules in `Docs/guides/AD-MAP.md`.

Tool: `Scipts/weights_audit.py` (art_direct only, no rendering, ~25 s). 24 corpus games x 300 seeds (seed = appid + k) = 7200 covers per run, run with and without logo+hero assets (placeholder images: `have` only toggles the NEEDS_LOGO factor). The proposal is simulated by rewriting `art_direct`'s source text in a private namespace; `vhs_engine.py` is untouched.
Re-run: `cd Scipts; python weights_audit.py [--seeds 100] [--no-proposal]`. Tuning knobs = the `PROPOSAL` dict at the top of the script.
Caveat: the corpus has only 24 games, 4 of them tag-forced, so "overall" columns over-represent horror/obi/retro; "draw-only" = games with no tag family = what most of a real library sees.

## 1. Where the covers come from (baseline, same with/without assets)
| path | covers | share |
|---|---|---|
| tag override (`choose_family` returns horror/obi/retro/kids/euro) | 1200 | 16.7% (Subnautica, Lethal Co. -> horror; Cyberpunk -> retro; Persona 5 -> obi) |
| budget rule kept (busy edges + logo: Dark Souls III, Balatro) | 223 of 600 | 3.1% |
| weighted `FAMILY_WEIGHTS` draw | 5777 | 80.2% |

## 2. Family share % (baseline). A = with assets, noA = without. draw = games with no tag family only
| family | w | nominal | draw A | draw noA | overall A | overall noA | flag |
|---|---|---|---|---|---|---|---|
| collector | .26 | 14.6 | **14.2** | 3.4 | 11.4 | 2.7 | DOMINANT (1 cover in 7 with assets, top family of 18/24 games) |
| poster | .14 | 7.9 | 8.1 | 9.6 | 6.5 | 7.7 | |
| ribbon / rental / colorspine | .12 | 6.7 | 7.0 | 7.9-8.7 | 5.6-5.7 | 6.3-7.0 | high |
| wrap | .10 | 5.6 | 5.9 | 6.9 | 4.8 | 5.5 | |
| sleeve | .09 | 5.1 | 4.7 | 6.1 | 3.8 | 4.9 | |
| budget | .08 | 4.5 | 4.2 | 5.3 | 6.5 | 7.4 | rule inflates it (see 4.3) |
| paperprint | .08 | 4.5 | 4.7 | **1.1** | 3.8 | **0.9** | STARVED without assets |
| overprint, tsrposter | .08 | 4.5 | 4.1-4.7 | 5.3 | 3.3-3.7 | 4.2-4.3 | |
| bars | .07 | 3.9 | 3.5 | 4.8 | 2.8 | 3.8 | |
| grid80, memphis, brandblock, arcs | .06 | 3.4 | 3.1-3.6 | 3.9-4.2 | 2.5-2.9 | 3.1-3.4 | |
| sunset | .05 | 2.8 | 2.8 | 3.6 | 2.2 | 2.9 | low |
| noir | .05 | 2.8 | 2.9 | **0.7** | 2.3 | **0.5** | STARVED without assets |
| retro | .02 | 1.1 | **1.3** | 1.1 | 5.2 | 5.0 | STARVED in draws (overall number is Cyberpunk 2077 = 100% retro) |
| euro | .02 | 1.1 | **1.2** | 1.6 | 1.0 | 1.3 | STARVED |
| kids | .02 | 1.1 | **1.0** | 1.4 | 0.8 | 1.1 | STARVED |
| horror | .02 | 1.1 | 1.0 | 1.2 | 9.1 | 9.3 | draw-starved, 100% for 2 games |
| obi | .02 | 1.1 | 1.2 | 1.3 | 5.1 | 5.2 | draw-starved, 100% for 1 game |

Spread: collector:retro weight ratio 13:1. Effective number of families 19.9 of 23. Assets flip the mix: collector 3.4% -> 14.2% (x4), noir/paperprint x3-4, so a library whose assets partly failed to download looks inconsistent.

## 3. Per game (re-rolling ONE game)
| game(s) | top family | share | distinct families in 300 | E[distinct in 10 re-rolls] |
|---|---|---|---|---|
| Subnautica, Lethal Company | horror | 100% | 1 | 1.0 |
| Cyberpunk 2077 | retro | 100% | 1 | 1.0 |
| Persona 5 Royal | obi | 100% | 1 | 1.0 |
| Balatro / Dark Souls III | budget | 46% / 38% | 22 | 5.5 / 6.1 |
| the other 18 | collector (A) | 12-19% (A); 9-13% (noA, top family differs) | 22-23 | 7.4-7.9 |
Games with one family > 40%: 5 of 24. Mean top-family share 30.7%. P(two consecutive re-rolls equal) = 0.23 avg (1.00 for the 4 tag-forced games).
(c) Other axes (fine, but note): profile rental 50.3 / sunned 22.3 / basement 15.8 / mint 11.5 (as coded). Frame is drawn 78/22 black/cream but `eff_frame` overrides it for every family except poster (6.5% of covers), so printed frames are 63.8% black / 36.2% cream and 11 families are hard-cream. Labels: rating 46%, score 46%, emblem 33%, studio 27%, burst 25%, rental 18%, tape 11%, new 5%; 0/1/2/3 labels per cover = 5/21/32/42% (labels_max 3 saturates: 42% of covers carry three).

## 4. Causes
1. Tag override is a hard, deterministic threshold. `choose_family` returns the best family whose rank-decayed score reaches .55, `art_direct` then skips the draw. Same game => same family for every seed. Knife edge: Subnautica is 100% horror because `horror` sits at tag rank 2 (1/(1+.7) = .59); at rank 3 (.49) it would be 0%. Ties go to the later dict entry (`>=`).
2. Specialty families (retro, euro, kids, horror, obi) are weight .02 = 1.1% of the draw, so they exist only via tags. A synthwave cover on a non-synthwave game appears about 1 time in 90 re-rolls; in a 100-game library with no cyberpunk/synthwave/arcade/neon tags you expect ~1 retro cover. The pool path makes it worse: `pool['families']` bypasses tag/budget logic and keeps these weights, so a user who explicitly enables {collector, retro} gets retro 7%.
3. Budget rule: busy edges + extractable logo => `choose_family` says budget, `art_direct` keeps it 40% (`r.random() < .6` -> poster) and the remaining 60% still hit the draw with budget x1.3 when a logo exists. Result 38% / 46% budget on Dark Souls III / Balatro, 7.4% overall vs 4.5% nominal.
4. Collector is .26 (14.6%) vs a median ~.07; with assets nothing else comes close, and 18 of 24 games have it as the top family.
5. NEEDS_LOGO x.2 without assets: collector .26 -> .052, noir .05 -> .010, paperprint .08 -> .016 (0.5-1.1% of covers). With assets the same families jump 3-4x. Only 3 of the corpus capsules have an extractable logo (Portal 2, Dark Souls III, Balatro), so the real library mostly follows the no-logo column unless the plugin supplies assets.
6. `poster` is both the no-tag fallback and a drawable family (.14); the draw has no memory, so nothing prevents streaks (nothing discourages two neighbours getting the same family).

## 5. Proposed rebalancing (all numbers verified by simulation, same 7200 covers x 2)
| change | old | new |
|---|---|---|
| FAMILY_WEIGHTS | collector .26, poster .14, ribbon/rental/colorspine .12, wrap .10, sleeve .09, noir .05, sunset .05, grid80/memphis/brandblock/arcs .06, bars .07, retro/euro/kids/horror/obi .02 | collector .14, poster .10, ribbon/rental/colorspine/wrap/sleeve .09, sunset/retro/paperprint/overprint/tsrposter/budget .08, noir/memphis/brandblock/arcs/bars/grid80 .07, euro .06, kids/horror/obi .04 (sum 1.77 vs 1.78) |
| no-assets factor | x.2 for collector/noir/paperprint | collector x.35, noir x.5, paperprint x.5 |
| tag override | always, once score >= .55 | probability `min(.60, .20 + .25*score)`; otherwise falls through to the draw |
| soft tag affinity | none | draw weight of a tag family x `(1 + 3*score)` even when the override did not fire |
| budget rule keep | 40% | 15% |

Predicted result (A = assets, noA = none; baseline -> proposal):
| metric | A | noA |
|---|---|---|
| covers via tag override / budget kept / draw | 16.7 / 3.1 / 80.2 -> 7.8 / 1.2 / 91.1 % | same |
| most common family | collector 11.4 -> collector 7.0 | horror 9.3 -> retro 6.6 |
| rarest family | kids 0.8 -> kids 2.0 | noir 0.5 -> kids 2.0 |
| families < 1.5% / > 12% | 2 / 0 -> 0 / 0 | 4 / 0 -> 0 / 0 |
| draw-only collector | 14.2 -> 7.7 | 3.4 -> 2.7 |
| draw-only retro / euro / kids / horror / obi | 1.3 / 1.2 / 1.0 / 1.0 / 1.2 -> 5.1 / 3.6 / 2.2 / 2.5 / 2.2 | 1.1 / 1.6 / 1.4 / 1.2 / 1.3 -> 5.6 / 4.3 / 2.2 / 2.9 / 2.4 |
| mean per-game top-family share | 30.7 -> 16.0 | 28.1 -> 15.8 |
| E[distinct families in 10 re-rolls] | 6.4 -> 7.6 | 6.4 -> 7.5 |
| P(two re-rolls equal), avg over games | 0.23 -> 0.09 | 0.23 -> 0.09 |
| library P(two games equal) / effective N | 0.057 / 19.9 -> 0.046 / 22.3 | 0.056 / 19.8 -> 0.047 / 22.0 |
| games with a family > 40% | 5 -> 3 (Persona 63, Lethal 58, Cyberpunk 46) | 5 -> 3 |
| Subnautica horror / Balatro budget | 100 -> 38 / 46 -> 16 | same |
| printed frame black / cream | 63.8 / 36.2 -> 57.5 / 42.5 (more cream families) | same |

Tag games stay clearly themed (Lethal Company 58% horror, Persona 63% obi) but now re-roll into ~4.4-6.4 distinct families per 10 rolls instead of 1.0. Dial: `p_max` .60 -> .45 for more variety, -> .80 for more theme fidelity. Retro/euro (style-neutral looks) are raised more than horror/kids/obi (content-bound looks) on purpose.

## 6. Patch sketch (engine, ~6 lines)
```diff
-FAMILY_WEIGHTS = {'collector': .26, ...}
+FAMILY_WEIGHTS = {'collector': .14, 'rental': .09, 'colorspine': .09, 'noir': .07, 'sleeve': .09, 'paperprint': .08, 'overprint': .08, 'tsrposter': .08, 'memphis': .07, 'brandblock': .07, 'arcs': .07, 'poster': .10, 'wrap': .09, 'ribbon': .09, 'bars': .07, 'grid80': .07, 'sunset': .08, 'budget': .08, 'retro': .08, 'euro': .06, 'kids': .04, 'horror': .04, 'obi': .04}
+NOASSET = {'collector': .35, 'noir': .5, 'paperprint': .5}
 # new choose_family_scored = choose_family body + returns (family, {tag family: score}); choose_family stays for render()
-    fam = choose_family(art, base, plan, meta)
+    fam, SC = choose_family_scored(art, base, plan, meta)
-    if fam == 'budget' and r.random() < .6: fam = 'poster'
+    if fam == 'budget' and r.random() >= .15: fam = 'poster'
+    elif fam not in ('poster', 'budget') and r.random() >= min(.60, .20 + .25 * SC.get(fam, 0)): fam = 'poster'
-    FAMILY_WEIGHTS.get(f, .05) * ((1. if have else .2) if f in NEEDS_LOGO else 1.)
+    FAMILY_WEIGHTS.get(f, .05) * (1. + 3. * SC.get(f, 0)) * ((1. if have else NOASSET.get(f, .2)) if f in NEEDS_LOGO else 1.)
```
Notes: `choose_family` is also called by `render()` (line ~2069, for `family='auto'`), so keep it returning a str and add a sibling `choose_family_scored` (as in the script) for `art_direct`. Tag-path covers consume one extra RNG draw, so their profile/labels shift versus today (harmless). Not simulated, optional: a shelf rule (redraw once if the family equals the one picked for `seed-1`) to cut streaks further; `labels_max` default 3 -> 2.
