# VHS family catalogue (33 builders in the v2 engine, 6 preset groups)

Reference-derived anatomy (55 game covers + ~120 real tape sleeves + the SteamGridDB fan-cover dumps): (A) black collector spine + full-bleed art, the dominant look; (B) colour spine from the art with a giant logo; (C) rental / TSR parchment; (D) poster wraps; plus brand-sleeve vocabulary (capacity numerals, rainbow fans / arcs, Memphis stamps, HQ / ULTRA COLOR chips, SP/LP/EP tables) and fan-cover styles (xerox grindhouse, Max Payne ink panel, LED dot art, Atari-logo stripes).

## Groups (the Style preset's broad choices; each family is in exactly one)
| Group | Families | Character |
|---|---|---|
| Retail Classic | collector, rental, poster, wrap, colorspine, overprint, tsrposter | what a shop shelf held: studio art, spine, chips |
| Art-Forward | cutposter, layered, paperprint, frostlabel | the picture is the cover; cut-outs, depth, minimal chrome |
| Graphic 80s | arcs, bars, sunset, ribbon, memphis, kids, brandblock | flat colour, stripes, geometry: the generic VHS template look |
| Paper & Print | paperback, typecard, gigposter, euro, obi, sleeve | typographic, editorial, printed matter |
| Pulp & Dark | grindhouse, horror, noir, noirpanel, budget | grit, ink, horror, exploitation |
| Screen & Tech | dotmatrix, retro, grid80, atari | synthwave, LED dots, arcade / Atari-logo looks |

## Families
| Family | Idea | Needs |
|---|---|---|
| poster | inset art + tape band, or art extended full-height with strip band; 5 spines | capsule |
| collector | black / art-coloured / frosted spine (emblem, vertical logo, framed thumbnail, chips, studio, VHS box); full-bleed hero + real logo; frames, grades, lockups | logo + hero best |
| rental | TSR parchment / black card, RENTAL labels, ruled window, round badge | logo optional |
| colorspine | spine colour from the art, giant vertical logo, rating, barcode | hero + logo best |
| wrap | picture runs across the spine (extend or overlay with frosted type) | capsule |
| overprint | whole artwork beside a strip (dark / tint / paper / glass), bleed only on a quiet edge | any |
| tsrposter | cream / kraft rental sleeve, rounded poster window, red bands | any |
| cutposter | the character cut out and worked into a graphic cover (giant tape code, stripes in the subject's hues, soft shadow); subject-gated | subject |
| layered | full-bleed picture + a stripe set printed OVER it + the subject put back in front (needs a depth / subject mask) | subject |
| paperprint | art feathered onto bright paper, outlined logo, bold colour spine | logo |
| frostlabel | frosted label plate over the art with a spec strip (cells / barcode) on the bare plate | any |
| arcs | brushed ground, thick rainbow arches swinging up behind an arch / round / rounded window with a mat and shadow, echo fan, format plate (v2 rebuild) | any |
| bars, sunset, ribbon, memphis, kids, brandblock | 80s graphic templates with mirror / full-bleed variants, recording tables, chips, stamps, wedges | any |
| paperback | pulp paperback cover | any |
| typecard | all lettering on a flat colour, stacked title set edge to edge, small picture tile | any |
| gigposter | screenprint poster graded into 2-3 spot inks, misregistered shadow, ticket stub | any |
| euro, obi | minimal euro sleeve; Japanese obi strip | any |
| sleeve | numeral / fan / ring motifs from real tape brands on cream / black paper; picture window on a shadow, foot stripes run across the face | any |
| grindhouse | xerox / photocopy: one spot colour + black, halftone, "NOW ON VIDEO" burst | any |
| horror | art crushed toward black / red, blood drips, Creepster title | any |
| noir | black sleeve, warm light leak, big logo corner | hero + logo |
| noirpanel | black sleeve, white panel carrying the SUBJECT as a hard two-tone ink print (Max Payne 3 look), red title; falls back to flat-art ink or another family | subject |
| budget | one-colour black release, slogan header, duotone window, re-inked wordmark | logo |
| dotmatrix | the picture re-drawn as a grid of LED dots; title + spine lettering laid crisp over the dots on dark banners | any |
| retro | synthwave frame (grid, gradient, neon title) | any |
| grid80 | graph-paper 80s card with chips and stripes | any |
| atari | Arc Raiders / Atari-logo stripe loops around the cut-out character; stripe-stack spine | subject |

Labels (shared pass): rental sticker, starburst badge, NEW ribbon, age-rating box, review-score stamp, studio emblem / mark, masking-tape marker label; extras: Hi-Fi / NTSC marks, laurels, banners, price stickers, seals, holo, barcode, VHS box.

Where to read: `assets/reference-implementation/vhs_engine.py` (`BUILDERS`, `FAMILY_WEIGHTS`, `STYLE_SCHEMA`, `art_direct`) and `presets.py` (`GROUPS`).
