# Docs map
- **Guides / status** (top-level `.md`): `IDEAS-AND-FEEDBACK.md` (running log of rulings + rounds), `REVIEW-WORKFLOW.md`, `CONSTRAINTS-AUDIT.md`, `CUTOUT-SPEC.md`, `SGDB-FINDINGS.md`, `MODEL-RESULTS.md` / `MODEL-OPTIONS.md`, `PLAN.md`, `INTEGRATION.md`, `PLUGIN-UX.md`.
- **`Examples/`** references (see `Examples/README.md`); **`Reviews/`** the owner's review notes + screenshots; **`Corpus/`** engine test data (capsules, scans, caches; `ref55/` holds ~870 MB of old render folders `out_*`, `t*` that can be deleted when the owner agrees).

*Up-To-Date Documentation will land in this here `Docs` folder. Current project status is in the pre-planning phase & thus Documentation is limited.*

---

*The documentation below was written specifically in reference to the Overlays that were built for a program of the name Steam Grunge Editor. Documentation has been kept for posterity and possible usefulness - however the projects scope has expanded past purely Steam Grunge Editor.*

# VHS overlay v2 (600x900)

## Fit modes (pick by how much crop you accept)
| File | Art X / Y / W / H | Bands | Crop of a 2:3 image |
|---|---|---|---|
| 1-Full | 120 / 0 / 480 / 900 | none | ~20% of width |
| 2-ThreeQuarter-Bottom | 120 / 0 / 480 / 810 | bottom | ~11% |
| 3-ThreeQuarter-Top | 120 / 90 / 480 / 810 | top | ~11% |
| 4-Letterbox-NoCrop | 120 / 90 / 480 / 720 | top + bottom | none |

All four contain every layer; only art slot and band visibility differ, so you can switch modes by hand.

## Layer groups (names are prefixed)

- `[SPINE 1-7]` black, retro stripes, rainbow, yellow grid, burgundy, bone, red. Each has a `title (edit)` text layer. Show one pair.
- `[BAND 1-3]` black / cream-retro / yellow strips, top + bottom.
- `[LABEL]` 9 optional marks. Hidden by default.
- `Wear`: edge scuffs light/medium/heavy, scratches A/B, grime normal/heavy, sheen A/B, chips.
- `[EXTRA]` heavy corners, water stain, dust, diagonal fold, sticker residue, scanlines.

## Flat overlays
`flat/` 600x900 and `flat-HD/` 1200x1800, one per spine. No title text; they cover the left 120px of the art.

Regenerate or tweak: `python final.py` (needs vhs2.py, Pillow, numpy, the editor's Steelfish font and VHS textures in /mnt/user-data/uploads).
