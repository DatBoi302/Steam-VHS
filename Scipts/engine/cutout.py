"""Cut-out geometry: notch archetypes, notch label, cut shadow, apply_cutout.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
from engine.dice import stream
import random
import numpy as np, cv2
from PIL import Image
from engine.base import ImageDraw, W, H, yy, xx
from engine.draw import blur

NOTCH_ARCH = [      # measured on 25 real sleeves (Docs/guides/CUTOUT-SPEC.md): f = share; (min, median, max) in px of the 600x900 canvas; V = a wedge with ONE rounded tip, B/C = flared trapezoids, D = shallow centred slot, E = deep narrow slot, F = rounded bell-mouth slot
    dict(id='A', f=.24, depth=(63, 77, 124), mouth=(124, 156, 226), floor=(24, 32, 34), dy=(-34, -6, 44), rfloor=(3, 16, 31), rmouth=(0, 8, 28)),
    dict(id='B', f=.24, depth=(32, 82, 93), mouth=(92, 160, 186), floor=(78, 98, 133), dy=(0, 0, 0), rfloor=(4, 6, 17), rmouth=(0, 15, 25)),
    dict(id='C', f=.20, depth=(29, 51, 61), mouth=(160, 188, 230), floor=(138, 142, 157), dy=(0, 0, 0), rfloor=(7, 8, 11), rmouth=(0, 0, 26)),
    dict(id='D', f=.20, depth=(24, 36, 53), mouth=(155, 200, 262), floor=(153, 176, 253), dy=(0, 0, 0), rfloor=(5, 7, 9), rmouth=(0, 9, 17)),
    dict(id='E', f=.08, depth=(70, 92, 114), mouth=(79, 104, 128), floor=(81, 106, 131), dy=(0, 0, 0), rfloor=(7, 9, 11), rmouth=(0, 8, 17)),
    dict(id='F', f=.04, depth=(52, 68, 85), mouth=(152, 200, 248), floor=(116, 152, 189), dy=(0, 0, 0), rfloor=(22, 28, 35), rmouth=(10, 14, 17))]

NOTCH_FORCE = None      # test hook: force an archetype id ('A'..'F') - used by Scipts/cutout_sheet.py

def cutout_geom(kind, seed, rect_only=False):
    """(mask float HxW 0..1, rect): 'face' = half-ellipse notch in the right edge of the front (slightly skewed downwards, like the real sleeves), 'spine' = arch (upside-down U) at the bottom of the spine"""
    k = 3; r = random.Random(seed * 53 + 11)
    if not rect_only: M = Image.new('L', (W * k, H * k), 0); d = ImageDraw.Draw(M)
    if kind == 'face':
        arc = NOTCH_ARCH[r.choices(range(len(NOTCH_ARCH)), [a_['f'] for a_ in NOTCH_ARCH])[0]]
        if NOTCH_FORCE: arc = [a_ for a_ in NOTCH_ARCH if a_['id'] == NOTCH_FORCE][0]
        tri = lambda lo, md, hi: r.triangular(lo, hi, md)
        dp, mh = tri(*arc['depth']), tri(*arc['mouth']); fh = tri(*arc['floor']); fh = min(fh, mh * .98); dy = tri(*arc['dy']) if arc['id'] == 'A' else 0.
        cy = .50 if arc['id'] == 'D' else (.50 if r.random() < .42 else r.uniform(.56, .75) if r.random() < .9 else r.uniform(.28, .42)); cy = float(np.clip(cy, (mh / 2 + 70) / H, 1 - (mh / 2 + 70) / H)) * H; E = 40.                       # a local canvas: hole = polygon, then round it
        sx, sy = 200, 520; ox_, oy_ = W - sx + E, cy - sy / 2; ph = lambda x, y: (int(round((x - ox_) * k)), int(round((y - oy_) * k)))
        if rect_only: return None, (W - dp, cy - mh / 2, W, cy + mh / 2)                                          # the polygon's own extent (the rounding only trims its corners): enough to rank candidate spots without the ~90 ms mask
        pts = [ph(W + E, cy - mh / 2), ph(W - dp, cy + dy - fh / 2), ph(W - dp, cy + dy + fh / 2), ph(W + E, cy + mh / 2)]; L = np.zeros((sy * k, sx * k), np.uint8); cv2.fillPoly(L, [np.array(pts, np.int32)], 255)
        rf = int(min(tri(*arc['rfloor']), fh / 2 if arc['id'] != 'A' else 16) * k); rm = int(tri(*arc['rmouth']) * k)
        if rf > 1: L = cv2.morphologyEx(L, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rf + 1, 2 * rf + 1)))              # rounded floor corners / the single rounded tip of a V
        if rm > 1: L = cv2.morphologyEx(L, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rm + 1, 2 * rm + 1)))            # bell-mouth: the paper corners at the sleeve edge round outward
        L = (cv2.GaussianBlur(L.astype(np.float32), (0, 0), .7 * k) > 127.5).astype(np.uint8) * 255; Mn = np.zeros((H * k, W * k), np.uint8); x0_, y0_ = int(round(ox_ * k)), int(round(oy_ * k))
        ya, yb, xa, xb = max(y0_, 0), min(y0_ + sy * k, H * k), max(x0_, 0), min(x0_ + sx * k, W * k); Mn[ya:yb, xa:xb] = L[ya - y0_:yb - y0_, xa - x0_:xb - x0_]; M = Image.fromarray(Mn)
        ys_, xs_ = np.nonzero(Mn > 127); rect = (xs_.min() / k, ys_.min() / k, W, ys_.max() / k)
    else:
        wd, hg = r.uniform(.5, .66) * 119, r.uniform(30, 46); cx = 59.5; rd = min(wd / 2, hg - 2); x0, x1 = cx - wd / 2, cx + wd / 2
        if rect_only: return None, (x0, H - hg, x1, H)                                                                            # the arch's own extent: lets build_ink rank the candidate arches against the spine prints
        d.rectangle([x0 * k, (H - hg + rd) * k, x1 * k, (H + 6) * k], fill=255); d.pieslice([x0 * k, (H - hg) * k, x1 * k, (H - hg + 2 * rd) * k], 180, 360, fill=255); d.ellipse([x0 * k, (H - hg) * k, x1 * k, (H - hg + 2 * rd) * k], fill=255)
        d.rectangle([x0 * k, (H - hg + rd) * k, x1 * k, (H + 6) * k], fill=255); rect = (x0, H - hg, x1, H)
    return np.asarray(M.resize((W, H), Image.LANCZOS), np.float32) / 255, rect

def notch_label(T, M, r):
    """the cassette's paper label seen through a notch: it runs the whole TAPE length (about .17 .. .85 of the height, far longer than any notch), so inside the notch it fills the full height edge to edge and only starts / stops where the label zone ends. Across the tape it runs from under the sleeve to short of the outer edge. Vertical ruled lines, a coloured margin bar on its outer edge"""
    ys, xs = np.nonzero(M > .5)
    if not len(ys): return T
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max(); ly0, ly1 = max(y0 - 3, .17 * H), min(y1 + 3, .85 * H); lx1 = x1 - (x1 - x0) * r.uniform(.28, .5); lx0 = x0 - 4      # v3 (owner): the label sits on the MIDDLE of the cassette, so in the notch it comes out from under the sleeve (the notch floor) and STOPS short of the tape's outer edge, leaving bare shell there. It used to start at the outer edge and stop on the way in
    if ly1 - ly0 < 20 or lx1 - x0 < 14: return T
    pap = np.array(r.choice([(224, 218, 200), (232, 228, 214), (214, 208, 188)]), np.float32); L = np.zeros((H, W), bool); L[int(ly0):int(ly1), max(int(lx0), 0):int(lx1)] = True
    shade = (.93 + .07 * np.clip((lx1 - xx) / max(lx1 - x0, 1), 0, 1)) * (1 - .05 * np.exp(-np.abs(yy - ly0) / 5.) - .05 * np.exp(-np.abs(yy - ly1) / 5.))
    Lc = np.ones((H, W, 3), np.float32) * pap * shade[..., None]
    ln = ((lx1 - xx) % 13. < 1.1) & (xx < lx1 - 10); Lc = Lc * (1 - .22 * ln[..., None])                                         # ruled lines along the tape
    if r.random() < .65:                                                                                         # coloured margin bar on the label's outer edge (red / blue / black like the real ones)
        bc = np.array(r.choice([(196, 52, 46), (52, 84, 156), (36, 34, 34)]), np.float32); bar = (xx < lx1) & (xx >= lx1 - r.uniform(5, 9)); Lc = np.where(bar[..., None], bc * shade[..., None], Lc)
    return np.where(L[..., None], Lc * .92, T)

CUT_SHADOW = None     # None = drawn per seed; or (amount 0..1, 'bottom' | 'top') to force it (presets / A-B)
def cut_shadow_params(seed):
    """roadmap V2 (Doom Eternal / Jedi Survivor refs): the sleeve's card edge shades the tape shell at the notch, mostly along its lower lip (light comes from above): amount 0 (flat) .. 1 (deep), side bottom | top"""
    if CUT_SHADOW is not None: return CUT_SHADOW
    r_ = random.Random(seed * 67 + 9); return (r_.choices([0., .3, .55, .85], [.14, .3, .34, .22])[0], 'bottom' if r_.random() < .78 else 'top')

def cut_shadow(T, M, di, seed):
    """darken the notch shell near the cut edge, weighted to one side (see cut_shadow_params): a soft gradient over ~14 px, strongest at the edge"""
    amt, side = cut_shadow_params(seed)
    if amt <= 0: return T
    ys, xs = np.nonzero(M > .5)
    if not len(ys): return T
    y0, y1 = ys.min(), ys.max(); wy = np.clip((yy - y0) / max(y1 - y0, 1), 0, 1); wy = wy if side == 'bottom' else 1 - wy
    sh = amt * np.exp(-di / (7. + 6. * amt)) * (.15 + .85 * wy ** 1.6); return T * (1 - .8 * np.clip(sh, 0, 1))[..., None]

def apply_cutout(out, n, M, kind, seed, paper_lum=.9):
    """punch the notch through the sleeve: the tape shell shows through (dark plastic, fine grip ribs, a hint of its label), the cut edge gets a bright card edge outside and a soft shadow inside (sleeve thickness)"""
    r = stream('render.cutout', seed); fray = (n.hf(77, .8) - .5)[..., None]
    near_ = (blur(M, 16) > .015) & (M < .5); gl_ = float((out[near_] @ np.array([.299, .587, .114], np.float32)).mean() / 255.) if near_.any() else .5; lift_ = float(np.clip((.26 - gl_) * 90, 0, 16))     # on a near-black cover the dark shell vanishes: lift it a hair so the notch still reads as a hole
    h = np.clip(M[..., None] + (.22 if kind != 'face' else .05) * fray * (blur(M, 2.2)[..., None] * (1 - blur(M, 2.2)[..., None]) * 4), 0, 1)         # ragged edge
    tone = r.choice([(38, 38, 42), (44, 43, 46), (34, 36, 41)]); T = np.ones((H, W, 3), np.float32) * np.array(tone, np.float32)
    classic = random.Random(seed * 61 + 5).random() < .35                                                  # both tape-shell designs are in use: the earlier dark ribbed shell (with its label peeking in, centred) and the measured waffle shell
    if kind == 'face' and classic:
        T = T * (.84 + .16 * np.sin(xx * 2 * np.pi / 3.4))[..., None]; ys, xs = np.nonzero(M > .5)
        if len(ys):
            x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max(); T = T * (1 - .35 * np.clip((yy - y0) / max(y1 - y0, 1), 0, 1) * (xx > x0))[..., None]
            if r.random() < .6: T = notch_label(T, M, r)
        di = cv2.distanceTransform((M > .5).astype(np.uint8), cv2.DIST_L2, 3); T = T * (1 - .55 * np.exp(-di / 7.))[..., None]; T = cut_shadow(T, M, di, seed); T = T * (.94 + .12 * n.hf(88, .5)[..., None]) + 14 * (n.hf(89, .4) > .985)[..., None]
        ring = np.clip(blur(M, 1.7) - M, 0, 1) * 1.6; rim = np.array([252, 248, 238], np.float32) * (.9 + .1 * paper_lum); out = out * (1 - np.clip(ring, 0, .8)[..., None] * .35) + rim * np.clip(ring, 0, .8)[..., None] * .35
        T = T + lift_; return out * (1 - h) + T * h
    if kind == 'face':
        T = np.ones((H, W, 3), np.float32) * np.array((45, 44, 44), np.float32) * (1 + .04 * (n.lf(60, 71) - .5))[..., None]; pk = r.choices(['grid', 'rib', 'diag', 'stipple', 'fine', 'brushed'], [.28, .22, .08, .17, .15, .10])[0]; ys, xs = np.nonzero(M > .5)
        if len(ys):
            x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max(); pit = r.uniform(8, 10); gx = (xx - x0) % pit; gy = (yy - y0) % (pit if pk == 'grid' else 27.5); pass
            if pk == 'grid': tex = np.clip(np.minimum(gx, gy) / 2., 0, 1)                                                      # 2 px grooves of a square waffle
            elif pk == 'rib': sm_ = np.clip((x1 - xx) / (.3 * max(x1 - x0, 1)), 0, 1); tex = sm_ * np.clip(np.minimum((xx - x0) % 9.4, gy) / 2., 0, 1) + (1 - sm_) * .9                # ribs between dividers; the band nearest the sleeve edge is smooth
            elif pk == 'diag': u_ = (xx + yy) % 8.; v_ = (xx - yy) % 8.; tex = np.clip(np.minimum(u_, v_) / 1.5, 0, 1)
            elif pk == 'fine': tex = .78 + .22 * np.clip(np.abs(np.sin((xx - x0) * np.pi / r.uniform(3.8, 5.2))) * 1.6, 0, 1)                 # fine grip ribs running along the tape (SKC / Philips shells in Docs/Examples/Real-VHS/Tapes)
            elif pk == 'brushed': tex = .9 + .1 * np.clip(cv2.GaussianBlur(n.hf(68, .5).astype(np.float32), (0, 0), sigmaX=.6, sigmaY=7) * 6 + .5, 0, 1)         # brushed black plastic, grain along the tape
            else: tex = .85 + .15 * np.clip(n.hf(66, .6) * 2, 0, 1)
            T = T * (.62 + .38 * tex + .06)[..., None] * (1 + .05 * (n.hf(67, .5) - .5))[..., None]
        if r.random() < .4: T = notch_label(T, M, r)
        di = cv2.distanceTransform((M > .5).astype(np.uint8), cv2.DIST_L2, 3); T = T * (1 - .18 * np.exp(-di / 3.))[..., None]            # the sleeve edge's weak shadow on the shell (x.82 -> 1 over ~4 px)
        T = cut_shadow(T, M, di, seed)
        T = T * (.97 + .06 * n.hf(88, .5)[..., None]); lt = (r.random() < .3) * 1.
        ring = np.clip(blur(M, 1.2) - M, 0, 1) * 1.6 * lt; rim = np.array([250, 246, 236], np.float32); out = out * (1 - np.clip(ring, 0, .6)[..., None] * .25) + rim * np.clip(ring, 0, .6)[..., None] * .25      # rarely: a faint lighter paper edge (sleeve thickness)
        h = np.clip(M[..., None], 0, 1); T = T + lift_; return out * (1 - h) + T * h
    T = T * (1 - .25 * np.clip((yy - (H - 46)) / 46, 0, 1))[..., None]; T = T * (.94 + .12 * n.hf(88, .5)[..., None]) + 14 * (n.hf(89, .4) > .985)[..., None]
    di = cv2.distanceTransform((M > .5).astype(np.uint8), cv2.DIST_L2, 3); T = T * (1 - .6 * np.exp(-di / 7.))[..., None]                 # shadow of the card edge on the tape
    # (no raised-rim line inside the notch: the owner read it as a stray 'interior outline'; the real shell is a flat waffle plane under the sleeve edge)
    ring = np.clip(blur(M, 1.7) - M, 0, 1) * 1.6; rim = np.array([252, 248, 238], np.float32) * (.9 + .1 * paper_lum)
    out = out * (1 - np.clip(ring, 0, .8)[..., None] * .55) + rim * np.clip(ring, 0, .8)[..., None] * .55                               # light card edge around the hole
    T = T + lift_; return out * (1 - h) + T * h
