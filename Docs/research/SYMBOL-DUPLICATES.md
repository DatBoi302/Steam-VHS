# Repeated symbols on spine + front (audit, 2026-10-25)

Tool: `Scipts/symbol_audit.py` (in-memory monkeypatch of `vhs_engine`, no engine edits). `--static` = call-site map, `--sweep natural|family|emblem` = real renders,
`SYMBOL_AUDIT_FIX=1` = simulate the fixes below. Spine = centre x < 123. "Adjacent" = centres <= 260 px apart. Line numbers = `vhs_engine.py` at write time (the file is being edited: re-grep the anchor text).

## Root cause of the globe complaint
`apply_labels` front label (L716-719) and `build_wrap` spine foot (L847) use the SAME formula `m.emblem or EMBLEMS[zlib.crc32((m.dev or m.title).encode()) % 5]`, so whenever wrap gets the `emblem` label the front emblem is *always* the spine's kind.
Spine disc centre ~(58,864), front ~(183,847): 119-180 px apart (60 px gap). 5 of 24 corpus games hash to `globe` (Hollow Knight, Dark Souls III, Celeste, Disco Elysium, Elden Ring), so globe is the visible one; every kind repeats equally (shield 25%, hex 25%, globe 21%, ring 21%, star 8% of locked-label wrap covers).

## Findings (real repeats)
| family | pair (S=spine F=front) | dist px | % of that family | notes |
|---|---|---|---|---|
| wrap | `emblem:K`@L847(S) + front label `emblem:K`@L717(F), same K | 119-180 | 100% if label on; 38% natural | globe 4/24, hex 2, shield/star/ring 1 each (family sweep) |
| noir | `make_emblem`@L1633(S) + front label `emblem`@L717(F) | 204-245 | 96% label on; 38% natural | two round badges, bottom-left spine and front |
| colorspine | `rating_box`@L1600(S) + `rating` label@L714(F); also band rating@L1590(F) | 120-161 | 38-42% natural | builder already prints the rating on spine whenever `m.rating` |
| kids | `starburst`@L620(F) + `burst` label@L687(F), same text | same side | 38% natural | two starbursts on front |
| collector | `studio_mark`@L1472(S) + `studio` label@L708(F) | 143-176 | 25% natural | same studio wordmark twice |
| paperprint | `studio_mark`@L1733(S) + `studio` label@L708(F) | 161-190 | 25% natural | same |
| grid80 | `rings_logo`@L1088(S) + `emblem:ring`@L717(F) | ~165 | 17% label on | only when the hashed kind is ring |
Population estimate (per-family rates x family mix): 5.7% observed / ~6.6% modelled over the 24-game x 8-seed corpus (no logo assets); ~11% with logo+hero assets (collector .26, colorspine .12 weights dominate). 0% after the fixes (simulated, all six families re-rendered).

## Probably intentional / ignore
| family | pair | % | why |
|---|---|---|---|
| ribbon, bars | `boxed`+`boxed` (VHS + HQ badge boxes, L974 / L1064) | 29% | template "badges" tail, different text |
| sunset | spine HQ box L1148 + front code box L1192 | 25% | different content, same helper |
| tsrposter | front header `VHS` L1796 + spine `TSR/VHS` L1817 | 42% | template vocabulary, 92 px apart; optional: drop the `'VHS'` line at L1817 |
No repeats found for starburst/score_stamp/code_chip/hq_chip/ultra_chip/barcode/rec_table anywhere else (other families and symbols: 0 spine+front repeats).

## Static map (spine side / front side, from AST + observed x)
| family | spine | front |
|---|---|---|
| poster, budget, retro, euro, obi, rental, sleeve, arcs, memphis | VHS text (budget/obi +barcode L542/L788) | memphis code_chip L1862; sleeve VHS L1676 |
| kids | - | starburst L620 |
| horror | - | - |
| wrap | emblem L847 | - |
| ribbon | VHS box L1034 | code_chip L1010, rec_table L1023, tail_row badges (rings_logo, boxed, VHS L974-975), hq/ultra L972 |
| bars | rings_logo L1071, barcode_v L1074/L1077 | rings_logo+boxed L1064, hq_chip L1066, rec_table L1068 |
| grid80 | VHS+boxed L1085, rings_logo L1088 | code_chip L1111/L1132, hq L1139, ultra L1140 |
| sunset | boxed(HQ) L1148 | boxed L1167/L1192, hq/ultra L1199 |
| collector | make_emblem L1450, studio_mark L1472, VHS L1474 | - |
| noir | studio_mark L1632, make_emblem L1633, VHS L1634 | - |
| paperprint | make_emblem L1727, studio_mark L1733, VHS, barcode L1735 | - |
| overprint | make_emblem L1771, VHS L1784 | - |
| tsrposter | make_emblem L1815, VHS L1817/L1822 | VHS header L1796 |
| colorspine | rating_box L1600, barcode L1601, VHS L1602 | rating_box (band) L1590 |
| brandblock | VHS L1892 | hq L1886, rec_table L1888, code_chip L1890 |
| ALL (after builder) | - | `apply_labels`: starburst L687, new_ribbon L697, studio_mark L708, rating_box L714, emblem L717, score_stamp L722 |

## Minimal fixes (all in `apply_labels`; one family guard per label, no builder edits)
```python
# L686  burst: build_kids L620 already prints a starburst with the same text
if 'burst' in st.labels and st.family != 'kids':
# L707  studio: collector L1472 / paperprint L1733 already print the studio_mark at the spine foot
if 'studio' in st.labels and st.family not in ('collector', 'paperprint'):
# L713  rating: colorspine L1590/L1600 prints the rating box itself
if 'rating' in st.labels and st.family != 'colorspine':
# L716  emblem: wrap L847 / noir L1633 already print a round emblem at the spine foot
if 'emblem' in st.labels and st.family not in ('wrap', 'noir'):
```
Generic variant (survives new builders): builders set `LAYOUT['spine_emblem'] = k` (wrap L847: `k = m.emblem or EMBLEMS[...]`; noir L1633: `'round'`), then `if 'emblem' in st.labels and 'spine_emblem' not in LAYOUT:`.
Keep-the-label alternative for wrap (different glyph instead of dropping): L717 `if k == LAYOUT.get('spine_emblem'): k = EMBLEMS[(EMBLEMS.index(k) + 2) % len(EMBLEMS)]`.
grid80 ring-vs-rings_logo (optional, 17% of label-on covers): L717 `if st.family == 'grid80' and k == 'ring': k = 'hex'`.
Verify: `SYMBOL_AUDIT_FIX=1 python symbol_audit.py --sweep family --seeds 1 --families wrap noir colorspine kids collector paperprint` -> all columns 0.0.
