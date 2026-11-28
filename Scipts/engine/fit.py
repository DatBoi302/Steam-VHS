"""Fit solver: letterbox removal, crop, plan_fit, art extension, wide art. Uniform scale, never warp.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
import extend_lab as XL
from engine.base import AX0, AX1, AY0

# ---------------------------------------------------------------- fit solver (uniform scale, never warp)
BLEED_Y0, BLEED_Y1 = 8, 880            # full-height art slot in bleed mode (band strip overlays its bottom)
MAX_EXT = .30                          # never invent more than 30% of the scaled art height
QUIET = 14.0                           # edge gradient energy below this = safe to extend (calibrated on the 3 golden capsules)

def unletterbox(img):
    b = unletterbox_box(img); return img if b is None else img.crop((0, b[0], img.width, b[1]))

def unletterbox_box(img):
    """Steam builds a capsule for some games by centring the small header image on a blurred copy of itself. Detect that (a sharp band in the middle, blurred bars above and below)
    and return the (y0, y1) of the sharp band; None when the image is not letterboxed."""
    g = cv2.cvtColor(np.asarray(img.convert('RGB').resize((300, 450))), cv2.COLOR_RGB2GRAY).astype(np.float32)
    r = np.convolve(np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), .6), cv2.CV_32F)).mean(1), np.ones(5) / 5, 'same'); on = r > max(1.2, r.max() * .12); on = np.convolve(np.convolve(on.astype(float), np.ones(25), 'same') > 0, np.ones(1), 'same') > 0; on = np.convolve(on.astype(float), np.ones(25), 'same') >= 25     # close gaps up to ~12 rows (soft skies)
    best, cur0, b0, b1 = 0, None, 0, 0
    for i, o in enumerate(list(on) + [False]):
        if o and cur0 is None: cur0 = i
        if (not o) and cur0 is not None:
            if i - cur0 > best: best, b0, b1 = i - cur0, cur0, i
            cur0 = None
    if not (.12 * 450 <= best <= .5 * 450 and b0 > .08 * 450 and b1 < .92 * 450 and float(on.mean()) < .45): return None
    bars = np.r_[r[:max(b0 - 3, 1)], r[b1 + 3:]]
    if len(bars) and float(bars.mean()) > .5 * float(r[b0 + 3:b1 - 3].mean() + 1e-3): return None       # real letterbox bars are BLURRED copies (energy far below the band); textured bars = ordinary dark art
    gm_ = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)); bm_ = np.r_[gm_[:max(b0 - 3, 1)].ravel(), gm_[b1 + 3:].ravel()]
    if len(bm_) and float(np.percentile(bm_, 99.5)) > 130.: return None                                  # round 12 (S4, Stray; also Control): a BLURRED copy has no sharp edge of its own (Google Earth VR: 72); a logo card on flat black (Stray: 545) or dark key art with lettering (Control: 246) has, and cropping to its 'sharp band' cut the cat's ears / kept only a title strip
    return int((b0 + 2) / 450 * img.height), int((b1 - 2) / 450 * img.height)        # (y0, y1) of the sharp band

def surround_crop(art, boxes):
    """art with a flat LIGHT surround (white-background key art: Prototype, Sonic Colors) and a small subject -> (x0, y0, x1, y1) in art px to crop to, else None.
    The surround is the border's own colour; baked-title boxes are ignored when finding the subject so a wide logo does not hold the crop open."""
    k = 200 / art.width; a = cv2.GaussianBlur(np.asarray(art.convert('RGB').resize((200, max(int(art.height * k), 8)), Image.BILINEAR), np.float32), (0, 0), 1.2); h, w = a.shape[:2]
    ring = np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3), a[:, :3].reshape(-1, 3), a[:, -3:].reshape(-1, 3)]); bc = np.median(ring, 0)
    if bc.min() < 214 or float((np.abs(ring - bc).max(1) < 18).mean()) < .5: return None                 # surround must be light and flat on at least half of the border
    m = (np.abs(a - bc).max(2) > 30).astype(np.uint8); free = float(1 - m.mean())
    for x0_, y0_, x1_, y1_ in boxes: m[max(int(y0_ * k) - 4, 0):int(y1_ * k) + 5, max(int(x0_ * k) - 4, 0):int(x1_ * k) + 5] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); cs, rs = m.sum(0), m.sum(1)
    if free < .45 or m.sum() < .03 * w * h: return None
    cx = np.nonzero(cs > .01 * h)[0]; ry = np.nonzero(rs > .01 * w)[0]
    if len(cx) < 2 or len(ry) < 2: return None
    x0, x1, y0, y1 = cx[0], cx[-1] + 1, ry[0], ry[-1] + 1; bw, bh = x1 - x0, y1 - y0
    if bw * bh > .55 * w * h or bw < .22 * w or bh < .22 * h: return None
    px, py = .12 * bw, .12 * bh; x0, x1, y0, y1 = x0 - px, x1 + px, y0 - py, y1 + py; cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2; bw, bh = x1 - x0, y1 - y0
    asp = bw / bh; lo, hi = .62, 1.15                                                               # a window-friendly shape: widen / heighten around the subject, the surround is blank anyway
    if asp < lo: bw = bh * lo
    elif asp > hi: bh = bw / hi
    x0, x1, y0, y1 = max(cxm - bw / 2, 0), min(cxm + bw / 2, w), max(cym - bh / 2, 0), min(cym + bh / 2, h)
    return tuple(float(v_ / k) for v_ in (x0, y0, x1, y1))

def edge_energy(A, top=True):
    """gradient energy of the outer ~6% rows (A: float h,w,3 in 0..1). low => quiet (sky, grass, flat colour)"""
    r = max(8, int(A.shape[0] * .06)); strip = A[:r] if top else A[-r:]
    g = cv2.GaussianBlur(cv2.cvtColor((strip * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0)
    return float(np.mean(np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))))

def plan_fit(art, style):
    sw = AX1 - AX0; ah = round(sw * art.height / art.width)
    A = np.asarray(art.resize((sw, ah), Image.BILINEAR), np.float32) / 255
    et, eb = edge_energy(A, True), edge_energy(A, False)
    room = (BLEED_Y1 - BLEED_Y0) - ah; feasible = 4 < room <= MAX_EXT * ah
    band = style.band if style.band != 'auto' else ('bleed' if feasible else 'tape')
    if band in ('strip', 'bleed'):
        wt, wb = 1 / (et + 2), 1 / (eb + 2); room = max(room, 0)
        top_e = int(round(room * np.clip(wt / (wt + wb), .12, .88)))
        modes = ('auto', 'auto')                                                                   # the critic picks detail / quilt / soft per edge
        return dict(band='strip', slot=(sw, BLEED_Y1 - BLEED_Y0), ext=(top_e, room - top_e), modes=modes, y0=BLEED_Y0, et=et, eb=eb, feasible=feasible)
    return dict(band='tape', slot=(sw, min(ah, 706)), ext=(0, 0), modes=('detail', 'detail'), y0=AY0, et=et, eb=eb, feasible=feasible)

def extend_art(A, top_e, bot_e, seed, modes=('auto', 'auto')):
    """invent rows above / below A (see extend_lab). modes: 'auto' = the critic picks detail | quilt | soft per side."""
    parts = []
    if top_e > 0: parts.append(XL.extend_side(A, top_e, seed + 77, 'top', modes[0] if modes[0] in XL.MODES else 'auto'))
    parts.append(A)
    if bot_e > 0: parts.append(XL.extend_side(A, bot_e, seed + 78, 'bottom', modes[1] if modes[1] in XL.MODES else 'auto'))
    return np.concatenate(parts, 0)
