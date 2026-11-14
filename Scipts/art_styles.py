"""Roadmap V2 experiments: two art treatments used by the `noirpanel` (Max Payne 3 sleeve) and `dotmatrix` (LED dot-art) families.
  mono_ink(rgb)            float (h,w,3) 0..1 -> float (h,w) 0..1 : a hard two-tone ink print (black on white), crisp but organic edges
  dot_matrix(rgb, pitch)   float (h,w,3) 0..1 -> float (h,w,3)    : the picture re-drawn as a grid of round LED dots on a dark ground (the dot-art refs)
Both are pure numpy / cv2 and deterministic for a given seed."""
import numpy as np, cv2

def _lum(a): return a @ np.array([.299, .587, .114], np.float32)

def mono_ink(A, mask=None, seed=0, keep=.46, outline=3):
    """The Max Payne 3 key-art look: the SUBJECT as a hard two-tone ink print, the backdrop left as blank paper. A (h,w,3) 0..1 is the subject crop, `mask` (h,w) 0..1 its cut-out (None = the whole frame). Inside the mask: CLAHE, edge-preserving smoothing, then a threshold = a blend of the subject's own tone percentile (`keep` = share of the subject printed black) and a local contrast term, cleaned of specks and re-softened so edges stay inky. A black keyline hugs the silhouette. Returns (paper float (h,w), 1 = white paper, 0 = ink)"""
    A = np.clip(A, 0, 1).astype(np.float32); h, w = A.shape[:2]; mk = np.ones((h, w), np.float32) if mask is None else np.clip(mask, 0, 1).astype(np.float32); inside = mk > .5
    g = _lum(A); g8 = (g * 255).astype(np.uint8); cl = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(6, 8)).apply(g8).astype(np.float32) / 255
    sm = cv2.bilateralFilter(cl, 7, .10, 5); g0 = cv2.GaussianBlur(sm, (0, 0), 1.0); ed = cv2.Canny((np.clip(g0, 0, 1) * 255).astype(np.uint8), 40, 110) > 0
    tex = float(np.clip((float(ed[inside].mean()) - .05) / .09, 0, 1)) if inside.any() else 0.                           # how busy the subject is (a painterly, textured character -> smoother, bigger shapes)
    sm = cv2.GaussianBlur(cv2.bilateralFilter(cl, 9, .13, 6 + int(4 * tex)), (0, 0), 1.0 + 1.5 * tex)
    med = float(np.median(g[inside])) if inside.any() else .4; keep = float(np.clip(keep + (.36 - med) * .8, .3, .7))                  # a dark subject (a suit) prints darker, a pale one lighter
    thr = float(np.percentile(sm[inside], keep * 100)) if inside.any() else .5
    glob = thr - sm; loc = cv2.GaussianBlur(sm, (0, 0), 6 + 5 * tex) - sm - .01
    ink = glob * .55 + loc * 1.7
    m = 1 / (1 + np.exp(-ink * 30)); b = (m > .5).astype(np.uint8); b[~inside] = 0
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    for flip, amin in ((0, int(34 * (1 + 2.2 * tex))), (1, int(22 * (1 + 2.2 * tex)))):                                                              # drop white islands inside ink and ink islands in white that are too small to read
        src = 1 - b if flip == 0 else b; n_, lab, st_, _ = cv2.connectedComponentsWithStats(src.astype(np.uint8), connectivity=8)
        for i in range(1, n_):
            if st_[i, cv2.CC_STAT_AREA] < amin and not (flip == 0 and (st_[i, cv2.CC_STAT_LEFT] == 0 or st_[i, cv2.CC_STAT_TOP] == 0)):
                if flip == 0: b[lab == i] = 1
                else: b[lab == i] = 0
    b[~inside] = 0; ink8 = b.astype(np.float32)
    if outline > 0: ed = (mk > .5).astype(np.uint8); ring = ed - cv2.erode(ed, np.ones((2 * outline + 1, 2 * outline + 1), np.uint8)); ink8 = np.maximum(ink8, ring.astype(np.float32))
    out = cv2.GaussianBlur(ink8, (0, 0), 1.0); out = np.clip((out - .5) * 2.8 + .5, 0, 1)
    return 1 - out

def dot_matrix(A, pitch=7, ground=(13, 13, 16), boost=1.4, dot=.43, over=None, grid=.12, glow=.0):
    """The picture as a grid of round LED dots (the dot-art refs): each cell's mean colour (saturation + value lifted) lights a disc whose radius follows its brightness - dark cells = small dots, so the dots themselves carry the shading; an unlit grid shows faintly under every cell. `over` = (mask (h,w) 0..1, rgb 0..1): a flat-colour overlay (the title) quantised onto the same grid as full-size dots. Returns float (h,w,3)."""
    A = np.clip(A, 0, 1).astype(np.float32); h, w = A.shape[:2]; gh, gw = h // pitch, w // pitch
    cells = cv2.resize(A, (gw, gh), interpolation=cv2.INTER_AREA); hsv = cv2.cvtColor(cells, cv2.COLOR_RGB2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.18, 0, 1); hsv[..., 2] = np.clip((hsv[..., 2] - .04) * boost, 0, 1) ** 1.3; cells = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    v = cells.max(2); rad = (dot * pitch) * (.38 + .62 * np.clip(v * 1.4, 0, 1) ** .75)
    if over is not None:
        om = cv2.resize(over[0].astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA); om = np.clip((om - .18) / .5, 0, 1); oc = np.asarray(over[1], np.float32)
        cells = cells * (1 - om[..., None]) + oc * om[..., None]; rad = rad * (1 - om) + dot * pitch * 1.06 * om
    S = pitch * 3; gd = np.asarray(ground, np.float32) / 255; yy, xx = np.mgrid[0:S, 0:S].astype(np.float32); dist = np.hypot(xx - (S - 1) / 2, yy - (S - 1) / 2) / 3          # 3x supersampled tile; the disc coverage per radius comes from a small lookup table (48 radii) instead of one big (gh,gw,S,S) array
    NL = 48; rmax = dot * pitch * 1.1; lv = np.clip(np.rint(rad / rmax * (NL - 1)).astype(np.int32), 0, NL - 1); radii = np.linspace(0, rmax, NL, dtype=np.float32)
    lut = np.clip((radii[:, None, None] - dist[None]) * 3 + .5, 0, 1).astype(np.float32); lut = lut.reshape(NL, pitch, 3, pitch, 3).mean((2, 4))                                  # (NL, pitch, pitch) final-resolution coverage
    unl = (np.clip((dot * pitch * .62 - dist) * 3 + .5, 0, 1).reshape(pitch, 3, pitch, 3).mean((1, 3)) * grid).astype(np.float32)                                              # the unlit dot, one tile
    cov = lut[lv]                                                                                              # (gh, gw, pitch, pitch)
    cov_full = cov.transpose(0, 2, 1, 3).reshape(gh * pitch, gw * pitch); un_full = np.tile(unl, (gh, gw)) * (1 - cov_full); col_full = np.repeat(np.repeat(cells, pitch, 0), pitch, 1)
    out = gd + cov_full[..., None] * (col_full - gd) + un_full[..., None] * (np.array([.78, .8, .86], np.float32) - gd)
    if glow > 0: out = out + cov_full[..., None] * col_full * glow
    out = np.clip(out, 0, 1).astype(np.float32); full = np.zeros((h, w, 3), np.float32); full[:] = gd; full[:out.shape[0], :out.shape[1]] = out; return full

def title_overlay(A, boxes, pad=7):
    """soft (h,w) mask of the TEXT pixels inside the given boxes (window coords): pixels that differ strongly from their local background (median), grown a little and feathered, so the original lettering can be laid crisp over a dot field"""
    A = np.clip(A, 0, 1).astype(np.float32); h, w = A.shape[:2]; g = (_lum(A) * 255).astype(np.uint8); bg = cv2.medianBlur(g, 21).astype(np.float32) / 255; d = np.abs(g.astype(np.float32) / 255 - bg)
    d = np.max([d] + [np.abs(A[..., c] - cv2.medianBlur((A[..., c] * 255).astype(np.uint8), 21).astype(np.float32) / 255) for c in range(3)], 0)
    m = np.clip((d - .06) / .12, 0, 1); box = np.zeros((h, w), np.float32)
    for x0, y0, x1, y1 in boxes: box[max(int(y0) - pad, 0):min(int(y1) + pad, h), max(int(x0) - pad, 0):min(int(x1) + pad, w)] = 1
    m = m * box; m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); m = cv2.dilate(m, np.ones((3, 3), np.uint8)); return np.clip(cv2.GaussianBlur(m, (0, 0), .9) * 1.15, 0, 1)
