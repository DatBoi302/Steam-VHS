"""What a crop / sticker must not cut or cover: baked-title boxes, logo masks, faces, protect maps, lint, stamp() registration.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import math, zlib
from dataclasses import replace
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import vhs_scan as VS
import constraints as CN
from engine.state import ASSETS, NOTES, FOCUS, LINT, LAYOUT
from engine.base import W, H, FRONT0, MARGIN, TITLE_DETECT, FOCUS_ON, FACE_W, TITLE_W
from engine.draw import mask_to_window
from engine.fit import unletterbox_box

_LTB = {}; _RAW = {}
MATCH_ENERGY = .30      # logo_title_box: a candidate window must hold at least this share of the logo template's mean edge energy (0 = off); a flat ground matched a logo at .84 (Cuphead) and put a phantom title box at the top of the picture
def logo_title_box(capsule, logo, tb):
    """where the game's logo is printed on the capsule: its alpha outline matched against the capsule's edges at 22 widths (half size, ~40 ms, cached). -> a normalised box, or None.
    Accepted when the text detector's boxes lie inside the match (score >= .28), or on its own at score >= .5 and at least 45 % of the width; nothing is added when the detector already covers it."""
    logo = getattr(logo, 'match_src', logo)                                                             # live test 2026-11-26: a logo whose baked shadow was dropped for printing is matched WITH it (that is how the capsule shows it)
    key = (zlib.crc32(capsule.resize((32, 48)).tobytes()), logo.size)
    if key in _LTB: return _LTB[key]
    if len(_LTB) > 64: _LTB.clear()
    _LTB[key] = None; cw, ch = capsule.size; W2, H2 = cw // 2, ch // 2
    g = cv2.GaussianBlur(cv2.cvtColor(np.asarray(capsule.convert('RGB').resize((W2, H2), Image.BILINEAR)), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255, (0, 0), .8); G_ = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    a = np.asarray(logo.convert('RGBA'), np.float32)[..., 3] / 255; ys, xs = np.nonzero(a > .3)
    if len(ys) < 50: return None
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; best = (0., None)
    for fw in np.linspace(.28, .99, 22):
        tw = int(W2 * fw); th = int(round(a.shape[0] * tw / a.shape[1]))
        if th < 8 or th > H2 * .6: continue
        t = cv2.GaussianBlur(cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA), (0, 0), .8); E_ = np.hypot(cv2.Sobel(t, cv2.CV_32F, 1, 0), cv2.Sobel(t, cv2.CV_32F, 0, 1))
        res_ = cv2.matchTemplate(G_, E_, cv2.TM_CCOEFF_NORMED)
        if MATCH_ENERGY > 0:                                                                                   # round 13 (owner 2026-11-21, Cuphead engrave ghost): a normalised correlation over a window with next to no edges is numerically unstable and can score .84 on a flat ground; a window must carry a real share of the template's own edge energy
            ii_ = cv2.integral(G_); ew_ = (ii_[th:th + res_.shape[0], tw:tw + res_.shape[1]] - ii_[:res_.shape[0], tw:tw + res_.shape[1]] - ii_[th:th + res_.shape[0], :res_.shape[1]] + ii_[:res_.shape[0], :res_.shape[1]]) / float(tw * th)
            res_ = np.where(ew_ >= MATCH_ENERGY * float(E_.mean()), res_, -1.).astype(np.float32)
        _, mx, _, loc = cv2.minMaxLoc(res_)
        if np.isfinite(mx) and best[0] < mx < .995: best = (float(mx), (loc[0] * 2, loc[1] * 2, (loc[0] + tw) * 2, (loc[1] + th) * 2))
    sc, b = best
    if b is None: return None
    M = np.zeros((ch, cw), bool)
    for nx0, ny0, nx1, ny1 in tb: M[int(ny0 * ch):int(ny1 * ch), int(nx0 * cw):int(nx1 * cw)] = True
    inside = float(M[b[1]:b[3], b[0]:b[2]].sum()) / max(1., float(M.sum())) if M.any() else 0.; filled = float(M[b[1]:b[3], b[0]:b[2]].mean()) if M.any() else 0.
    LAYOUT_DBG['logo_match'] = (round(sc, 2), round(inside, 2), round(filled, 2), b)
    _RAW[key] = (sc, (b[0] / cw, b[1] / ch, b[2] / cw, b[3] / ch), inside)
    if filled < .9 and ((inside >= .6 and sc >= .28) or (sc >= .5 and (b[2] - b[0]) >= .45 * cw)): _LTB[key] = (b[0] / cw, b[1] / ch, b[2] / cw, b[3] / ch)
    return _LTB[key]
LAYOUT_DBG = {}
_LOGO_GM = {}
def _logo_gm(capsule, logo, lb, art):
    """round 10 (owner): the capsule's baked title is the game page's own logo 95% of the time. Once logo_title_box has found where it sits, the logo's ALPHA (resized into that box) is an exact glyph mask: the text net's probability blob is only a thin band on a gradient sky (Dave the Diver). Stored in art pixels for the art look's keep step"""
    try:
        cw, ch = capsule.size; x0, y0, x1, y1 = int(lb[0] * cw), int(lb[1] * ch), int(lb[2] * cw), int(lb[3] * ch)
        a = np.asarray(logo.convert('RGBA'), np.float32)[..., 3] / 255; ys, xs = np.nonzero(a > .3)
        if len(ys) < 50 or x1 - x0 < 8 or y1 - y0 < 8: return
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        try:                                                                                                          # round 12 (S4, Firewatch / Hades): the box came from a half-size match at 22 coarse widths (up to ~8 px off at the ends of a wide logo): re-fit scale (+-3.5 %) and offset at FULL size so the letter-shaped fill hole sits on the letters
            gF = cv2.GaussianBlur(cv2.cvtColor(np.asarray(capsule.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255, (0, 0), .8); EF = np.hypot(cv2.Sobel(gF, cv2.CV_32F, 1, 0), cv2.Sobel(gF, cv2.CV_32F, 0, 1)); pd = 12
            RX0, RY0, RX1, RY1 = max(0, x0 - pd), max(0, y0 - pd), min(cw, x1 + pd), min(ch, y1 + pd); roi = EF[RY0:RY1, RX0:RX1]; best_ = (-2., (x0, y0, x1, y1)); bw, bh = x1 - x0, y1 - y0
            for k_ in np.linspace(-.035, .035, 11):
                tw, th = int(round(bw * (1 + k_))), int(round(bh * (1 + k_)))
                if tw < 8 or th < 8 or tw > roi.shape[1] or th > roi.shape[0]: continue
                ta = cv2.GaussianBlur(cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA), (0, 0), .8); te = np.hypot(cv2.Sobel(ta, cv2.CV_32F, 1, 0), cv2.Sobel(ta, cv2.CV_32F, 0, 1))
                _, mx_, _, loc_ = cv2.minMaxLoc(cv2.matchTemplate(roi, te, cv2.TM_CCOEFF_NORMED))
                if np.isfinite(mx_) and mx_ > best_[0]: best_ = (float(mx_), (RX0 + loc_[0], RY0 + loc_[1], RX0 + loc_[0] + tw, RY0 + loc_[1] + th))
            x0, y0, x1, y1 = best_[1]
        except Exception: pass
        a = cv2.resize(a, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA); full = np.zeros((ch, cw), np.float32); full[y0:y1, x0:x1] = (a > .88)
        oy = (unletterbox_box(capsule) or (0, 0))[0]; full = full[int(oy):int(oy) + art.height]
        if full.shape[0] < art.height: full = np.pad(full, ((0, art.height - full.shape[0]), (0, 0)))
        _LOGO_GM.clear(); _LOGO_GM['m'] = cv2.resize(full, (art.width, art.height), interpolation=cv2.INTER_AREA) if full.shape[1] != art.width else full; _LOGO_GM['art'] = art
    except Exception: _LOGO_GM.clear()

def _merge_logo_gm(band, lm):
    """the logo's own glyph shape replaces the text net's band INSIDE the logo's box (the band also fills counters); a baked line the logo does not carry (Cult of the Lamb's UNHOLY ALLIANCE) keeps the text net's band"""
    if band is None or band.shape != lm.shape: return lm
    ys, xs = np.nonzero(lm > .3)
    if len(ys) == 0: return band
    m = 8; r = np.zeros(lm.shape, bool); r[max(ys.min() - m, 0):ys.max() + m, max(xs.min() - m, 0):xs.max() + m] = True
    out = np.where(r, lm, band)
    lr_, br_ = cv2.GaussianBlur(lm.sum(1, keepdims=True).astype(np.float32), (0, 0), 3), cv2.GaussianBlur(band.sum(1, keepdims=True).astype(np.float32), (0, 0), 3)
    miss = (r.any(1, keepdims=True)) & (br_ > 40) & (lr_ < .3 * br_)           # rows INSIDE the logo's box where the logo carries next to nothing but the band found lettering: a subtitle line the logo asset lacks
    return np.where(miss, np.maximum(out, band), out)

def title_boxes_art(capsule, art, assets):
    """baked-title boxes in `art` pixels: from the job's scan.title (normalised 0..1 of the capsule), else found by the in-engine text detector (cached per capsule), else none"""
    a_ = assets or {}; tb = (a_.get('scan') or {}).get('title')
    if not tb and TITLE_DETECT:                  # an empty scan result is 'found nothing', not 'no title': ask the in-engine detector too (the capsule is the art even when a real logo exists: its baked title still counts)
        try: tb = VS.titles_norm(np.asarray(capsule.convert('RGB')))
        except Exception: tb = []
    cw0_, ch0_ = capsule.size
    if tb: tb = [b_ for b_ in tb if not ((b_[2] - b_[0]) * (b_[3] - b_[1]) > .14 and (b_[2] - b_[0]) * cw0_ / max((b_[3] - b_[1]) * ch0_, 1e-6) < 1.6)]          # round 12 (Portal): a big SQUARISH 'title' (>14 % of the capsule, aspect < 1.6) is the picture's own pictogram / emblem, not lettering: keeping its pixels un-styled left a blotch of the old colours in the middle of the cover
    if a_.get('logo') is not None and TITLE_DETECT:                  # v3: the text detector misses stylised lettering (Mad Max: only 'MAX' was boxed). The game's own logo is the title's shape: find it on the capsule and add its box
        try:
            lb_ = logo_title_box(capsule, a_['logo'], tb or [])
            if lb_: tb = list(tb or []) + [lb_]
            rw_ = _RAW.get((zlib.crc32(capsule.resize((32, 48)).tobytes()), a_['logo'].size))
            if lb_: _logo_gm(capsule, a_['logo'], lb_, art)
            elif rw_ and rw_[0] >= .28 and rw_[2] >= .6: _logo_gm(capsule, a_['logo'], rw_[1], art)                      # the detector already covers it, but the logo's own shape is the exact glyph mask
        except Exception: pass
    out = []; y0 = (unletterbox_box(capsule) or (0, 0))[0]; cw, ch = capsule.size
    for nx0, ny0, nx1, ny1 in (tb or []):
        b = (max(0., nx0 * cw), max(0., ny0 * ch - y0), min(float(art.width), nx1 * cw), min(float(art.height), ny1 * ch - y0))
        if b[2] - b[0] > 4 and b[3] - b[1] > 4: out.append(b)
    if a_.get('logo') is not None and out and not _LOGO_GM.get('art') is art: out = [_logo_extent_box(art, a_['logo'], b) for b in out]
    return out

EXTENT_HP = 12.      # _logo_extent_box: max mean high-pass detail (RGB distance from the ring's own blur) of the ground around the logo for the box to reach the whole logo asset
def _logo_extent_box(art, logo, b):
    """round 12 (S4, Firewatch): the text detector boxes the lettering only; the logo ASSET also carries an emblem (a shield) above / below the word that then survives the paint-out as a ghost under the printed logo. Where the half-size template match failed (a grunge-textured asset against a clean capsule), scale the asset by the word's width, align its WORD ROW on the detector's box, and take the logo's full extent as the box, but ONLY over a flat ground (a rectangle fill is invisible there; on busy art the box stays the lettering)"""
    try:
        a = np.asarray(logo.convert('RGBA'), np.float32)[..., 3] / 255; ys, xs = np.nonzero(a > .3)
        if len(ys) < 50: return b
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; ah, aw = a.shape; rw = (a > .3).sum(1).astype(np.float32)
        if ah < 20 or float(rw.max()) < .5 * aw: return b
        rows = np.nonzero(rw >= .6 * rw.max())[0]; r0, r1 = int(rows.min()), int(rows.max()); cols = np.nonzero((a[r0:r1 + 1] > .3).any(0))[0]; wx0, wx1 = int(cols.min()), int(cols.max())
        bw, bh = b[2] - b[0], b[3] - b[1]; k = bw / max(wx1 - wx0, 1)
        if not (.12 <= k * aw / art.width <= 1.05): return b
        cy = (b[1] + b[3]) / 2; x0 = b[0] - wx0 * k; y0 = cy - (r0 + r1) / 2 * k; x1 = x0 + aw * k; y1 = y0 + ah * k
        if (y1 - y0) < 1.35 * bh or (y1 - y0) > 3.2 * bh: return b
        h_, w_ = art.height, art.width; X0, Y0, X1, Y1 = max(0, int(x0)), max(0, int(y0)), min(w_, int(x1)), min(h_, int(y1))
        if (X1 - X0) * (Y1 - Y0) > .3 * w_ * h_: return b
        rgb = np.asarray(art.convert('RGB')).astype(np.float32); pd = 16; RX0, RY0, RX1, RY1 = max(0, X0 - pd), max(0, Y0 - pd), min(w_, X1 + pd), min(h_, Y1 + pd); rm = np.ones((RY1 - RY0, RX1 - RX0), bool); rm[Y0 - RY0:Y1 - RY0, X0 - RX0:X1 - RX0] = False
        if rm.sum() < 300: return b
        rp = rgb[RY0:RY1, RX0:RX1][rm]; bg = np.median(rp, 0)
        if float(np.sqrt(((rp - bg) ** 2).sum(1)).mean()) > 22:                                                                  # round 13 (owner 2026-11-21, Celeste 'mountains and name double printed'): a SMOOTH gradient (a starry violet sky) is not flat but is just as easy to fill; judged by the ring's high-pass detail against its own blur instead of its distance from one median colour
            reg_ = rgb[RY0:RY1, RX0:RX1]; hp_ = np.sqrt(((reg_ - cv2.GaussianBlur(reg_, (0, 0), 9)) ** 2).sum(2))[rm]
            if float(hp_.mean()) > EXTENT_HP: return b
        return (float(min(b[0], X0)), float(min(b[1], Y0)), float(max(b[2], X1)), float(max(b[3], Y1)))
    except Exception: return b

def _po(pinned, drawn, ok=None):
    """pinned-or-drawn (v3): the random draw is ALWAYS made (it is an argument, so Python evaluates it before the call) and the user's pinned value then replaces it. `st.x or r.choice(...)` skipped the draw when x was pinned, so pinning one option moved every later choice of the seed. ok = the values this family accepts"""
    return pinned if (pinned is not None and pinned != '' and (ok is None or pinned in ok)) else drawn

# NOTES (used.fallbacks, written by note()) lives in engine/state.py
def note(what, asked, did, why=''):
    e = dict(what=what, asked=asked, did=did, why=why)
    if e not in NOTES: NOTES.append(e)

def title_free(art):
    """the capsule picture shows no game title of its own: it never had one, or it was painted out (then any family may print the real logo on it without doubling the title)"""
    return not (FOCUS.get('title') and FOCUS.get('art') is art)

def focus_reset(capsule, art, assets, title=None):
    FOCUS.clear(); LINT.clear(); FOCUS.update(art=art, faces={}, maps=[], title=title if title is not None else title_boxes_art(capsule, art, assets))

def focus_prot(img):
    """[(box, weight, kind)] in img pixels: faces of this image (cached), plus the baked-title boxes when img is the capsule art"""
    if not FOCUS: return []
    k = id(img)
    if k not in FOCUS['faces']: FOCUS['faces'][k] = (img, [f[:4] for f in VS.faces(np.asarray(img.convert('RGB')))])      # (img, boxes): holding img keeps id(img) from being reused mid-render
    return [(b, FACE_W, 'face') for b in FOCUS['faces'][k][1]] + ([(b, TITLE_W, 'title') for b in FOCUS['title']] if img is FOCUS.get('art') else [])

def _area(r): return max(0., r[2] - r[0]) * max(0., r[3] - r[1])
def _ov(a, b): return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
def _cut(b, win):
    """how badly window `win` treats protected box b: 0 whole inside, 0..1 partly cut, .35 entirely outside (lost from view)"""
    a = _area(b); o = _ov(b, win)
    return .35 if o <= 0 else 1. - o / max(a, 1e-6)

TITLE_CLIP_WORST = .018      # LT89: share of ONE title line a crop may cut before the art is scaled to the width and extended instead (was .035: 'WRONG' lost half its G on a 600-px title in a 477-px window)
TITLE_CLIP_MARGIN = 26.      # px of the art: a title line wider than the crop minus this counts as clipped
def title_clip_risk(art, w, h, thr=.035):
    """would the best w:h crop of `art` still cut a baked title (area-weighted share > thr)? then the caller should scale the whole art to the width and extend rows instead"""
    t = [b for b, _, kd in focus_prot(art) if kd == 'title'] if FOCUS_ON else []
    if not t: return False
    aw, ah = art.size; asp = w / h; cw, ch = (int(ah * asp), ah) if aw / ah > asp else (aw, int(aw / asp)); tot = sum(_area(b) for b in t) or 1.
    best = min(sum(_cut(b, (x, y, x + cw, y + ch)) * _area(b) for b in t) / tot for x in range(0, aw - cw + 1, 8) for y in range(0, ah - ch + 1, 8)) if (aw > cw or ah > ch) else 0.
    if best > thr: return True
    worst = min(max(_cut(b, (x, y, x + cw, y + ch)) for b in t if _area(b) > 900) if any(_area(b) > 900 for b in t) else 0. for x in range(0, aw - cw + 1, 8) for y in range(0, ah - ch + 1, 8)) if (aw > cw or ah > ch) else 0.
    return worst > TITLE_CLIP_WORST or (aw > cw and max(b[2] - b[0] for b in t) > cw - TITLE_CLIP_MARGIN)      # ... or a title line that fits the window with less than a margin to spare (it would sit on the sheet's edge)                                                                  # a thin, wide title line loses its last letter long before it moves the area-weighted share (Cult of the Lamb's UNHOLY ALLIANCE: 6 % of one line)

def note_map(kind, asp, prot, **kw):
    if FOCUS: FOCUS['maps'].append(dict(kind=kind, asp=asp, prot=prot, **kw))

TITLE_PAD = 10.      # px of clear space kept round a baked title (output pixels)
def prot_win(bw, bh):
    """protected boxes in the coordinates of a picture window of size bw x bh (origin = window corner): [(rect, weight, kind)], through the crop / fit whose aspect matches the window best"""
    if not FOCUS or not FOCUS.get('maps') or bh <= 0: return []
    mp = min(FOCUS['maps'], key=lambda m: abs(math.log(m['asp'] / (bw / bh)))); out = []
    if abs(math.log(mp['asp'] / (bw / bh))) > .25: return []                              # the last crops were thumbnails, not the picture window
    for (x0, y0, x1, y1), w_, kd in mp['prot']:
        if mp['kind'] == 'crop': ox, oy, cw, ch = mp['src']; kx, ky = bw / cw, bh / ch; r = ((x0 - ox) * kx, (y0 - oy) * ky, (x1 - ox) * kx, (y1 - oy) * ky)
        else: sc_ = mp['s']; kx = bw / mp['sw']; r = (x0 * sc_ * kx, y0 * sc_ + mp['ty'], x1 * sc_ * kx, y1 * sc_ + mp['ty'])
        if kd == 'title': r = (r[0] - TITLE_PAD, r[1] - TITLE_PAD, r[2] + TITLE_PAD, r[3] + TITLE_PAD)      # LT50: a baked title gets a margin, so a sticker never sits touching or covering its lettering
        if _ov(r, (0, 0, bw, bh)) > 0: out.append((r, w_, kd))
    return out

def win_boxes(boxes, bw, bh):
    """capsule-space boxes (e.g. FOCUS['title']) -> the coordinates of a picture window bw x bh, through the same crop / fit prot_win uses; [] when no map matches"""
    if not FOCUS or not FOCUS.get('maps') or bh <= 0: return []
    mp = min(FOCUS['maps'], key=lambda m: (round(abs(math.log(m['asp'] / (bw / bh))), 2), m['kind'] != 'fit'))                  # same aspect: the capsule's own 'fit' map (a 'crop' map may belong to the hero image, in other coordinates)
    if abs(math.log(mp['asp'] / (bw / bh))) > .25: return []
    out = []
    for (x0, y0, x1, y1) in boxes:
        if mp['kind'] == 'crop': ox, oy, cw, ch = mp['src']; kx, ky = bw / cw, bh / ch; r = ((x0 - ox) * kx, (y0 - oy) * ky, (x1 - ox) * kx, (y1 - oy) * ky)
        else: sc_ = mp['s']; kx = bw / mp['sw']; r = (x0 * sc_ * kx, y0 * sc_ + mp['ty'], x1 * sc_ * kx, y1 * sc_ + mp['ty'])
        if _ov(r, (0, 0, bw, bh)) > 0: out.append(r)
    return out

def prot_out():
    """protected boxes in OUTPUT pixels, mapped through the visible art box (LAYOUT['box']); when that box is not the window the picture was cropped / fitted for (feathered or inset art), the full front panel is tried next"""
    if not FOCUS or not FOCUS.get('maps'): return []
    box = LAYOUT.get('box'); wins = ([tuple(box)] if box else []) + [(FRONT0, 0, W, H)]
    for wx in wins:
        bw, bh = wx[2] - wx[0], wx[3] - wx[1]
        if bw <= 0 or bh <= 0: continue
        mp = min(FOCUS['maps'], key=lambda m: abs(math.log(m['asp'] / (bw / bh))))
        if abs(math.log(mp['asp'] / (bw / bh))) <= .25: return [((r[0] + wx[0], r[1] + wx[1], r[2] + wx[0], r[3] + wx[1]), w_, kd) for r, w_, kd in prot_win(bw, bh)]
    return []

def subject_out():
    """the character / subject mask (FOCUS['fg_main'], the U-2-Net / depth cut-out) in OUTPUT pixels as an (H, W) float map, or None when there is no whole, compact subject (a ground strip, a fragment, a scene that is all subject). Cached per visible-art box"""
    if not FOCUS or FOCUS.get('fg_main') is None: return None
    box = LAYOUT.get('box'); key = tuple(int(v_) for v_ in box) if box else None; c_ = FOCUS.get('_so')
    if c_ is not None and c_[0] == key: return c_[1]
    res = None
    try:
        fgm = FOCUS['fg_main']; fr_ = float((fgm > .5).mean())
        if .03 < fr_ < .62:
            wx = tuple(key) if key else (FRONT0, 0, W, H); bw, bh = wx[2] - wx[0], wx[3] - wx[1]
            mw = mask_to_window(fgm.astype(np.float32), bw, bh) if bw > 0 and bh > 0 else None
            if mw is None and key: wx = (FRONT0, 0, W, H); mw = mask_to_window(fgm.astype(np.float32), W - FRONT0, H)
            if mw is not None:
                res = np.zeros((H, W), np.float32); x0_, y0_ = max(int(wx[0]), 0), max(int(wx[1]), 0); h_, w_ = min(mw.shape[0], H - y0_), min(mw.shape[1], W - x0_); res[y0_:y0_ + h_, x0_:x0_ + w_] = mw[:h_, :w_]
    except Exception: res = None
    FOCUS['_so'] = (key, res); return res

def subject_cov(rect):
    """share of `rect` (output px) that sits on the character / subject, 0 when unknown"""
    m_ = subject_out()
    if m_ is None: return 0.
    x0, y0, x1, y1 = (int(round(v_)) for v_ in rect); x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    return float(m_[y0:y1, x0:x1].mean()) if x1 > x0 and y1 > y0 else 0.

PRINT = CN.PRINT; PRINT.prot = lambda: prot_out()          # baked-title boxes + faces (output px) come from the focus map
def _mirror(it):                                           # legacy view of what the registry learns: face text lands in LAYOUT['rects'] so lint / probes keep working
    if it.kind == 'text' and it.panel == 'face': LAYOUT.setdefault('rects', []).append(('text', it.box))
PRINT.mirror = _mirror

def reg(name, rect):
    """register a printed element (output px) so later stickers keep off it and the lint can see it.  Shim: the element goes into the tagged registry CN.PRINT (kind -> tags: studio mark = studio, rating box = rating ...)"""
    rc = tuple(float(v_) for v_ in rect); LAYOUT.setdefault('rects', []).append((name, rc)); PRINT.add(name, rc)

def obstacle_pen(rect, extra=()):
    """overlap of `rect` with protected boxes and already printed elements, as a fraction of rect's area (weights: face 1.5, title/logo 1-2, printed element 2).  Shim over CN.PRINT.penalty"""
    if not FOCUS_ON: return 0.
    PRINT.sloppy = bool(LAYOUT.get('sloppy')); return PRINT.penalty(rect, extra, physical=bool(LAYOUT.get('phys')))                # carelessness is only for stuck-on things (tape label); the printed design never collides

def lint_findings():
    out = []; box = LAYOUT.get('box'); prot = prot_out(); rects = LAYOUT.get('rects', [])
    for r, w_, kd in prot:
        a = _area(r)
        for name, rc in rects:
            if LAYOUT.get('sloppy') and name == 'tape': continue                  # a careless sticker job is part of the look
            f = _ov(r, rc) / max(a, 1.)
            if f > (.05 if kd == 'face' else .08): out.append(dict(type='covered', what=kd, by=name, frac=round(f, 2)))
        if box:
            f = 1. - _ov(r, box) / max(a, 1.)
            if f > .06: out.append(dict(type='clip-window', what=kd, frac=round(f, 2)))
    for name, rc in rects:
        if name in ('ribbon', 'cutout'): continue                                                         # corner ribbons run into the corner by design
        txt = name == 'text'                                                                  # printed text: a wrap cover's title may cross the seam, so only the outer edges count, and only when it is really tight (<6 px) or over the trim (<0 = cut off)
        for side, v_ in (('left', rc[0] - FRONT0), ('right', W - rc[2]), ('top', rc[1]), ('bottom', H - rc[3])):
            if txt and side == 'left': continue
            if v_ < (0 if txt else MARGIN - 3) or (txt and v_ < 6): out.append(dict(type='overflow' if v_ < 0 else 'margin', by=name, side=side, px=int(v_)))
    if LAYOUT.get('own_title') and FOCUS_ON and FOCUS.get('title') and not LAYOUT.get('hero_used') and not ASSETS.get('_lt_used'): out.append(dict(type='double-title', family=LAYOUT.get('fam', '?')))      # an own-title family printing over a capsule that still carries its baked title
    return out + PRINT.audit()                                                                         # + what only the registry knows: spine prints, duplicates, seam / trim margins, stickers over a title / logo

def stamp(ink, im, xy, kind, mask=None, tags=(), panel=None, flush=False):
    """paste a printed mark (rating / emblem / burst / studio mark / thumbnail / logo ...) through the constraint layer: duplicate gate (once per cover), GEO.safe margin clamp, registry.  -> pasted rect or None (a repeat: nothing drawn)"""
    x, y = xy; g = CN.gate((x, y, x + im.width, y + im.height), kind=kind, tags=tags, panel=panel, flush=flush)
    if g is None: return None
    x, y = int(x + g[0]), int(y + g[1])
    if kind == 'spine logo' and mask is not None: im = legible_halo(ink, im, mask, x, y)
    if kind == 'spine logo' and mask is not None: LAYOUT['spine_logo_treatment'] = ASSETS.get('_spine_logo_treatment', 'after')
    if kind == 'spine logo' and mask is not None: LAYOUT['spine_logo_rgb'] = np.asarray(im.convert('RGB'), np.float32)
    if kind == 'spine logo' and mask is not None: LAYOUT['spine_logo'] = (x, y, np.asarray(mask, np.float32) / 255)                                  # the final grade (black lift, fades) can squeeze a logo that was fine at print time: checked again on the finished picture
    if mask is not None and kind in ('spine glyph', 'platform mark'): mark_mask(x, y, mask)
    ink.paste(im, (x, y), mask); return (x, y, x + im.width, y + im.height)

def shift_tone(rgb, a, base, span):
    """move a glyph's tonal range to sit around luminance `base` (0..1) keeping its internal light-dark structure (scaled so it fits inside `span` either side); colour is kept. rgb float 0..255 (h,w,3), a (h,w) 0..1 coverage"""
    L = (rgb @ np.array([.299, .587, .114], np.float32)) / 255; w = a / max(float(a.sum()), 1e-6); mu = float((L * w).sum()); sd = float(np.sqrt(max(float((((L - mu) ** 2) * w).sum()), 1e-6)))
    g = float(np.clip(span * .5 / (2.2 * sd), .6, 1.25)); newL = np.clip(base + (L - mu) * g, .02, .98)
    return rgb + ((newL - L)[..., None] * 255) * np.clip(a, 0, 1)[..., None]

def self_grounded(L, a):
    """a logo carrying its OWN ground (a plate / tile behind the lettering, e.g. Space Wars' teal plate): the opaque pixels fill most of the box and hold BOTH a light and a dark extreme, so the lettering already read on the plate whatever the spine ground does, and its MEAN tone against that ground says nothing about legibility. Tone-shifting such a logo as one body floods plate and letters into one pale band (live test 2026-12-15, Space Wars spine: purple-on-teal printed as a glowing cream pill). L is luminance 0..1, a coverage 0..1"""
    core = a > .5
    if core.sum() < 300: return False
    v = L[core]
    return bool(float((a > .3).mean()) >= .65 and float((v > .62).mean()) >= .12 and float((v < .3).mean()) >= .12 and float(np.percentile(v, 90) - np.percentile(v, 10)) >= .4)

def legible_halo(ink, im, mask, x, y):
    """a spine logo / title whose tone is too close to the ground under it (white on cream, pale on tan, grey on charcoal) gets a soft contrasting halo; when it is nearly the SAME tone the glyphs are pushed to the opposite extreme as well (the owner: 'make the faded items more legible, across the board'). Returns the (maybe re-toned) RGB image to paste"""
    try:
        a = np.asarray(mask, np.float32) / 255
        if a.sum() < 40 or LG.bimodal(im.convert('RGBA')): return im                                         # round 12: a light fill inside a dark outline (Undertale) carries its own contrast; averaging it against the ground turned the fill grey
        reg_ = np.asarray(ink.crop((x, y, x + im.width, y + im.height)).convert('L'), np.float32) / 255; lg_ = np.asarray(im.convert('L'), np.float32) / 255
        ring = (cv2.dilate((a > .3).astype(np.uint8), np.ones((9, 9), np.uint8)) - (a > .3).astype(np.uint8)) > 0
        if ring.sum() < 20: return im
        bg = float(reg_[ring].mean()); fg = float((lg_ * a).sum() / a.sum()); cr = (max(bg, fg) + .05) / (min(bg, fg) + .05)
        if cr >= 2.3: return im
        rgbf = np.asarray(im.convert('RGB'), np.float32) / 255; sat = float(((rgbf.max(2) - rgbf.min(2)) * a).sum() / a.sum()); colourful = sat > .28                  # a multi-colour logo keeps its colours (halo only)
        sd = float(np.sqrt(max(float((((lg_ - fg) ** 2) * a).sum() / a.sum()), 0.)))                              # inner detail (tone spread inside the glyphs): flattening it to one tone turns a logo into a blob
        retone = cr < 1.5 and not colourful and sd < .09
        light = (1.02 / (bg + .05)) >= ((bg + .05) / .11) if retone else (fg >= bg - .02)                              # near-identical tones (< 1.5): the text flips to whichever extreme contrasts the GROUND more; otherwise it keeps its side and just gets a halo
        hal = cv2.GaussianBlur(cv2.dilate((a > .2).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 1.6) * float(np.clip((2.3 - cr) / .9, .4, .9))
        col = np.array((16, 12, 10) if light else (248, 242, 228), np.float32); box = np.asarray(ink.crop((x, y, x + im.width, y + im.height)), np.float32)
        box = box * (1 - hal[..., None]) + col * hal[..., None]; ink.paste(Image.fromarray(np.clip(box, 0, 255).astype(np.uint8)), (x, y))
        if (retone or (cr < 2.3 and not colourful)) and not self_grounded(lg_, a):                    # neutral/shaded marks may be re-toned; a colourful logo keeps its own hue/value and gets the halo only (the old partial white/black blend could wash a mic silver or flip Soundscape's ring to black); a self-grounded plate also keeps its own colours
            if not retone and cr < 1.4: light = (1.02 / (bg + .05)) >= ((bg + .05) / .11)
            tgt = np.array((250, 246, 236) if light else (22, 18, 16), np.float32); k = .92 if retone else float(np.clip(1.15 - (cr - 1.0) * .5, .35, .9)); rgb = np.asarray(im.convert('RGB'), np.float32)
            bs_ = float(np.clip(2.3 * (bg + .05) - .05, .02, .95)) if light else float(np.clip((bg + .05) / 2.3 - .05, .02, .95))          # 2026-12-15: shift a shaded logo only as far as this pass's 2.3:1 bar needs against THIS ground, instead of the old fixed .80/.24 bases (a plate-carrying logo never reaches here now: self_grounded above)
            if sd >= .09 and not retone: im = Image.fromarray(np.clip(shift_tone(rgb, a, bs_, .5), 0, 255).astype(np.uint8))                       # a glyph with inner light-dark structure (DOOM's metallic letters, a shaded crest): blending it flat toward one tone turned it into a black blob, so its tonal range is MOVED to the contrasting side instead
            else: im = Image.fromarray(np.clip(rgb * (1 - k) + tgt * k, 0, 255).astype(np.uint8))
    except Exception: pass
    return im

def mark_mask(x, y, a):
    """round 8: the spine's printed marks (Steam badge, format glyphs, barcode) keep their own cut-out mask for the whole render (LAYOUT['mark_mask'], (H, W) 0..1) so the face-colour re-ink can treat THEM, not guess at them from pixels"""
    mm = LAYOUT.get('mark_mask')
    if mm is None: mm = LAYOUT['mark_mask'] = np.zeros((H, W), np.float32)
    a = np.asarray(a, np.float32); a = a / 255. if a.max() > 1.5 else a; h_, w_ = a.shape[:2]; x0, y0 = max(int(x), 0), max(int(y), 0); x1, y1 = min(int(x) + w_, W), min(int(y) + h_, H)
    if x1 > x0 and y1 > y0: mm[y0:y1, x0:x1] = np.maximum(mm[y0:y1, x0:x1], a[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)])


def drop_baked_rating(capsule, meta):
    """LT17: a capsule that prints its own age-rating box (old PEGI / ESRB box art) gets no rating mark from the engine: the meta with its rating blanked, else the meta unchanged"""
    if not (TITLE_DETECT and getattr(meta, 'rating', '')): return meta
    try:
        if VS.baked_rating(np.asarray(capsule.convert('RGB'))): note('rating', 'dropped', 'the art carries its own age-rating box'); return replace(meta, rating='')
    except Exception: pass
    return meta
