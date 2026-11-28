"""Height map / base damage: creases, folds, tears, corner wear.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import math
import numpy as np
from engine.base import W, H, yy, xx
from engine.draw import blur

# ---------------------------------------------------------------- height map / damage
def crease_full(n, p0, p1, amp, k, taper=True, w=1.3, hinge=False):
    (x0, y0), (x1, y1) = p0, p1; L = np.hypot(x1 - x0, y1 - y0); nx, ny = (y1 - y0) / L, -(x1 - x0) / L
    t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / L ** 2
    wob = .16 if hinge else 1.                                                                   # spine hinge is a machine-straight fold: ~1px wobble, not a wavy crease
    base = (xx - x0) * nx + (yy - y0) * ny + wob * (9 * (n.lf(60, k) - .5) + 3 * (n.lf(15, k + 1) - .5))
    inside = ((t > 0) & (t < 1)).astype(np.float32)
    env = (np.sin(np.clip(t, 0, 1) * np.pi) ** .5 if taper else 1.) * (.3 + .7 * n.lf(50, k + 2)) * inside
    prof = -np.exp(-(base / w) ** 2) + .55 * np.exp(-((base - 2.6) / (2.2 * w)) ** 2) - .5 * np.exp(-(base / 5.5) ** 2)   # sharp valley + soft fold shoulder
    jag = .28 if hinge else 1.
    dj = base + jag * (7 * (n.hf(k + 3, .7) - .5) + 3 * (n.hf(k + 6, 1.6) - .5))                                         # jagged ink-crack path
    line = np.exp(-(dj / (w * (.7 + 1.1 * n.lf(14, k + 7)) * (.7 if hinge else 1.))) ** 2)
    if hinge:                                                                                                                  # ink only breaks in patches, mostly near the head/foot of the case where it flexes
        dend = np.minimum(yy, H - 1 - yy); gate = np.clip((n.lf(34, k + 9) - .50) / .14, 0, 1) * .75 + np.exp(-dend / 55.) * .9
        line = line * np.clip(gate, 0, 1.2)
    crack = ((line * (.4 + .6 * n.lf(18, k + 4)) * env) > .30) & (n.hf(k + 5, .5) > .36)
    rub = np.exp(-(base / (w * 3.2)) ** 2) * env * n.lf(10, k + 8)                                                          # ink rubbed thin at crest
    return amp * prof * env, crack.astype(np.float32), rub

CREASE_MARGIN = 96                                                                                   # px beyond the segment bbox that can still hold non-zero crease terms (verified bit-exact by bench.py --compare)
_XX, _YY = xx, yy
def crease(n, p0, p1, amp, k, taper=True, w=1.3, hinge=False, roi=False):
    (x0, y0), (x1, y1) = p0, p1; L = np.hypot(x1 - x0, y1 - y0); nx, ny = (y1 - y0) / L, -(x1 - x0) / L
    ya, yb = max(0, int(math.floor(min(y0, y1))) - CREASE_MARGIN), min(H, int(math.ceil(max(y0, y1))) + CREASE_MARGIN + 1); xa, xb = max(0, int(math.floor(min(x0, x1))) - CREASE_MARGIN), min(W, int(math.ceil(max(x0, x1))) + CREASE_MARGIN + 1)
    sl = (slice(ya, yb), slice(xa, xb)); xx, yy = _XX[sl], _YY[sl]; lf = lambda sz, kk: n.lf(sz, kk)[sl]; hf = lambda kk, bb: n.hf(kk, bb)[sl]                      # ROI: every term is exactly 0 beyond ~75px of the segment; slices of the SAME cached noise keep output bit-identical
    t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / L ** 2
    wob = .16 if hinge else 1.                                                                   # spine hinge is a machine-straight fold: ~1px wobble, not a wavy crease
    base = (xx - x0) * nx + (yy - y0) * ny + wob * (9 * (lf(60, k) - .5) + 3 * (lf(15, k + 1) - .5))
    inside = ((t > 0) & (t < 1)).astype(np.float32)
    env = (np.sin(np.clip(t, 0, 1) * np.pi) ** .5 if taper else 1.) * (.3 + .7 * lf(50, k + 2)) * inside
    prof = -np.exp(-(base / w) ** 2) + .55 * np.exp(-((base - 2.6) / (2.2 * w)) ** 2) - .5 * np.exp(-(base / 5.5) ** 2)   # sharp valley + soft fold shoulder
    jag = .28 if hinge else 1.
    dj = base + jag * (7 * (hf(k + 3, .7) - .5) + 3 * (hf(k + 6, 1.6) - .5))                                         # jagged ink-crack path
    line = np.exp(-(dj / (w * (.7 + 1.1 * lf(14, k + 7)) * (.7 if hinge else 1.))) ** 2)
    if hinge:                                                                                                                  # ink only breaks in patches, mostly near the head/foot of the case where it flexes
        dend = np.minimum(yy, H - 1 - yy); gate = np.clip((lf(34, k + 9) - .50) / .14, 0, 1) * .75 + np.exp(-dend / 55.) * .9
        line = line * np.clip(gate, 0, 1.2)
    crack = ((line * (.4 + .6 * lf(18, k + 4)) * env) > .30) & (hf(k + 5, .5) > .36)
    rub = np.exp(-(base / (w * 3.2)) ** 2) * env * lf(10, k + 8)                                                          # ink rubbed thin at crest
    if roi: return sl, amp * prof * env, crack.astype(np.float32), rub                                                  # the three terms on their own box only: the caller accumulates them in place (no 3 full-frame arrays per crease)
    o0 = np.zeros((H, W), np.float32); o1 = np.zeros((H, W), np.float32); o2 = np.zeros((H, W), np.float32); o0[sl] = amp * prof * env; o1[sl] = crack; o2[sl] = rub
    return o0, o1, o2

def _edge_pt(rng, edge):
    return {'t': (float(rng.uniform(140, 590)), 0.), 'b': (float(rng.uniform(140, 590)), float(H - 1)), 'l': (125., float(rng.uniform(60, 840))), 'r': (599., float(rng.uniform(60, 840)))}[edge]

def fold_plan(rng, wr, pf):
    """the sleeve's big folds + crumple marks, drawn from DIFFERENT patterns per cover (was one fixed '/_' shape on every cover). returns [(p0, p1, amp, taper, width)]"""
    pat = rng.choice(['clean', 'diag', 'diag', 'two', 'across', 'corner', 'upright', 'crumple', 'crumple', 'x'], p=[.14, .16, .10, .12, .12, .12, .08, .10, .04, .02]); out = []
    def edge_fold(amp, w_, e0=None, e1=None, taper=True):
        es = ['t', 'b', 'l', 'r']; a = e0 or es[int(rng.integers(0, 4))]; b = e1 or [e for e in es if e != a][int(rng.integers(0, 3))]
        for _ in range(8):
            p0, p1 = _edge_pt(rng, a), _edge_pt(rng, b)
            if np.hypot(p0[0] - p1[0], p0[1] - p1[1]) > 260: break
        out.append((p0, p1, amp, taper, w_))
    if pat == 'diag': edge_fold(rng.uniform(1.0, 1.8), 1.3)
    elif pat == 'two': edge_fold(rng.uniform(1.0, 1.7), 1.3); edge_fold(rng.uniform(.6, 1.2), 1.1)
    elif pat == 'across':
        y = rng.uniform(260, 640); out.append(((125., y + rng.uniform(-14, 14)), (599., y + rng.uniform(-14, 14)), rng.uniform(.9, 1.5), True, 1.3))
    elif pat == 'upright':
        x = rng.uniform(200, 520); out.append(((x + rng.uniform(-12, 12), 0.), (x + rng.uniform(-12, 12), float(H - 1)), rng.uniform(.8, 1.4), True, 1.2))
    elif pat == 'corner':
        c = int(rng.integers(0, 4)); L = rng.uniform(90, 190); (cx_, cy_) = [(125., 0.), (599., 0.), (125., float(H - 1)), (599., float(H - 1))][c]; sx = 1 if cx_ < 300 else -1; sy = 1 if cy_ < 450 else -1
        out.append(((cx_ + sx * L, cy_), (cx_, cy_ + sy * L), rng.uniform(1.0, 1.6), True, 1.2))
    elif pat == 'x':
        edge_fold(rng.uniform(.9, 1.4), 1.2, 't', 'b'); edge_fold(rng.uniform(.7, 1.2), 1.1, 'l', 'r')
    elif pat == 'crumple':
        cx_, cy_ = rng.uniform(190, 540), rng.uniform(140, 760)
        for _ in range(int(rng.integers(4, 8))):
            a = rng.uniform(0, np.pi); l = rng.uniform(40, 120); ox, oy = rng.normal(0, 40, 2); out.append(((cx_ + ox - l * np.cos(a), cy_ + oy - l * np.sin(a)), (cx_ + ox + l * np.cos(a), cy_ + oy + l * np.sin(a)), rng.uniform(.5, 1.0), True, 1.0))
    for i in range(int(rng.integers(1, 7))):                                        # small stray creases everywhere
        a = rng.uniform(0, np.pi); c = (rng.uniform(150, 560), rng.uniform(80, 820)); l = rng.uniform(25, 70)
        out.append(((c[0] - l * np.cos(a), c[1] - l * np.sin(a)), (c[0] + l * np.cos(a), c[1] + l * np.sin(a)), .5, True, 1.0))
    return out

def noise1d(rng, length, scales=((60, 1.), (14, .6), (4, .35), (1.3, .2))):
    out = np.zeros(length, np.float32)
    for sc, a in scales:
        pts = rng.random(int(length / sc) + 3); out += a * np.interp(np.arange(length) / sc, np.arange(len(pts)), pts)
    return (out - out.min()) / (out.max() - out.min())

EDGE_STIP_S = 1.5; EDGE_STIP_K = 2.4      # base edge: size (px) and strength of the ink-fleck map in the fade halo (was .6 px: pixel-level confetti; owner B1 2026-11-21)
TEAR_JIT = 2.6      # px of fibre jitter on the torn-rim boundary
def tear_masks(rng, n, wear):
    side = rng.choice(['top', 'bottom', 'right', 'bottom', 'right'])
    s, dist = {'top': (xx, yy), 'bottom': (xx, H - 1 - yy), 'right': (yy, W - 1 - xx)}[side]
    smax = W if side != 'right' else H; L = rng.uniform(80, 170); s0 = rng.uniform(140 if side != 'right' else 60, smax - L - 20)
    u1 = (np.arange(smax) - s0) / L; env = np.where((u1 > 0) & (u1 < 1), np.sin(np.clip(u1, 0, 1) * np.pi) ** .6, 0)
    depth1 = env * rng.uniform(6, 15) * min(1.4, wear) * (.35 + .9 * noise1d(rng, smax)); lipw1 = (1.3 + 2.2 * noise1d(rng, smax)) * (env > 0)
    si = np.clip(s.astype(int), 0, smax - 1); dep = depth1[si]; lw = lipw1[si]; inside = (env[si] > 0)
    dj = dist + TEAR_JIT * (n.hf(57, .8) - .5) * 2 + TEAR_JIT * .6 * (n.hf(58, 2.2) - .5) * 2                          # the torn rim is fibrous, not a clean dome (owner B1 2026-11-21)
    hole = (dj < dep) & inside; lip = (dj >= dep) & (dj < dep + lw) & inside
    return blur(hole, .7), blur(lip, .45), dist, dep, inside

# ---------------------------------------------------------------- render
SPECK_S = 1.7; SPECK_W = .10      # size (px) and softness of the thresholded noise behind the spine-cap and rim wear (was .7-.8 px hard threshold = black pixel confetti on the spine ends; owner B1 2026-11-21)
CORNER_ROI = 96; CORNER_JIT = 11.      # corner loss boundary noise (px, size ~1.8 px): was 7 px at .9 px = pixel confetti (owner B1 2026-11-21)
def corner_wear(n, rng, k, wr):
    """worn corners like old playing cards (NOT dog-ears): ink lost in a ragged quarter-disc, board fibre exposed in the tip, slightly rounded edge.
    returns (ink_loss, board, outside) masks"""
    loss = np.zeros((H, W), np.float32); board = loss.copy(); outside = loss.copy()
    for i, (cx, cy) in enumerate([(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)]):
        if rng.random() > min(.95, .55 * k * min(wr, 1.6)): continue
        r = rng.uniform(10, 26) * (.7 + .3 * wr); rr = rng.uniform(2.5, 6.5)
        sl = (slice(0, CORNER_ROI) if cy == 0 else slice(H - CORNER_ROI, H), slice(0, CORNER_ROI) if cx == 0 else slice(W - CORNER_ROI, W)); xs, ys = _XX[sl], _YY[sl]         # all three masks are 0 beyond ~r+10 px of the corner: work on a CORNER_ROI square
        dist = np.hypot(xs - cx, ys - cy) + CORNER_JIT * (n.hf(70 + i, 1.8)[sl] - .5) + 4 * (n.lf(7, 71 + i)[sl] - .5)
        loss[sl] = np.maximum(loss[sl], blur(dist < r, .9)); board[sl] = np.maximum(board[sl], blur(dist < r * (.35 + .25 * rng.random()), .8))
        lx, ly = np.abs(xs - cx), np.abs(ys - cy); outside[sl] = np.maximum(outside[sl], ((lx < rr) & (ly < rr) & (np.hypot(rr - lx, rr - ly) > rr)).astype(np.float32))
    return loss, board, outside
