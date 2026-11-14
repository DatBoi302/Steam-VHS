# Fitting artwork without warping

Never stretch. Scale uniformly, then either crop or **invent** the missing rows/columns.

## Canvas extension (Over-the-Hill effect: sky and grass grown beyond the art)
`extend_lab.py` extends the TOP edge; flip/transpose the array for other sides (`extend_side`). Three modes, chosen **per edge by a critic**:
- `detail`: mirrored thin strip (<= 26 px, so titles near the edge can never ghost) high-frequency detail + the edge gradient continued with exponential decay. For skies, ground, gradients.
- `quilt`: patch synthesis (14 px blocks of high-frequency layer from the plain band beside the edge, matched to the row already placed, re-use penalty, shape-bearing blocks excluded). For stars, clouds, speckle.
- `soft`: reflected content blurred with distance, drifting to a low-percentile edge colour (bright logos must not tint the haze). For busy edges.
`critic()` renders every candidate and scores seam jump, stray edges (stronger gradients than the plain band has = copied shapes), texture mismatch, plus a small prior favouring `detail`. Lowest score wins. Invent at most ~30-46 % of the picture height; beyond that crop instead (tiled blocks on flat posters showed up when 25 % of a poster was invented).

## Saliency crop
`crop_window(img, y0, y1, aspect)`: pan a window to the most salient columns/rows (edges + colour deviation), centred slightly. Used for heroes, windows, emblems (`subject_crop` avoids the bands where logos print).

## Wide pictures in tall windows
`wide_art`: full width in the middle, graded haze above/below. `unletterbox`: Steam builds some capsules by centring a small header on a blurred copy; detect by the row-sharpness profile and keep only the sharp band (0 false positives on 49 capsules).

## Logos as titles (`logo_engine.py`)
`load_logo` strips glow (alpha floor), trims to the bbox, rejects opaque pictures. Recolour modes: original | mono | accent | duo | auto. `lift` keeps hues but moves lightness away from the background until legible; `spine_ready` recolours single-tone logos to the ink colour but keeps sticker-style / multi-tone logos (recolouring turned one into a blob); `fit_spine` rotates 90 deg when that is bigger, upright for stacked/square logos; `composite` adds soft shadow/outline; when a coloured logo still does not contrast, darken/lighten the art *behind* it rather than recolouring.
When a logo is printed as the title, use the **title-free hero** art (so the name never appears twice) and gate it with `hero_ok` (contrast, edge energy, brightness, washed-out test); fall back to the capsule with its baked title.

## Emblem logic
A round spine emblem must show something meaningful: the game ICON, else a SUBJECT crop of the title-free key art, else a monogram. A circle with a barely visible repeat of the cover reads as a bug.
