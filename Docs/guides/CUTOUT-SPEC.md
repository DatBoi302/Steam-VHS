# CUTOUT-SPEC: the cassette-grab notch on real VHS sleeves

Generated from measurements, not eyeballing. Tools: `Build/notch_measure.py` (segmentation + geometry), `Build/notch_stats.py` (stats, JSON, sheet), `Build/notch_doc.py` (this file). Machine-readable archetypes: `Build/cutout_spec.json`. Raw per-notch data: `Build/notch_measurements.json`. Visual check: `Build/preview/notch_measure_sheet.jpg` (green = measured outline, magenta = the owner's trace where one exists; tile label = archetype | id).

## 0. Headline

* **Notch is NOT a generic trapezoid.** Median real notch is shallow and wide: depth **0.131 of face width (~63 px of our 481 px front panel)**, mouth **0.194 of face height (~175 px)**, centred at **0.56 of height** (0.28-0.75), i.e. lower half more often than not.
* 25 unique sleeves measured (35 outlines incl. back-panel mirrors and vector art): 13 sleeves from the owner's two composites (a 14th, Rainbow, duplicates a real scan and is counted once), 7 real front scans (Blockbuster, Agfa, Certron, Rainbow, T-120 generic, Silver Shadow, Scotch), 4 flat die-cut blanks (Example_1 x2, _2, _6) and 1 rendered mockup (Dreamstime). Vector designs (Example_7/8, Reference_1-3) are listed but **excluded from stats**: they place the notch near the TOP (centre 0.18H), which no real tape does.
* Six archetypes cover 100%: V-wedge 24%, flared trapezoid 24%, near-slot with slight flare 20%, shallow straight slot 20%, deep narrow slot 8%, big-radius rounded slot 4% (F = one flat die-cut blank, design-only, not a photographed tape). Archetype split keys on **taper = h(90% depth)/h(10% depth)**: A <0.25, B 0.5-0.75, C 0.76-0.90, D/E >0.9. Taper is the stable discriminator (front-vs-back pairs agree to ~0.03); the flat-floor length is not (Generic stripes 0.02 vs 0.08, Rainbow 0.01 vs 0.11 depending on tip rounding). So **floor H below = notch height at 90% of the depth**; flat length is `floor_flat_frac` in the JSON (indicative only).
* Interior: dark grey moulded shell (RGB ~45,44,44), a **waffle/rib grid**, a soft wall shadow, **no interior outline** (the only edge is the paper/shell step itself).

## 1. Method and caveats

* Face = the sleeve front panel; each crop normalised to **face height = 900 px** (our canvas height). Back-panel notches were mirrored so the notch is always on the right. Widths are fractions of the face (front-panel) width; real face aspect w/h measured **0.508 / 0.546 / 0.558** (min/median/max) vs our 481/900 = 0.534, so px depth = fraction x 481.
* Outline source: tape-shell colour flood fill (Lab, blurred, adaptive threshold plateau) inside an ROI, clipped at the sleeve edge; flat blanks use the paper silhouette. For three dark-on-dark sleeves (Philips, Maxell, Sony 6hrs) segmentation failed and the owner's trace was used (flagged `trace`). Traces were otherwise only used for IoU cross-check (0.4-0.9; the traces are rough, as warned).
* Repeatability: front vs back-panel notch of the same sleeve (6 pairs) differ by <=0.015 W in depth and <=0.007 H in mouth (outliers: Generic stripes depth 0.055 W, Rainbow mouth 0.088 H, caused by the mirror being a different print) - treat all numbers as about +-0.015 W / +-0.01 H. Cutouts_1 sleeves are only ~170 px wide in the composite (+-1 px = +-0.006 W).
* Radii come from smoothed contour curvature (sigma 3.5 px): anything under ~5 px reads as "sharp". Floor radius 2-12 px = machine-cut square corners.

## 2. Per-notch table (all outlines; last column x = unique sleeve counted in stats)

`Arch` is the curated grouping (taper + depth + radii); `Outline type` is the raw auto-classifier output and can disagree on borderline rows (e.g. Avanti, taper 0.57, sits between wedge and trapezoid). `Floor H` = height at 90% of depth. C2-3 (Cutouts_2 Rainbow) is the same sleeve as R30F and is listed but not counted twice. Source `seg` = colour segmentation, `trace` = owner trace used because the shell is dark-on-dark; flat-blank tiles on the sheet show the real source crop (the notch itself is background there).

depth/mouth/floor are fractions of face width / height; px columns are in OUR canvas (depth x481, mouth x900). Wall = angle of each side wall from horizontal. rF/rM = floor corner / mouth fillet radius, px at H=900.

| Arch | Sleeve | Source/method | Depth W | Depth px | Mouth H | Mouth px | Floor H | Centre y | Wall deg | rF | rM | Outline type | uniq |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| - | E3B Blockbuster back | photo/scan/seg | 0.094 | 45 | 0.191 | 172 | 0.154 | 0.68 | 22 | 10 | 0 | flared trapezoid |  |
| - | E4B Agfa back | photo/scan/seg | 0.086 | 41 | 0.292 | 263 | 0.287 | 0.50 | 0 | 12 | 0 | straight-walled slot |  |
| - | E6L flat wide blank (left) | flat blank/sil | 0.142 | 68 | 0.222 | 200 | 0.169 | 0.59 | 11 | 31 | 14 | flared trapezoid + bell mouth |  |
| - | E7B vector B-300 back | vector/seg | 0.071 | 34 | 0.241 | 217 | 0.208 | 0.18 | 26 | 15 | 0 | flared trapezoid |  |
| - | E7F vector B-300 front | vector/seg | 0.075 | 36 | 0.242 | 218 | 0.210 | 0.18 | 26 | 18 | 0 | flared trapezoid |  |
| - | R30B Rainbow back | photo/scan/seg | 0.172 | 83 | 0.107 | 96 | 0.100 | 0.77 | 22 | 8 | 11 | straight-walled slot |  |
| - | R31B Generic stripes back | photo/scan/seg | 0.203 | 98 | 0.224 | 202 | 0.089 | 0.76 | 38 | 4 | 0 | tapered wedge (blunt floor) |  |
| - | R32B Scotch EG back | photo/scan/seg | 0.108 | 52 | 0.167 | 150 | 0.170 | 0.48 | -2 | 7 | 21 | straight slot + bell mouth |  |
| - | R35B Silver Shadow back | photo/scan/seg | 0.178 | 86 | 0.161 | 145 | 0.111 | 0.69 | 17 | 7 | 0 | flared trapezoid |  |
| A | C1-1 Polaroid HS | photo/scan/seg | 0.197 | 95 | 0.166 | 149 | 0.037 | 0.64 | 45 | 16 | 28 | triangle / V-wedge | x |
| A | C1-3 Kodak E-180 | photo/scan/seg | 0.131 | 63 | 0.164 | 148 | 0.038 | 0.54 | 48 | 16 | 28 | triangle / V-wedge | x |
| A | C1-4 Hitachi 180 | photo/scan/seg | 0.185 | 89 | 0.138 | 124 | 0.033 | 0.56 | 44 | 31 | 0 | triangle / V-wedge | x |
| A | C1-6 Philips E180 | photo/scan/trace | 0.133 | 64 | 0.182 | 164 | 0.034 | 0.28 | 52 | 16 | 0 | triangle / V-wedge | x |
| A | E2 flat blank (V-wedge) | flat blank/sil | 0.136 | 65 | 0.214 | 193 | 0.037 | 0.39 | 54 | 13 | 16 | triangle / V-wedge | x |
| A | R31F Generic stripes front | photo/scan/seg | 0.258 | 124 | 0.251 | 226 | 0.027 | 0.75 | 37 | 3 | 0 | triangle / V-wedge | x |
| B | C1-5 JVC Dynarec | photo/scan/seg | 0.066 | 32 | 0.102 | 92 | 0.087 | 0.65 | 38 | 17 | 0 | flared trapezoid | x |
| B | C2-1 Avanti SHG | photo/scan/seg | 0.193 | 93 | 0.198 | 178 | 0.106 | 0.68 | 23 | 5 | 5 | tapered wedge (blunt floor) | x |
| B | C2-2 Sony T-120 | photo/scan/seg | 0.110 | 53 | 0.207 | 186 | 0.148 | 0.67 | 23 | 4 | 12 | flared trapezoid | x |
| B | E5 Certron | photo/scan/seg | 0.155 | 75 | 0.147 | 132 | 0.111 | 0.71 | 17 | 6 | 24 | flared trapezoid + bell mouth | x |
| B | R30F Rainbow front | photo/scan/seg | 0.184 | 89 | 0.194 | 175 | 0.116 | 0.74 | 22 | 7 | 19 | flared trapezoid + bell mouth | x |
| B | R35F Silver Shadow front | photo/scan/seg | 0.185 | 89 | 0.161 | 145 | 0.102 | 0.69 | 18 | 6 | 25 | flared trapezoid + bell mouth | x |
| B(dup) | C2-3 Rainbow T-120 | photo/scan/seg | 0.191 | 92 | 0.217 | 195 | 0.102 | 0.74 | 25 | 7 | 11 | tapered wedge (blunt floor) |  |
| C | C2-5 Maxell Std | photo/scan/trace | 0.060 | 29 | 0.178 | 160 | 0.153 | 0.50 | 26 | 8 | 0 | flared trapezoid | x |
| C | C2-6 Sony 6hrs | photo/scan/trace | 0.068 | 33 | 0.209 | 188 | 0.158 | 0.50 | 37 | 9 | 0 | flared trapezoid | x |
| C | E1L flat blank | flat blank/sil | 0.126 | 61 | 0.216 | 194 | 0.169 | 0.50 | 22 | 7 | 0 | flared trapezoid | x |
| C | E3F Blockbuster front | photo/scan/seg | 0.109 | 53 | 0.198 | 178 | 0.157 | 0.68 | 21 | 11 | 26 | flared trapezoid + bell mouth | x |
| C | M28 Dreamstime mockup | mockup/seg | 0.106 | 51 | 0.256 | 230 | 0.174 | 0.48 | 26 | 8 | 6 | flared trapezoid + bell mouth | x |
| D | C1-2 JVC XR | photo/scan/seg | 0.065 | 31 | 0.172 | 155 | 0.170 | 0.50 | 3 | 7 | 17 | straight slot + bell mouth | x |
| D | C1-7 AGFA E-180 | photo/scan/seg | 0.074 | 36 | 0.262 | 236 | 0.271 | 0.48 | 0 | 7 | 0 | straight-walled slot | x |
| D | E1R flat blank | flat blank/sil | 0.050 | 24 | 0.222 | 200 | 0.196 | 0.50 | 17 | 8 | 12 | straight slot + bell mouth | x |
| D | E4F Agfa front | photo/scan/seg | 0.091 | 44 | 0.291 | 262 | 0.281 | 0.50 | 6 | 5 | 5 | straight-walled slot | x |
| D | R32F Scotch EG front | photo/scan/seg | 0.111 | 53 | 0.182 | 164 | 0.177 | 0.48 | -3 | 9 | 8 | straight-walled slot | x |
| E | C1-8 BASF E180 | photo/scan/seg | 0.184 | 88 | 0.093 | 84 | 0.111 | 0.62 | 0 | 10 | 0 | straight-walled slot | x |
| E | C2-4 BASF T160 | photo/scan/seg | 0.199 | 96 | 0.137 | 123 | 0.124 | 0.59 | 1 | 8 | 17 | straight slot + bell mouth | x |
| F | E6R flat wide blank (right) | flat blank/sil | 0.142 | 68 | 0.222 | 200 | 0.169 | 0.59 | 11 | 28 | 14 | flared trapezoid + bell mouth | x |

## 3. Statistics (25 unique sleeves: 20 photographed/scanned sleeves + 1 mockup + 4 flat die-cut blanks; vector art excluded; Rainbow T-120 counted once, since it appears in both Cutouts_2 and 30_Real_Rainbow and C2-3 is not counted)

| Quantity | min | median | max | our canvas px (min / med / max) |
|---|---|---|---|---|
| Depth / face width | 0.050 | 0.131 | 0.258 | 24 / 63 / 124 px |
| Depth / face height | 0.028 | 0.069 | 0.141 | 25 / 62 / 127 px |
| Mouth height / face height | 0.093 | 0.194 | 0.291 | 84 / 175 / 262 px |
| Floor flat height / face height | 0.027 | 0.124 | 0.281 | 24 / 112 / 253 px |
| Floor/mouth height ratio | 0.11 | 0.76 | 1.19 |  |
| Mouth centre y / face height | 0.279 | 0.558 | 0.748 |  |
| Wall angle (deg from horizontal, per wall) | -3 | 22 | 54 |  |
| Floor corner radius (px @ H=900) | 3 | 8 | 31 |  |
| Mouth (paper-corner) fillet radius (px @ H=900) | 0 | 8 | 28 |  |
| Face aspect w/h | 0.508 | 0.546 | 0.558 |  |

Vertical centre: 11/25 within 0.44-0.56 (centred), 12/25 in 0.56-0.75 (low), 2/25 above (Philips 0.28, flat-blank V 0.39). All five straight slots in archetype D sit at 0.50 +-0.02.

Mouth fillets: 16/25 outlines show a convex round on the PAPER corner where the sleeve edge meets the cut (the paper curves outward into the cut, a "bell mouth"), radius 5-28 px, median ~16 px; in the 13 hi-res scans: Blockbuster 26, Silver Shadow 25, Certron 24, Rainbow 19, BASF T160 17, Rainbow(T-120 scan) 11, Sony 12, flat-blank E6 14. Triangular wedges (Polaroid, Kodak, Hitachi, Generic) also have a rounded entry. Floor corners: slots/trapezoids R 4-12; wedge tips R 12-31 (tip is a rounded blunt point ~25 px wide, not a needle); only the big die-cut blank (E6) has R ~28 at the floor.

## 4. Archetypes (observed frequency, recommended parameter ranges)

All numbers in OUR canvas: face = x 119..600, y 0..900, notch cut into x = 600. min / typical / max, widened ~12% where n<3. `centre` = mouth centre / 900.

| Archetype | n (freq) | depth px | mouth px | floor px | centre y | wall deg | rF px | rM px |
|---|---|---|---|---|---|---|---|---|
| **A** deep_vee_wedge | 6 (24%) | 63 / 77 / 124 | 124 / 156 / 226 | 24 / 32 / 34 | 0.28 / 0.55 / 0.75 | 38 / 47 / 54 | 3 / 16 / 31 | 0 / 8 / 28 |
| **B** flared_trapezoid_deep | 6 (24%) | 32 / 82 / 93 | 92 / 160 / 186 | 78 / 98 / 133 | 0.65 / 0.69 / 0.74 | 17 / 23 / 38 | 4 / 6 / 17 | 0 / 15 / 24 |
| **C** flared_trapezoid_shallow | 5 (20%) | 29 / 51 / 61 | 160 / 188 / 230 | 138 / 142 / 157 | 0.48 / 0.50 / 0.68 | 21 / 26 / 37 | 7 / 8 / 10 | 0 / 0 / 26 |
| **D** straight_slot_shallow | 5 (20%) | 24 / 36 / 53 | 155 / 200 / 262 | 153 / 176 / 253 | 0.48 / 0.50 / 0.50 | -3 / 3 / 17 | 5 / 7 / 9 | 0 / 8 / 17 |
| **E** straight_slot_deep_narrow | 2 (8%) | 70 / 92 / 114 | 79 / 104 / 128 | 81 / 106 / 131 | 0.51 / 0.60 / 0.70 | 0 / 1 / 1 | 7 / 9 / 11 | 0 / 8 / 17 |
| **F** rounded_bellmouth_slot | 1 (4%) | 52 / 68 / 84 | 152 / 200 / 248 | 116 / 152 / 188 | 0.50 / 0.59 / 0.69 | 11 / 11 / 11 | 22 / 28 / 35 | 10 / 14 / 17 |

Descriptions
* **A V-wedge (24%)**: Polaroid, Kodak, Hitachi, Philips, Generic stripes, flat-blank V. Mouth 125-225, depth 63-124, no flat floor: ONE rounded tip arc, radius ~16 (3-31) px, tip chord 24-34 px at 90% depth; walls 25-54 deg; often asymmetric (one wall steeper, floor centre offset -34..+44 px from mouth centre, like Kodak/Avanti). Generic-stripes variant has a rounded (circular-arc) entry and a black recessed crescent at the tip.
* **B flared trapezoid (24%)**: Avanti, Sony T-120, Certron, Rainbow, Silver Shadow, JVC Dynarec (shallow outlier, depth 32 px). Walls 17-38 deg, floor 80-135 px, square-ish floor corners (R 4-17), strong bell-mouth fillets (R 5-25) on the paper corners.
* **C near-slot with slight flare (20%)**: Blockbuster, Maxell, Sony 6hrs, Dreamstime mockup, flat blank. Depth 29-61 px only, mouth 160-230. Centre 0.50 (4 of 5) or 0.68 (Blockbuster).
* **D shallow straight slot (20%)**: Agfa, Scotch, JVC XR, flat blank. Walls ~0-17 deg, mouth 155-262 px (the TALLEST mouths), always centred 0.50 +-0.02, corners R 5-9, rounded paper corners (R 0-17).
* **E deep narrow slot (8%)**: BASF E180/T160. Mouth only 79-128 px, depth 70-115, centre 0.59-0.62.
* **F rounded slot (4%, DESIGN-ONLY, n=1)**: the owner's die-cut blank (Example_6, a flat paper template, not a photographed tape). Floor R 22-35 and mouth fillet R 10-17 on a 10 deg flared slot; the ranges are +-12% around one sample, not observed variance. Keep as a low-weight variant.
* Not for use (vector art only): half-disc "D" notch (Example_8: depth ~63 px, mouth ~133 px, centre 0.18), rounded trapezoid near the top (Example_7, Reference_1-3, centre 0.18).

Suggested sampling: pick archetype by the frequencies; centre = 0.50 with p=0.42 (D: always 0.50), else uniform 0.56-0.75; 8% chance 0.28-0.42. Depth and mouth are mildly correlated (deep wedges are also tall); sample each uniformly inside the archetype min..max, then clamp the polygon to y in [0.1H, 0.9H].

### Construction recipe (per archetype)
1. Mouth points at x=600: (600, cy-m/2) and (600, cy+m/2). Floor points at x=600-d: (600-d, cy+dy-f/2), (600-d, cy+dy+f/2). Straight walls between them (dy = floor offset, 0 for B-F, +-<=40 for A).
2. Round the floor corners with radius rF (arc tangent to wall and floor), **clamped to rF <= floor_h/2** (a 24 px floor cannot carry two r=16 fillets). **Archetype A has no flat floor: replace the floor edge by ONE circular arc of radius ~16 px tangent to both walls** (tip chord ~24-34 px). Round the PAPER corners at the mouth with a convex fillet of radius rM tangent to the sleeve edge and the wall (the paper curves outward; the cut mouth is a hair wider than m at x=600).
3. Cut that polygon out of the paper layer; render the shell underneath (section 6). Do NOT stroke the polygon.

## 5. Real cassette proportions and the label

* Cassette (standard 188 x 104 x 25 mm): top face aspect measured **1.78** (VHS_Tape_Example, 562 x 316 px); thickness/length measured **0.125** (std 0.133) which is our spine (119 px = 0.132 H).
* Sleeve vs cassette (Dreamstime mockup, a rendered mockup, not a photo): tape length 662 px vs sleeve height 664 px = **0.997**, i.e. the cassette is flush with sleeve top and bottom. Tape width ~363 px (std ratio) vs sleeve 370 px = 0.98. Measured face aspect 0.546 matches 104/188 = 0.553. About 25% of the tape width lies under the sleeve; the notch exposes the first ~0.11-0.13 of the tape width at the mouth.
* **Label (paper) on the tape top face is centred on the tape's LONG axis**: centre at **0.500** (Dreamstime mockup), **0.506** (VHS_Tape_Example), **0.486** (real Paramount tape, RealVHSCovers_11); label length **0.38-0.42** of tape length, i.e. it spans ~0.29-0.71 of height, never near the ends. Across the short axis it spans ~0.50-0.61 of tape width and starts ~0.30 of the tape width in from the sleeve-side edge. Consequence: with the tape fully seated the label is **not visible through the notch**: it starts ~0.30 of the tape width in; even the deepest measured notch (Generic stripes, 0.258 W of the sleeve, ~0.20 of the tape width) stops short of it, and the median notch (0.131 W) exposes only ~0.10 of the tape width. If a pulled-out tape / label is ever drawn near a notch it must be centred at y = 0.50 H (+-0.02), independent of the notch centre. Side-view label (VHS_Tape_Example bottom strip) is a separate long strip x 0.18-0.97 of tape length - not seen through the face notch.

## 6. Rendering the exposed tape shell (no interior outline)

Measured on 22 shell crops: base colour **RGB median (45,44,44)**, luma 39-63 (min/median/max: 39/44/63; Silver Shadow and Blockbuster-back are the lighter 55-63). Slightly cool/neutral, never pure black. The notch floor and walls are the paper edge only; across the cut edge the profile is a 3-4 px step from paper to shell with no separate dark or light ring.

1. **Base fill**: flat (45,44,44) +-4; add very low-frequency mottling (+-2 luma, 60-120 px scale).
2. **Texture layer** (choose variant; all aligned axis-aligned except diamond):
   * square grid (35%): pitch 8-10 px both axes, 2 px grooves at base x0.6, cells at base +6..+10 luma (high-pass std 7-10). Rainbow, Certron, BASF.
   * ribbed (30%): vertical ribs pitch ~9.4 px x ~27.5 px between horizontal dividers (cells 7 x 25), grooves ~2 px, same luma as above; the outer ~30% of the depth (nearest the sleeve edge / x=600) is a smooth fine-stipple band (+-2.5 luma noise), grid only on the floor side. Blockbuster, Silver Shadow (verified by 5x zoom).
   * diamond grid (10%): 45 deg, pitch 7-9 px, 1.5 px grooves (Generic T-120); wedge tip gets a black recess crescent (luma ~15, 6-10 px).
   * fine stipple (25%): pitch 4.5-5.5 px, almost smooth (std 2-5 luma) (Agfa, Scotch, BASF E180).
   Texture lines are cropped by the cut polygon; do not draw a border around the texture. **Relative to the notch** (900-px space): median notch depth 62 px = ~7 grid cells deep (range 3-14); median mouth 175 px = ~19 square cells or ~6 rib cells tall. The pitch belongs to the cassette, not the notch: a deep A/B notch (90-125 px) shows 10-14 cells, a shallow D slot (24-53 px) only 3-6. Keep the pitch absolute (8-10 px) and do not scale it with notch size.
3. **Wall shadow** (sleeve edge on shell): visible in 7/22 scans: luma ratio at the wall 0.76-0.92 (median 0.85 where visible, else 1.0), width 3-5 px, recovers to base by 5 px; apply as an inner-edge multiply gradient x0.82 -> 1.0 over 4 px, stronger on the top wall.
4. **Rim highlight on the shell side**: none measurable (median +2 luma); skip.
5. **Paper-edge lighter line (sleeve thickness)**: visible in ~3/22 (Generic stripes, Silver Shadow, Scotch back) as a 1-3 px line +8..+20 luma over the local paper; add at 30% probability: 1.5 px, +10% luma, only along the diagonal/wall edges, not the mouth.
6. **Contact**: where the shell meets x=600 nothing is drawn (the shell continues off the face).
7. Never: inner outline/stroke, bevel line, drop shadow outside the paper cut, label inside a seated-tape notch.

## 7. Cross-check against the owner's rough traces
Traces (Cutouts_1/2) were used only as ROI seeds and IoU checks (median IoU 0.65; 0.85-0.92 on the clean Cutouts_2 scans). The traces slightly overstate depth on wedges (tip clipped) and understate the bell-mouth fillets; they get the archetype right in every case.
