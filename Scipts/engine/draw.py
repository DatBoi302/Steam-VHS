"""Drawing helpers: fonts, noise, blur, luminance, spaced text, font fitting, palette.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import math, os, urllib.request, urllib.parse
from functools import lru_cache
import numpy as np, cv2
from PIL import ImageFont
import constraints as CN
from engine.state import FOCUS
from engine.base import W, H, FROZEN, FONT_DIR, FONTS, BLACK

# rim = speckled paper-white lip all round the sleeve, seam = broken light streak along the spine hinge, cap = flaking at the head / foot of the spine (all subtractive: ink lost, paper shows)

# ---------------------------------------------------------------- helpers
@lru_cache(None)
def font(key, size):
    spec = FONTS[key]; fn, folder = spec[0], spec[1]; p = os.path.join(FONT_DIR, fn)
    if not os.path.exists(p):
        if FROZEN: raise FileNotFoundError(f'font missing: {p}')                       # shipped builds never touch the network
        os.makedirs(FONT_DIR, exist_ok=True)
        lic, _, fold = folder.partition(':') if ':' in folder else ('ofl', '', folder)
        urllib.request.urlretrieve(f'https://raw.githubusercontent.com/google/fonts/main/{lic}/{fold}/{urllib.parse.quote(fn)}', p)
    f = ImageFont.truetype(p, size)
    if len(spec) > 2: f.set_variation_by_axes([spec[2]])
    return f

def _unit(a):
    """(a - min) / (max - min) in place on a fresh float32 array: same float32 ops as the plain expression, no temporaries (cv2.minMaxLoc is ~8x faster than ndarray.min + max)"""
    mn, mx = (np.float32(x) for x in cv2.minMaxLoc(a)[:2]); np.subtract(a, mn, out=a); np.divide(a, np.float32(mx - mn), out=a); return a

class Noise:
    def __init__(s, seed): s.seed = seed; s._c = {}
    def lf(s, sz, k):
        key = ('l', sz, k)
        if key not in s._c:
            r = np.random.default_rng(s.seed * 1000 + k); a = r.random((H // sz + 2, W // sz + 2)).astype(np.float32)
            a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC); s._c[key] = _unit(a)
        return s._c[key]
    def hf(s, k, b=.8):
        key = ('h', k, b)
        if key not in s._c:
            a = cv2.GaussianBlur(np.random.default_rng(s.seed * 1000 + k).random((H, W)).astype(np.float32), (0, 0), b)
            s._c[key] = _unit(a)
        return s._c[key]

def blur(m, r): return cv2.GaussianBlur(np.clip(m, 0, 1).astype(np.float32), (0, 0), r)

def lum(c):
    c = [x / 255 for x in c]; c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
def contrast(a, b): la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + .05) / (lb + .05)
def readable(c, bg=BLACK, need=4.5):
    c = np.array(c, float)
    for _ in range(12):
        if contrast(tuple(c), bg) >= need: break
        c = c + (255 - c) * .18
    return tuple(int(x) for x in c)

def spaced(d, xy, text, f, fill, sp=0, anchor='l'):
    w = sum(d.textlength(c, font=f) + sp for c in text) - sp; x, y = xy
    if anchor == 'm': x -= w / 2
    s_ = CN.canvas_scale(d)
    if s_ and text.strip():                                                                            # printed straight on the sleeve (not a temp layer): through the constraint layer
        g_ = CN.gate((x / s_, (y - f.size * .5) / s_, (x + w) / s_, (y + f.size * .5) / s_), text, size=f.size / s_)
        if g_ is None: return                                                                          # a repeat (second studio / rating / badge / title): draw nothing
        x += g_[0] * s_; y += g_[1] * s_                                                               # GEO.safe margin clamp
    if hasattr(d, '_lock'): d._lock += 1                                                               # per-character draws below are part of this one gated print
    try:
        for c in text: d.text((x, y), c, font=f, fill=fill, anchor='lm'); x += d.textlength(c, font=f) + sp
    finally:
        if hasattr(d, '_lock'): d._lock -= 1
def swidth(text, f, sp=0): return sum(f.getlength(c) + sp for c in text) - sp
def fit_font(key, text, max_w, hi=80, lo=12, sp=0):
    for s in range(hi, lo - 1, -1):
        if swidth(text, font(key, s), sp) <= max_w: return font(key, s), True
    return font(key, lo), False
NAME_SUFFIX = {'INC', 'INC.', 'LLC', 'LTD', 'LTD.', 'CO', 'CO.', 'GMBH', 'CORP', 'CORP.', 'ENTERTAINMENT', 'INTERACTIVE', 'STUDIOS', 'STUDIO', 'GAMES', 'GAME', 'SOFTWARE', 'PUBLISHING', 'DIGITAL', 'PRODUCTIONS'}
def fit_name(key, text, max_w, hi=16, lo=9, sp=0):
    """(font, text) for a developer / publisher name in a fixed-width spine box: the full name at the largest size >= lo that fits, else the name without corporate suffixes (INC, ENTERTAINMENT...), else its first words; ellipsis only as the last resort (the owner: names were cut 'dangerously' short while a smaller font would have fit)"""
    max_w = min(max_w, CN.GEO.spine_label_w)                                                           # every caller is a spine label: never wider than the 91 px label box
    w_ = text.split(); alts = [text]
    while len(w_) > 1 and w_[-1].strip('.,') in NAME_SUFFIX: w_ = w_[:-1]; alts.append(' '.join(w_))
    for n_ in range(len(w_) - 1, 0, -1): alts.append(' '.join(w_[:n_]))
    for t_ in alts:
        f, ok = fit_font(key, t_, max_w, hi, lo, sp)
        if ok: return f, t_
    r_ = CN.fit_text(text, max_w, hi, lo, lambda t_, s_, sp_: swidth(t_, font(key, s_), sp_), sp=sp)                    # parentheticals / initialism / first word / word-boundary cut; None = omit the label (no 'PILLBUGGAM...')
    return (font(key, r_[1]), r_[0]) if r_ else (font(key, lo), '')
def ellipsize(text, f, max_w, sp=0):
    t0 = text
    while text and swidth(text + '…', f, sp) > max_w: text = text[:-1]
    if ' ' in t0.strip() and text.strip() != t0.strip():                                                     # round 12 (de-slop): cut on a WORD, never in the middle of one ('THIRD-PERSON SHOOT…', 'A STUDIO MDHR ENTERTAINMENT PRODUCTI…')
        k = text.rfind(' ')
        if k >= max(6, len(text) * .45): text = text[:k]
    return text.rstrip(' ,-/·*') + '…'

def palette(img):
    a = np.asarray(img.convert('RGB').resize((48, 72)), np.uint8).reshape(-1, 3).astype(np.float32)
    cv2.setRNGSeed(1); _, lab, cen = cv2.kmeans(a, 5, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=5) / len(a); best, bs = (232, 190, 60), -1
    for c, n in zip(cen, cnt):
        hsv = cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_RGB2HSV)[0, 0] / 255.
        sc = hsv[1] * hsv[2] * n ** .35 if hsv[2] > .3 else 0
        if sc > bs: bs, best = sc, tuple(int(x) for x in c)
    dom = tuple(int(x) for x in cen[int(np.argmax(cnt))])
    return {'accent': readable(best), 'raw_accent': best, 'dominant': dom}

def hsv_to_rgb(h, s, v): return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[h / 2, s * 255, v * 255]]]), cv2.COLOR_HSV2RGB)[0, 0])

def hue_stats(art):
    """(mean hue deg, concentration 0..1, mean sat) of the saturated pixels, so we know if art is 'one colour'"""
    a = np.asarray(art.convert('RGB').resize((60, 90)), np.uint8); hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32)
    wgt = (hsv[:, 1] / 255) * (hsv[:, 2] / 255); ang = hsv[:, 0] * 2 * np.pi / 180
    if wgt.sum() < 1e-3: return 0., 0., 0.
    c, s_ = (wgt * np.cos(ang)).sum() / wgt.sum(), (wgt * np.sin(ang)).sum() / wgt.sum()
    return float(np.degrees(np.arctan2(s_, c)) % 360), float(np.hypot(c, s_)), float((hsv[:, 1] / 255).mean())

def subject_edges(g):
    """share of pixels (at a fixed 400 px width, so crops of any size compare) that carry a real edge: a hazy backdrop with no subject scores under .09"""
    h_, w_ = g.shape; g4 = cv2.GaussianBlur(cv2.resize(g, (400, max(1, round(400 * h_ / w_))), interpolation=cv2.INTER_AREA), (0, 0), 1.5); return float(((np.abs(cv2.Sobel(g4, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g4, cv2.CV_32F, 0, 1))) > 40).mean())

def mask_to_window(mask, bw, bh):
    """art-sized float mask (the depth subject) -> the picture window of size bw x bh, through the crop / fit that built the window (same pairing as prot_win). None when unknown"""
    if mask is None or not FOCUS or not FOCUS.get('maps'): return None
    mp = min(FOCUS['maps'], key=lambda m_: abs(math.log(m_['asp'] / (bw / bh))))
    if abs(math.log(mp['asp'] / (bw / bh))) > .25: return None
    if mp['kind'] == 'crop': ox, oy, cw, ch = mp['src']; Mx = np.float32([[bw / cw, 0, -ox * bw / cw], [0, bh / ch, -oy * bh / ch]])
    else: k = mp['s']; kx = bw / mp['sw']; Mx = np.float32([[k * kx, 0, 0], [0, k, mp['ty']]])
    return np.clip(cv2.warpAffine(mask, Mx, (bw, bh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0), 0, 1)
