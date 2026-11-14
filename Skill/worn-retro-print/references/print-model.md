# The print model

## Why subtractive
Real print = ink on paper. Light passes through ink, reflects off paper, passes back: `result = paper x ink_transmittance`. Wear that scrapes ink makes `transmittance -> 1` locally, so the paper tone shows. This one equation gives, for free: edge chips that are paper-coloured, cracks that follow the art's own colours, scuffs that lighten dark areas more than light ones, and white-on-black chips on black frames.

```
T      = ink(picture + type + labels)            # flat sheet, 1.0 = unprinted paper
L      = max(edge, crack, scuff, rub, rim, seam, stain, corner_loss ...)   # 0..1 'ink removed' per layer
out    = paper * grime * (L + (1-L)*T) * shade + gloss      # shade/gloss from the height map
```
`scripts/wear.py` implements exactly this; `apply_wear` is the reference.

## Ink treatment (before any damage)
Printed art is not a screen picture. Apply: slight blur (ink bleed ~0.45 px), saturation cap (~7 %), lifted blacks (+0.045) and whites pulled to paper (x0.925), faint warm cast, 1 px channel misregistration (R shifted +x, B shifted +y), grain that fades in mid-tones. Grain beats a flat colour wash: a wash shifts hues (a blue sky turned teal in an early test).

## Paper
Neutral cream with low-frequency mottling (`lf`) and fine fibre (`hf`). Keep the paper nearly neutral: tint belongs to wear profiles (sunned/basement), not the base.

## Height map -> light
One height map `Hm` = sum of fold profiles + broad warp. Its gradient gives shading (`shade = 1 + k*(gx*.75 + gy*.65)`, one light direction) and specular catch-lights on crests. Cracks and rub are masks built from the same fold lines, so ridge, shadow and ink loss line up. Folds drawn as thin dark lines read as pen strokes: use a sharp valley + soft shoulder profile and an amplitude envelope that tapers and varies along the fold.

## Seeded noise bank
Every effect takes its own noise key (`lf(size, k)` blobs, `hf(k, blur)` speckle) from one seeded bank, so effects are independent, cached, and the whole render is a pure function of the seed.

## Surface layers on top (not subtractive)
Stickers (own drop shadow, edge lift, residue), dust specks, gloss sheen, grain. Stickers are objects ON the surface: render them after the subtractive pass and shade them with the same height map.
