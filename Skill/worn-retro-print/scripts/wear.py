#!/usr/bin/env python3
"""wear.py - make ANY flat picture look like a printed, handled, aged object (generic core of the worn-retro-print skill).

    python wear.py in.png out.png [--profile mint|rental|sunned|basement] [--wear 1.2] [--seed 7] [--paper cream|white|kraft] [--hinge-x 120]
    from wear import apply_wear;  img = apply_wear(Image.open(..), profile='rental', wear=1.2, seed=3)

The model (see references/print-model.md): result = paper x ink_transmittance x shade (+ gloss).  Damage never paints on top: it REMOVES ink (transmittance -> 1, paper shows),
which is why it reads as part of the print.  Every effect is its own layer, driven by one seeded noise bank and one height map (folds), so lighting and cracks agree.
Deps: numpy, opencv-python, pillow.  Pure function of (image, profile, wear, seed)."""
import argparse
import numpy as np, cv2
from PIL import Image

PROFILES = {   # multipliers per damage layer (x wear). rim = speckled lip, seam = broken hinge streak, fade = sun, stain = water
    'mint':     dict(edge=.35, crack=.25, scuff=.2, rub=.2, grime=.3, rim=.12, seam=.10, fade=0., stain=0., corner=.35, paper=.0),
    'rental':   dict(edge=1., crack=1., scuff=1., rub=1., grime=1., rim=.55, seam=.50, fade=.12, stain=0., corner=.9, paper=.2),
    'sunned':   dict(edge=.7, crack=.6, scuff=.6, rub=.8, grime=.6, rim=.4, seam=.4, fade=1., stain=0., corner=.5, paper=.9),
    'basement': dict(edge=1.1, crack=.9, scuff=.8, rub=1., grime=1.6, rim=.85, seam=.6, fade=.2, stain=1., corner=1., paper=.5),
}
PAPERS = {'cream': (246, 242, 230), 'white': (250, 249, 246), 'kraft': (214, 188, 150)}


class Noise:
    """seeded, cached noise bank: lf = low frequency (blobs), hf = fine grain (speckle). keys make each effect independent of the others."""
    def __init__(s, seed, h, w): s.seed, s.h, s.w, s.c = seed, h, w, {}
    def lf(s, size, k):
        key = ('l', size, k)
        if key not in s.c:
            a = np.random.default_rng(s.seed * 1000 + k).random((s.h // size + 2, s.w // size + 2)).astype(np.float32)
            a = cv2.resize(a, (s.w, s.h), interpolation=cv2.INTER_CUBIC); s.c[key] = (a - a.min()) / (a.max() - a.min() + 1e-6)
        return s.c[key]
    def hf(s, k, blur=.8):
        key = ('h', k, blur)
        if key not in s.c:
            a = cv2.GaussianBlur(np.random.default_rng(s.seed * 1000 + k).random((s.h, s.w)).astype(np.float32), (0, 0), blur); s.c[key] = (a - a.min()) / (a.max() - a.min() + 1e-6)
        return s.c[key]


def blur(m, r): return cv2.GaussianBlur(np.clip(m, 0, 1).astype(np.float32), (0, 0), r)


def crease(n, yy, xx, p0, p1, amp, k, w=1.3, taper=True, straight=False):
    """one fold line: returns (height contribution, ink-crack mask, ink-rub mask). straight=True for machine folds (spine hinge): ~1px wobble, ink breaks only in patches."""
    (x0, y0), (x1, y1) = p0, p1; L = np.hypot(x1 - x0, y1 - y0) + 1e-6; nx, ny = (y1 - y0) / L, -(x1 - x0) / L
    t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / L ** 2; wob = .16 if straight else 1.
    base = (xx - x0) * nx + (yy - y0) * ny + wob * (9 * (n.lf(60, k) - .5) + 3 * (n.lf(15, k + 1) - .5))
    inside = ((t > 0) & (t < 1)).astype(np.float32); env = (np.sin(np.clip(t, 0, 1) * np.pi) ** .5 if taper else 1.) * (.3 + .7 * n.lf(50, k + 2)) * inside
    prof = -np.exp(-(base / w) ** 2) + .55 * np.exp(-((base - 2.6) / (2.2 * w)) ** 2) - .5 * np.exp(-(base / 5.5) ** 2)       # sharp valley + soft shoulder
    jag = .28 if straight else 1.; dj = base + jag * (7 * (n.hf(k + 3, .7) - .5) + 3 * (n.hf(k + 6, 1.6) - .5))
    line = np.exp(-(dj / (w * (.7 + 1.1 * n.lf(14, k + 7)) * (.7 if straight else 1.))) ** 2)
    crack = ((line * (.4 + .6 * n.lf(18, k + 4)) * env) > .30) & (n.hf(k + 5, .5) > .36)
    rub = np.exp(-(base / (w * 3.2)) ** 2) * env * n.lf(10, k + 8)
    return amp * prof * env, crack.astype(np.float32), rub


def fold_plan(rng, h, w):
    """a DIFFERENT set of big folds per seed (a fixed '/_' on every item reads as a stamp). returns [(p0, p1, amp)]"""
    pat = rng.choice(['clean', 'diag', 'two', 'across', 'upright', 'corner', 'crumple', 'x'], p=[.14, .26, .12, .12, .08, .12, .12, .04]); out = []
    def pt(e): return {'t': (rng.uniform(.1 * w, .95 * w), 0.), 'b': (rng.uniform(.1 * w, .95 * w), h - 1.), 'l': (0., rng.uniform(.08 * h, .92 * h)), 'r': (w - 1., rng.uniform(.08 * h, .92 * h))}[e]
    def edge_fold(amp):
        a, b = rng.choice(['t', 'b', 'l', 'r'], 2, replace=False); out.append((pt(a), pt(b), amp))
    if pat in ('diag', 'two'): edge_fold(rng.uniform(1.0, 1.8))
    if pat == 'two': edge_fold(rng.uniform(.6, 1.2))
    if pat == 'across': y = rng.uniform(.3 * h, .7 * h); out.append(((0., y), (w - 1., y + rng.uniform(-14, 14)), rng.uniform(.9, 1.5)))
    if pat == 'upright': x = rng.uniform(.3 * w, .85 * w); out.append(((x, 0.), (x + rng.uniform(-12, 12), h - 1.), rng.uniform(.8, 1.4)))
    if pat == 'corner': L = rng.uniform(.1 * w, .3 * w); out.append(((L, 0.), (0., L), rng.uniform(1.0, 1.6)))
    if pat == 'x': edge_fold(rng.uniform(.9, 1.4)); edge_fold(rng.uniform(.7, 1.2))
    if pat == 'crumple':
        cx, cy = rng.uniform(.3 * w, .8 * w), rng.uniform(.15 * h, .85 * h)
        for _ in range(int(rng.integers(4, 8))):
            a = rng.uniform(0, np.pi); l = rng.uniform(.05 * w, .2 * w); ox, oy = rng.normal(0, .06 * w, 2); out.append(((cx + ox - l * np.cos(a), cy + oy - l * np.sin(a)), (cx + ox + l * np.cos(a), cy + oy + l * np.sin(a)), rng.uniform(.5, 1.)))
    for _ in range(int(rng.integers(1, 7))):
        a = rng.uniform(0, np.pi); c = (rng.uniform(.1 * w, .9 * w), rng.uniform(.08 * h, .92 * h)); l = rng.uniform(.04 * w, .12 * w); out.append(((c[0] - l * np.cos(a), c[1] - l * np.sin(a)), (c[0] + l * np.cos(a), c[1] + l * np.sin(a)), .5))
    return out


def ink_treat(A, n):
    """picture -> 'ink': slight bleed, capped saturation, lifted blacks, whites -> paper, CMYK-style misregistration, grain instead of a wash"""
    A = cv2.GaussianBlur(A, (0, 0), .45); g = A.mean(2, keepdims=True); A = g + (A - g) * .93; A = .045 + .925 * A; A = A * np.array([1., .995, .965], np.float32)
    A = A.copy(); A[..., 0] = np.roll(A[..., 0], 1, 1); A[..., 2] = np.roll(A[..., 2], -1, 0)
    return np.clip(A + (n.hf(41, .6)[..., None] - .5) * .10 * (1 - .5 * np.abs(A - .5) * 2), 0, 1)


def apply_wear(img, profile='rental', wear=1.2, seed=1, paper='cream', hinge_x=None, tear=None):
    """img: PIL RGB (any size). hinge_x: x of a machine-straight fold (a spine), None = none. returns PIL RGB."""
    pf = PROFILES[profile]; im = img.convert('RGB'); w, h = im.size; n = Noise(seed, h, w); rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); T = ink_treat(np.asarray(im, np.float32) / 255, n); T = T * (.95 + .05 * n.hf(5, .6)[..., None])
    pap = np.array(PAPERS[paper] if isinstance(paper, str) else paper, np.float32)[None, None, :] * (.95 + .08 * n.hf(2, .7)[..., None] + .03 * n.lf(8, 3)[..., None]); pap = pap * (1 - np.array([0, .04, .14], np.float32) * pf['paper'])
    de = np.minimum.reduce([xx, w - 1 - xx, yy, h - 1 - yy]); sc = min(w, h) / 600.
    if pf['fade'] > 0:                                                                                       # sun: cyan / magenta ink fades first -> warm, pale
        f = np.clip(pf['fade'] * min(wear, 2.2) * .55 * (.4 + .5 * (1 - xx / w)) * (.8 + .4 * n.lf(80, 90)), 0, .85)[..., None]; T = T + (1 - T) * f * np.array([.75, .55, .22], np.float32)
    folds = ([(( hinge_x, 0.), (hinge_x, h - 1.), 2.4, True)] if hinge_x else []) + [(a, b, amp, False) for a, b, amp in fold_plan(rng, h, w)]
    Hm = 7 * n.lf(90, 7) + 1.5 * n.lf(20, 8); crack = np.zeros((h, w), np.float32); rub = crack.copy()
    for i, (a, b, amp, straight) in enumerate(folds):
        dh, ck, rb = crease(n, yy, xx, a, b, amp, 20 + 9 * i, 1.6 if straight else 1.2, not straight, straight); Hm = Hm + dh; crack = np.maximum(crack, ck); rub = np.maximum(rub, rb)
    gy, gx = np.gradient(Hm); g = gx * .75 + gy * .65; shade = np.clip(1 + .42 * wear ** .5 * g, .45, 1.55); spec = np.clip(g - .30, 0, None) * 16 * wear ** .5
    e = np.exp(-de / (6. * sc)); s_ = e * (.4 + 1.1 * n.lf(25, 11)) + .5 * (n.hf(12, 1.1) - .5) + .1
    edge = blur(s_ > (.62 - .10 * (wear * pf['edge'] - 1)), .6) * min(1, .4 + pf['edge'])
    crack = blur(crack, .45) * min(.95, .6 * wear * pf['crack']); rub = rub * .30 * min(1.3, wear) * pf['rub']
    aniso = cv2.resize(cv2.resize(n.lf(3, 15), (w, max(1, h // 6)), interpolation=cv2.INTER_CUBIC), (w, h), interpolation=cv2.INTER_CUBIC)
    scuff = blur((aniso > .80) & (n.lf(40, 16) > .62), .6) * (.15 + .85 * np.exp(-de / (70. * sc))) * .6 * wear * pf['scuff']
    rim = blur((de < 2 + 4.5 * n.lf(12, 91) * sc) & (n.hf(90, .8) > .40), .5) * min(1., pf['rim'] * wear)
    parts = [edge, crack, scuff, rub, rim]
    if hinge_x:
        gate = (np.interp(np.arange(h) / 34., np.arange(h // 34 + 3), np.random.default_rng(seed + 5).random(h // 34 + 3)) > .36)[:, None]; parts.append(np.exp(-((xx - hinge_x) / 1.4) ** 2) * gate * min(.9, pf['seam'] * wear * .75))
    if pf['stain'] > 0:                                                                                      # water: tide-line + tint + cockled paper
        fld = .65 * n.lf(110, 60) + .35 * n.lf(40, 61); fld = (fld - fld.min()) / (fld.max() - fld.min() + 1e-6); th = .60 - .08 * min(wear, 2); wet = blur(fld > th, 4.); ring = np.exp(-((fld - th) / .011) ** 2) * (.45 + .55 * n.hf(64, .8)); parts.append(ring * .22 * pf['stain'])
    L = np.clip(np.maximum.reduce(parts), 0, 1)[..., None]; grime = 1 - .16 * wear * pf['grime'] * np.exp(-de / (30. * sc))[..., None] * (.5 + n.lf(30, 17)[..., None])
    out = pap * grime * (L + (1 - L) * T) * shade[..., None] + spec[..., None]                               # subtractive print model
    if pf['stain'] > 0: k = pf['stain'] * min(wear, 2) / 1.3; out = out * (1 - np.clip(wet * .30 * k, 0, .8)[..., None] * np.array([.10, .18, .34], np.float32)); out = out * (1 - np.clip(ring * .40 * k, 0, .8)[..., None] * np.array([.28, .40, .60], np.float32))
    out += 255 * (np.clip(1 - np.abs(xx + yy * .55 - .72 * w) / (.38 * w), 0, 1) ** 2 * .06)[..., None]        # gloss sheen
    out *= (1 - .35 * (n.hf(33, .5) > .988)[..., None]); out += 40 * (n.hf(34, .5) > .99)[..., None]; out += (n.hf(21, .5)[..., None] - .5) * 14      # dust, grain
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--profile', default='rental', choices=list(PROFILES)); ap.add_argument('--wear', type=float, default=1.2)
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--paper', default='cream'); ap.add_argument('--hinge-x', type=int)
    a = ap.parse_args(); apply_wear(Image.open(a.src), a.profile, a.wear, a.seed, a.paper, a.hinge_x).save(a.dst); print('wrote', a.dst)
