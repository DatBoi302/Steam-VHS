#!/usr/bin/env python3
"""VHS print-sheet engine v3 (capsule 600x900 only).
Pure function:  render(capsule: PIL.Image, meta: Meta, seed: int, style: Style) -> PIL.Image  (opaque RGB)
CLI:  python vhs_engine.py capsule.png [more...] -o OUT [--seed N] [--wear W] [--frame black|cream] [--profile mint|rental|sunned|basement] [--spine auto|classic|mono|tint|bone|stripe]
                           [--band auto|tape|bleed] [--family auto|poster|budget|retro|euro|kids|horror|obi] [--slogan TXT] [--duo on|off] [--labels rental,burst,new,rating,emblem] [--badge TXT] [--title T] [--dev D] [--year Y] [--tags "A,B,C"] [--sheet]
deps: pillow numpy opencv-python. Fonts (OFL) live in ../Resources/fonts (auto-downloaded if missing)."""
import family_specs as FS
import wear_decals as WD
import random, argparse, math, os, re, sys, urllib.request, urllib.parse, zlib
from dataclasses import dataclass, field, replace
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extend_lab as XL
import logo_engine as LG
import vhs_scan as VS
import constraints as CN                         # shared constraint layer: geometry (GEO), the tagged print registry (PRINT) and the gates every print goes through
ImageDraw = CN.guard_imagedraw(ImageDraw)         # ImageDraw.Draw(<sleeve canvas>).text() -> CN.gate: studio / rating / badge once per cover, GEO.safe off the trim, registered

W, H = CN.GEO.W, CN.GEO.H
HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, 'frozen', False))
RES_DIR = os.environ.get('VHS_RES_DIR') or (os.path.join(os.path.dirname(sys.executable), 'resources') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Resources')))      # studios/, presets.json, taglines.json
ASSET_DIR = os.environ.get('VHS_ASSET_DIR') or (os.path.join(os.path.dirname(sys.executable), 'assets') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Assets')))      # steam_mark.png + glyphs/ (the pooled logos); a frozen exe MUST ship them beside itself
FONT_DIR = os.environ.get('VHS_FONT_DIR') or (os.path.join(os.path.dirname(sys.executable), 'fonts') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Resources', 'fonts')))
FONTS = {'bebas': ('BebasNeue-Regular.ttf', 'bebasneue'), 'semi': ('BarlowCondensed-SemiBold.ttf', 'barlowcondensed'),
         'med': ('BarlowCondensed-Medium.ttf', 'barlowcondensed'),
         'black': ('ArchivoBlack-Regular.ttf', 'archivoblack'), 'mich': ('Michroma-Regular.ttf', 'michroma'), 'lilita': ('LilitaOne-Regular.ttf', 'lilitaone'),
         'creep': ('Creepster-Regular.ttf', 'creepster'), 'serif': ('Cinzel[wght].ttf', 'cinzel', 700),
         'mont9': ('Montserrat[wght].ttf', 'montserrat', 900), 'mont8': ('Montserrat[wght].ttf', 'montserrat', 800), 'mont7': ('Montserrat[wght].ttf', 'montserrat', 700), 'mont5': ('Montserrat[wght].ttf', 'montserrat', 500), 'mont4': ('Montserrat[wght].ttf', 'montserrat', 400),
         'orb': ('Orbitron[wght].ttf', 'orbitron', 800), 'osw': ('Oswald[wght].ttf', 'oswald', 600), 'rajd': ('Rajdhani-SemiBold.ttf', 'rajdhani'), 'lato9': ('Lato-Black.ttf', 'lato'), 'hand': ('Caveat[wght].ttf', 'caveat', 700), 'lato4': ('Lato-Regular.ttf', 'lato'), 'type': ('SpecialElite-Regular.ttf', 'apache:specialelite')}
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
CREAM = (236, 228, 206); BLACK = (18, 18, 20); GREY = (150, 146, 136)
# front panel geometry
AX0, AX1, AY0 = CN.GEO.art_x0, CN.GEO.art_x1, CN.GEO.art_y0          # art slot x-range / top (6px margin)

# ---- focus: what a crop / sticker must not cut or cover = YuNet faces (always, in-engine) + baked-title boxes (job field assets['scan']['title'], normalised 0..1 of the capsule). rebuilt per render
from engine.state import ASSETS, NOTES, FOCUS, LINT, ART_FX, LAYOUT   # the six per-render containers (one place, each documented there: who resets, who writes); mutate in place, never rebind
FRONT0, MARGIN = CN.GEO.face_x0, CN.GEO.safe_pref               # front panel starts right of the spine seam; every printed element keeps >= MARGIN px (~4%) from the panel edges
RENTAL_STICKER = os.environ.get('VHS_RENTAL_STICKER', '1') != '0'      # the 'rental' label's peeling sticker was dead code until session 3 (never drawn); the user likes it: ON (users switch it off via the Stickers / marks setting)
SLOP = {'mint': 0., 'sunned': .12, 'basement': .30, 'rental': .45}     # chance that a cover was stickered by someone who did not care: stickers go to their usual corner even over a face / title
TITLE_DETECT = os.environ.get('VHS_TITLE_DETECT', '1') != '0'   # find baked titles in-engine when the job gives no scan.title
SUBJECT_ON = os.environ.get('VHS_SUBJECT', '1') != '0'   # U-2-Netp subject mass steers every crop / cut-out (0 = off)
FOCUS_ON = os.environ.get('VHS_FOCUS', '1') != '0'      # 0 = lint only, no avoidance (A/B tests)
FACE_W, TITLE_W = 1.5, 1.0

_LTB = {}; _RAW = {}
MATCH_ENERGY = .30      # logo_title_box: a candidate window must hold at least this share of the logo template's mean edge energy (0 = off); a flat ground matched a logo at .84 (Cuphead) and put a phantom title box at the top of the picture
def logo_title_box(capsule, logo, tb):
    """where the game's logo is printed on the capsule: its alpha outline matched against the capsule's edges at 22 widths (half size, ~40 ms, cached). -> a normalised box, or None.
    Accepted when the text detector's boxes lie inside the match (score >= .28), or on its own at score >= .5 and at least 45 % of the width; nothing is added when the detector already covers it."""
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

def title_clip_risk(art, w, h, thr=.035):
    """would the best w:h crop of `art` still cut a baked title (area-weighted share > thr)? then the caller should scale the whole art to the width and extend rows instead"""
    t = [b for b, _, kd in focus_prot(art) if kd == 'title'] if FOCUS_ON else []
    if not t: return False
    aw, ah = art.size; asp = w / h; cw, ch = (int(ah * asp), ah) if aw / ah > asp else (aw, int(aw / asp)); tot = sum(_area(b) for b in t) or 1.
    best = min(sum(_cut(b, (x, y, x + cw, y + ch)) * _area(b) for b in t) / tot for x in range(0, aw - cw + 1, 8) for y in range(0, ah - ch + 1, 8)) if (aw > cw or ah > ch) else 0.
    if best > thr: return True
    worst = min(max(_cut(b, (x, y, x + cw, y + ch)) for b in t if _area(b) > 900) if any(_area(b) > 900 for b in t) else 0. for x in range(0, aw - cw + 1, 8) for y in range(0, ah - ch + 1, 8)) if (aw > cw or ah > ch) else 0.
    return worst > .035                                                                  # a thin, wide title line loses its last letter long before it moves the area-weighted share (Cult of the Lamb's UNHOLY ALLIANCE: 6 % of one line)

def note_map(kind, asp, prot, **kw):
    if FOCUS: FOCUS['maps'].append(dict(kind=kind, asp=asp, prot=prot, **kw))

def prot_win(bw, bh):
    """protected boxes in the coordinates of a picture window of size bw x bh (origin = window corner): [(rect, weight, kind)], through the crop / fit whose aspect matches the window best"""
    if not FOCUS or not FOCUS.get('maps') or bh <= 0: return []
    mp = min(FOCUS['maps'], key=lambda m: abs(math.log(m['asp'] / (bw / bh)))); out = []
    if abs(math.log(mp['asp'] / (bw / bh))) > .25: return []                              # the last crops were thumbnails, not the picture window
    for (x0, y0, x1, y1), w_, kd in mp['prot']:
        if mp['kind'] == 'crop': ox, oy, cw, ch = mp['src']; kx, ky = bw / cw, bh / ch; r = ((x0 - ox) * kx, (y0 - oy) * ky, (x1 - ox) * kx, (y1 - oy) * ky)
        else: sc_ = mp['s']; kx = bw / mp['sw']; r = (x0 * sc_ * kx, y0 * sc_ + mp['ty'], x1 * sc_ * kx, y1 * sc_ + mp['ty'])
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
    if kind == 'spine logo' and mask is not None: LAYOUT['spine_logo_rgb'] = np.asarray(im.convert('RGB'), np.float32)
    if kind == 'spine logo' and mask is not None: LAYOUT['spine_logo'] = (x, y, np.asarray(mask, np.float32) / 255)                                  # the final grade (black lift, fades) can squeeze a logo that was fine at print time: checked again on the finished picture
    if mask is not None and kind in ('spine glyph', 'platform mark'): mark_mask(x, y, mask)
    ink.paste(im, (x, y), mask); return (x, y, x + im.width, y + im.height)

def shift_tone(rgb, a, base, span):
    """move a glyph's tonal range to sit around luminance `base` (0..1) keeping its internal light-dark structure (scaled so it fits inside `span` either side); colour is kept. rgb float 0..255 (h,w,3), a (h,w) 0..1 coverage"""
    L = (rgb @ np.array([.299, .587, .114], np.float32)) / 255; w = a / max(float(a.sum()), 1e-6); mu = float((L * w).sum()); sd = float(np.sqrt(max(float((((L - mu) ** 2) * w).sum()), 1e-6)))
    g = float(np.clip(span * .5 / (2.2 * sd), .6, 1.25)); newL = np.clip(base + (L - mu) * g, .02, .98)
    return rgb + ((newL - L)[..., None] * 255) * np.clip(a, 0, 1)[..., None]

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
        if retone or cr < 2.3:                                                      # same tone as the ground: re-tone the glyphs themselves (a colourful logo only part-way, so it stays recognisable: Hitman Contracts' gold on olive, CoD's green on cream)
            if not retone and cr < 1.4: light = (1.02 / (bg + .05)) >= ((bg + .05) / .11)
            tgt = np.array((250, 246, 236) if light else (22, 18, 16), np.float32); k = .92 if retone else float(np.clip(1.15 - (cr - 1.0) * .5, .35, .9)); rgb = np.asarray(im.convert('RGB'), np.float32)
            if sd >= .09 and not retone: im = Image.fromarray(np.clip(shift_tone(rgb, a, .8 if light else .24, .5), 0, 255).astype(np.uint8))                       # a glyph with inner light-dark structure (DOOM's metallic letters, a shaded crest): blending it flat toward one tone turned it into a black blob, so its tonal range is MOVED to the contrasting side instead
            else: im = Image.fromarray(np.clip(rgb * (1 - k) + tgt * k, 0, 255).astype(np.uint8))
    except Exception: pass
    return im

LOGO_CHROMA_MIN = .30; LOGO_LIFT_CR = 3.0; LOGO_LIFT_MAX = .62      # spine-logo legibility: a logo this colourful (mean chroma of its pixels) is lifted by exposure instead of a flat tone shift; target contrast vs the ground; hard ceiling on the target mean luminance

def spine_logo_fix(out):
    """final-picture legibility of the spine logo: measured on the graded picture (profile black-lift / fades flatten a logo that had contrast when it was stamped: Hitman Contracts' gold on a lifted olive spine); a logo under 2.1:1 against the ground around it is pulled toward the extreme that contrasts the ground, part-way so colours stay"""
    sl = LAYOUT.get('spine_logo')
    if not sl: return out
    x, y, a = sl; h, w = a.shape; x1, y1 = min(x + w, out.shape[1]), min(y + h, out.shape[0])
    if x < 0 or y < 0 or x1 <= x or y1 <= y: return out
    a = a[:y1 - y, :x1 - x]; reg = out[y:y1, x:x1]
    if a.sum() < 40: return out
    L = (reg @ np.array([.299, .587, .114], np.float32)) / 255; ring = (cv2.dilate((a > .3).astype(np.uint8), np.ones((11, 11), np.uint8)) - (a > .3).astype(np.uint8)) > 0
    if ring.sum() < 20: return out
    bg = float(L[ring].mean()); fg = float((L * a).sum() / a.sum()); cr = (max(bg, fg) + .05) / (min(bg, fg) + .05); ttl = LAYOUT.get('spine_logo_kind') == 'title'
    core_ = a > .5
    if not ttl and core_.sum() > 300:                                                                      # round 12 (Undertale): a logo with BOTH a light fill and a dark outline averages out to the ground's tone and was flooded toward one extreme (a cream slab). Judged by its two extremes: when either one contrasts the ground it is already legible
        lt_, dk_ = (L > .62) & core_, (L < .3) & core_
        if lt_.sum() > .25 * core_.sum() and dk_.sum() > .08 * core_.sum():
            lf_, df_ = float(L[lt_].mean()), float(L[dk_].mean())
            if max((max(bg, lf_) + .05) / (min(bg, lf_) + .05), (max(bg, df_) + .05) / (min(bg, df_) + .05)) >= 2.4: return out
    if LAYOUT.get('spine_logo_slab') is not None and not ttl:                                                 # round 9 (Disco Elysium): a logo that carries its own tile is judged by the TILE against the ground; shifting the whole tonal range washed slab and letters to grey
        sb_ = LAYOUT['spine_logo_slab']; cs_ = (max(bg, sb_) + .05) / (min(bg, sb_) + .05)
        if cs_ >= 1.8: return out
    if ttl: bl_, fl_ = bg ** 2.2, fg ** 2.2; cr = (max(bl_, fl_) + .05) / (min(bl_, fl_) + .05)                 # a typeset title is judged in LINEAR light (WCAG): the gamma-space ratio called a near-black title on a mid-dark blue slab fine (3.2) when it read as dark on dark (2.2)
    if cr >= ((3.6 if w < 48 else 2.4) if ttl else 2.1): return out                                           # round 12 (NoirPanel: red face title, WHITE spine title): a BIG spine title (letters 48 px and more across the spine) keeps its signature ink at the large-text bar (red on black is 2.8:1); small type still needs 3.6:1
    if ttl: cl_, cd_ = (.95 ** 2.2 + .05) / (bl_ + .05), (bl_ + .05) / (.03 ** 2.2 + .05); light_ = (cl_ >= 3.6 and fg >= bg - .02) or (cl_ > cd_ and not (cd_ >= 3.6 and fg < bg)); tgt = np.array((250, 246, 236) if light_ else (22, 18, 16), np.float32); k = .94; m_ = (cv2.GaussianBlur(a, (0, 0), .6) * k)[..., None]              # a typeset title: whichever extreme contrasts the ground most (its own side when that reaches 3.2:1), nearly full strength
    else: light_ = ((1.02 / (bg + .05)) >= ((bg + .05) / .11)) if cr < 1.4 else (fg >= bg - .02); tgt = np.array((250, 246, 236) if light_ else (22, 18, 16), np.float32); k = float(np.clip((2.1 - cr) * 1.1, .45, .92)); m_ = (cv2.GaussianBlur(a, (0, 0), .6) * k)[..., None]      # near-identical tones flip to whichever extreme contrasts the ground; otherwise the logo keeps its side
    sd_ = float(np.sqrt(max(float((((L - fg) ** 2) * a).sum() / a.sum()), 0.)))
    lr_ = LAYOUT.get('spine_logo_rgb')
    if not ttl and core_.sum() > 300 and lr_ is not None and lr_.shape[:2] == (h, w) and sd_ < .09 and float((lr_ @ np.array([.299, .587, .114], np.float32))[core_].std()) / 255. >= .08 and float(core_.sum()) / max(float((a > .3).sum()), 1.) > .5 and (lambda g_: float((g_ > .62 * 255).mean()) > .2 and float((g_ < .3 * 255).mean()) > .1)((lr_ @ np.array([.299, .587, .114], np.float32))[core_]):          # round 12 (owner: 'a white square round Hades / Baldur's Gate on the spine'): ONLY a truly two-sided logo (light fill AND dark outline: Undertale) is put back on a plate; a dark one-body logo (Hades, Baldur's Gate) takes the ordinary pull below. Round 12 (Undertale): the logo has real inner tone structure (black letters in a grey outline) but the re-ink / flip left it too close to the ground, and the pull below would flood it into one flat slab. It goes back as it was printed, on a plate of the opposite extreme
        ys_, xs_ = np.nonzero(a > .3); px0, px1, py0, py1 = max(int(xs_.min()) - 9, 0), min(int(xs_.max()) + 10, w), max(int(ys_.min()) - 9, 0), min(int(ys_.max()) + 10, h); lm_ = float((lr_ @ np.array([.299, .587, .114], np.float32))[core_].mean()) / 255.
        pm = np.zeros((h * 4, w * 4), np.uint8); cv2.rectangle(pm, (px0 * 4, py0 * 4), (px1 * 4 - 1, py1 * 4 - 1), 255, -1); pm = cv2.resize(cv2.GaussianBlur(pm, (0, 0), 3), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.; pm = np.clip((pm - .5) * 6 + .5, 0, 1)
        pc_ = np.array((236, 230, 214) if lm_ < .5 else (24, 22, 20), np.float32); pl_ = float(pc_ @ np.array([.299, .587, .114], np.float32)) / 255.
        if abs(pl_ - bg) < .3: pm = pm * 0.                                                                              # the ground already IS that extreme (a cream label under dark lettering): no plate, just the logo back as printed
        base = reg * (1 - pm[..., None]) + pc_ * pm[..., None]; out[y:y1, x:x1] = base * (1 - a[..., None]) + lr_ * a[..., None]; return out
    chroma_ = (float(((reg.max(-1) - reg.min(-1)) / (reg.max(-1) + 8.))[core_].mean()) if core_.sum() > 30 else 0.)
    if chroma_ >= LOGO_CHROMA_MIN and ((sd_ >= .09 and light_) or (not ttl and cr < 1.4 and bg < .5)):      # (round 13: BG3's bronze logo sat at the SAME tone as the mid-lavender spine (1.02:1); the dark/light coin-toss went dark and flooded it to near-black. A coloured logo on a ground under mid-tone is lifted, keeping its hue)   # round 13 (owner 2026-11-21, Factorio): a COLOURED, shaded logo (orange 3D letters) on a dark spine was moved to a flat cream base (the same grey added on every channel = a washed pastel); it is now EXPOSED up (multiplied, so hue and the shaded sides stay) just to a contrast target
        tg_ = float(np.clip(LOGO_LIFT_CR * (bg + .05) - .05, .25, LOGO_LIFT_MAX)); mu_ = max(float((L * a).sum() / a.sum()), .03); rr_ = float(np.clip(tg_ / mu_, 1., 3.2)); lifted_ = reg * rr_; lifted_ = lifted_ * np.minimum(1., 255. / np.maximum(lifted_.max(-1, keepdims=True), 1.))
        out[y:y1, x:x1] = reg * (1 - m_ / max(k, 1e-3)) + lifted_ * (m_ / max(k, 1e-3)); return out
    if sd_ >= .09:                                                                           # inner tonal structure: shift the whole tonal range (keeps the lettering's shading) instead of flooding it
        sh_ = shift_tone(reg, a, .8 if light_ else .24, .5); out[y:y1, x:x1] = reg * (1 - m_ / max(k, 1e-3)) + sh_ * (m_ / max(k, 1e-3)); return out
    out[y:y1, x:x1] = reg * (1 - m_) + tgt * m_; return out

def _logo_keyline(ink, lg, cx, cy, kw):
    """round 9 (Dave the Diver): a COLOURED logo printed on a ground of its own colour (yellow letters on a gold sleeve) loses those letters; when >22% of its pixels sit within a small colour distance of the ground under it, a hard keyline in the contrasting extreme is added (colours kept)"""
    if kw.get('outline'): return kw
    try:
        x0, y0 = int(cx - lg.width / 2), int(cy - lg.height / 2); box = ink.crop((x0, y0, x0 + lg.width, y0 + lg.height))
        if box.size != lg.size: return kw
        g_ = np.asarray(box.convert('RGB'), np.float32); l_ = np.asarray(lg.convert('RGBA'), np.float32); w = l_[..., 3] > 200
        if w.sum() < 300: return kw
        bg = np.median(g_.reshape(-1, 3), 0); dist = np.sqrt(((l_[..., :3] - bg) ** 2).sum(2))
        if float(((dist < 70) & w).sum() / w.sum()) < .22: return kw
        gl = float(bg @ np.array([.299, .587, .114]) / 255.); kw = dict(kw); kw['outline'] = 2; kw['outline_col'] = (22, 18, 16) if gl > .38 else (246, 242, 230); return kw
    except Exception: return kw

def put_logo(ink, lg, cx, cy, **kw):
    """LG.composite through the constraint layer (one logo / title per panel, margin clamp, registered as a protected print).  False when it was a repeat"""
    g = CN.gate((cx - lg.width / 2, cy - lg.height / 2, cx + lg.width / 2, cy + lg.height / 2), kind='logo', panel='face' if cx >= CN.GEO.spine_x1 else 'spine') if CN.canvas_scale(ink) else (0., 0.)
    if g is None: return False
    kw = _logo_keyline(ink, lg, cx + g[0], cy + g[1], kw)
    LG.composite(ink, lg, cx + g[0], cy + g[1], **kw); LAYOUT.setdefault('logo_used', []).append('face' if cx >= CN.GEO.spine_x1 else 'spine'); return True      # (the sidecar reports which panels printed the real logo)

@dataclass
class Meta:
    title: str = 'Untitled'; dev: str = 'Studio Name'; publisher: str = ''; year: str = '2026'
    tags: tuple = ('Action', 'Adventure'); badge: str = ''; slogan: str = ''; rating: str = ''; emblem: str = ''
    subtitle: str = ''; score: str = ''; catno: str = ''; runtime: str = '120 MIN'; appid: int = 0; all_tags: tuple = ()   # score = 'NUM|LABEL' e.g. '89|CRITIC SCORE'
    def __post_init__(self):                                                                          # near-synonym tags (Roguelike / Roguelite, Action Roguelike / Roguelite) would print twice on one band
        for f_ in ('tags', 'all_tags'):
            seen, out = set(), []
            for t in getattr(self, f_) or ():
                ks = {re.sub(r'[^a-z]', '', w_)[:6] for w_ in str(t).lower().split() if len(re.sub(r'[^a-z]', '', w_)) >= 7}
                if ks and ks & seen: continue
                seen |= ks; out.append(t)
            object.__setattr__(self, f_, tuple(out))

@dataclass
class Style:
    frame: str = 'black'     # black | cream
    busy: object = None      # 0..1 how crowded the print is (stickers / seals / labels beyond the base set); None = decided by the art director (higher on mint / sealed copies, which have no wear to carry the look)
    pin: bool = False        # True = the caller fixed the family on purpose (never swapped for a title-safe one)
    spine: str = 'auto'      # classic | mono | tint | bone | stripe | auto
    band: str = 'auto'       # tape (inset art) | bleed (art extended to full height, strip band over it) | auto
    wear: float = 1.3        # 0.3 light .. 2.5 wrecked (intensity; the UI range); `profile` decides WHAT kind of wear
    profile: str = 'rental'  # mint | rental | sunned | basement
    tear: object = None      # None=auto, True/False force
    corners: object = None   # worn corners: None=auto
    labels: tuple = ()       # 'rental' (peeling sticker), 'burst' (printed starburst badge)
    board: bool = False      # True = thick card stock (box sets / wide caps): tears + corner tips expose brown board. False = paper-over-plastic VHS sleeve
    wrap_mode: object = None  # wrap family: 'overlay' | 'extend' | None=auto
    serif: object = None     # wrap family: serif title (None=by hash)
    spine_tone: float = .34  # wrap family: mean brightness of the frosted spine (.24 dark .. .5 pale)
    mirror: object = None    # graphic families: mirrored layout (None = by seed)
    layout: object = None    # graphic families: 'frame' (picture in a graphic frame) | 'full' (picture dominates the sleeve) | None = by seed
    art_source: object = None # 'capsule' (default: None is the same) | 'hero' = use the wide title-free hero picture instead (v3: an explicit choice on every family that can take it, never automatic)
    logo_title: object = None # True / None = the supplied logo is the title wherever the family prints one | False = typeset title everywhere (v3: the ~80 % draw is the art director's, visible in the style)
    overprint_layout: object = None # overprint: inset (whole art beside a strip) | bleed (type on a quiet art edge)
    strip: object = None     # overprint: none | dark | tint | paper (left strip behind the vertical title)
    studio_style: object = None # studio mark: plain | bar | box (None = by studio name)
    spine_hue: object = None # collector art spine: deep (vivid, darker) | soft (pastel, dominant hue) | sky (pastel from the TOP band's colour) | None = by seed
    frame_style: object = None # collector picture frame: gold | double | rounded | ornate | none
    spine_style: object = None # collector: 'black' | 'art' (spine takes the art's own colour) | 'glass' (frosted blur of the art edge) | None = by seed
    allowed: tuple = ()      # families the caller restricted the draw to (pool.families, set by art_direct): a title-safe swap stays inside it; a one-entry pool also sets `pin`
    spine_match: object = None   # spine takes the cover's colourway: 'match' | 'contrast' (stock) | None = auto: 'match' always on MATCH_ALWAYS families, ~80% of seeds on the rest, never on wrap / overprint / colorspine / atari / frostlabel / noirpanel / dotmatrix (they have a fixed spine design)
    art_fx: object = None    # printed-art look: none | gradmap (3-colour ramp) | posterize (flat screenprint inks) | riso (2-ink halftone); None = by seed (~14% of covers on picture families)
    grade: object = None     # collector: natural | film | dusk | matte | vivid (tonal grade of the key art)
    lockup: object = None    # collector: plain | tagline | studio | plate (print around the front logo)
    emblem_src: object = None # collector: auto | icon | subject | monogram (what the round spine emblem shows)
    spine_thumb: object = None # collector: framed thumbnail on the spine (None = by seed, ~65%)
    motif: object = None     # sleeve: numeral | fan | ring (None = by seed)
    round_window: object = None # rental: rounded picture window (None = by seed)
    logo_mode: object = None # collector: 'auto' | 'orig' | 'mono' | 'accent' | 'duo' (how the real logo is recoloured)
    ground: object = None    # graphic families: cream | black | charcoal | paper (None=by seed)
    stripes: object = None   # stripe set (arcs, ribbon, sleeve, sunset): rainbow | muted | sunset | cool | art (the artwork's own hue)
    grid: object = None      # ribbon family: graph-paper lines
    accent: object = None    # bars / grid80 family: print colour (rgb tuple)
    invert: object = None    # bars family: accent ground instead of black
    family: str = 'auto'     # poster | budget | retro | euro | kids | auto
    pixel_size: object = None     # pixelart family: small | medium | large (None = by seed)
    grind_fx: object = None       # grindhouse family: how heavy the photocopy screen is: faint | light | standard | heavy (None = by seed, 'standard' about two covers in three)
    pixel_palette: object = None  # pixelart family: art (the picture's own colours) | pico8 | c64 | gameboy (None = by seed)
    duo: object = None       # budget family: force one-colour duotone window (None=auto from art)
    read_down: bool = True   # spine text reads top->bottom (US VHS convention)
    cutout: str = None       # tape-grab notch: None = art director's choice | 'none' | 'face' (notch in the right edge of the front, tape visible) | 'spine' (arch at the bottom of the spine). never both
    wear_kinds: object = None     # wear: pin WHICH damage kinds this cover gets (list of fray edgewear creases scratches residue ring tide strip sharpie chips); None = the art director draws them (kind_bias by family + cover tone). A sleeved profile still carries none
    wear_bias: object = None      # wear: False = the art director's say is off, kinds drawn from the flat base weights (the 'random' pipeline); None / True = art director
    depth_fx: str = None     # depth-aware print effects (needs assets['depth']): plate | halo | shadow | dof | pop | mix, '+'-joined. prototype, see depth_fx.py

# wear profiles: multipliers on each damage channel (x Style.wear). fade = sun, stain = water, sticker = rental residue
PROFILES = {
    'mint':     dict(edge=0., crack=0., scuff=0., rub=0., grime=0., tear=0., corner=0., fade=0., stain=0., paper=.0, fold=0.),      # in its plastic: NO damage of any kind (owner rule: sleeved artworks carry none)
    'nearmint': dict(edge=0., crack=.10, scuff=.08, rub=.10, grime=.10, tear=0., corner=0., fade=0., stain=0., paper=.0, fold=.18),   # unsleeved but near-perfect: crisp die-cut edge, only the faintest touch of handling (a soft corner, a hairline crease)
    'rental':   dict(edge=1., crack=1., scuff=1., rub=1., grime=1., tear=.45, corner=.9, fade=.12, stain=0., paper=.2),
    'sunned':   dict(edge=.7, crack=.6, scuff=.6, rub=.8, grime=.6, tear=.1, corner=.5, fade=1., stain=0., paper=.9),
    'basement': dict(edge=1.1, crack=.9, scuff=.8, rub=1., grime=1.6, tear=.35, corner=1., fade=.2, stain=1., paper=.5),
    'sealed':   dict(edge=0., crack=0., scuff=0., rub=0., grime=0., tear=0., corner=0., fade=0., stain=0., paper=.0, fold=0.),      # still in the shrink-wrap: pristine under a plastic film (apply_film); NO damage of any kind
}

for _k, _v in {'mint': (0., 0., 0.), 'nearmint': (.18, .05, 0.), 'rental': (.55, .5, .5), 'sunned': (.4, .4, .3), 'basement': (.85, .6, .75), 'sealed': (0., 0., 0.)}.items(): PROFILES[_k].update(rim=_v[0], seam=_v[1], cap=_v[2], film={'sealed': 1., 'mint': .7}.get(_k, 0.), pristine=1. if _k in ('mint', 'sealed', 'nearmint') else 0.)
for _k, _d in {'sealed': 0., 'mint': 0., 'nearmint': .25, 'rental': 1., 'sunned': .8, 'basement': 1.2}.items(): PROFILES[_k]['dmg'] = _d      # dmg = how many / how strong the shared damage decals are (wear_decals.py); 0 under plastic
FORCE_DAMAGE = None      # dev: list of wear_decals kinds to force on every cover
for _v in PROFILES.values(): _v.setdefault('fold', 1.)      # fold = how much of the sleeve's big folds / stray creases and dust specks show (0 = none, 1 = full)      # mint / sealed copies are still in their plastic: no wear on the paper edges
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

# ART_FX (the printed-art look, set by set_art_fx) lives in engine/state.py
FX_FAMS = FS.flag_set('fx_ok')
STENCIL_LOCAL = float(os.environ.get('VHS_STENCIL_LOCAL', .4))      # share of the stencil look's tone that is judged locally (0 = the old global thresholds)
EXACT_BLEED = float(os.environ.get('VHS_EXACT_BLEED', .35)); EXACT_TEX = float(os.environ.get('VHS_EXACT_TEX', 1.0))      # round 12 (owner): the title is masked but must not look pasted on: it takes this share of the look's COLOUR and the look's own fine texture (halftone / hatch / grain) at this strength
EXACT_KEEP = float(os.environ.get('VHS_EXACT_KEEP', 1.0)); EXACT_SOFT = float(os.environ.get('VHS_EXACT_SOFT', .6))       # an exact (logo-shaped) title mask: how much of the original the glyph pixels keep, and the edge feather in px
FX_TITLE_KEEP = {'comic': .9, 'stencil': .85, 'pop': .75, 'engrave': .75, 'riso': .7, 'posterize': .6, 'gradmap': .55}      # how much of the ORIGINAL a baked title's glyph pixels keep (the owner's idea: ease the look off on the name, feather the edge)
FX_FACE_KEEP = {'comic': .7, 'stencil': .88, 'pop': .65, 'engrave': .75, 'riso': .5, 'posterize': .65, 'gradmap': .35}      # a half-strength keep reads as a ghostly double exposure: the face either stays itself or the look owns it
FX_KINDS = ['gradmap', 'posterize', 'riso', 'pop', 'stencil', 'engrave', 'comic']; FX_KIND_W = [.04, .03, .03, .025, .03, .025, .02]
FX_RAMPS = [((18, 22, 56), (214, 60, 92), (255, 214, 150)), ((10, 40, 52), (40, 150, 150), (246, 228, 176)), ((52, 10, 28), (222, 72, 40), (255, 226, 120)), ((20, 16, 40), (120, 70, 190), (255, 170, 200)),
            ((14, 28, 24), (70, 140, 90), (235, 230, 170)), ((30, 24, 20), (176, 120, 64), (244, 230, 200)), ((8, 18, 44), (30, 110, 200), (250, 240, 200)), ((40, 12, 12), (190, 40, 36), (250, 220, 190))]

MATCH_ALWAYS = FS.flag_tuple('match_always')      # designed-ground spines (the owner's 2026-11-05 sweep): the spine always speaks the face's colourway
def ring_ground(F):
    """per-row ground colour (H, 3) of a face F (H, w, 3 float 0..1) from its outer edge strips, or None when the strips are not a flat design ground (a full-bleed picture reaches the edge: its strip is noisy)"""
    h = F.shape[0]; L = F[:, 6:20]; R = F[:, -20:-6]; both = np.concatenate([L, R], 1)
    g = np.median(both, 1)                                                                                      # (h, 3) median over both strips
    g = cv2.GaussianBlur(g[:, None, :], (0, 0), 14)[:, 0, :]; dev = np.abs(both - g[:, None, :]).max(2); coh = float((dev < .12).mean())
    return g.astype(np.float32) if coh > .62 else None

def dom_ground(P, tol=.13, share=.22):
    """(3,) float32 dominant colour of pixels P (n, 3) 0..1, or None when no colour covers `share` of them (within `tol` of the modal 8-level bin's mean)"""
    q = np.clip((P * 7.99).astype(np.int32), 0, 7); ix = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]; top = int(np.argmax(np.bincount(ix, minlength=512)))
    sel = np.abs(P - P[ix == top].mean(0)).max(1) < tol
    return np.median(P[sel], 0).astype(np.float32) if sel.mean() >= share else None

def mark_mask(x, y, a):
    """round 8: the spine's printed marks (Steam badge, format glyphs, barcode) keep their own cut-out mask for the whole render (LAYOUT['mark_mask'], (H, W) 0..1) so the face-colour re-ink can treat THEM, not guess at them from pixels"""
    mm = LAYOUT.get('mark_mask')
    if mm is None: mm = LAYOUT['mark_mask'] = np.zeros((H, W), np.float32)
    a = np.asarray(a, np.float32); a = a / 255. if a.max() > 1.5 else a; h_, w_ = a.shape[:2]; x0, y0 = max(int(x), 0), max(int(y), 0); x1, y1 = min(int(x) + w_, W), min(int(y) + h_, H)
    if x1 > x0 and y1 > y0: mm[y0:y1, x0:x1] = np.maximum(mm[y0:y1, x0:x1], a[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)])

MARK_KEEP = .6
def spine_contrast(sp, M, flipped):
    """round 8 (owner: 'we already have the symbols cut out - mask them, about half, so some recolour bleeds through but the mark never melts into the ground'): every printed mark (own cut-out mask, `mark_mask`; small text lines by box) is judged by the ground it sits on. (a) the ground around it kept its colour (a design panel the re-ink left alone): the mark is put back as printed; (b) the ground was re-inked and the print's light-dark order kept: the printed mark is blended back through its mask at MARK_KEEP; (c) the re-ink FLIPPED the ground: the mark goes to whichever extreme the new ground leaves room for (full strength on the mask, so it neither melts nor looks stamped: it is the ground's own hue, dark or light)"""
    wv = np.array([.299, .587, .114], np.float32); mm = LAYOUT.get('mark_mask'); mm = np.zeros((H, W), np.float32) if mm is None else mm.copy(); h_, w_ = M.shape[:2]
    boxes = [tuple(it_.box) for it_ in PRINT.items if it_.kind == 'text' and (it_.panel == 'spine' or it_.box[2] < 125) and it_.box[3] - it_.box[1] < 100] + list(LAYOUT.get('mark_boxes', ()))      # small printed lines on the spine (year, imprint, catalogue number, a builder's emblem): masked from their own box where the print differs from its ground; the title (tall) is not one
    lp_ = sp @ wv
    for bx_ in boxes:
        x0_, y0_, x1_, y1_ = max(int(bx_[0]) - 2, 0), max(int(bx_[1]) - 2, 0), min(int(bx_[2]) + 2, w_), min(int(bx_[3]) + 2, H); pt_ = lp_[y0_:y1_, x0_:x1_]
        if pt_.size > 20:
            ya_, yb_, xa_, xb_ = max(y0_ - 7, 0), min(y1_ + 7, H), max(x0_ - 7, 0), min(x1_ + 7, w_); big_ = lp_[ya_:yb_, xa_:xb_]; rg_ = np.ones(big_.shape, bool); rg_[y0_ - ya_:y1_ - ya_, x0_ - xa_:x1_ - xa_] = False
            ref_ = float(np.median(big_[rg_])) if rg_.sum() > 20 else float(np.median(pt_))                          # round 12 (Dave the Diver): the GROUND is read from the ring round the line, not the median of the box: a bold line fills over half its box, its median is the INK, and the whole ground became the 'mark' (a dark rectangle with faint letters in it)
            mm[y0_:y1_, x0_:x1_] = np.maximum(mm[y0_:y1_, x0_:x1_], (np.abs(pt_ - ref_) > .1).astype(np.float32))
    m0 = mm[:, :w_]
    if not m0.any(): return M
    out = M.copy(); lm = M @ wv; k3 = np.ones((3, 3), np.uint8); grp = cv2.dilate((m0 > .3).astype(np.uint8), np.ones((9, 9), np.uint8))
    n_, lab = cv2.connectedComponents(grp, connectivity=8)
    for c in range(1, n_):
        reg = lab == c; core = reg & (m0 > .05); ys_, xs_ = np.nonzero(reg)
        if len(ys_) == 0 or not core.any(): continue
        y0_, y1_, x0_, x1_ = max(ys_.min() - 12, 0), min(ys_.max() + 13, H), max(xs_.min() - 12, 0), min(xs_.max() + 13, w_)
        sub = np.zeros((y1_ - y0_, x1_ - x0_), np.uint8); sub[(reg[y0_:y1_, x0_:x1_])] = 1; ring = (cv2.dilate(sub, np.ones((15, 15), np.uint8)) > 0) & (cv2.dilate(sub, np.ones((5, 5), np.uint8)) == 0)
        if ring.sum() < 30: continue
        gM = float(np.median(lm[y0_:y1_, x0_:x1_][ring])); gS = float(np.median(lp_[y0_:y1_, x0_:x1_][ring])); kk = cv2.GaussianBlur(m0[y0_:y1_, x0_:x1_], (0, 0), .5)[..., None]
        sl = (slice(y0_, y1_), slice(x0_, x1_)); cS = float(np.median(lp_[sl][core[sl]])) - gS; cM = float(np.median(lm[sl][core[sl]])) - gM
        if abs(gM - gS) < .06: out[sl] = M[sl] + (sp[sl] - M[sl]) * kk                                                                         # (a) the ground around it kept its colour: the mark is as printed
        elif abs(cS) < .08 or (cS * cM > 0 and abs(cM) >= min(.22, .5 * abs(cS))): out[sl] = M[sl] + (sp[sl] - M[sl]) * (kk * MARK_KEEP)                                          # (b) re-inked ground, light-dark order kept
        else:                                                                                                                                  # (c) the ground flipped, or the re-ink left the mark under half its printed contrast (a light year on a light ground): it goes to the extreme the new ground leaves room for
            g3 = np.median(M[sl][ring], 0); tg = np.clip(g3 * .3 + .7, 0, 1) if gM < .5 else g3 * .22; out[sl] = M[sl] + (tg - M[sl]) * (np.clip(kk * 1.4, 0, 1) * .88)
    return np.clip(out, 0, 1)

SEAM_MIN = .015; SEAM_MAX = .22; SEAM_TOL = .14      # spine_match: re-inked ground vs the band that kept its print colour: nudge when they differ by SEAM_MIN..SEAM_MAX (0..1 per channel), only for pixels within SEAM_TOL of the ground (letters untouched)
SPINE_SAME_PALETTE = {'bars'}      # families whose spine is drawn in the very inks of the face (checked per cover against the colours, below): no re-ink

SPINE_STOCK = FS.flag_tuple('spine_stock')      # families whose spine is never re-inked from the face (was a literal inside spine_match; see family_specs.LEGACY_NOTES)
def spine_match(T, style, seed, art):
    """(drawn 50/50 match vs contrast when the style leaves it open: owner call 2026-11-01) T: float ink sheet (H,W,3) 0..1. Re-ink the spine strip in the FACE's colourway (a gradient map of its luminance through the picture's dark / mid / light), keeping the spine's own light-dark order so every label stays as legible as before"""
    mode = style.spine_match
    if mode is None: mode = 'match' if style.family not in SPINE_STOCK and (style.family in MATCH_ALWAYS or random.Random(seed * 71 + 5).random() < .8) else 'contrast'
    if mode != 'match': return T
    x0 = CN.GEO.face_x0; F = T[:, x0 + 8:W - 8]; fm = np.ones(F.shape[:2], bool); bx = LAYOUT.get('box')                      # the colourway is the DESIGN's (frame, ground, stripes, lettering plate), not the picture's: the picture window is left out when the design around it is big enough to read (Retro's purple frame round a red picture: the spine was taking the picture's red)
    if bx is not None:
        wx0, wy0, wx1, wy1 = (int(v_) for v_ in bx); fm[max(wy0, 0):max(wy1, 0), max(wx0 - x0 - 8, 0):max(wx1 - x0 - 8, 0)] = False
    des = F[fm] if fm.mean() > .14 else F.reshape(-1, 3); face = F.reshape(-1, 3); y = face @ np.array([.299, .587, .114], np.float32); yd = des @ np.array([.299, .587, .114], np.float32); o = np.argsort(yd)
    dk = des[o[:max(len(o) // 8, 1)]].mean(0); lt = des[o[-max(len(o) // 16, 1):]].mean(0); sat = des.max(1) - des.min(1); w_ = np.clip(sat - .15, 0, None) * np.clip(yd, .12, .9)
    if w_.sum() <= max(1., .002 * len(des)): sat = face.max(1) - face.min(1); w_ = np.clip(sat - .15, 0, None) * np.clip(y, .12, .9); des = face                  # a neutral design ground (cream paper, black): fall back to the picture's own colour
    md = (des * w_[:, None]).sum(0) / w_.sum() if w_.sum() > 1 else des.mean(0)
    def at(c, lo=None, hi=None):
        l_ = float(c @ np.array([.299, .587, .114], np.float32))
        if lo is not None and l_ < lo: c = c * (lo / max(l_, 1e-3)) if l_ > .02 else np.full(3, lo, np.float32)
        if hi is not None and l_ > hi: c = c * (hi / l_)
        return np.clip(c, 0, 1)
    sp = T[:, :x0]; ys = np.clip(sp @ np.array([.299, .587, .114], np.float32), 0, 1)[..., None]; ys0_ = ys[..., 0].copy()
    sq_ = np.clip((sp[40:H - 40].reshape(-1, 3) * 7.99).astype(np.int32), 0, 7); ix_ = sq_[:, 0] * 64 + sq_[:, 1] * 8 + sq_[:, 2]; cnt_ = np.bincount(ix_, minlength=512); P_ = sp[40:H - 40].reshape(-1, 3)
    cols_ = [P_[ix_ == b_].mean(0) for b_ in np.nonzero(cnt_ >= .10 * len(ix_))[0]]
    dm_ = dom_ground(des) if bx is not None and fm.mean() > .14 else None                                                              # the face design's own main colour must be one of the spine's (a black spine under an orange face is NOT a match)
    if style.family in SPINE_SAME_PALETTE and cols_ and dm_ is not None and any(np.abs(c_ - dm_).max() < .12 for c_ in cols_) and all((np.abs(des - c_).max(1) < .12).mean() >= .08 for c_ in cols_): return T                          # round 8 (owner: 'the top is black on the face, the spine's top went grey-white - find the real fix'): a spine whose big colours ARE already colours of the face DESIGN (the part round the picture window, never a full-bleed picture; Bars: black and tan on both) speaks the face's colourway; re-inking it through a gradient map only turned its black band grey
    gl_ = LAYOUT.get('ground'); gy = np.tile(np.asarray(gl_, np.float32) / 255., (H, 1)) if gl_ is not None else None                  # 1. the family's registered ground
    dom_ = None
    if gy is None and bx is not None and fm.mean() > .14 and len(des) > 4000:                                           # 2. the DOMINANT colour of the design round the picture window (Arcs' charcoal, Bars' / Memphis' black, Gigposter's pink): the edge strips below reach into a picture that starts at the margin and read a mix of its pixels (Bars: a grey-lavender spine beside a black face)
        dom_ = dom_ground(des)
        if dom_ is not None: gy = np.tile(dom_, (H, 1))
    if gy is None: gy = ring_ground(F)                                                                                  # 3. read off the face's OUTER edge strips: flat paper, a flat colour, black, or a vertical gradient (Retro's navy -> purple)
    if gy is not None:
        Gm = gy.mean(0); Lg = float(Gm @ np.array([.299, .587, .114], np.float32)); yg = float(np.median(ys[40:H - 40]))
        if abs(Lg - yg) > .3: ys = 1. - ys; yg = 1. - yg                                                            # light face over a dark spine ground (or the reverse): the spine's tones flip so every label stays legible
        yg = float(np.clip(yg, .1, .9)); G3 = gy[:, None, :]; c0 = np.clip(G3 * .22, 0, 1)
        c2 = np.clip(G3 * .45 + .55, 0, 1) if Lg > .3 else np.clip(G3 * .30 + .70, 0, 1)             # light ink on a dark ground carries the ground's hue (the design's own neon accents are not borrowed)
        lo_ = c0 + (G3 - c0) * np.clip(ys / yg, 0, 1); hi_ = G3 + (c2 - G3) * np.clip((ys - yg) / (1. - yg), 0, 1); gr = np.where(ys < yg, lo_, hi_).astype(np.float32); ch_ = (sp.max(2) - sp.min(2)); wc_ = np.clip((ch_ - .12) / .18, 0, 1)[..., None]
        sg_ = dom_ground(sp[40:H - 40].reshape(-1, 3))                                                                  # the spine's OWN ground colour (Arcs' brown): chromatic, so it used to pass as a stripe accent and survive; it is re-inked unless the face wears that colour too (Brandblock's yellow frame) - then it is the colourway
        if sg_ is not None and (np.abs(des - sg_).max(1) < .15).mean() < .04: wc_ = wc_ * (1 - np.clip(1.4 - np.abs(sp - sg_).max(2) / .11, 0, 1))[..., None]
        flipped = bool(abs(Lg - float(np.median(ys0_[40:H - 40]))) > .3)
        M = np.clip((gr * .94 + sp * .06) * (1 - wc_) + sp * wc_, 0, 1)
        xa_, xb_ = 8, min(x0 - 8, 110); wcb_ = (wc_[:, xa_:xb_, 0] > .5).astype(np.float32); vld_ = np.ones_like(wcb_); sl_ = LAYOUT.get('spine_logo')
        if sl_ is not None:                                                                                                      # round 10 (Dave the Diver): the spine's own title / logo is not 'design ground': a saturated logo spanning the label width made every letter row count as a kept coloured band and its black ground stayed as black bars
            lx_, ly_, la_ = sl_; lm_ = np.zeros((H, x0), np.uint8); ys_, xs_ = max(ly_, 0), max(lx_, 0); sub_ = la_[:H - ys_, :x0 - xs_] if la_.shape[0] and la_.shape[1] else la_; lm_[ys_:ys_ + sub_.shape[0], xs_:xs_ + sub_.shape[1]] = (sub_ > .05)
            vld_ = 1. - cv2.dilate(lm_, np.ones((7, 7), np.uint8))[:, xa_:xb_].astype(np.float32)
        if sl_ is not None:                                                                                                      # round 12: a logo on its own plate, or one with BOTH dark and light parts (Undertale's black letters in a grey outline), keeps its printed tones: the re-ink / flip mapped its dark letters through the ground ramp and the whole logo came out one cream slab
            lx_, ly_, la_ = sl_; pm_ = np.zeros((H, x0), bool); ys_, xs_ = max(ly_, 0), max(lx_, 0); sub_ = la_[:H - ys_, :x0 - xs_]; pm_[ys_:ys_ + sub_.shape[0], xs_:xs_ + sub_.shape[1]] = sub_ > .5
            if pm_.sum() > 300:
                lg_ = ys0_[pm_]; bim_ = float((lg_ < .3).mean()) > .12 and float((lg_ > .42).mean()) > .25
                if LAYOUT.get('spine_logo_plate') or bim_: M = np.where(pm_[..., None], sp, M)
        pv_ = np.zeros((H, x0), np.uint8)                                                                                        # round 12 (Dave the Diver): every printed thing on the spine (emblem, glyphs, title) is excluded from the 'kept coloured band' row test with a wide margin; a coloured emblem or logo halo made whole rows read as design bands and the blue-grey ground was kept across the logo and the emblem
        for it_ in PRINT.items:
            if it_.panel == 'spine' or it_.box[2] < 125: pv_[max(int(it_.box[1]) - 8, 0):max(int(it_.box[3]) + 9, 0), max(int(it_.box[0]) - 8, 0):max(int(it_.box[2]) + 9, 0)] = 1
        for eb_ in LAYOUT.get('emb', ()): pv_[max(int(eb_[1]) - 8, 0):max(int(eb_[3]) + 9, 0), max(int(eb_[0]) - 8, 0):max(int(eb_[2]) + 9, 0)] = 1                              # the round emblem is pasted straight on the picture (not registered)
        vld_ = vld_ * (1. - pv_[:, xa_:xb_].astype(np.float32))
        rows_ = ((wcb_ * vld_).sum(1) / np.maximum(vld_.sum(1), 1.) > .5) & (vld_.sum(1) >= 12)
        rk = cv2.medianBlur(rows_.astype(np.uint8)[:, None] * 255, 41)[:, 0] > 127                  # rows whose design ground kept its colour (the tan lower panel of Bars): the WHOLE band stays as printed, title and marks with it (the title is a minority of the row, so the row's median is still the ground). Per-pixel keeping left the panel blotched round the lettering
        if rk.any() and (~rk).sum() > 60:                                                                                       # round 13 (owner 2026-11-21, Hotline Miami: 'a rectangle highlight round the title, you can see its corner'): the re-inked ground and the band that kept its printed colour are the SAME colour family but not the same colour (a grey tan over a warm tan), so the band edge showed as a hard rectangle. The re-inked ground is nudged onto the kept band's colour (letters / marks untouched: weighted by closeness to the ground)
            gk_ = np.median(sp[rk][:, 8:110].reshape(-1, 3), 0); gm_ = np.median(M[~rk][:, 8:110].reshape(-1, 3), 0); dg_ = float(np.abs(gk_ - gm_).max())
            if SEAM_MIN < dg_ < SEAM_MAX: M = M + (gk_ - gm_) * np.clip(1. - np.abs(M - gm_).max(-1) / SEAM_TOL, 0, 1)[..., None] * (~rk)[:, None, None]
        M = np.where(rk[:, None, None], sp, M)
        T = T.copy(); T[:, :x0] = spine_contrast(sp, M, flipped); return T                  # the design's own colour accents (the stripe stacks) keep their colour: only the neutral ground is re-inked
    c1 = at(md, .25, .62); c0, c2 = at(.35 * dk + .65 * c1 * .3, hi=.15), at(lt, lo=.80)
    rm = np.where(ys < .45, c0 + (c1 - c0) * (ys / .45), c1 + (c2 - c1) * ((ys - .45) / .55)); T = T.copy(); T[:, :x0] = spine_contrast(sp, np.clip(rm * .9 + sp * .1, 0, 1), False); return T

FLAT_SHARE_T = .45; ENGRAVE_FLAT_W = .25      # AD lean (owner 2026-11-21): a picture that is mostly ONE flat tone (share of its modal colour > FLAT_SHARE_T) gets ruled engraving lines across the whole ground; the engrave look's draw weight is multiplied by ENGRAVE_FLAT_W there (a dice roll that leans away, never a ban)
def flat_share(art):
    """share of the picture taken by its single most common colour (5 bits per channel, 96x144 thumbnail): ~.6 for Cuphead's yellow, ~.05 for a painted scene"""
    try:
        a = np.asarray(art.convert('RGB').resize((96, 144), Image.BILINEAR)).astype(np.int32) >> 3; k = (a[..., 0] << 10) | (a[..., 1] << 5) | a[..., 2]; return float(np.bincount(k.ravel()).max()) / k.size
    except Exception: return 0.
def fx_weights(art):
    """(kinds, weights) for the random art-look draw: the base weights, with engrave leaning away on a mostly flat picture"""
    w = [.80] + list(FX_KIND_W)
    if flat_share(art) > FLAT_SHARE_T: w[1 + FX_KINDS.index('engrave')] *= ENGRAVE_FLAT_W
    return ['none'] + FX_KINDS, w

def set_art_fx(style, seed, art, soft_only=False):
    """choose this cover's printed-art look (deterministic, own RNG stream): the picture is graded INTO the design's inks instead of the design matching the picture"""
    import random as _r
    ART_FX.clear(); kind = style.art_fx
    if kind is None:
        r = _r.Random(seed * 131 + 17); kind = r.choices(*fx_weights(art))[0] if style.family in FX_FAMS else 'none'
    if soft_only and kind not in (None, 'none', 'gradmap'): kind = 'none'                                   # an inpainted capsule: posterising / halftoning amplifies the faint seam of the painted-out title into a ghost band
    if kind not in (None, 'none', 'gradmap') and subject_edges(cv2.cvtColor(np.asarray(art.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32)) < .11: kind = 'gradmap'      # a hazy, blurred render (Aim Lab) has no detail to quantise: posterise / stencil / comic turn its smooth gradients into lumpy contour blobs, so only the soft colour-map look runs
    if kind in (None, 'none'): return
    r = _r.Random(seed * 131 + 19); hh, ss, vv = hue_stats(art)[0], 0, 0
    mid_h = [cv2.cvtColor(np.uint8([[c[1]]]), cv2.COLOR_RGB2HSV)[0, 0, 0] * 2. for c in FX_RAMPS]; dist = [min(abs(m_ - hh), 360 - abs(m_ - hh)) for m_ in mid_h]
    ramp = r.choices(FX_RAMPS, [math.exp(-d_ / 140.) for d_ in dist])[0] if r.random() < .5 else gen_ramp(hh, r); ART_FX.update(kind=kind, ramp=ramp, seed=seed, rr=r.random())

def gen_ramp(hh, r):
    """procedural split-toned 3-ink ramp (shadow, mid, light) around the art's hue: hues travel one way so the picture reads as one colourway, not a stock gradient"""
    hs = hh + r.choice([-60, -30, 0, 150, 180, 210]); sg = r.choice([-1, 1]); h1 = hs + sg * r.uniform(25, 75); h2 = h1 + sg * r.uniform(15, 65)
    return (hsv_to_rgb(hs % 360, r.uniform(.6, .9), r.uniform(.16, .26)), hsv_to_rgb(h1 % 360, r.uniform(.62, .85), r.uniform(.7, .88)), hsv_to_rgb(h2 % 360, r.uniform(.18, .4), r.uniform(.93, 1.)))

def _keep_mask(h, w):
    """(h,w,1) soft mask of the baked-title boxes inside the picture (ART_FX['keep']), 1 = keep the lettering legible"""
    kp = np.zeros((h, w), np.float32)
    for x0_, y0_, x1_, y1_ in ART_FX.get('keep', []): cv2.rectangle(kp, (max(int(x0_) - 8, 0), max(int(y0_) - 8, 0)), (min(int(x1_) + 8, w), min(int(y1_) + 8, h)), 1., -1)
    return cv2.GaussianBlur(kp, (0, 0), 5)[..., None]

def _screen(h, w, deg, cs):
    """tiled dot-screen field 0..1 (1 = dot centre) at angle deg, cell size cs px"""
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); a_ = np.deg2rad(deg); u_ = (xx_ * np.cos(a_) + yy_ * np.sin(a_)) / cs; v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / cs
    return (np.cos(u_ * 2 * np.pi) * np.cos(v_ * 2 * np.pi)) * .5 + .5

def _lines(h, w, deg, sp, warp):
    """engraving line field: triangle wave 0..1 across lines at angle deg, spacing sp px, phase wobbled by the warp field"""
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); a_ = np.deg2rad(deg); v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / sp + warp
    return np.abs((v_ % 1.) * 2 - 1)

def art_look(A):
    """float art (h,w,3) 0..1 -> the cover's printed-art look (ART_FX): gradient-mapped, flat-ink posterised or two-ink halftone"""
    k = ART_FX['kind']; h, w = A.shape[:2]; A = np.clip(A, 0, 1).astype(np.float32); L = cv2.cvtColor(A, cv2.COLOR_RGB2GRAY); lo, hi = np.percentile(L, 1.5), np.percentile(L, 98.5); t = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1)
    c0, c1, c2 = (np.array(c, np.float32) / 255 for c in ART_FX['ramp'])
    ramp = lambda t_: np.where(t_[..., None] < .5, c0 + (c1 - c0) * (t_[..., None] * 2), c1 + (c2 - c1) * ((t_[..., None] - .5) * 2))
    if k == 'gradmap': ts = t * t * (3 - 2 * t); return np.clip(ramp(.55 * ts + .45 * t) * .93 + A * .07, 0, 1)
    if k == 'posterize':
        u = (np.clip(A, 0, 1) * 255).astype(np.uint8)
        for _ in range(2): u = cv2.bilateralFilter(u, 7, 40, 7)
        hsv = cv2.cvtColor(u, cv2.COLOR_RGB2HSV).astype(np.float32); hsv[..., 2] = np.round(hsv[..., 2] / 255 * 4.4) / 4.4 * 255; hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255)
        P = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) / 255; return np.clip(P * .78 + ramp(t) * .22, 0, 1)
    if k == 'pop':                                   # Ben-Day CMYK dots on cream paper, pushed saturation
        g_ = A.mean(2, keepdims=True); P = np.clip(g_ + (A - g_) * 1.35, 0, 1); P = np.clip((P - .5) * 1.12 + .5, 0, 1); P = cv2.GaussianBlur(P, (0, 0), 1.3); kk = 1 - P.max(2); den = np.maximum(1 - kk, 1e-3)
        cov = [(1 - P[..., 0] - kk) / den, (1 - P[..., 1] - kk) / den, (1 - P[..., 2] - kk) / den, kk * 1.25]; inks = [(0, .66, .9), (.92, .1, .52), (1, .9, .1), (.1, .09, .1)]; out = np.broadcast_to(np.array([.96, .93, .85], np.float32), A.shape).copy()
        for cv_, ang, ink in zip(cov, (15, 75, 0, 45), inks):
            m_ = cv2.GaussianBlur(np.clip((np.clip(cv_, 0, 1) * 1.15 - (1 - _screen(h, w, ang, 7.5))) * 9, 0, 1), (0, 0), .45); out *= 1 - m_[..., None] * (1 - np.array(ink, np.float32) * .96)
        return np.clip(out, 0, 1)
    if k == 'stencil':                               # three flat inks, cut-paper edges: hard thresholds with a wobbled boundary, speckle removed
        rng_ = np.random.RandomState(ART_FX['seed'] % 2 ** 31); nz = cv2.GaussianBlur(rng_.rand(h, w).astype(np.float32), (0, 0), 2.2); nz = (nz - nz.mean()) / max(nz.std(), 1e-3)
        tc = cv2.createCLAHE(2.2, (4, 6)).apply(cv2.bilateralFilter(cv2.bilateralFilter((t * 255).astype(np.uint8), 9, 28, 7), 9, 28, 7)).astype(np.float32) / 255; t0_ = cv2.GaussianBlur(tc, (0, 0), 1.0); tt = t0_ + nz * .03
        if STENCIL_LOCAL > 0:                                                                                  # round 12 (Doom: 'looks like the things melted'): global thresholds turn a dark figure into ONE black blob. Where the picture has real local structure (armour folds, hair, cloth) part of the tone is judged against its own neighbourhood and keeps them as the middle ink; flat areas (a cartoon's ground, a sky) keep the global thresholds
            tl_ = cv2.GaussianBlur(t0_, (0, 0), 26); dv_ = t0_ - tl_; sr_ = np.sqrt(cv2.GaussianBlur(dv_ * dv_, (0, 0), 26)); wl_ = cv2.GaussianBlur(np.clip((sr_ - .03) / .05, 0, 1), (0, 0), 6)
            loc_ = cv2.GaussianBlur(np.clip(.5 + dv_ / (4. * (sr_ + .035)) * .9, 0, 1), (0, 0), 1.8); tt = tt + (loc_ - t0_) * STENCIL_LOCAL * wl_
        q1, q2 = _off_plateau(tt, np.percentile(tt, (30, 70))); lv = (tt > q1).astype(np.uint8) + (tt > q2).astype(np.uint8); lv = cv2.medianBlur(lv * 120, 5).astype(np.int32) // 120
        cols = np.stack([c0, c1, c2]).astype(np.float32); out = np.clip(cols[np.clip(lv, 0, 2)] * .92 + A * .08, 0, 1)
        lb_ = cv2.cvtColor(cv2.GaussianBlur(A, (0, 0), 1.5), cv2.COLOR_RGB2LAB); gm_ = np.zeros((h, w), np.float32)
        for ci_, sc_ in ((0, 1 / 100.), (1, .8 / 128.), (2, .8 / 128.)): c_ = lb_[..., ci_] * sc_; gm_ += cv2.Sobel(c_, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(c_, cv2.CV_32F, 0, 1) ** 2
        gm_ = np.sqrt(gm_); ln_ = cv2.GaussianBlur(np.clip((gm_ - np.percentile(gm_, 90)) / max(np.percentile(gm_, 99) - np.percentile(gm_, 90), 1e-4), 0, 1), (0, 0), .6)[..., None]      # round 9: ink linework along every strong edge of tone OR colour: a figure the flat thresholds merge into its ground (Celeste's jacket on green) stays drawn
        out = out * (1 - .7 * ln_) + c0 * .7 * ln_
        kp = _keep_mask(h, w)                                                                             # a baked title keeps its lettering: soft gradient-map there instead of flat cut-outs
        return out * (1 - kp) + np.clip(ramp(cv2.GaussianBlur(t, (0, 0), .6)) * .93 + A * .07, 0, 1) * kp
    if k == 'engrave':                               # single-ink line engraving, lines swell with tone, cross-hatch in the deepest shadows
        rng_ = np.random.RandomState(ART_FX['seed'] % 2 ** 31); wp = cv2.GaussianBlur(rng_.rand(h, w).astype(np.float32), (0, 0), 14) * 5.5; D = 1 - cv2.GaussianBlur(cv2.createCLAHE(1.7, (4, 6)).apply((t * 255).astype(np.uint8)).astype(np.float32) / 255 * .6 + t * .4, (0, 0), 1.2); ang = (-18, 0, 12, 32)[int(ART_FX['rr'] * 4) % 4]; sp = 4.6 + 1.6 * (int(ART_FX['rr'] * 16) % 2)
        ln = _lines(h, w, ang, sp, wp); m1 = np.clip((np.clip(D * 1.2, 0, 1) - ln * .96) * 7, 0, 1); ln2 = _lines(h, w, ang + 70, sp * 1.05, wp * .6); m2 = np.clip((np.clip((D - .55) * 2.2, 0, 1) - ln2 * .9) * 7, 0, 1); m_ = np.maximum(m1, m2)
        m_ = cv2.GaussianBlur(m_, (0, 0), .5)[..., None]; paper = c2 * .55 + np.array([.93, .9, .82], np.float32) * .45; return np.clip(paper * (1 - m_) + c0 * m_, 0, 1)
    if k == 'comic':                                 # flat 5-step colour + inked outlines + a light dot shade in the shadows
        u = (np.clip(A, 0, 1) * 255).astype(np.uint8)
        for _ in range(3): u = cv2.bilateralFilter(u, 7, 55, 7)
        hsv = cv2.cvtColor(u, cv2.COLOR_RGB2HSV).astype(np.float32); hsv[..., 2] = np.round(hsv[..., 2] / 255 * 4.) / 4. * 255; hsv[..., 1] = np.clip(hsv[..., 1] * 1.25, 0, 255)
        P = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) / 255
        Lb = cv2.GaussianBlur(L, (0, 0), 1.4); ed = np.abs(cv2.GaussianBlur(L, (0, 0), 1.0) - cv2.GaussianBlur(L, (0, 0), 2.6)); ed = cv2.dilate(np.clip((ed - .042) * 16, 0, 1), np.ones((2, 2), np.uint8))
        sh = np.clip((.38 - Lb) * 4, 0, 1) * np.clip((_screen(h, w, 45, 5.5) - .35) * 3, 0, 1); ink = np.array([.07, .06, .09], np.float32)
        kp = _keep_mask(h, w); ed = ed * (1 - kp[..., 0])                       # a baked title stays as drawn: no outlines, no smear
        out = P * (1 - sh[..., None] * .55) * (1 - ed[..., None] * .9) + ink * ed[..., None] * .9; return np.clip(out * (1 - kp) + A * kp, 0, 1)
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); tb = cv2.GaussianBlur(t, (0, 0), 1.1); D = 1 - tb
    def screen(deg, cs):
        a_ = np.deg2rad(deg); u_ = (xx_ * np.cos(a_) + yy_ * np.sin(a_)) / cs; v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / cs; return (np.cos(u_ * 2 * np.pi) * np.cos(v_ * 2 * np.pi)) * .5 + .5
    m1 = cv2.GaussianBlur(np.clip((np.clip(D * 1.25, 0, 1) - (1 - screen(15, 6.2)) * .9) * 10, 0, 1), (0, 0), .5); m2 = cv2.GaussianBlur(np.clip((np.clip((D - .32) * 1.7, 0, 1) - (1 - screen(75, 6.2)) * .9) * 10, 0, 1), (0, 0), .5)
    out = c2 * (1 - m1[..., None]) + c1 * m1[..., None]; return np.clip(out * (1 - m2[..., None]) + c0 * m2[..., None], 0, 1)

def _off_plateau(tt, qs, bins=100, dense=.02):
    """round 12 (Cuphead: a flat yellow ground that is 70 % of the picture): a percentile threshold that lands INSIDE a big flat tone splits it by noise into a speckled marble. The threshold moves to the nearer edge of the dense run of tones round it, so the plateau is one flat ink"""
    lo_, hi_ = float(tt.min()), float(tt.max()); span = max(hi_ - lo_, 1e-6); hst, _ = np.histogram(tt, bins=bins, range=(lo_, hi_)); fr = hst / float(tt.size); out = []
    for q in qs:
        k = int(np.clip((q - lo_) / span * bins, 0, bins - 1))
        if fr[k] < dense * 2: out.append(float(q)); continue
        a_ = k
        while a_ > 0 and fr[a_ - 1] >= dense: a_ -= 1
        b_ = k
        while b_ < bins - 1 and fr[b_ + 1] >= dense: b_ += 1
        up = lo_ + (b_ + 1.6) * span / bins; dn = lo_ + (a_ - .6) * span / bins
        out.append(float(up if (up - q) <= (q - dn) else dn))
    return out[0], out[1]

def window_gmask(bw, bh):
    """glyph mask of the capsule's baked title in the coordinates of a picture window bw x bh (the logo's own alpha when it was found on the capsule, else the text net's band), through the crop / fit that built the window. Cached per render in FOCUS. Direct ink_treat callers (frostlabel, noirpanel, wrap ...) never went through treat_art, so a gradmap / engrave look ate the title there (Dave the Diver, round 10)"""
    if not (FOCUS_ON and FOCUS and FOCUS.get('title') and FOCUS.get('maps') and ART_FX): return None
    art = FOCUS.get('art'); c_ = FOCUS.get('_gm')
    if c_ is None:
        try:
            g0 = VS.glyph_mask(np.asarray(art.convert('RGB')), list(FOCUS['title']), grow=3); ex = False
            if _LOGO_GM.get('art') is art and _LOGO_GM['m'].shape == (art.height, art.width):
                lm_ = _LOGO_GM['m']; g0 = _merge_logo_gm(g0, lm_); ex = True
        except Exception: g0, ex = None, False
        c_ = FOCUS['_gm'] = (g0, ex)
    if c_[0] is None: return None
    m = mask_to_window(np.asarray(c_[0], np.float32), bw, bh)
    if m is None or float(m.max()) <= 0: return None
    ART_FX['exact'] = c_[1]; return m

def _glyph_contrast(A, gm, need=.24):
    """glyph pixels (mask gm) must stand off the ring around them by `need` luminance, else they are lifted / sunk toward that"""
    m = (gm > .5).astype(np.uint8)
    if m.sum() < 60: return A
    L = A.mean(2)
    n, lab = cv2.connectedComponents(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 9))))      # one component per line of lettering
    out = A.copy()
    for i in range(1, n):
        reg = lab == i
        gl = reg & (m > 0)
        if gl.sum() < 60: continue
        ys, xs = np.where(reg); y0, y1, x0, x1 = max(ys.min() - 14, 0), ys.max() + 15, max(xs.min() - 14, 0), xs.max() + 15
        mm = m[y0:y1, x0:x1]; Ls = L[y0:y1, x0:x1]
        ring = (cv2.dilate(mm, np.ones((19, 19), np.uint8)) - cv2.dilate(mm, np.ones((7, 7), np.uint8))) > 0
        g2 = gl[y0:y1, x0:x1]
        if ring.sum() < 60: continue
        lr, lg = float(np.median(Ls[ring])), float(np.median(Ls[g2]))
        if abs(lr - lg) >= need: continue
        tgt = float(np.clip(lr + need * 1.15 if lr < .6 else lr - need * 1.15, .04, .97))      # lighter on a mid / dark ground, darker on a pale one
        w = (cv2.GaussianBlur(g2.astype(np.float32), (0, 0), 1.0) * .9)[..., None]
        sub = A[y0:y1, x0:x1]
        out[y0:y1, x0:x1] = np.clip(out[y0:y1, x0:x1] * (1 - w) + np.clip(sub + (tgt - lg), 0, 1) * w, 0, 1)
    return out


def ink_treat(A, n, strong=False, gm=None, gm_pad=0):
    """float art (h,w,3) -> 'ink': bleed, capped desat, lifted blacks, whites -> paper, misregistration, grain"""
    h, w = A.shape[:2]
    if ART_FX and h >= 400 and w >= 300:
        A0 = A; A = art_look(A); gm_ = ART_FX.pop('gmask', None)
        if gm is not None and gm_pad: gm = np.pad(gm, ((0, 0), (gm_pad, 0)))                    # the mask of the front panel, left-padded to the picture that also carries the extended spine side
        elif gm is None: gm = gm_ if gm_ is not None else window_gmask(w, h)
        m0_, m1_ = float(A0.mean()), float(A.mean())
        if m0_ < .34 and m1_ > m0_ + .06: A = np.clip(A * ((m0_ + .06) / m1_), 0, 1)                    # a dark picture must stay dark: the look may not wash it out into a pale blob (Outer Wilds in riso: the campfire scene became a white smear)
        if gm is not None and gm.shape == A.shape[:2]:               # soft, feathered blend: glyph pixels keep (1 - strength) of the look, edges melt into the styled picture
            ex_ = ART_FX.pop('exact', False); g_ = (cv2.GaussianBlur(gm, (0, 0), EXACT_SOFT) if ex_ else cv2.GaussianBlur(cv2.dilate(gm, np.ones((3, 3), np.uint8)), (0, 0), 1.5))[..., None] * (EXACT_KEEP if ex_ else FX_TITLE_KEEP.get(ART_FX['kind'], .6))
            if ex_ and (EXACT_BLEED > 0 or EXACT_TEX > 0): LA_ = A.mean(2); T0_ = A0 * (1 - EXACT_BLEED) + A * EXACT_BLEED + (LA_ - cv2.GaussianBlur(LA_, (0, 0), 2.5))[..., None] * EXACT_TEX; A = A * (1 - g_) + T0_ * g_                 # the glyph keeps its own colours, with a slice of the look's colour and all of its texture
            else: A = A * (1 - g_) + A0 * g_
            A = _glyph_contrast(A, gm)                              # a baked name the look flattened (olive on olive) is pushed off its surround
        fm = ART_FX.pop('fmask', None)
        if fm is None and FOCUS_ON:                                  # generic: faces (YuNet) of whatever crop / fit built this window (prot_win maps them), as soft ovals
            fm = np.zeros((h, w), np.float32)
            for (x0_, y0_, x1_, y1_), _, kd_ in prot_win(w, h):
                if kd_ == 'face': cv2.ellipse(fm, (int((x0_ + x1_) / 2), int((y0_ + y1_) / 2)), (max(int((x1_ - x0_) / 2 * 1.08), 2), max(int((y1_ - y0_) / 2 * 1.25), 2)), 0, 0, 360, 1., -1, cv2.LINE_AA)
            fg_ = mask_to_window(FOCUS.get('fg'), w, h) if FOCUS.get('fg') is not None else None
            if fg_ is not None and fm.max() > 0: fm = fm * np.clip(cv2.dilate(fg_, np.ones((9, 9), np.uint8)) * 1.5, 0, 1)      # only the person, not the backdrop inside the oval (no coloured halo)
            fm = fm if fm.max() > 0 else None
        if fm is not None and fm.shape == A.shape[:2]:               # the owner's idea, for faces: the person keeps part of the original so a face is never butchered by the look; a wide feather melts the oval into the styled picture
            f_ = cv2.GaussianBlur(fm, (0, 0), 7.)[..., None] * FX_FACE_KEEP.get(ART_FX['kind'], .4); A = A * (1 - f_) + A0 * f_
    A = cv2.GaussianBlur(A, (0, 0), .45)                                         # ink bleed
    g = A.mean(2, keepdims=True); A = g + (A - g) * (1. if strong else .93)      # cap desat ~7%
    A = .045 + .925 * A
    if not strong: A = A * np.array([1.0, .995, .965], np.float32)               # faint warm cast
    A = A.copy(); A[..., 0] = np.roll(A[..., 0], 1, 1); A[..., 2] = np.roll(A[..., 2], -1, 0)  # CMYK misregistration
    gr = (cv2.resize(n.hf(41, .6), (w, h)) - .5)[..., None]                      # grain instead of wash
    return np.clip(A + gr * .10 * (1 - .5 * np.abs(A - .5) * 2), 0, 1)

def treat_art(art, n, plan, seed):
    """art -> 'ink' float array (h,w,3). extension (bleed mode) happens BEFORE treatment so grain/misregistration cover the seam."""
    sw, sh = plan['slot']; a = art.resize((sw, round(sw * art.height / art.width)), Image.LANCZOS)
    A = np.asarray(a, np.float32) / 255
    note_map('fit', sw / sh, focus_prot(art), s=sw / art.width, ty=plan['ext'][0] if plan['band'] == 'strip' else 0, sw=sw)      # lint / sticker avoidance: where the art's faces / baked title land
    if plan['band'] == 'strip':
        A = extend_art(A, *plan['ext'], seed, plan['modes'])
        if A.shape[0] != sh: A = cv2.resize(A, (sw, sh), interpolation=cv2.INTER_AREA)      # rounding guard only
    if ART_FX:
        s_ = sw / art.width; ty_ = plan['ext'][0] if plan['band'] == 'strip' else 0; ART_FX['keep'] = [(b[0] * s_, b[1] * s_ + ty_, b[2] * s_, b[3] * s_ + ty_) for b, _, k_ in focus_prot(art) if k_ == 'title']
        if ART_FX['keep']:
            try:                                                     # the title's own glyph pixels (text net), mapped onto the treated picture: the look is eased off there so the name stays readable
                g0 = VS.glyph_mask(np.asarray(art.convert('RGB')), [b for b, _, k_ in focus_prot(art) if k_ == 'title'], grow=3)
                if _LOGO_GM.get('art') is art and _LOGO_GM['m'].shape == (art.height, art.width):
                    lm_ = _LOGO_GM['m']; g0 = _merge_logo_gm(g0, lm_); ART_FX['exact'] = True                        # the logo's own shape, when it was found on the capsule
                if g0 is not None:
                    gh = max(int(round(art.height * s_)), 1); g1 = cv2.resize(g0, (A.shape[1], gh), interpolation=cv2.INTER_AREA); gm = np.zeros(A.shape[:2], np.float32); r0 = max(int(round(ty_)), 0); r1 = min(r0 + gh, A.shape[0])
                    if r1 > r0: gm[r0:r1] = g1[:r1 - r0]; ART_FX['gmask'] = gm
            except Exception: pass
    out = ink_treat(A, n)
    if ART_FX: ART_FX['keep'] = []; ART_FX.pop('gmask', None)
    return out

# ---------------------------------------------------------------- ink sheet
def vtext(d_img, text, f, fill, cx, cy, down=True, sp=0):
    tw = int(swidth(text, f, sp)) + 8; th = f.size + 24
    t = Image.new('RGBA', (tw, th), (0, 0, 0, 0)); spaced(ImageDraw.Draw(t), (4, th // 2), text, f, fill + (255,), sp)
    t = t.rotate(-90 if down else 90, expand=True)
    if CN.canvas_scale(d_img):
        g_ = CN.gate((cx - f.size * .375, cy - (tw - 8) / 2, cx + f.size * .375, cy + (tw - 8) / 2), text, size=f.size)               # vertical run: ~cap height wide, as long as the text
        if g_ is None: return
        cx += g_[0]; cy += g_[1]
    bb_ = t.split()[3].getbbox()
    ox_ = (t.width - (bb_[0] + bb_[2])) / 2 if bb_ and isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H) else 0.             # spine type: centre the INK (caps sit off the font's em-middle), not the line box
    px_, py_ = int(cx - t.width / 2 + ox_), int(cy - t.height / 2)
    if isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H):                                  # spine type: same contrast guard as the spine logos
        rgb_ = legible_halo(d_img, t.convert('RGB'), t.split()[3], px_, py_); t = Image.merge('RGBA', (*rgb_.split(), t.split()[3]))
    if isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H) and text.upper().strip() == ASSETS.get('_title', ''): reg_spine_title(t, px_, py_)
    d_img.paste(t, (px_, py_), t)

def reg_spine_title(t, px, py):
    """round 7 (owner): a typeset spine title (rotated RGBA `t` pasted at px, py) gets the same final-picture legibility check the logo does (spine_logo_fix): the colourway re-ink / sun fade left it pale on pale or dark on dark (Gigposter, Grindhouse, Typecard, Bars)"""
    if 'spine_logo' in LAYOUT: return
    m_ = np.asarray(t.split()[3], np.float32) / 255; ys_, xs_ = np.nonzero(m_ > .05)
    if len(xs_): LAYOUT['spine_logo'] = (px + int(xs_.min()), py + int(ys_.min()), m_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]); LAYOUT['spine_logo_kind'] = 'title'

def initials(title): return ''.join(w[0] for w in re.findall(r'[A-Za-z0-9]+', title)[:2]).upper() or 'V'
def fit_dev_short(dev, n=18):
    """a developer name short enough for a handwritten tape label: corporate suffixes then trailing words dropped, never cut mid-word"""
    w_ = dev.split()
    while len(w_) > 1 and (len(' '.join(w_)) > n or w_[-1].lower().strip('.,') in NAME_SUFFIX): w_ = w_[:-1]
    return ' '.join(w_)[:n]

def smart_title(t):
    """str.title() that keeps roman numerals and digit words intact (II stays II, 3D stays 3D)"""
    return ' '.join(w.upper() if re.fullmatch(r'[IVXivx]{2,5}[:,.!?]*', w) or any(c.isdigit() for c in w) else w.title() for w in t.split(' '))
def catno(m): return m.catno or initials(m.title) + '-001'
def an(name):
    """round 12 (de-slop): the right article for a printed company name: 'AN ATLUS PRODUCTION', 'A VALVE PRODUCTION' (it printed 'A ATLUS', 'A ASKIISOFT', 'A ARSI')"""
    w = (name or '').strip().upper().lstrip('"\'(')
    if not w: return 'A'
    if w.startswith(('UN', 'UM', 'UP')) and not w.startswith(('UNI', 'UNITY', 'UNREAL')): return 'AN'
    if w[0] in 'AEIO' or w.startswith(('HONEST', 'HOUR')): return 'AN'
    return 'A'

def credit(m, max_w, hi=15, lo=10, sp=2):
    """'PUBLISHER PRESENTS . A DEV PRODUCTION' that always fits: falls back to dev-only, then ellipsis. returns (text, font)"""
    d_ = m.dev.upper(); cands = ([f'{m.publisher.upper()} PRESENTS  \u00b7  {an(d_)} {d_} PRODUCTION'] if m.publisher else []) + [f'{an(d_)} {d_} PRODUCTION', f'{d_} PRESENTS', d_]
    for t in cands:
        f, ok = fit_font('med', t, max_w, hi + 1, lo + 1, sp)                                               # round 10 (owner): the credit lines read a hair small; +1 px, no more
        if ok: return t, f
    return ellipsize(cands[-1], f, max_w, sp), f

def spine_classic(ink, d, m, st, pal):
    d.rectangle([0, 0, 115, H], fill=BLACK); d.rectangle([111, 0, 114, H], fill=(44, 44, 46))
    LAYOUT['vhs_rect'] = (20, 24, 96, 70); d.rounded_rectangle([20, 24, 96, 70], 6, outline=CREAM, width=2); spaced(d, (58, 48), 'VHS', font('bebas', 40), CREAM, 2, 'm')
    spaced(d, (58, 94), 'HI-FI', font('semi', 20), CREAM, 2, 'm'); spaced(d, (58, 114), 'STEREO', font('semi', 20), (235, 120, 150), 2, 'm')
    for i, c in enumerate([(70, 160, 80), (232, 190, 60), (214, 60, 60)]): d.rectangle([20, 134 + i * 8, 96, 139 + i * 8], fill=c)
    vspine_text(ink, m.title, 'bebas', 70, 26, CREAM, 58, 440, 500, 0)
    ini = initials(m.title); d.ellipse([40, 716, 76, 752], outline=CREAM, width=2); d.text((58, 735), ini, font=font('semi', 18), fill=CREAM, anchor='mm')
    d.text((58, 782), 'DEVELOPER', font=font('med', 11), fill=GREY, anchor='mm')
    f, T_ = fit_name('semi', m.dev.upper(), 90, 14, 9); d.text((58, 798), T_, font=f, fill=CREAM, anchor='mm')
    d.text((58, 836), str(m.year), font=font('bebas', 30), fill=CREAM, anchor='mm')
    d.rectangle([16, 856, 100, 884], outline=CREAM, width=2); d.text((58, 870), catno(m), font=font('med', 14), fill=CREAM, anchor='mm')

def spine_mono(ink, d, m, st, pal):
    ac = pal['accent']
    d.rectangle([0, 0, 115, H], fill=BLACK); d.rectangle([111, 0, 114, H], fill=(44, 44, 46))
    ini = initials(m.title); d.ellipse([34, 26, 82, 74], outline=ac, width=3); d.text((58, 50), ini, font=font('bebas', 26), fill=ac, anchor='mm')
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 92, 15, 9); d.text((58, 92), T_, font=f, fill=CREAM, anchor='mm')
    vspine_text(ink, m.title, 'bebas', 104, 30, ac, 58, 450, 660, 0)
    d.line([20, 808, 96, 808], fill=ac, width=2); d.text((58, 832), str(m.year), font=font('bebas', 30), fill=ac, anchor='mm')
    t_ = 'DESIGNED BY ' + m.dev.upper(); f, ok = fit_font('med', t_, 90, 12, 9)
    if not ok: f, t_ = fit_name('med', m.dev.upper(), 90, 12, 9)                                         # the 'DESIGNED BY' prefix goes before the name gets cut
    d.text((58, 862), t_, font=f, fill=GREY, anchor='mm')

def spine_tint(ink, d, m, st, pal, art_arr):
    r, g, b = pal['raw_accent']; top = np.array(pal['dominant'], float); bot = np.array(pal['raw_accent'], float)
    t = np.linspace(0, 1, H)[:, None]; col = (top * (1 - t) + bot * t) * .75 + 30
    sp = np.repeat(col[:, None, :], 116, 1); sp += (np.random.default_rng(3).random((H, 116, 1)) - .5) * 8
    ink.paste(Image.fromarray(np.clip(sp, 0, 255).astype(np.uint8)), (0, 0)); d.rectangle([112, 0, 115, H], fill=(70, 60, 40))
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 100, 17, 9); d.text((10, 24), T_, font=f, fill=(250, 246, 236), anchor='lm')
    f, _ = fit_font('bebas', m.title, 520, 66, 28); vtext(ink, m.title, f, (252, 248, 238), 58, 400, st.read_down)
    ini = initials(m.title); d.ellipse([22, 790, 94, 862], outline=(252, 248, 238), width=3); d.text((58, 826), ini, font=font('bebas', 34), fill=(252, 248, 238), anchor='mm')

def tags_fit(m, f, max_w, sp=3, sep=' / '):
    """the tag list set in font `f`: as many WHOLE tags as fit (never cut mid-word with an ellipsis, unless even the first tag is too long)"""
    tags = [t.upper() for t in m.tags if t] or ['VHS']
    for k in range(len(tags), 0, -1):
        s_ = sep.join(tags[:k])
        if swidth(s_, f, sp) <= max_w: return s_
    return ellipsize(tags[0], f, max_w, sp)

def tagtxt(m, s_, f, max_w, sp=3):
    """tagline text `s_` (as returned by tagline()) set in font f within max_w: a tag list drops whole tags, a slogan is ellipsized"""
    if m.tags and not (m.slogan and s_.strip().upper() == m.slogan.strip().upper()): return tags_fit(m, f, max_w, sp, ' · ')
    return ell(s_.replace('//', '·'), f, max_w, sp)

def tagline(m, max_w, hi=36, lo=20):
    if m.slogan and zlib.crc32((m.title + 'tl').encode()) % 3 != 0:            # a real tagline (curated / store line) beats a tag list on ~2 of 3 covers
        f, ok = fit_font('bebas', m.slogan.upper(), max_w, hi, lo, 3)
        if ok: return m.slogan.upper(), f
    tags = [t.upper() for t in m.tags if t] or ['VHS']
    for k in range(len(tags), 0, -1):
        s = ' // '.join(tags[:k]); f, ok = fit_font('bebas', s, max_w, hi, lo, 3)
        if ok: return s, f
    for t in sorted(tags, key=len):                                                                       # round 12: the shortest whole tag that fits beats a cut-off long one
        f, ok = fit_font('bebas', t, max_w, hi, lo, 3)
        if ok: return t, f
    f = font('bebas', lo); return ellipsize(tags[0], f, max_w, 3), f

def spine_bone(ink, d, m, st, pal):
    bg = (228, 218, 192); dk = (30, 28, 26); ac = pal['raw_accent']; ac = tuple(int(c * .75) for c in ac)
    d.rectangle([0, 0, 115, H], fill=bg); d.rectangle([111, 0, 114, H], fill=(150, 140, 118))
    d.rectangle([0, 0, 110, 14], fill=ac); d.rectangle([0, 886, 110, H], fill=ac)
    LAYOUT['vhs_rect'] = (20, 34, 96, 78); d.rounded_rectangle([20, 34, 96, 78], 6, outline=dk, width=2); spaced(d, (58, 57), 'VHS', font('bebas', 38), dk, 2, 'm')
    spaced(d, (58, 100), 'HI-FI STEREO', font('semi', 14), dk, 1, 'm')
    vspine_text(ink, m.title, 'bebas', 84, 28, dk, 58, 430, 560, 0)
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 92, 15, 9); d.text((58, 770), T_, font=f, fill=dk, anchor='mm')
    d.line([20, 790, 96, 790], fill=dk, width=1); d.text((58, 822), str(m.year), font=font('bebas', 30), fill=dk, anchor='mm')
    d.text((58, 862), catno(m), font=font('med', 14), fill=dk, anchor='mm')

def spine_stripe(ink, d, m, st, pal):
    """80s studio look: cream spine, rainbow band top + bottom, black condensed title"""
    bg = (232, 224, 200); dk = (28, 26, 24)
    d.rectangle([0, 0, 115, H], fill=bg); d.rectangle([111, 0, 114, H], fill=(150, 140, 118))
    cols = [(214, 60, 60), (236, 140, 50), (236, 196, 60), (80, 160, 90), (60, 120, 200)]
    for i, c in enumerate(cols): d.rectangle([0, 26 + i * 9, 110, 33 + i * 9], fill=c); d.rectangle([0, 828 + i * 9, 110, 835 + i * 9], fill=c)
    spaced(d, (58, 100), 'VHS', font('bebas', 40), dk, 3, 'm'); d.line([22, 124, 94, 124], fill=dk, width=2)
    vspine_text(ink, m.title, 'bebas', 80, 28, dk, 58, 450, 520, 0)
    f, T_ = fit_name('med', m.dev.upper(), 92, 13, 8); d.text((58, 790), T_, font=f, fill=dk, anchor='mm')

def starburst(text, col, size=92, pts=16, rot=-12):
    """printed badge (ink layer). returns RGBA"""
    S = size * 2; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
    poly = [(c + (c * (.97 if i % 2 == 0 else .80)) * np.cos(np.pi * i / pts), c + (c * (.97 if i % 2 == 0 else .80)) * np.sin(np.pi * i / pts)) for i in range(pts * 2)]
    d.polygon(poly, fill=col + (255,)); d.ellipse([S * .12, S * .12, S * .88, S * .88], outline=(24, 22, 20, 255), width=3)
    words = text.upper().split(); lines = [' '.join(words[:len(words) // 2 + len(words) % 2]), ' '.join(words[len(words) // 2 + len(words) % 2:])] if len(words) > 1 else [text.upper()]
    lines = [l for l in lines if l]
    for i, l in enumerate(lines):
        f, _ = fit_font('bebas', l, S * .62, 56, 12); d.text((c, c + (i - (len(lines) - 1) / 2) * f.size * .9), l, font=f, fill=(24, 22, 20, 255), anchor='mm')
    return im.resize((size, size), Image.LANCZOS).rotate(rot, expand=True, resample=Image.BICUBIC)

def build_poster(art, m, st, pal, plan, n, seed):
    black = eff_frame(st) == 'black'
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink)
    if black: d.rectangle([119, 0, W, H], fill=BLACK)
    mode = st.spine
    if mode == 'auto': mode = ('mono' if lum(pal['raw_accent']) > .12 and lum(pal['dominant']) < .08 else 'tint' if pal['raw_accent'][0] > pal['raw_accent'][2] and lum(pal['dominant']) > .1 else 'classic')
    A = treat_art(art, n, plan, seed); ah, aw = A.shape[:2]; ay = plan['y0']
    {'classic': spine_classic, 'mono': spine_mono, 'bone': spine_bone, 'stripe': spine_stripe}.get(mode, None) and \
        {'classic': spine_classic, 'mono': spine_mono, 'bone': spine_bone, 'stripe': spine_stripe}[mode](ink, d, m, st, pal)
    if mode == 'tint': spine_tint(ink, d, m, st, pal, A)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (AX0, ay))
    if not black and plan['band'] == 'tape': d.rectangle([AX0 - 1, ay - 1, AX0 + aw, ay + ah], outline=(60, 54, 46))
    if plan['band'] == 'tape': spaced(d, (360, 17), f'NTSC   HI-FI STEREO   {m.runtime}', font('med', 13), GREY if black else (70, 64, 56), 2, 'm')
    stripes = [(120, 90, 200), (60, 130, 220), (230, 70, 150)]
    if plan['band'] == 'tape':
        by = ay + ah + 8
        d.rectangle([AX0, by, AX1, 894], fill=(26, 26, 28) if black else BLACK)
        if black: d.rectangle([AX0, by, AX1, 894], outline=CREAM, width=2)
        for i, c in enumerate(stripes): d.polygon([(142 + i * 14, by + 22), (156 + i * 14, by + 22), (146 + i * 14, by + 46), (132 + i * 14, by + 46)], fill=c)
        s, f = tagline(m, 360); spaced(d, (392, by + 34), s, f, CREAM, 3, 'm')
        ct, f2 = credit(m, 360, 15, 10, 2); spaced(d, (392, by + 66), ct, f2, GREY, 2, 'm')
        if 894 - (by + 86) > 40:   # spare room: barcode-ish block
            rg = np.random.default_rng(zlib.crc32(m.title.encode())); x = 400
            for _ in range(46): w_ = int(rg.integers(1, 4)); d.rectangle([x, 894 - 44, x + w_, 894 - 14], fill=CREAM); x += w_ + int(rg.integers(1, 4))
    else:   # bleed: art runs the full height, strip band printed over the extended ground
        by = 842; d.rectangle([AX0 + 4, by, AX1 - 4, 884], fill=BLACK); d.rectangle([AX0 + 4, by, AX1 - 4, 884], outline=(60, 56, 50), width=1)
        for i, c in enumerate(stripes): d.polygon([(AX0 + 18 + i * 13, by + 8), (AX0 + 31 + i * 13, by + 8), (AX0 + 24 + i * 13, by + 34), (AX0 + 11 + i * 13, by + 34)], fill=c)
        s, f = tagline(m, AX1 - AX0 - 130, 30, 16); spaced(d, (AX0 + 76, by + 21), s, f, CREAM, 3)
    LAYOUT['box'] = (AX0, ay, AX1, (842 if plan['band'] == 'strip' else ay + ah) - 4)
    return ink

# ---------------------------------------------------------------- families (template = layout + spine + type + palette roles)
FRAME_BY_FAMILY = FS.values('frame')      # frame colour a family forces (was a literal inside eff_frame)
def eff_frame(st): return FRAME_BY_FAMILY.get(st.family, st.frame)

def hsv_to_rgb(h, s, v): return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[h / 2, s * 255, v * 255]]]), cv2.COLOR_HSV2RGB)[0, 0])

def hue_stats(art):
    """(mean hue deg, concentration 0..1, mean sat) of the saturated pixels, so we know if art is 'one colour'"""
    a = np.asarray(art.convert('RGB').resize((60, 90)), np.uint8); hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32)
    wgt = (hsv[:, 1] / 255) * (hsv[:, 2] / 255); ang = hsv[:, 0] * 2 * np.pi / 180
    if wgt.sum() < 1e-3: return 0., 0., 0.
    c, s_ = (wgt * np.cos(ang)).sum() / wgt.sum(), (wgt * np.sin(ang)).sum() / wgt.sum()
    return float(np.degrees(np.arctan2(s_, c)) % 360), float(np.hypot(c, s_)), float((hsv[:, 1] / 255).mean())

def one_colour_ink(h):
    """bright single print colour that contrasts with art hue h (deg): yellow for most, red-orange for gold, mint for purples"""
    if h < 35 or h >= 330: return (246, 214, 20)
    if h < 75: return (240, 86, 58)
    if h < 170: return (250, 196, 36)
    if h < 265: return (248, 214, 24)
    return (96, 236, 206)

def find_logo(art):
    """white wordmark/logo sitting in the top or bottom third of a capsule. returns dict(box, alpha, where) or None. conservative on purpose."""
    s_ = 300 / art.width; sm = np.asarray(art.convert('RGB').resize((300, max(1, int(art.height * s_))), Image.BILINEAR), np.float32) / 255
    mx, mn = sm.max(2), sm.min(2); sat = (mx - mn) / (mx + 1e-6); white = ((mn > .78) & (sat < .20)).astype(np.uint8); hh = sm.shape[0]
    if white.mean() > .25: return None
    nl, lab, stt, _ = cv2.connectedComponentsWithStats(cv2.dilate(white, np.ones((9, 19), np.uint8))); best = None
    for i in range(1, nl):
        x, y, w, h, ar = stt[i]
        if w < 300 * .28 or h < 12 or w / h < 1.8 or h > .26 * hh: continue
        cy = (y + h / 2) / hh
        if not (cy < .38 or cy > .66) or not .10 < white[y:y + h, x:x + w].mean() < .75: continue
        if best is None or w * h > best[2] * best[3]: best = (x, y, w, h)
    if best is None: return None
    x, y, w, h = best; pad = 6; k = art.width / 300
    x0, y0, x1, y1 = [int(v * k) for v in (max(0, x - pad), max(0, y - pad), min(300, x + w + pad), min(hh, y + h + pad))]
    full = np.asarray(art.convert('RGB'), np.float32) / 255; c = full[y0:y1, x0:x1]; mn = c.min(2); sat = (c.max(2) - mn) / (c.max(2) + 1e-6)
    strict = ((mn > .82) & (sat < .2)).astype(np.uint8); ring = np.concatenate([full[max(0, y0 - 14):y0, x0:x1].reshape(-1, 3), full[y1:y1 + 14, x0:x1].reshape(-1, 3)])
    ncomp = sum(1 for q in cv2.connectedComponentsWithStats(strict)[2][1:] if q[4] > 20)
    if not .08 < strict.mean() < .5 or ncomp < 3 or (len(ring) and ring.mean() > .45): return None                      # must be legible light type on a darker ground
    al = np.clip((mn - .60) / .28, 0, 1) * np.clip(1 - sat * 3., 0, 1)
    return dict(box=(x0, y0, x1, y1), alpha=al.astype(np.float32), where='top' if (y + h / 2) / hh < .5 else 'bottom')

def crop_window(art, y0, y1, asp):
    """crop of art rows y0..y1 to aspect asp (w/h), panned onto the most salient columns/rows. no scaling here, no warp."""
    a = art.crop((0, y0, art.width, y1)); w, h = a.size
    cw, ch = (int(h * asp), h) if w / h > asp else (w, int(w / asp))
    g = cv2.GaussianBlur(cv2.cvtColor(np.asarray(a.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2)
    sal = cv2.GaussianBlur(np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)) + .6 * np.abs(g - g.mean()), (0, 0), 9)
    def pan(prof, win):
        if win >= len(prof): return 0
        cs = np.concatenate([[0], np.cumsum(prof)]); sc = cs[win:] - cs[:-win]; ctr = 1 - .25 * np.abs(np.linspace(-1, 1, len(sc)))
        return int(np.argmax(sc * ctr))
    fg = FOCUS.get('fg') if FOCUS and art is FOCUS.get('art') else None
    if fg is not None and fg.shape[0] >= y1: sal = sal / (float(sal.max()) + 1e-6) + 2.2 * cv2.GaussianBlur(fg[y0:y1], (0, 0), 9)      # subject mass from the depth map outweighs plain texture
    ox = pan(sal.sum(0), cw); oy = pan(sal.sum(1), ch); pr = [((b[0], b[1] - y0, b[2], b[3] - y0), w_, kd) for b, w_, kd in focus_prot(art)]
    if pr and FOCUS_ON and (w > cw or h > ch): ox, oy = pan_protect(sal, cw, ch, ox, oy, pr)
    note_map('crop', asp, pr, src=(ox, oy, cw, ch))
    return a.crop((ox, oy, ox + cw, oy + ch))

def pan_protect(sal, cw, ch, ox0, oy0, prot):
    """re-pick the crop offset: saliency inside the window (as before) minus a heavy price for cutting / losing a face or baked title"""
    h, w = sal.shape; ii = cv2.integral(sal.astype(np.float64)); xs = sorted(set(range(0, w - cw + 1, max(2, (w - cw) // 40 or 1))) | {ox0, w - cw}); ys = sorted(set(range(0, h - ch + 1, max(2, (h - ch) // 40 or 1))) | {oy0, h - ch})
    S = lambda x, y: ii[y + ch, x + cw] - ii[y, x + cw] - ii[y + ch, x] + ii[y, x]; smax = max(S(x, y) for x in xs for y in ys) or 1.; best, pos = -1e9, (ox0, oy0)
    for x in xs:
        for y in ys:
            win = (x, y, x + cw, y + ch); ctr = (1 - .25 * abs(2 * x / max(w - cw, 1) - 1)) if w > cw else 1.; ctr *= (1 - .25 * abs(2 * y / max(h - ch, 1) - 1)) if h > ch else 1.
            sc = S(x, y) / smax * ctr - sum(w_ * _cut(b, win) for b, w_, _ in prot) + (.03 if (x, y) == (ox0, oy0) else 0)
            if sc > best: best, pos = sc, (x, y)
    return pos

def duo_map(A, hue):
    L = A.mean(2); lo, hi = np.percentile(L, 1), np.percentile(L, 99.5); t = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1) ** .85
    c = np.array(hsv_to_rgb(hue, .92, 1.0), np.float32) / 255
    return t[..., None] * c + (1 - t[..., None]) * c * .05

def paste_tint(ink, alpha, color, x, y):
    layer = Image.new('RGB', (alpha.shape[1], alpha.shape[0]), color); ink.paste(layer, (int(x), int(y)), Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8)))

def wrap2(text, fkey, max_w, hi, lo, sp=0):
    """1 line if it fits at >= lo*1.6, else 2 balanced lines. returns (lines, font)"""
    f, ok = fit_font(fkey, text, max_w, hi, int(lo * 1.6), sp)
    if ok or ' ' not in text: return [text], fit_font(fkey, text, max_w, hi, lo, sp)[0]
    ws = text.split(); best = min(range(1, len(ws)), key=lambda i: abs(len(' '.join(ws[:i])) - len(' '.join(ws[i:]))))
    ls = [' '.join(ws[:best]), ' '.join(ws[best:])]; return ls, fit_font(fkey, max(ls, key=len), max_w, hi, lo, sp)[0]

def barcode(d, x, y, w, h, col, seed):
    rg = np.random.default_rng(seed); cx = x
    while cx < x + w: bw = int(rg.integers(1, 4)); d.rectangle([cx, y, cx + bw - 1, y + h], fill=col); cx += bw + int(rg.integers(1, 4))

def build_budget(art, m, st, pal, plan, n, seed):
    """one-colour black budget release (Helldivers After refs): slogan header, framed window crop, re-inked wordmark, accent spine."""
    hue, conc, msat = hue_stats(art); duo = st.duo if st.duo is not None else (conc > .80 and msat > .30)
    ac = one_colour_ink(hue); LAYOUT['label_ink'] = ac; ink = Image.new('RGB', (W, H), BLACK); d = ImageDraw.Draw(ink); logo = find_logo(art)            # (round 12: the face's symbols print in the same single ink as its lettering)
    # spine
    d.ellipse([27, 22, 89, 84], outline=ac, width=4); d.ellipse([34, 29, 82, 77], outline=ac, width=1); d.text((58, 54), initials(m.title), font=font('black', 22), fill=ac, anchor='mm')
    LAYOUT['vhs_rect'] = (22, 788, 94, 820); d.rectangle([22, 788, 94, 820], outline=ac, width=2); spaced(d, (58, 804), 'VHS', font('black', 18), ac, 2, 'm'); barcode(d, 22, 834, 72, 36, ac, zlib.crc32(m.title.encode()))
    # slogan
    cands_ = ([m.slogan] if m.slogan else []) + [' '.join(m.tags[:k_]) for k_ in (2, 1) if m.tags]; slogan, f = '', None          # the header never runs to the cover's edge: the first line that fits at a readable size, else the shortest one cut on a word
    for c_ in cands_:
        f_, ok_ = fit_font('black', c_.upper(), 410, 46, 22)
        if ok_: slogan, f = c_.upper(), f_; break
    if f is None: slogan = ellipsize((cands_[-1] if cands_ else 'VHS').upper(), font('black', 22), 410); f = font('black', 22)
    d.text((362, 52), slogan, font=f, fill=ac, anchor='mm')
    # window
    y0, y1 = 88, 690; rg = (0, art.height)
    if logo: rg = (logo['box'][3] + 6, art.height) if logo['where'] == 'top' else (0, logo['box'][1] - 6)
    asp = float(np.clip((art.width) / max(rg[1] - rg[0], 1), .56, .74)); wh = y1 - y0; ww = int(wh * asp)
    rl, rh = ASSETS.get('logo'), ASSETS.get('hero'); use_real = bool(rl is not None and rh is not None and hero_ok(hero_window(rh, 400, 400)))
    real_logo_only = rl is not None and not use_real                                      # an official logo but no usable hero: the logo still beats a wordmark cut out of the capsule (which comes out as blobs)
    _lt0 = ASSETS.get('_lt'); ASSETS['_lt'] = bool(_lt0 or use_real or real_logo_only)                    # the face prints the official logo: the spine does too (the same title style on both)
    _mono0 = ASSETS.get('_mono'); ASSETS['_mono'] = True                                                 # one-colour family: the spine logo is printed in the same single ink as the face wordmark (Hades: red/white spine vs yellow face)
    vspine_text(ink, m.title, 'black', 62, 24, ac, 58, 440, 560, 0); ASSETS['_lt'] = _lt0; ASSETS['_mono'] = _mono0
    if real_logo_only: logo = None; rg = (0, art.height)
    if use_real: LAYOUT['hero_used'] = True; win = crop_window(rh, 0, rh.height, asp).resize((ww, wh), Image.LANCZOS); art_for_hue = rh                    # title-free key art + the official logo as the one-colour wordmark
    else: win = crop_window(art, rg[0], rg[1], asp).resize((ww, wh), Image.LANCZOS)
    A = np.asarray(win, np.float32) / 255
    if duo: A = duo_map(A, hue)
    A = ink_treat(A, n, strong=duo); wx = 362 - ww // 2
    if not duo: d.rectangle([wx - 8, y0 - 8, wx + ww + 7, y1 + 7], fill=ac); d.rectangle([wx - 3, y0 - 3, wx + ww + 2, y1 + 2], fill=BLACK)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (wx, y0))
    # wordmark zone
    if use_real:
        al = np.asarray(rl.split()[3], np.float32) / 255; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (max(1, int(al.shape[1] * sc)), max(1, int(al.shape[0] * sc))), interpolation=cv2.INTER_AREA); reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); (paste_tint(ink, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2) if not LG.mixed(rl) else ink.paste(rl.resize((al.shape[1], al.shape[0]), Image.LANCZOS).convert('RGB'), (int(362 - al.shape[1] / 2), int(790 - al.shape[0] / 2)), rl.resize((al.shape[1], al.shape[0]), Image.LANCZOS).split()[3]))   # a multi-colour logo (LEGO's red tile) keeps its colours instead of flooding into one block
    elif real_logo_only:
        al = np.asarray(rl.split()[3], np.float32) / 255; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (max(1, int(al.shape[1] * sc)), max(1, int(al.shape[0] * sc))), interpolation=cv2.INTER_AREA); reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); paste_tint(ink, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2)
    elif logo:
        al = logo['alpha']; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (int(al.shape[1] * sc), int(al.shape[0] * sc)), interpolation=cv2.INTER_AREA)
        reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); paste_tint(ink, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2)
    else:
        ls, f = wrap2(m.title.upper(), 'black', 430, 76, 26); lh = int(f.size * 1.02); ty = 790 - (len(ls) - 1) * lh / 2
        for i, l in enumerate(ls): d.text((362, ty + i * lh), l, font=f, fill=ac, anchor='mm')
        reg('title', (362 - 215, ty - lh / 2, 362 + 215, ty + (len(ls) - .5) * lh)); yb = ty + (len(ls) - 1) * lh / 2 + f.size * .62; d.rectangle([150, yb, 574, yb + 3], fill=ac); d.rectangle([150, 706, 574, 709], fill=ac)
    ct, f3 = credit(m, 430, 12, 9, 3); spaced(d, (362, 876), ct, f3, tuple(int(c * .6) for c in ac), 3, 'm')
    LAYOUT['box'] = (wx, y0, wx + ww, y1); return ink

def build_retro(art, m, st, pal, plan, n, seed):
    """retrowave: violet-black card, neon double frame, sun-stripe spine, perspective grid floor + skewed Michroma title"""
    BG = (16, 10, 30); MG = (255, 64, 170); CY = (60, 230, 240); ink = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(ink)
    for y in range(0, 330, 22):       # sunset bars on the spine
        t = y / 330; d.rectangle([0, 40 + y, 110, 40 + y + max(2, int(14 * (1 - t) + 2))], fill=(int(255 * (1 - t) + 90 * t), int(150 * (1 - t) + 30 * t), int(60 * (1 - t) + 160 * t)))
    d.rectangle([111, 0, 114, H], fill=(60, 30, 100)); vspine_text(ink, m.title, 'mich', 36, 14, CY, 58, 560, 470, 2)
    spaced(d, (58, 872), str(m.year), font('mich', 13), MG, 1, 'm'); LAYOUT['vhs_rect'] = (24, 9, 92, 46); spaced(d, (58, 18), 'VHS', font('mich', 14), MG, 2, 'm')
    aw = 444; a = art.convert('RGB').resize((aw, round(aw * art.height / art.width)), Image.LANCZOS); a = a.crop((0, 0, aw, min(a.height, 668))); note_map('fit', aw / a.height, focus_prot(art), s=aw / art.width, ty=0, sw=aw)
    A = ink_treat(np.asarray(a, np.float32) / 255, n); ax, ay = 138, 36
    for k, c in ((7, MG), (3, CY)): d.rectangle([ax - k - 2, ay - k - 2, ax + aw + k + 1, ay + A.shape[0] + k + 1], outline=c, width=2)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); gy = ay + A.shape[0] + 24; hz = gy
    for i in range(1, 9): y = hz + int((894 - hz) * (i / 8) ** 1.7); d.line([126, y, 594, y], fill=(150, 30, 120), width=1)
    for i in range(-10, 11): d.line([360 + i * 12, hz, 360 + i * 56, 894], fill=(150, 30, 120), width=1)
    t = m.title.upper(); f, _ = fit_font('mich', t, 410, 40, 16, 2); tw = int(swidth(t, f, 2)) + 40
    L = Image.new('RGBA', (tw, f.size + 30), (0, 0, 0, 0)); ld = ImageDraw.Draw(L); spaced(ld, (20 + 3, 15 + f.size / 2 + 2), t, f, MG + (255,), 2); spaced(ld, (20, 15 + f.size / 2), t, f, CY + (255,), 2)
    L = L.transform(L.size, Image.AFFINE, (1, .28, -L.height * .14, 0, 1, 0), Image.BICUBIC); ink.paste(L, (int(362 - L.width / 2), int(hz + 16)), L)
    fm = font('mich', 13); s = tags_fit(m, fm, 380, 3, ' / '); spaced(d, (362, 866), s, fm, CY, 3, 'm')
    LAYOUT['box'] = (ax, ay, ax + aw, ay + A.shape[0]); return ink

def build_euro(art, m, st, pal, plan, n, seed):
    """euro minimal: bare paper, one hairline, one accent square, generous margin, spaced small caps"""
    DK = (34, 32, 34); ac = tuple(int(c * .85) for c in pal['raw_accent']); ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink)
    d.line([108, 0, 108, H], fill=DK, width=1)
    vspine_text(ink, m.title, 'med', 40, 20, DK, 56, 450, 600, 8)
    d.rectangle([44, 40, 68, 64], fill=ac); LAYOUT['vhs_rect'] = (26, 80, 86, 118); spaced(d, (56, 96), 'VHS', font('semi', 16), DK, 3, 'm'); spaced(d, (56, 868), str(m.year), font('med', 15), DK, 2, 'm')
    aw = 428; a = art.convert('RGB').resize((aw, round(aw * art.height / art.width)), Image.LANCZOS); a = a.crop((0, 0, aw, min(a.height, 650))); note_map('fit', aw / a.height, focus_prot(art), s=aw / art.width, ty=0, sw=aw)               # round 12 (owner): the picture was 392 wide with a lot of paper left: bigger, still with a margin all round; the room that is left goes to the title
    A = ink_treat(np.asarray(a, np.float32) / 255, n); ax, ay = 148, 80; ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); by = ay + A.shape[0] + 26
    yw_ = swidth(str(m.year), font('med', 15), 3); ft_, _ = fit_font('semi', m.title.upper(), aw - yw_ - 28, 30, 18, 4); room_ = 836 - (by + 22 + ft_.size)                                    # the title takes the room the picture left: as big as it can be on one line
    d.line([ax, by, ax + aw, by], fill=DK, width=1); spaced(d, (ax, by + 22 + ft_.size * .5), m.title.upper(), ft_, DK, 4, 'lm'); spaced(d, (ax + aw - yw_, by + 22 + ft_.size * .5), str(m.year), font('med', 15), DK, 3, 'lm')
    spaced(d, (ax, by + 30 + ft_.size * 1.5), ' / '.join(t.upper() for t in m.tags[:3]), font('med', 14), (100, 98, 100), 3); spaced(d, (ax + aw / 2, 40), 'VIDEO CASSETTE   NTSC   HI-FI STEREO', font('med', 12), (100, 98, 100), 3, 'm')
    d.rectangle([ax, 856, ax + 18, 874], fill=ac); spaced(d, (ax + 30, 865), m.dev.upper(), font('med', 13), DK, 3); reg('text', (ax, 856, ax + 30 + swidth(m.dev.upper(), font('med', 13), 3), 874))
    LAYOUT['box'] = (ax, ay, ax + aw, ay + A.shape[0]); return ink

def corner_pick(cands, size, ox, oy, bw, bh):
    """a sticker / burst of `size` (w, h) goes to the first candidate centre that does not sit on the picture's baked title or a face; if all do, to the least-covered one. Candidates are in canvas coords, the picture window is bw x bh with its corner at (ox, oy)"""
    pw = prot_win(bw, bh) if FOCUS_ON else []; best = None
    for cx, cy in cands:
        rc = (cx - size[0] / 2, cy - size[1] / 2, cx + size[0] / 2, cy + size[1] / 2); pen = sum(w_ * _ov((r_[0] + ox, r_[1] + oy, r_[2] + ox, r_[3] + oy), rc) / max(_area(rc), 1.) for r_, w_, _k in pw)
        if pen < .03: return (cx, cy)
        if best is None or pen < best[0]: best = (pen, (cx, cy))
    return best[1]

def build_kids(art, m, st, pal, plan, n, seed):
    """family/kids v3 (round 6 overhaul, PROTOTYPE): a Saturday-morning clamshell. Loud card in the art's hue with a seeded pattern (dots / diagonal stripes / confetti shapes), the picture as a big STICKER (fat white border, hard offset shadow), a bouncy title (every letter its own tilt, hop and colour, fat dark outline) on a wavy band of the second colour, a tagline pill, the starburst; title above or below the picture by seed. Spine: second colour, confetti dots up top, outlined title. (v2 - small white window + skewed white foot - is in git before round 6)"""
    import random
    r = random.Random(seed * 53 + 19); rb = random.Random(seed * 7 + 3); h_ = float(cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0][0]) * 2; WH = (255, 255, 255)
    bg = hsv_to_rgb(h_, .72, .94); c2 = hsv_to_rgb((h_ + r.choice([150, 180, 210])) % 360, .70, .90); c3 = hsv_to_rgb((h_ + 60) % 360, .55, 1.); dk = hsv_to_rgb(h_, .85, .26); lt = tuple(int(c + (255 - c) * .28) for c in bg)
    ink = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(ink); pat = r.choice(['dots', 'stripes', 'confetti']); top = r.random() < .5
    if pat == 'dots':
        for iy, y in enumerate(range(0, H + 40, 40)):
            for x in range(116 + (20 if iy % 2 else 0), W + 40, 40): d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=lt)
    elif pat == 'stripes':
        for x in range(-H, W, 46): d.line([(116 + x, H), (116 + x + H, 0)], fill=lt, width=16)
    else:
        for _ in range(46):
            x, y, s_ = r.randint(124, 592), r.randint(8, 892), r.randint(7, 13); c = r.choice([lt, lt, c3, WH]); k_ = r.random()
            if k_ < .4: d.ellipse([x - s_, y - s_, x + s_, y + s_], fill=c)
            elif k_ < .75: d.regular_polygon((x, y, s_ + 3), 3, rotation=r.randint(0, 119), fill=c)
            else: d.arc([x - s_ * 2, y - s_, x + s_ * 2, y + s_ * 3], 200, 340, fill=c, width=5)
    d.rectangle([0, 0, 115, H], fill=c2); d.rectangle([112, 0, 115, H], fill=WH); rg = np.random.default_rng(seed)
    for _ in range(18):                                                                                             # confetti on the upper spine only: the foot stays flat for the pooled spine marks
        x, y = int(rg.integers(10, 104)), int(rg.integers(10, 640)); q = int(rg.integers(3, 8)); d.ellipse([x - q, y - q, x + q, y + q], fill=[WH, c3, bg][int(rg.integers(0, 3))])
    f, _ = fit_font('lilita', m.title, 600, 76, 28); t = Image.new('RGBA', (int(f.getlength(m.title)) + 24, f.size + 30), (0, 0, 0, 0)); td = ImageDraw.Draw(t)
    td.text((14, 14 + f.size / 2 + 4), m.title, font=f, fill=dk + (255,), anchor='lm'); td.text((10, 14 + f.size / 2), m.title, font=f, fill=WH + (255,), anchor='lm')
    t = t.rotate(-90, expand=True); ink.paste(t, (int(58 - t.width / 2), 440 - t.height // 2), t)
    aw = 432; a = art.convert('RGB').resize((aw, round(aw * art.height / art.width)), Image.LANCZOS); a = a.crop((0, 0, aw, min(a.height, 580))); note_map('fit', aw / a.height, focus_prot(art), s=aw / art.width, ty=0, sw=aw)
    A = ink_treat(np.asarray(a, np.float32) / 255, n); ah = A.shape[0]; ax, ay = 142, (262 if top else 32)
    ls, f = wrap2(m.title.upper(), 'lilita', 400, 80, 30); hb = min(98, int(len(ls) * f.size * .48 + 30)); zc = (30 + hb) if top else (ay + ah + 34 + hb)
    def wave(yc, per, ph): return [(x, yc + 9 * np.sin((x - 116) / per * 2 * np.pi + ph)) for x in range(116, W + 7, 6)]
    t_, b_ = wave(zc - hb, 120, r.uniform(0, 6)), wave(zc + hb, 150, r.uniform(0, 6))
    put(ink, ss_layer(lambda dd, k: (dd.polygon([(x * k, y * k) for x, y in t_ + b_[::-1]], fill=c2 + (255,)), dd.line([(x * k, y * k) for x, y in t_], fill=WH + (255,), width=5 * k), dd.line([(x * k, y * k) for x, y in b_], fill=WH + (255,), width=5 * k)))); d = ImageDraw.Draw(ink)
    d.rounded_rectangle([ax - 3, ay - 3, ax + aw + 20, ay + ah + 20], 30, fill=dk); d.rounded_rectangle([ax - 12, ay - 12, ax + aw + 11, ay + ah + 11], 30, fill=WH); mask = Image.new('L', (aw, ah), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, aw - 1, ah - 1], 20, fill=255)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay), mask)
    def bouncy(text):
        ws = [f.getlength(ch) for ch in text]; sw_ = max(3, f.size // 11); Ht = int(f.size * 1.5) + 12; im = Image.new('RGBA', (int(sum(ws)) + sw_ * 2 + 40, Ht), (0, 0, 0, 0)); x = sw_ + 12; k = 0
        for ch, w_ in zip(text, ws):
            if ch != ' ':
                g = Image.new('RGBA', (int(w_) + sw_ * 2 + 20, Ht), (0, 0, 0, 0)); gd = ImageDraw.Draw(g); gd.text((g.width / 2 + 4, Ht / 2 + 5), ch, font=f, fill=dk + (255,), anchor='mm', stroke_width=sw_, stroke_fill=dk + (255,)); gd.text((g.width / 2, Ht / 2), ch, font=f, fill=(WH, c3)[k % 2] + (255,), anchor='mm', stroke_width=sw_, stroke_fill=dk + (255,))
                g = g.rotate(rb.uniform(-7, 7), resample=Image.BICUBIC); im.alpha_composite(g, (max(0, int(x - sw_ - 10)), 0)); k += 1; lift_ = rb.choice([0, 0, 1])
            x += w_
        return im
    lh = int(f.size * .94); y0_ = zc - 6 - (len(ls) - 1) * lh / 2
    LTk = logo_title(ink, st, 140, 580, zc - 4, max(46, 2 * hb - 26), WH, .3, False, .8)           # the real logo (white, hard shadow) on the wavy band when the cover prints one
    for i_, l in ([] if LTk else enumerate(ls)):
        bi = bouncy(l)
        if bi.width > 470: bi = bi.resize((470, int(bi.height * 470 / bi.width)), Image.LANCZOS)
        ink.paste(bi, (int(360 - bi.width / 2), int(y0_ + i_ * lh - bi.height / 2)), bi)
    d = ImageDraw.Draw(ink); s_t, _f2 = tagline(m, 380, 26, 14); fl = font('lilita', 18); tx_ = ''.join(ch if ord(ch) < 128 else '//' for ch in tagtxt(m, s_t, fl, 380, 2)); tw_ = swidth(tx_, fl, 2); py_ = zc + hb
    d.rounded_rectangle([360 - tw_ / 2 - 18, py_ - 15, 360 + tw_ / 2 + 18, py_ + 15], 15, fill=WH, outline=dk, width=3); spaced(d, (360, py_), tx_, fl, dk, 2, 'm')
    reg('text', (CN.GEO.face_x0 + 26, int(zc - hb - 12), W - 26, int(zc + hb + 18)))
    b = starburst(m.badge or (m.tags[0] if m.tags else 'FUN'), c3, 104, 14, 10); bc_ = corner_pick([(ax + aw - b.width / 2 - 4, ay + 8 + b.height / 2), (ax + 8 + b.width / 2, ay + 8 + b.height / 2), (ax + 8 + b.width / 2, ay + ah - 8 - b.height / 2)], (b.width, b.height), ax, ay, aw, ah); stamp(ink, b, (int(bc_[0] - b.width / 2), int(bc_[1] - b.height / 2)), 'burst', b)
    LAYOUT['box'] = (ax, ay, ax + aw, ay + ah); return ink
# ---------------------------------------------------------------- label library + families v2 (horror, obi)
# LAYOUT (filled by each family builder, read by the label pass) lives in engine/state.py

def emblem(kind, text, col, size=60):
    """procedural studio emblem (no real logos). returns RGBA"""
    S = size * 3; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2; r = S * .46; lw = max(3, S // 28); fc = col + (255,)
    if kind == 'ring': d.ellipse([c - r, c - r, c + r, c + r], outline=fc, width=lw); d.ellipse([c - r * .8, c - r * .8, c + r * .8, c + r * .8], outline=fc, width=max(1, lw // 3))
    elif kind == 'shield': d.polygon([(c - r * .85, c - r), (c + r * .85, c - r), (c + r * .85, c + r * .1), (c, c + r), (c - r * .85, c + r * .1)], outline=fc, width=lw)
    elif kind == 'hex': d.polygon([(c + r * np.cos(np.pi / 3 * i + np.pi / 6), c + r * np.sin(np.pi / 3 * i + np.pi / 6)) for i in range(6)], outline=fc, width=lw)
    elif kind == 'star':
        d.ellipse([c - r, c - r, c + r, c + r], outline=fc, width=lw)
        pts = [(c + (r * .78 if i % 2 == 0 else r * .34) * np.cos(np.pi * i / 5 - np.pi / 2), c + (r * .78 if i % 2 == 0 else r * .34) * np.sin(np.pi * i / 5 - np.pi / 2)) for i in range(10)]; d.polygon(pts, outline=fc, width=max(1, lw // 2))
    else:  # globe
        d.ellipse([c - r, c - r, c + r, c + r], outline=fc, width=lw)
        for k in (.45, .8): d.ellipse([c - r * k, c - r, c + r * k, c + r], outline=fc, width=max(1, lw // 2))
        for k in (-.5, 0, .5): d.line([c - r, c + r * k, c + r, c + r * k], fill=fc, width=max(1, lw // 2))
    if kind != 'globe': d.text((c, c + (r * .08 if kind == 'shield' else 0)), text, font=font('black', int(S * .22)), fill=fc, anchor='mm')
    return im.resize((size, size), Image.LANCZOS)

EMBLEMS = ('ring', 'shield', 'hex', 'star', 'globe')

def rating_box(text, size=52, col=None):
    """round 12 (owner): printed ON the cover like an ESRB mark, not stuck on: no black backing, just an outline box with the age and the descriptor in ink (`col`, the cover's own lettering colour), and a shorter box"""
    num = re.search(r'\d+', text); age = int(num.group(0)) if num else 0; sub = 'ALL AGES' if not age else 'MATURE' if age >= 17 else 'TEEN' if age >= 12 else 'EVERYONE'
    cr = tuple(col) + (255,) if col is not None else (236, 228, 206, 255); S = size * 3; hh = int(S * .94); im = Image.new('RGBA', (S, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im); w, h = im.size
    d.rectangle([0, 0, w - 1, h - 1], outline=cr, width=max(3, S // 26))
    f, _ = fit_font('black', text, w * .66, int(S * .44), 20); d.text((w / 2, h * .40), text, font=f, fill=cr, anchor='mm')
    d.line([w * .16, h * .70, w * .84, h * .70], fill=cr, width=max(2, S // 56)); d.text((w / 2, h * .85), sub, font=font('semi', int(S * .115)), fill=cr, anchor='mm')
    return im.resize((size, int(size * .94)), Image.LANCZOS)

def label_col(ink, rc, over=None):
    """ink colour for a printed symbol at rect rc: the cover's own lettering colour (LAYOUT['label_ink'] / `over`) when it reads on what is under it, else cream on a dark ground / near-black on a light one"""
    bg = LG.bg_luminance(ink, tuple(int(v_) for v_ in rc)); c = over if over is not None else LAYOUT.get('label_ink')
    if c is not None and abs(lum(c) - bg) >= .25: return tuple(int(v_) for v_ in c)
    return (240, 232, 210) if bg < .5 else (24, 22, 20)

def meld(im, ink, x, y, k=.2):
    """round 12 (owner: 'a very moderate to light percentage of tint, just enough to cut the harsh contrast'): a printed symbol takes a slice of the ground colour under it"""
    try:
        a = np.asarray(im.convert('RGBA'), np.float32); x, y = int(x), int(y); box = np.asarray(ink.crop((x, y, x + im.width, y + im.height)).convert('RGB'), np.float32)
        if box.shape[:2] != a.shape[:2]: return im
        g = cv2.GaussianBlur(box, (0, 0), 7); a[..., :3] = a[..., :3] * (1 - k) + g * k; return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')
    except Exception: return im

def with_halo(im, col, k=.55, r=3):
    """a soft halo in the opposite extreme under thin printed lettering / outline marks (rating box): legible on any busy art without a backing plate"""
    a = im.split()[3]; pad = r * 3; big = Image.new('L', (im.width + pad * 2, im.height + pad * 2), 0); big.paste(a, (pad, pad))
    h = big.filter(ImageFilter.MaxFilter(r * 2 + 1)).filter(ImageFilter.GaussianBlur(r * .8)).point(lambda v_: int(v_ * k))
    out = Image.new('RGBA', big.size, ((16, 14, 12) if lum(col) > .5 else (244, 238, 224)) + (0,)); out.putalpha(h); fg = Image.new('RGBA', big.size, (0, 0, 0, 0)); fg.paste(im, (pad, pad)); out.alpha_composite(fg); return out

def ribbon_colors(pal, dark):
    """(fill, text) for the corner ribbon taken from the cover's own accent, so it sits in the palette instead of a stock yellow / black; falls back to the stock pair for a grey cover"""
    h_, s_, v_ = (float(x) for x in cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([180., 255., 255.]))
    if s_ < .22: return ((244, 206, 52), (24, 22, 20)) if dark else ((22, 20, 18), (240, 232, 210))
    col = hsv_to_rgb(h_ * 360, min(max(s_, .5), .85), .86 if dark else .34)
    return col, ((24, 22, 20) if lum(col) > .35 else (244, 236, 214))

def new_ribbon(text, col, box, L=150, wd=26, txt=(24, 22, 20), ang=45):
    x0, y0, x1, y1 = box; im = Image.new('RGBA', (L, wd), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rectangle([0, 0, L, wd], fill=col + (255,))
    d.line([0, 2, L, 2], fill=txt + (255,), width=1); d.line([0, wd - 3, L, wd - 3], fill=txt + (255,), width=1)
    f, _ = fit_font('bebas', text, L * .8, 20, 10); spaced(d, (L / 2, wd / 2 + 1), text, f, txt + (255,), 2, 'm')
    return im.rotate(ang, expand=True, resample=Image.BICUBIC)

def score_stamp(score, col, size=74, ang=0, ground=None):
    """round review-score stamp: big number, small caption. col = print colour of the ring. round 12: upright by default, and the disc takes the cover's own ground (a dark disc on dark art, a cream one on a light cover) instead of a pasted black button"""
    num, _, lab = score.partition('|'); S = size * 3; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
    gl_ = None if ground is None else float(np.asarray(ground, np.float32) @ np.array([.299, .587, .114], np.float32) / 255.); light = gl_ is not None and gl_ > .55
    if light: cr = (28, 26, 24, 255); fill = tuple(int(.5 * 246 + .5 * g_) for g_ in ground) + (236,)
    else: cr = (240, 232, 210, 255); fill = ((18, 18, 20) if ground is None else tuple(int(.7 * 18 + .3 * g_) for g_ in ground)) + (232,)
    d.ellipse([2, 2, S - 3, S - 3], fill=fill); d.ellipse([S * .06, S * .06, S * .94, S * .94], outline=tuple(col) + (255,), width=S // 26); d.ellipse([S * .12, S * .12, S * .88, S * .88], outline=cr, width=max(2, S // 70))
    f, _ = fit_font('bebas', num, S * .56, int(S * .42), 20); d.text((c, c * .86), num, font=f, fill=cr, anchor='mm')
    for i, w_ in enumerate(lab.split()[:2]): d.text((c, c * 1.28 + i * S * .1), w_, font=font('semi', int(S * .1)), fill=tuple(col) + (255,), anchor='mm')
    im = im.resize((size, size), Image.LANCZOS)
    return im.rotate(ang, expand=True, resample=Image.BICUBIC) if ang else im

def _corners(w, h):
    """top-left positions of a w x h sticker in each corner / mid-edge of the visible art box, kept MARGIN px (~4%) off the panel edges"""
    x0, y0, x1, y1 = LAYOUT.get('_cbox') or LAYOUT['box']; ix0, ix1, iy0, iy1 = max(x0 + 10, FRONT0 + MARGIN), min(x1 - 10, W - MARGIN), max(y0 + 10, MARGIN), min(y1 - 10, H - MARGIN)
    return {'tl': (ix0, iy0), 'tr': (ix1 - w, iy0), 'bl': (ix0, iy1 - h), 'br': (ix1 - w, iy1 - h), 'tm': ((ix0 + ix1 - w) / 2, iy0), 'bm': ((ix0 + ix1 - w) / 2, iy1 - h), 'ml': (ix0, (iy0 + iy1 - h) / 2), 'mr': (ix1 - w, (iy0 + iy1 - h) / 2), 'ul': (ix0, iy0 + (iy1 - iy0 - h) * .3), 'ur': (ix1 - w, iy0 + (iy1 - iy0 - h) * .3), 'll': (ix0, iy0 + (iy1 - iy0 - h) * .7), 'lr': (ix1 - w, iy0 + (iy1 - iy0 - h) * .7)}

def slot(w, h, prefs, drop_at=.2, kind='sticker'):
    """round 7 (owner: stickers / badges / marks were all packed onto the little picture of an inset-window cover; the face and the picture are ONE unit): a family whose picture sits inside a card tries the corners of the WHOLE face first (a sticker may straddle the picture's frame, never more than 55 % of it on the picture), the picture's own corners second"""
    if LAYOUT.get('inset') and not LAYOUT.get('unit_off') and not LAYOUT.get('_slotting'):
        LAYOUT['_slotting'] = True; LAYOUT['_cbox'] = (FRONT0, 0, W, H)                                                  # (only the corner grid changes: the protected-box / subject maps stay keyed to the picture box)
        try: r_ = _slot_box(w, h, prefs, drop_at, kind)
        finally: LAYOUT['_cbox'] = None; LAYOUT['_slotting'] = False
        if r_ is not None: return r_
    return _slot_box(w, h, prefs, drop_at, kind)

def pic_stickers(win):
    """how many stickers / marks already printed sit mostly (> 30 %) on the picture window"""
    return sum(1 for n_, r_ in LAYOUT.get('rects', []) if (n_ in ('burst', 'tape', 'studio mark', 'rating box', 'emblem', 'score stamp') or n_.startswith('extra')) and _ov(r_, tuple(win)) > .3 * max(_area(r_), 1.))

SYMBOL_KINDS = ('rating box', 'score stamp', 'emblem', 'studio mark', 'burst')
def _clear_of_type(rect, lim=.06):
    """round 12: pixel check for a SYMBOL spot on the flat card (outside the picture): the pixels already printed there (labels run on the finished face, before the wear passes) must not carry small print / rules / barcode bars. Picture / full-bleed spots are exempt (art detail is the art; baked titles are the registry's job)"""
    ink = LAYOUT.get('_ink_ref'); box = LAYOUT.get('box')
    if ink is None or box is None: return True
    if _ov(rect, tuple(box)) > .3 * max(_area(rect), 1.): return True
    x0, y0, x1, y1 = (int(round(v_)) for v_ in rect); x0, y0, x1, y1 = max(x0 - 4, FRONT0), max(y0 - 4, 0), min(x1 + 4, W), min(y1 + 4, H)
    if x1 - x0 < 8 or y1 - y0 < 8: return True
    return corner_detail(ink, (x0, y0, x1, y1)) < lim

def _slot_box(w, h, prefs, drop_at=.2, kind='sticker'):
    """rect of a w x h sticker: the preferred corner (or explicit (x, y)) that buries the least face / baked title / printed element; None when even the best buries more than drop_at of itself"""
    cs = _corners(w, h); best = None; bx0, by0, bx1, by1 = LAYOUT.get('_cbox') or LAYOUT['box']; win_ = LAYOUT.get('pic') or LAYOUT.get('win')
    for rank, p_ in enumerate(prefs):
        x, y = cs[p_] if isinstance(p_, str) else p_; rect = (x, y, x + w, y + h)
        if LAYOUT.get('_slotting') and win_ is not None and _ov(rect, tuple(win_)) > .55 * max(_area(rect), 1.): continue
        if LAYOUT.get('inset') and win_ is not None and _ov(rect, tuple(win_)) > .3 * max(_area(rect), 1.) and pic_stickers(win_) >= 2: continue                 # an inset-window cover carries at most two stickers / marks ON the little picture: the rest take free card or are left off                 # (unit mode) mostly on the picture: that is what the picture's own corners are for
        if not isinstance(p_, str) and (x + w > min(bx1 - 10, W - MARGIN) or y + h > min(by1 - 10, H - MARGIN) or x < max(bx0 + 10, FRONT0 + MARGIN) or y < max(by0 + 10, MARGIN)): continue      # explicit spot would leave the margins
        if not PRINT.can_place(kind, rect, panel='face', physical=bool(LAYOUT.get('phys')), allow=('margin', 'cover', 'sticker', 'seam'))[0]: continue         # duplicate cap: a studio / rating / badge / emblem / score is printed once per cover
        if LAYOUT.get('phys') and any(it_.panel == 'face' and it_.kind in ('text', 'logo', 'label box') and _ov(rect, it_.box) > 0 for it_ in PRINT.items): continue      # round 12 (S9, Cuphead pixel art): a careless sticker job may cross the ART, never the printed title / credit line
        if kind in SYMBOL_KINDS and not _clear_of_type(rect): continue                # round 12 (owner, Sekiro gigposter): a symbol never lands on the card's own small print (ticket stub, barcode, credit line, header), whether or not the family registered that print
        pen = obstacle_pen(rect) + rank * .01; rk = pen + (.3 * subject_cov(rect) if kind not in ('studio mark', 'rating box', 'score stamp', 'emblem') else 0.)      # the preferred corner still wins unless it sits on the character; the DROP test below uses the plain penalty
        if best is None or rk < best[0]: best = (rk, rect, pen)
    return best[1] if best and best[2] < (drop_at if (LAYOUT.get('phys') and LAYOUT.get('sloppy')) else min(drop_at, .06)) else None             # a PRINTED sticker never buries a title / logo / baked title / face (<= 6 %); only the stuck-on tape may (sloppy covers)

def apply_film(out, n, seed, k=1.):
    """shrink-wrap over a never-opened copy. It is sold by its corners (tight, crinkled heat-shrink folds), the ridged heat-seal seam and a window-light glimmer (a broad sheen plus a narrow bright streak with star glints); the face stays almost clean: a few faint, short wrinkles at the edges only"""
    r = np.random.default_rng(seed + 977); sp = np.zeros((H, W), np.float32); sh = np.zeros((H, W), np.float32); ang = np.deg2rad(r.uniform(52, 70)); ca, sa = np.cos(ang), np.sin(ang)
    patch = .6 + .4 * n.lf(6, 96); proj = xx * ca + yy * sa; dmax = W * ca + H * sa
    sp += .11 * np.exp(-((proj - r.uniform(.25, .6) * dmax) / r.uniform(110, 170)) ** 2) * patch                       # broad sheen
    c1 = r.uniform(.3, .75) * dmax; w1 = r.uniform(9, 15); sp += .20 * np.exp(-((proj - c1) / w1) ** 2) * patch; sp += .09 * np.exp(-((proj - c1 - r.uniform(26, 40)) / (w1 * .55)) ** 2) * patch      # the glimmer streak + a thin echo
    for _ in range(int(r.integers(2, 4))):                                                                           # star glints sitting on the streak
        t_ = r.uniform(-500, 500); gx, gy = c1 * ca - t_ * sa, c1 * sa + t_ * ca
        if 12 < gx < W - 12 and 12 < gy < H - 12: ln_ = int(r.uniform(10, 22)); cv2.line(sp, (int(gx) - ln_, int(gy)), (int(gx) + ln_, int(gy)), .55, 1, cv2.LINE_AA); cv2.line(sp, (int(gx), int(gy) - ln_), (int(gx), int(gy) + ln_), .55, 1, cv2.LINE_AA)
    def wrinkle(x, y, th, ln, bend, a_=1.):
        pts = []; cx, cy = x, y
        for i in range(10): pts.append((cx, cy)); th += bend * r.normal(0, .12); cx += np.cos(th) * ln / 10; cy += np.sin(th) * ln / 10
        P = np.array(pts, np.int32).reshape(-1, 1, 2); cv2.polylines(sp, [P], False, float(r.uniform(.5, .8) * a_), 1, cv2.LINE_AA); cv2.polylines(sh, [P + np.array([[[2, 1]]], np.int32)], False, float(r.uniform(.45, .75) * a_), 1, cv2.LINE_AA)
    for _ in range(int(r.integers(3, 6))):                                                                           # a few faint, SHORT wrinkles, only at the very edges, running inward
        e = int(r.integers(0, 4)); x = r.uniform(0, W) if e < 2 else (r.uniform(0, 14) if e == 2 else W - r.uniform(0, 14)); y = (r.uniform(0, 14) if e == 0 else H - r.uniform(0, 14)) if e < 2 else r.uniform(0, H)
        th = np.arctan2((H / 2 - y), (W / 2 - x)) + r.normal(0, .3); wrinkle(x, y, th, r.uniform(22, 60), .8, .32)
    rl = np.zeros((H, W), np.float32)                                                                                # ridge layer: every crease also refracts the print beneath it
    def ridge(P, al, th_=2):
        pt_ = P.reshape(-1, 2); mg = th_ + 10; x0_, x1_ = max(int(pt_[:, 0].min()) - mg, 0), min(int(pt_[:, 0].max()) + mg + 1, W); y0_, y1_ = max(int(pt_[:, 1].min()) - mg, 0), min(int(pt_[:, 1].max()) + mg + 1, H)      # one crease only touches its own bounding box (+ the blur reach): work on that, not on the whole frame (280 full-frame passes per film was the render's biggest cost)
        if x1_ <= x0_ or y1_ <= y0_: return
        lyr = np.zeros((y1_ - y0_, x1_ - x0_), np.float32); cv2.polylines(lyr, [P - np.array([[[x0_, y0_]]], np.int32)], False, 1., th_, cv2.LINE_AA); np.maximum(rl[y0_:y1_, x0_:x1_], lyr * al, out=rl[y0_:y1_, x0_:x1_])
        sp[y0_:y1_, x0_:x1_] += al * .26 * blur(np.roll(lyr, -1, 0), .9); sh[y0_:y1_, x0_:x1_] += al * 1.0 * blur(np.roll(np.roll(lyr, 2, 0), 2, 1), 1.1)
    for cx_, cy_, sx_, sy_ in ((0, 0, 1, 1), (W - 1, 0, -1, 1), (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)):          # the corners are where a shrink-wrap shows: the film is pinched into a fan of narrow, ragged pleats that run in from the tip, plus a flat heat-fused ear
        R = r.uniform(34, 62); base = np.arctan2(sy_, sx_); npl = int(r.integers(5, 8))
        for i in range(npl):                                                                                         # a few broad soft pleats fanning off the tip (not a web: short, curved, nearly parallel)
            f = i / (npl - 1); th = base + (f - .5) * np.deg2rad(r.uniform(70, 100)) + r.normal(0, .05); ln = R * (1 - .45 * abs(f - .5) * 2) * r.uniform(.6, 1.); o = r.uniform(6, 30)
            x, y = cx_ + sx_ * (o if f < .5 else 4), cy_ + sy_ * (o if f >= .5 else 4); pts = []
            for j in range(10): pts.append((x, y)); th += r.normal(0, .05); x += np.cos(th) * ln / 9; y += np.sin(th) * ln / 9
            ridge(np.array(pts, np.int32).reshape(-1, 1, 2), r.uniform(.35, .65), int(r.integers(2, 4)))
        e1 = r.uniform(26, 40); tri = np.array([[cx_, cy_], [cx_ + sx_ * e1, cy_], [cx_, cy_ + sy_ * e1 * r.uniform(.8, 1.2)]], np.int32); tm = np.zeros((H, W), np.float32); cv2.fillConvexPoly(tm, tri, 1., cv2.LINE_AA)     # the flat heat-fused ear: a slightly milky triangle with a crisp fold edge
        sp += .045 * tm; cv2.line(sp, tuple(int(v_) for v_ in tri[1]), tuple(int(v_) for v_ in tri[2]), .2, 1, cv2.LINE_AA); sh += .25 * blur(np.roll(np.roll(tm, sy_ * 2, 0), sx_ * 2, 1) * (1 - tm), 1.2)
    mode = str(r.choice(['classic', 'rising', 'mixed', 'dusty'], p=[.22, .34, .30, .14]))                                  # roadmap V2 (Disco Elysium PS3 ref): the film RISES from a corner - a dense field of long, straight, hair-thin diagonal creases that catch the light, thickest at the source corner and thinning out across the picture. classic = the old tight pleats only; rising = the new field; mixed = both, lighter; dusty = a sparse field + milky haze + dust
    if mode != 'classic':
        corners_ = [(0, 0, 1, 1), (W - 1, 0, -1, 1), (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)]; src = [corners_[int(r.integers(0, 4))]]
        if mode == 'rising' and r.random() < .4: src.append(corners_[int(r.integers(0, 4))])
        dens_ = np.zeros((H, W), np.float32); ang_main = None
        def ribbon(x0, y0, th, ln, w, al, bend=.035):
            """one fold of the film seen as a LIGHT BAND (Disco Elysium ref v2): a soft-edged ribbon of variable width with a brighter core, tapering at both ends and fading unevenly along its length, a hair-thin fold shadow on its lower-right edge; it also bends the print under it a little. (v1 drew 1 px hairlines: they read as scratches)"""
            pts = [(x0, y0)]; cx2, cy2, t_ = x0, y0, th; m_ = 6
            for j in range(m_): t_ += r.normal(0, bend); cx2 += np.cos(t_) * ln / m_; cy2 += np.sin(t_) * ln / m_; pts.append((cx2, cy2))
            P_ = np.array(pts, np.float32); mg = int(w * 2.4 + 8); xa, xb = max(int(P_[:, 0].min()) - mg, 0), min(int(P_[:, 0].max()) + mg + 1, W); ya, yb = max(int(P_[:, 1].min()) - mg, 0), min(int(P_[:, 1].max()) + mg + 1, H)
            if xb <= xa or yb <= ya: return
            wide = np.zeros((yb - ya, xb - xa), np.float32); core = np.zeros_like(wide)
            for j in range(m_):
                tp = float(np.sin(np.pi * (j + .5) / m_)) ** .6; a_j = tp * (.55 + .45 * r.random()); p0 = (int(P_[j, 0] - xa), int(P_[j, 1] - ya)); p1 = (int(P_[j + 1, 0] - xa), int(P_[j + 1, 1] - ya))
                cv2.line(wide, p0, p1, float(a_j), max(1, int(round(w * tp ** .5))), cv2.LINE_AA); cv2.line(core, p0, p1, float(a_j), max(1, int(round(w * .28 * tp))), cv2.LINE_AA)
            wide = cv2.GaussianBlur(wide, (0, 0), max(.8, w * .4)); core = cv2.GaussianBlur(core, (0, 0), .85)
            sp[ya:yb, xa:xb] += (.62 * wide + .38 * core) * al; sh[ya:yb, xa:xb] += np.roll(np.roll(core, 2, 0), 2, 1) * al * .55 + np.roll(np.roll(wide, 3, 0), 3, 1) * al * .10
            np.maximum(rl[ya:yb, xa:xb], core * al * .5, out=rl[ya:yb, xa:xb])
        def bundle(x0, y0, th, d0, nb, wmax):
            """a few parallel folds side by side: widths mostly thin with the odd broad one, uneven gaps (the film is flat facets between fold lines)"""
            nx_, ny_ = -np.sin(th), np.cos(th); off = 0.
            for _ in range(nb):
                off += r.exponential(9.) + 2.; w = float(np.exp(r.uniform(np.log(2.), np.log(wmax)))); ln = r.uniform(70, 300) * (.5 + .8 * d0); sh_ = r.uniform(-.2, .2) * ln
                ribbon(x0 + nx_ * off + np.cos(th) * sh_, y0 + ny_ * off + np.sin(th) * sh_, th + r.normal(0, .018), ln, w, r.uniform(.16, .52) * (.4 + .6 * d0))
        for cx_, cy_, sx_, sy_ in src:                                                                                  # the folds are tension lines round the corner: they run PERPENDICULAR to the corner's diagonal (Disco Elysium: '/' at the bottom right, backslash at the top right), parallel to each other, densest at the tip
            Lf = r.uniform(210, 400); dm = np.exp(-np.hypot(xx - cx_, yy - cy_) / Lf); dens_ = np.maximum(dens_, dm); ang0 = np.arctan2(sy_, sx_) + np.pi / 2 + r.normal(0, .12); ang_main = ang0 if ang_main is None else ang_main
            nbund = int({'rising': r.uniform(9, 14), 'mixed': r.uniform(5, 8), 'dusty': r.uniform(2, 4)}[mode] * (.7 + .3 * k)); tries = 0
            while nbund > 0 and tries < 800:
                tries += 1; x0_, y0_ = r.uniform(0, W), r.uniform(0, H); d0 = float(dm[int(y0_), int(x0_)])
                if r.random() > d0 * .95 + .03: continue
                nbund -= 1; bundle(x0_, y0_, ang0 + r.normal(0, .04), d0, int(r.integers(2, 7)), 20 if mode != 'dusty' else 12)
            for _ in range(int(r.integers(5, 9))):                                                                      # the pinched tip: a fan of longer, brighter folds right at the corner where the film rises off the box
                x0_, y0_ = cx_ + sx_ * r.uniform(2, 120), cy_ + sy_ * r.uniform(2, 120); ribbon(x0_, y0_, ang0 + r.normal(0, .14), r.uniform(90, 260), float(np.exp(r.uniform(np.log(2.5), np.log(14)))), r.uniform(.3, .7))
            if mode == 'rising' and r.random() < .6:                                                                    # one or two broad flat facets: wide, faint, soft-edged panels of the film catching the window
                for _ in range(int(r.integers(1, 3))):
                    x0_, y0_ = r.uniform(0, W), r.uniform(0, H); ribbon(x0_, y0_, ang0 + r.normal(0, .05), r.uniform(220, 480), r.uniform(28, 60), r.uniform(.07, .14) * float(dm[int(y0_), int(x0_)] + .4))
        if ang_main is not None:                                                                                        # brushed streaks: the film's fine, soft, parallel grain along the fold direction, strongest where the folds are dense
            D2 = int(np.hypot(W, H) / 2) + 8; nz = r.standard_normal((D2, D2)).astype(np.float32); nz = cv2.GaussianBlur(nz, (0, 0), sigmaX=r.uniform(14, 26), sigmaY=r.uniform(.8, 1.5)); nz /= float(nz.std()) + 1e-6
            rot_ = cv2.warpAffine(nz, cv2.getRotationMatrix2D((D2 / 2, D2 / 2), -float(np.degrees(ang_main)), 1.), (D2, D2), flags=cv2.INTER_LINEAR); ox_, oy_ = (D2 - W // 2) // 2, (D2 - H // 2) // 2
            stk = cv2.resize(rot_[oy_:oy_ + H // 2, ox_:ox_ + W // 2], (W, H), interpolation=cv2.INTER_LINEAR); sp += np.clip(stk - .55, 0, None) * .05 * dens_ * (1. if mode != 'dusty' else .6); sh += np.clip(-stk - .9, 0, None) * .03 * dens_
        sp += dens_ * (.075 if mode == 'dusty' else .03) * (.6 + .4 * n.lf(5, 931))                                      # a milky haze where the film lies in tight folds
    for e in range(4):                                                                                               # tiny edge crinkles: the film puckers where it folds over the box edge (short ticks across the edge, in clusters)
        for _ in range(int(r.integers(2, 4))):
            c0 = r.uniform(.08, .92) * (W if e < 2 else H); span = r.uniform(50, 150); step = r.uniform(2.2, 4.2); t = c0
            while t < c0 + span:
                l_ = r.uniform(4, 11) * (.5 + .5 * np.sin((t - c0) / span * np.pi)); t += step * r.uniform(.6, 1.5); o = r.uniform(0, 3); a_ = r.uniform(.1, .26) * (.4 + .6 * np.sin((t - c0) / span * np.pi))
                if e == 0: p0, p1 = (t, o), (t + r.normal(0, 1.5), o + l_)
                elif e == 1: p0, p1 = (t, H - 1 - o), (t + r.normal(0, 1.5), H - 1 - o - l_)
                elif e == 2: p0, p1 = (o, t), (o + l_, t + r.normal(0, 1.5))
                else: p0, p1 = (W - 1 - o, t), (W - 1 - o - l_, t + r.normal(0, 1.5))
                if not (0 <= p0[0] < W and 0 <= p0[1] < H): continue
                ridge(np.array([p0, p1], np.int32).reshape(-1, 1, 2), a_, 1)
    if r.random() < .5: band = (xx > W - 15) & (xx < W - 4); sp += band * .16 * (.5 + .5 * np.sin(yy * 1.9)); sh += band * .24 * (xx > W - 6)         # heat-seal seam (open end of the film)
    else: band = (yy < 14) & (yy > 4); sp += band * .16 * (.5 + .5 * np.sin(xx * 1.9)); sh += band * .24 * (yy < 6)
    rb_ = blur(rl, 1.4); gy_, gx_ = np.gradient(rb_); out = cv2.remap(np.ascontiguousarray(out, np.float32), (xx - 20 * k * gx_).astype(np.float32), (yy - 20 * k * gy_).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)       # the creases bend the print beneath them (refraction)
    sp = blur(sp, .6) + (n.hf(95, .5) > .995) * .3 * (.5 + .5 * n.hf(97, .5)); sh = blur(sh, .6)                      # + a little dust
    return np.clip(out * (1 - .26 * np.clip(sh, 0, 1)[..., None] * k) * (1 - .02 * k) + 255 * np.clip(sp, 0, 1)[..., None] * k + 5 * k, 0, 255)

FADE_LIFT = np.array([.40, .37, .33], np.float32); FADE_WARM = np.array([.09, .02, -.25], np.float32)      # lift: pale, only mildly warm (a faded black is a warm grey, not brown); drift: a uniform warm cast on every ink
FADE_BASE, FADE_SLOPE, FADE_KEEP = .50, .22, .50     # sun-fade field: base + a gentle slope towards the spine (no step), and how much detail (lettering, picture) shields from it
FADE_COOL_KEEP = .8      # how much of the warm drift a cool (blue > red) ink is spared, 0..1
FADE_CAP = FS.values('fade_cap')      # sun-fade scale per family: a black sleeve goes brown fast (owner 2026-11-05), the dot grid mildly

def composite_over_film(out, lay):
    """an RGBA sticker layer (output size) laid on top of the shrink-wrap: it casts a short soft shadow on the plastic and keeps no glare of its own"""
    a = np.asarray(lay.split()[3], np.float32) / 255; rgb = np.asarray(lay.convert('RGB'), np.float32); shd = blur(np.roll(np.roll(a, 5, 0), 3, 1), 3.2) * .5
    out = out * (1 - shd[..., None]); return out * (1 - a[..., None]) + rgb * a[..., None]

def apply_labels(ink, m, st, pal):
    if not st.labels or 'box' not in LAYOUT: return
    LAYOUT['_ink_ref'] = ink
    try: _apply_labels(ink, m, st, pal)
    finally: LAYOUT.pop('_ink_ref', None)

def _apply_labels(ink, m, st, pal):
    x0, y0, x1, y1 = LAYOUT['box']; ac = pal['raw_accent']; acr = pal['accent']
    if st.family == 'bars': st = replace(st, labels=tuple(l for l in st.labels if l in ('rating', 'score', 'emblem'))[:2])             # bars already carry their own chips / badges in the foot: only small corner marks may ride on the picture
    if x1 - x0 < 340:                                                                                   # small picture window: big stickers would bury it
        st = replace(st, labels=tuple(l for l in st.labels if l in ('rating', 'score', 'emblem'))[:2])
    if 'burst' in st.labels and PRINT.once('badge'):                                                    # duplicate rules live in CN.DUP_RULES: a badge (burst XOR ribbon), studio, rating, emblem, score once per cover, spine included (replaces the hand-written DUP table)
        b = starburst(m.badge or (m.tags[0] if m.tags else 'NEW'), ac); rc = slot(b.width, b.height, ['tr', 'tl', 'br'], kind='burst')
        if rc: ink.paste(b, (int(rc[0]), int(rc[1])), b); reg('burst', rc)
    if 'new' in st.labels and LAYOUT.get('no_ribbon') and PRINT.once('badge'):                         # no true picture corner (arch / round window, full-bleed under a plate): the same message as a printed banner sticker instead of a corner ribbon
        try:
            import stickers as SK; bn = SK.banner_ribbon((m.badge.upper() if m.badge and 'burst' not in st.labels else 'NEW RELEASE'), col=ribbon_colors(pal, False)[0], seed=zlib.crc32(m.title.encode()) % 97); bn = bn.resize((200, max(8, int(bn.height * 200 / bn.width))), Image.LANCZOS)
            rc = slot(bn.width, bn.height, ['tl', 'tr', 'bl', 'br'], kind='burst')
            if rc: ink.paste(bn.convert('RGB'), (int(rc[0]), int(rc[1])), bn.split()[3]); reg('burst', rc)
        except Exception: pass
    if 'new' in st.labels and not LAYOUT.get('no_ribbon') and PRINT.once('badge'):
        bx0 = FRONT0 if x0 - FRONT0 <= 24 else x0; by0 = 0 if y0 <= 24 else y0; bx1 = W if x1 >= W - 24 else x1                       # the ribbon wraps the picture's REAL corner: flush with the spine seam and the top trim (the owner: 'never lined up with the spine')
        for side in ('tl', 'tr'):                                                                       # corner ribbon: whichever top corner is free
            probe = (bx0, by0, bx0 + 96, by0 + 96) if side == 'tl' else (bx1 - 96, by0, bx1, by0 + 96)
            try: rb_ = tuple(CN.ribbon_box(side, bx0, bx1, by0))
            except Exception: rb_ = probe
            if obstacle_pen(probe) < .3 and obstacle_pen(rb_) < .12 and not any(_ov(rb_, r_) > .05 * max(_area(r_), 1.) for r_, _w, _k in (prot_out() if FOCUS_ON else [])): break                                    # the band's REAL footprint must be clear too (Outer Wilds: the 96 px probe missed a baked title the ribbon then cut)
        else: side = None
        if side:
            cx = bx0 + 46 if side == 'tl' else bx1 - 46; dark = float(np.asarray(ink.crop((int(cx - 45), by0, int(cx + 45), by0 + 90)).convert('L'), np.float32).mean()) < 120      # ribbon contrasts with whatever it sits on
            r = new_ribbon(m.badge.upper() if m.badge and 'burst' not in st.labels else 'NEW RELEASE', ribbon_colors(pal, dark)[0], LAYOUT['box'], txt=ribbon_colors(pal, dark)[1], ang=45 if side == 'tl' else -45); lay = Image.new('RGBA', ink.size, (0, 0, 0, 0))
            lay.alpha_composite(r, (int(cx - r.width / 2), int(by0 + 46 - r.height / 2))); msk = Image.new('L', ink.size, 0); ImageDraw.Draw(msk).rectangle([bx0, by0, bx1, y1], fill=255)
            a_ = np.minimum(np.asarray(lay.split()[3]), np.asarray(msk)); lay.putalpha(Image.fromarray(a_)); ink.paste(lay, (0, 0), lay); reg('ribbon', CN.ribbon_box(side, bx0, bx1, by0))             # the registry gets the band's real footprint (the 96 px probe missed ~28 % of it)
    if 'tape' in st.labels and not (FOCUS.get('title') and st.family not in OWN_TITLE_FAMS):                  # (a baked title that stays on the art IS the title: a handwritten copy of it would print it twice) masking-tape strip with marker handwriting across a corner of the picture (home-recorded / rental feel)
        txt = (smart_title(m.title) if len(m.title) < 22 else smart_title(m.title.split(':')[0]))
        if st.family in OWN_TITLE_FAMS: txt = ['DO NOT ERASE!', 'Taped off TV', 'Rec. ' + str(m.year), 'Best of ' + str(m.year), 'Keep!', 'Watch first', (fit_dev_short(m.dev) if m.dev else 'Mine')][zlib.crc32((m.title + 'tp').encode()) % 7]      # the face already prints the title: a handwritten copy would be a second one
        f = font('hand', 30); tw = int(swidth(txt, f, 0)) + 44; tw = min(max(tw, 130), 250)
        T = Image.new('RGBA', (tw, 46), (0, 0, 0, 0)); td = ImageDraw.Draw(T); td.polygon([(2, 3), (tw - 5, 0), (tw, 12), (tw - 4, 24), (tw - 1, 40), (3, 46), (0, 30), (4, 14)], fill=(236, 228, 196, 232))
        td.text((tw / 2, 24), ell(txt, f, tw - 26, 0), font=f, fill=(34, 30, 140, 255), anchor='mm'); T = T.rotate(-5 + (zlib.crc32(m.title.encode()) % 11) - 5, expand=True, resample=Image.BICUBIC)
        c_ = _corners(T.width, T.height); LAYOUT['phys'] = True; rc = slot(T.width, T.height, [(c_['tl'][0], c_['tl'][1] + 16), (c_['tr'][0], c_['tr'][1] + 16), 'bl', 'br']); LAYOUT['phys'] = False
        if rc:
            tx, ty = int(rc[0]), int(rc[1])
            if PROFILES[st.profile].get('film', 0) > 0: ol = Image.new('RGBA', ink.size, (0, 0, 0, 0)); Tb = Image.new('RGBA', T.size, (236, 228, 196, 0)); Tb.putalpha(T.split()[3].point(lambda v_: int(v_ * .96))); ol.alpha_composite(Tb, (tx, ty)); ol.alpha_composite(T, (tx, ty)); LAYOUT['over_film'] = ol; reg('tape', rc)
            else: ink.paste(Image.new('RGB', T.size, (236, 228, 196)), (tx, ty), T.split()[3].point(lambda v_: int(v_ * .96))); ink.paste(T.convert('RGB'), (tx, ty), T.split()[3]); reg('tape', rc)
    gfx_studio = ASSETS.get('studio_logo') is not None or ASSETS.get('studio_avatar') is not None or studio_asset(m) is not None              # a real studio logo / avatar (id's mark ...) is a different print from the spine's typeset name: both may stay
    if 'studio' in st.labels and (PRINT.once('studio') or (gfx_studio and not any(it.kind == 'studio mark' for it in PRINT.items))):                # studio / publisher mark printed on the artwork's lower corner (real logo file when known, typeset wordmark otherwise)
        bgl = LG.bg_luminance(ink, (int(x0), int(y1 - 70), int(x0 + 150), int(y1 - 12))); col = (244, 238, 222) if bgl < .5 else (22, 20, 20); sm_ = studio_mark(m, col, 150, 44, bgl); rc = slot(sm_.width, sm_.height, ['bl', 'br'], kind='studio mark')
        if rc:
            sx, sy = int(rc[0]), int(rc[1]); sh_ = Image.new('L', (sm_.width + 20, sm_.height + 20), 0); sh_.paste(sm_.split()[3], (10, 10)); sh_ = sh_.filter(ImageFilter.GaussianBlur(4)).point(lambda v_: int(v_ * .5)); ink.paste(Image.new('RGB', sh_.size, (0, 0, 0) if bgl < .5 else (255, 255, 255)), (sx - 10, sy - 10), sh_)
            ink.paste(sm_.convert('RGB'), (sx, sy), sm_.split()[3]); reg('studio mark', rc)
    rrc = None                                                                                          # bottom row, left->right: rating, emblem.  bottom-right: score
    if 'rating' in st.labels and PRINT.once('rating'):
        b = rating_box(m.rating or 'ALL'); zr_ = LAYOUT.get('label_zone', {}).get('rating'); rrc = (zr_[0], min(zr_[1], H - 20 - b.height / 2) - b.height / 2, zr_[0] + b.width, min(zr_[1], H - 20 - b.height / 2) + b.height / 2) if zr_ else slot(b.width, b.height, ['bl', 'br', 'tl'], kind='rating box')      # a family may park its rating / score in a band of its own (paperback: the foot band) instead of on the picture
        if rrc: rcol_ = label_col(ink, rrc); b = with_halo(meld(rating_box(m.rating or 'ALL', 52, rcol_), ink, rrc[0], rrc[1], .10), rcol_); ink.paste(b, (int(rrc[0]) - 9, int(rrc[1]) - 9), b); reg('rating box', rrc)
    if 'emblem' in st.labels and not LAYOUT.get('label_zone') and PRINT.once('emblem'):
        k = m.emblem or EMBLEMS[zlib.crc32((m.dev or m.title).encode()) % len(EMBLEMS)]
        if st.family == 'grid80' and k == 'ring': k = 'hex'                                             # grid80's spine already shows ring logos
        e = emblem(k, initials(m.dev or m.title), (240, 232, 210), 54)
        rc = slot(66, 66, ([(rrc[2] + 10, rrc[3] - 66)] if rrc else []) + ['bl', 'br', 'bm'], kind='emblem')
        if rc:
            ex, ey = int(rc[0]), int(rc[1]); disc = Image.new('L', (66, 66), 0); ImageDraw.Draw(disc).ellipse([0, 0, 65, 65], fill=215); ink.paste(Image.new('RGB', (66, 66), (18, 18, 20)), (ex, ey), disc); ink.paste(e.convert('RGB'), (ex + 6, ey + 6), e); reg('emblem', rc)
    if 'score' in st.labels and m.score and PRINT.once('score'):
        cant_ = (8 if zlib.crc32(m.title.encode()) % 3 == 0 else -6) if st.family in ROUGH_FAMS and zlib.crc32((m.title + 'sc').encode()) % 4 == 0 else 0                                    # round 12 (owner): only rough, busy covers wear it crooked
        b = score_stamp(m.score, ac, ang=cant_); zs_ = LAYOUT.get('label_zone', {}).get('score'); rc = (zs_[0] - b.width, min(zs_[1], H - 20 - b.height / 2) - b.height / 2, zs_[0], min(zs_[1], H - 20 - b.height / 2) + b.height / 2) if zs_ else slot(b.width, b.height, ['br', 'bl', 'tr'], kind='score stamp')
        if rc:
            lc_ = LAYOUT['label_ink'] if LAYOUT.get('label_ink') is not None else label_col(ink, rc, ac); g_ = np.asarray(ink.crop(tuple(int(v_) for v_ in rc)).convert('RGB'), np.float32).reshape(-1, 3).mean(0) if rc[2] > rc[0] and rc[3] > rc[1] else None
            b = meld(score_stamp(m.score, tuple(int(v_) for v_ in lc_), ang=cant_, ground=g_), ink, rc[0], rc[1], .16); ink.paste(b, (int(rc[0]), int(rc[1])), b); reg('score stamp', rc)

MELD_K = {'diamond': .24, 'seal': .16, 'holo': .1, 'laurel': .14, 'hifi': .14, 'vhsbox': .12, 'ntsc': .14, 'tile': .18, 'globe': .14, 'gridbadge': .18, 'stamp': .1, 'price': .08, 'lowprice': .08}      # how much ground colour each printed sticker takes
ROUGH_FAMS = FS.flag_set('rough')      # families that may carry a crooked score stamp
EXTRA_W = {'vhsbox': 76, 'credits': 330, 'price': 96, 'seal': 84, 'holo': 82, 'laurel': 118, 'barcode': 98, 'hifi': 74, 'strip': 150, 'stamp': 150, 'banner': 150, 'diamond': 78, 'ntsc': 66, 'lowprice': 108, 'tagband': 340, 'tile': 70, 'globe': 88, 'gridbadge': 104}
FACE_BASE = FS.values('face_base')      # round 6: per-family multiplier on the number of face stickers at a given busy (free space / what looks good); 1 = the general default
EXTRA_PHYS = {'price', 'holo', 'barcode', 'strip', 'lowprice', 'seal'}                       # stuck-on stickers (ride above the plastic on a wrapped copy); the rest are printed on the card
EXTRA_PREF = {'vhsbox': ['bl', 'br'], 'credits': ['bm'], 'price': ['tr', 'tl', 'br'], 'seal': ['tr', 'tl'], 'holo': ['bl', 'br', 'tr'], 'laurel': ['bl', 'br', 'bm'], 'barcode': ['br', 'bl'], 'hifi': ['bl', 'br'], 'strip': ['tl', 'tr', 'bm'], 'stamp': ['tm', 'bm', 'tr'], 'banner': ['bm', 'tm'], 'diamond': ['tr', 'br', 'tl'], 'ntsc': ['tl', 'tr', 'bl'], 'lowprice': ['tr', 'tl'], 'tagband': ['bm', 'tm'], 'tile': ['tr', 'br', 'tl'], 'globe': ['bl', 'br', 'tl'], 'gridbadge': ['tr', 'bl', 'br']}
def corner_detail(ink, rc):
    """share of strong edge pixels under rect: high = art with its own small logo / text / fine drawing (a sticker would hide it)"""
    x0, y0, x1, y1 = [int(v_) for v_ in rc]; g = np.asarray(ink.crop((x0, y0, x1, y1)).convert('L'), np.float32)
    if g.size < 100: return 0.
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1); return float((np.hypot(gx, gy) > 140).mean())

def vhs_box(col):
    """the boxed VHS logo the fan covers print bottom-left of the face"""
    S = 4; im = Image.new('RGBA', (76 * S, 38 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rounded_rectangle([3 * S, 3 * S, 73 * S, 35 * S], 5 * S, outline=col + (255,), width=3 * S // 2); f, _ = fit_font('bebas', 'VHS', 52 * S, 28 * S, 10); d.text((38 * S, 20 * S), 'VHS', font=f, fill=col + (255,), anchor='mm')
    return im.resize((76, 38), Image.LANCZOS)

def credits_block(m, col):
    """a small condensed credits strip along the foot (real VHS sleeves: 'A ... PRODUCTION', rating, runtime)"""
    S = 3; lines = [t for t in (f"{an(m.dev or m.publisher)} {(m.dev or m.publisher).upper()} PRODUCTION" if (m.dev or m.publisher) else '', f"{(m.publisher or '').upper()} PRESENTS" if m.publisher and m.publisher != m.dev else '', f"RATED {m.rating.upper()}  ·  {m.year}" if m.rating and m.year else (m.year or '')) if t][:2] or ['HI-FI STEREO']
    f = font('semi', 12 * S); im = Image.new('RGBA', (330 * S, (len(lines) * 15 + 6) * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, t in enumerate(lines): spaced(d, (165 * S, (9 + i * 15) * S), ell(t, f, 320 * S, 2), f, col + (255,), 2, 'm')
    return im.resize((330, len(lines) * 15 + 6), Image.LANCZOS)

TAGBAND_LINES = ['BE KIND, REWIND', 'FIRST TIME ON VIDEO', 'NOW ON VIDEO', 'HI-FI STEREO', 'VIDEO CASSETTE']                                  # round 12 (de-slop): only lines a tape sleeve really carries; the invented hype ('THE ONE EVERYONE IS TALKING ABOUT', 'ONE LAST ADVENTURE', 'FROM THE HOME OF GREAT GAMES', 'PLAY IT LOUD' ...) is gone
def tagband(m, col, rr):
    """a slim tagline band across the foot (23% of the fan covers carry one): the store's slogan, else a tag list, else a stock line; dark strip, spaced caps, end ticks"""
    S = 3; txt = (m.slogan.upper() if m.slogan else '  *  '.join(t.upper() for t in m.tags[:3]) if rr.random() < .6 and m.tags else rr.choice(TAGBAND_LINES)); f, _ = fit_font('semi', txt, 300 * S, 15 * S, 9 * S, 3 * S)
    im = Image.new('RGBA', (340 * S, 26 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rectangle([0, 0, 340 * S, 26 * S], fill=(14, 12, 12, 215)); d.rectangle([0, 0, 340 * S, 2 * S], fill=col + (255,)); d.rectangle([0, 24 * S, 340 * S, 26 * S], fill=col + (255,))
    spaced(d, (170 * S, 13 * S), txt, f, col + (255,), 3 * S, 'm'); im = im.resize((340, 26), Image.LANCZOS); return im

def peak_hue_rgb(ink):
    """the most visible saturated hue of the printed cover (area x saturation x value weighted histogram), as an RGB colour"""
    hsv = cv2.cvtColor(np.asarray(ink.convert('RGB').resize((120, 180))), cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32); w = (hsv[:, 1] / 255) ** 1.2 * (hsv[:, 2] / 255) * (hsv[:, 1] > 60)
    h_ = np.bincount((hsv[:, 0] // 6).astype(int), weights=w, minlength=30); h_ = np.convolve(np.r_[h_[-1:], h_, h_[:1]], [1, 2, 1], 'valid'); pk = (int(np.argmax(h_)) + .5) * 6
    return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[pk, 200, 220]]]), cv2.COLOR_HSV2RGB)[0, 0])

def retint(im, accent, amount=1.):
    """rotate the saturated hues of an RGBA sticker toward the cover's accent hue (neutrals - black, white, grey, cream - stay), so a stock red / navy sticker sits in the cover's palette"""
    a = np.asarray(im.convert('RGBA')).copy(); hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32); w = (a[..., 3] > 60) & (hsv[..., 1] > 95) & (hsv[..., 2] > 50)
    if w.sum() < 30: return im
    ang = hsv[..., 0][w] * 2 * np.pi / 90; dom = (np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360) / 2          # dominant hue (opencv 0..180)
    cands = []
    for c_ in (accent if isinstance(accent, list) else [accent]):
        hh_ = cv2.cvtColor(np.uint8([[c_]]), cv2.COLOR_RGB2HSV)[0, 0]
        if hh_[1] > 70 and hh_[2] > 60: cands.append(float(hh_[0]))
    if not cands: return im
    near = min(cands, key=lambda t: abs((t - dom + 90) % 180 - 90))
    if abs((near - dom + 90) % 180 - 90) < 22: return im                                     # already in the cover's palette (an orange sticker on orange art): leave it alone
    dh = ((near - dom + 90) % 180 - 90) * amount
    hsv[..., 0] = np.where(w, (hsv[..., 0] + dh) % 180, hsv[..., 0]); a[..., :3] = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB); return Image.fromarray(a, 'RGBA')

def place_extras(ink, m, st, pal):
    """the busy-slider stickers (Scipts/stickers.py): each goes through slot() so it keeps off faces / titles / earlier prints, and through the registry's once-per-cover rule"""
    ex = list(dict.fromkeys(l for l in st.labels if l in EXTRA_W))
    if not ex or 'box' not in LAYOUT: return
    try: import stickers as SK
    except Exception: return
    x0, y0, x1, y1 = box0_ = LAYOUT['box']; boxes_ = [box0_]; fgr_ = LAYOUT.setdefault('face_groups', set()); gl0_ = len(LAYOUT.setdefault('glyphs', []))
    if x1 - x0 < 440 or y1 - y0 < .8 * H: boxes_ = [(CN.GEO.face_x0 + 6, 6, W - 6, H - 6), box0_]; ex = ex[:2 if (st.busy or 0.) < .8 else 3]         # round 6: an inset-window family tries the corners of the whole FACE first (flat card around the picture), the little picture second                # v3 (owner: every family carries the stickers; `busy` decides how many): an inset-window family takes up to two - slot() keeps them off its type
    if False: return                                    # an inlaid picture window (budget / bars / ribbon ...): extras would be squeezed onto the little picture - full-art covers only for now
    col_l = (244, 238, 222); film = PROFILES[st.profile].get('film', 0) > 0; ac = pal['raw_accent']; rr = random.Random(zlib.crc32(m.title.encode()) + 17)
    _g = np.asarray(ink.crop((int(x0), int(y0), int(x1), int(y1))).resize((48, 72)), np.float32).reshape(-1, 3); _gm = _g.mean(0); _gs = _g[_g.max(1) - _g.min(1) > 30]; _gm = _gs.mean(0) if len(_gs) > 200 else _gm; ground_dark = tuple(int(c * .40 + 6) for c in _gm)          # round 12: stickers with a fixed blue ground take a deep shade of THE COVER's own hue (a blue diamond on a purple Portal looked pasted on)
    for k in ex:
        if not PRINT.once('extra ' + k): continue
        fn = {'price': lambda: SK.price_sticker(rr.choice(['$3.99', '$4.99', '$9.99', '$14.99', '$19.99']), seed=rr.randint(0, 99)), 'seal': lambda: SK.gold_seal(rr.choice(['SPECIAL EDITION', "COLLECTOR'S", 'LIMITED']), seed=rr.randint(0, 99)), 'holo': lambda: SK.hologram_sticker(rr.choice(['OFFICIAL', 'GENUINE', 'LICENSED']), seed=rr.randint(0, 99)),
              'laurel': lambda: SK.laurel_badge(rr.choice(['GAME OF THE YEAR', "CRITICS' CHOICE", 'BEST SELLER']), (m.year if str(m.year).isdigit() else ''), col=(240, 232, 210), seed=rr.randint(0, 99)), 'barcode': lambda: SK.barcode_sticker(seed=rr.randint(0, 999)), 'hifi': lambda: SK.hifi_box(), 'strip': lambda: SK.rewind_strip(seed=rr.randint(0, 99)),
              'stamp': lambda: SK.promo_stamp(rr.choice(['PROMO COPY - NOT FOR RESALE', 'PREVIEW COPY', 'RENTAL ONLY']), col=rr.choice([(176, 40, 40), (40, 56, 130)]), seed=rr.randint(0, 99)), 'banner': lambda: SK.banner_ribbon(rr.choice(["COLLECTOR'S EDITION", 'LIMITED RUN', "DIRECTOR'S CUT"]), col=ac, seed=rr.randint(0, 99)), 'diamond': lambda: SK.diamond_badge('HQ', 'HIGH GRADE', col=ground_dark),
              'ntsc': lambda: SK.ntsc_corner('NTSC'), 'tile': lambda: SK.retro_tile(initials(m.title)[:1], seed=rr.randint(0, 99)), 'globe': lambda: SK.wire_globe(rr.choice(['VIDEO SYSTEM', 'HI-FI VIDEO', 'WORLD WIDE']), seed=rr.randint(0, 99)), 'gridbadge': lambda: SK.grid_badge(rr.choice(['HI-FI', 'STEREO', 'VIDEO']), rr.choice(['VIDEO SYSTEM', 'HIGH GRADE', 'PLAY BACK']), seed=rr.randint(0, 99)), 'lowprice': lambda: SK.new_lower_price(seed=rr.randint(0, 99))}.get(k)
        if k in ('vhsbox', 'credits', 'tagband'): fn = (lambda k=k: vhs_box(col_l) if k == 'vhsbox' else credits_block(m, col_l) if k == 'credits' else tagband(m, ac if lum(ac) > .25 else (236, 206, 90), rr))
        try: im = fn()
        except Exception: continue
        gname = None
        if k in ('vhsbox', 'hifi'):                                                                                 # roadmap V2: the pooled real logos stand in for the hand-drawn box, picked from a stream of their own (the other rolls stay put)
            rg = random.Random(zlib.crc32(m.title.encode()) + 29 + len(k)); pool_ = (('vhs_box', 76, .3), ('hifi_vhs_stereo', 54, .2), ('fmt_vhsc', 96, .06), ('fmt_hi8', 80, .03), (None, 0, .5)) if k == 'vhsbox' else (('dolby_box', 104, .26), ('dolby_modern', 96, .12), ('dolby_digital_stack', 100, .16), ('hifi_block', 52, .1), ('hifi_vhs_dolby', 60, .1), ('hifi_stack', 66, .14), ('hifi_stack_vhs', 58, .1), (None, 0, .26))
            gname, gw, _w = rg.choices(pool_, [p[2] for p in pool_])[0]
            if gname and (mark_groups(gname) & fgr_): gname, gw = next(((p[0], p[1]) for p in pool_ if p[0] and not (mark_groups(p[0]) & fgr_)), (None, 0))          # round 6 (owner): nothing repeats on the face - a second Hi-Fi / VHS / Dolby becomes another mark
            if gname and glyph_mask(gname) is not None: im = glyph_mark(gname, col_l, w=gw)
            else: gname = None
            kg_ = mark_groups(gname) if gname else {'vhs' if k == 'vhsbox' else 'hifi'}
            if kg_ & fgr_: continue
        if k in ('price', 'lowprice', 'diamond', 'stamp', 'globe', 'gridbadge') and ac is not None and lum(ac) > .02 and max(ac) - min(ac) > 40 and rr.random() < .8: im = retint(im, [peak_hue_rgb(ink)])       # a stock red / navy / orange sticker takes the cover's accent hue
        w_ = EXTRA_W[k]
        if not gname: im = im.resize((w_, max(8, int(im.height * w_ / im.width))), Image.LANCZOS)
        phys = k in EXTRA_PHYS
        if phys: LAYOUT['phys'] = True
        rc = None; used = [r_ for n_, r_ in LAYOUT.get('rects', []) if n_ in ('ribbon', 'burst', 'tape', 'rental', 'rating box', 'emblem', 'score stamp', 'logo') or n_.startswith('extra')]
        for sj_ in (.22, 2.):                                                                                      # first corner that is free, not crowded by another label, not sitting on in-art detail and (first pass) not on the character; the second pass accepts the character
            for bx_, pref in [(b_, p_) for b_ in boxes_ for p_ in EXTRA_PREF[k] + (['mr', 'ml', 'ur', 'ul', 'lr', 'll'] if sj_ < 1 and im.width <= 160 and k in EXTRA_PHYS else [])]:      # round 6: corners taken -> a STUCK-ON sticker (price, barcode, seal ...) may sit on a side edge, never on the character; printed marks keep to the corners
                LAYOUT['_cbox'] = bx_; LAYOUT['unit_off'] = True; rc0 = slot(im.width, im.height, [pref], kind='extra ' + k, drop_at=.12); LAYOUT['unit_off'] = False; LAYOUT['_cbox'] = None
                if rc0 and not any(_ov((rc0[0] - 12, rc0[1] - 12, rc0[2] + 12, rc0[3] + 12), u) > 0 for u in used) and corner_detail(ink, rc0) < (.16 if bx_ is box0_ else .07) and (bx_ is box0_ or _ov(rc0, tuple(LAYOUT.get('win', box0_))) <= .55 * _area(rc0)) and subject_cov(rc0) < sj_: rc = rc0; break
            if rc: break
        LAYOUT['phys'] = False; LAYOUT['box'] = box0_
        if not rc: continue
        x, y = int(rc[0]), int(rc[1])
        if gname:                                                                                                   # a pooled logo is one ink: cream on a dark patch, near-black on a light one (+ a faint halo when the patch is mid-tone)
            lp_ = float(np.asarray(ink.crop((x, y, x + im.width, y + im.height)).convert('L'), np.float32).mean()) / 255; im = glyph_mark(gname, (24, 20, 20) if lp_ > .5 else (246, 240, 224), w=im.width)
        if k in ('laurel', 'credits') or (k == 'vhsbox' and not gname):                                           # round 6 (placement critique): cream one-ink prints vanished on a cream card - near-black there
            gl_ = np.asarray(ink.crop((x, y, x + im.width, y + im.height)).convert('L'), np.float32) / 255; am_ = np.asarray(im.split()[3], np.float32) > 40; under_ = gl_[am_] if am_.any() else gl_.ravel()          # round 9: judge by the pixels the lettering really covers, not the box mean (Celeste's credit line sat half on pale blotches, half on dark green)
            cs_ = [(float((np.abs(under_ - lc_) > .32).mean()), c_) for lc_, c_ in ((.1, (30, 26, 24)), (.93, (244, 238, 222)))]; best_ = max(cs_, key=lambda t_: t_[0])
            im = Image.merge('RGBA', (*[Image.new('L', im.size, c_) for c_ in best_[1]], im.split()[3]))
            if best_[0] < .75:                                                                                      # neither ink reads everywhere: a thin contrasting keyline
                ha_ = im.split()[3].filter(ImageFilter.MaxFilter(3)); hl_ = Image.new('RGBA', im.size, ((244, 238, 222) if best_[1][0] < 100 else (30, 26, 24)) + (0,)); hl_.putalpha(ha_.point(lambda v_: int(v_ * .85))); hl_.alpha_composite(im); im = hl_
        a_ = im.split()[3]
        if film and phys:
            ol = LAYOUT.get('over_film') or Image.new('RGBA', ink.size, (0, 0, 0, 0)); ol.alpha_composite(im, (x, y)); LAYOUT['over_film'] = ol
        else:
            if phys: sh_ = Image.new('L', (im.width + 12, im.height + 12), 0); sh_.paste(a_, (6, 6)); sh_ = sh_.filter(ImageFilter.GaussianBlur(1.6)).point(lambda v_: int(v_ * .38)); ink.paste(Image.new('RGB', sh_.size, (0, 0, 0)), (x - 6 + 1, y - 6 + 2), sh_)
            if k in MELD_K: im = meld(im.convert('RGBA'), ink, x, y, MELD_K[k]); a_ = im.split()[3] if a_.size == im.size and a_.getextrema()[1] > 0 and k not in ('barcode',) else a_             # round 12 (owner): printed symbols take a light slice of the ground colour under them
            ink.paste(im.convert('RGB'), (x, y), a_)
        reg('extra ' + k, rc); fgr_ |= kg_ if k in ('vhsbox', 'hifi') else set()
    LAYOUT['face_glyphs'] = LAYOUT['glyphs'][gl0_:]; del LAYOUT['glyphs'][gl0_:]

def wide_art(art, w, h, n, seed):
    """a wide picture (un-letterboxed header image) in a tall window: shown at full width in the middle, the rest is depth-of-field haze grown from its own edges (like Steam's own blurred bars, but graded)"""
    a = art.resize((w, max(1, round(w * art.height / art.width))), Image.LANCZOS); A = np.asarray(a, np.float32) / 255; room = h - A.shape[0]
    if room > 0: top = int(room * .46); A = extend_art(A, top, room - top, seed, ('soft', 'soft'))
    return ink_treat(A[:h], n)

def is_wide(art): return art.height < .8 * art.width

def fit_extend_raw(art, sw, sh_max, seed, max_ext=None):
    """scale to width sw; invent rows (critic-chosen mode per edge) up to MAX_EXT to reach sh_max, else crop bottom-biased. returns UNTREATED float array (sh<=sh_max, sw, 3)"""
    a = art.resize((sw, round(sw * art.height / art.width)), Image.LANCZOS); A = np.asarray(a, np.float32) / 255; ah = A.shape[0]; k = sw / art.width; pr = focus_prot(art); ty = 0
    if ah > sh_max:
        et, eb = edge_energy(A, True), edge_energy(A, False); off = int((ah - sh_max) * np.clip((1 / (et + 2)) / (1 / (et + 2) + 1 / (eb + 2)), .05, .95))   # cut from the quieter edge ...
        if pr and FOCUS_ON:                                                                             # ... unless that slices a face / baked title
            def cost(o_): return abs(o_ - off) / max(ah - sh_max, 1) * .4 + sum(w_ * _cut((b[0] * k, b[1] * k, b[2] * k, b[3] * k), (0, o_, sw, o_ + sh_max)) for b, w_, _ in pr)
            off = min(sorted(set(range(0, ah - sh_max + 1, 2)) | {off}), key=cost)
        A = A[off:off + sh_max]; ty = -off
    elif ah < sh_max:
        room = min(sh_max - ah, int((max_ext or MAX_EXT) * ah)); et, eb = edge_energy(A, True), edge_energy(A, False); top = int(round(room * np.clip((1 / (et + 2)) / (1 / (et + 2) + 1 / (eb + 2)), .12, .88)))
        A = extend_art(A, top, room - top, seed, ('auto', 'auto')); ty = top
    note_map('fit', sw / sh_max, pr, s=k, ty=ty, sw=sw)
    return A

def fit_extend(art, sw, sh_max, n, seed, max_ext=None): return ink_treat(fit_extend_raw(art, sw, sh_max, seed, max_ext), n)

def blood(d, x0, x1, y0, rng, n_drips=9, col=(150, 10, 16)):
    """blood running down from the top edge (y0 should be the real edge). Round 10 (owner: 'looks like paint that dried running down a wall'): the mask is a THICKNESS field, not flat columns. Wet blood is dark and nearly black where it is thick and a clearer red toward its thin edges (translucent: the picture shows through), with a sharp specular glint along each rounded edge, a soft shadow on the picture, uneven stream widths with teardrop ends, hair-thin runs, merged pools under the top edge and spatter. Drawn 3x"""
    k = 3; Wd = int(x1 - x0); Hh = 200; im = d._image; yb = int(y0)
    M = np.zeros((Hh * k, Wd * k), np.uint8); xs = np.arange(Wd * k); ph1, ph2, ph3 = rng.uniform(0, 6.28, 3)
    band = (11 + 5 * np.sin(xs / (k * 11.) + ph1) + 3.5 * np.sin(xs / (k * 4.1) + ph2) + 2 * np.sin(xs / (k * 1.9) + ph3)) * k                  # the pooled edge under the sleeve's top
    for x in range(Wd * k): M[:int(band[x]), x] = 255
    def run(c, w, ln, drop):
        ys = np.linspace(0, ln, max(int(ln * k), 2)); nz = np.convolve(rng.normal(0, 1, len(ys) + 40), np.ones(25) / 25, 'same')[20:-20] * 3.2
        wv = np.clip(w * (1 - .32 * (ys / ln) ** .9) * (1 + nz * .5), w * .45, w * 1.5); cx = c + rng.uniform(-.06, .06) * ys + 1.0 * np.sin(ys / 17. + c) + np.cumsum(rng.normal(0, .03, len(ys)))
        for yv, cx_, ww in zip(ys, cx, wv): cv2.circle(M, (int(cx_ * k), int((yv + 8) * k)), max(1, int(ww * k / 2)), 255, -1)
        if drop:                                                                                                                  # teardrop at the end: heavier, longer than wide
            bw = w * .72 + 1.2; cv2.ellipse(M, (int(cx[-1] * k), int((ys[-1] + 8 + bw * .55) * k)), (int(bw * k * .8), int(bw * k * 1.25)), 0, 0, 360, 255, -1)
    cols_ = sorted(rng.choice(np.arange(8, Wd - 8), size=min(n_drips, max(Wd // 14, 1)), replace=False).tolist())
    for c in cols_:
        run(c + rng.uniform(-3, 3), float(rng.uniform(4.5, 11)), float(rng.choice([rng.uniform(22, 55), rng.uniform(55, 120), rng.uniform(95, 165)], p=[.4, .4, .2])), rng.random() < .8)
    for _ in range(max(4, n_drips)):                                                                                              # hair-thin runs
        run(float(rng.uniform(4, Wd - 4)), float(rng.uniform(1.6, 3.0)), float(rng.uniform(18, 90)), rng.random() < .5)
    for _ in range(16):                                                                                                           # spatter: small ovals, some with a tail
        x, y, r = rng.uniform(4, Wd - 4), rng.uniform(24, 150), rng.uniform(.7, 2.6); a_ = rng.uniform(-30, 30)
        cv2.ellipse(M, (int(x * k), int(y * k)), (int(r * k), int(r * k * rng.uniform(.8, 1.5))), a_, 0, 360, 255, -1)
    M = cv2.GaussianBlur(M, (0, 0), .6 * k); Mf = np.asarray(Image.fromarray(M).resize((Wd, Hh), Image.LANCZOS), np.float32) / 255
    T = cv2.distanceTransform((Mf > .5).astype(np.uint8), cv2.DIST_L2, 3); T = cv2.GaussianBlur(T, (0, 0), .7)                      # thickness (px from the nearest edge)
    ht = cv2.GaussianBlur(np.minimum(T, 5.5), (0, 0), 1.1); gx = cv2.Sobel(ht, cv2.CV_32F, 1, 0) / 8; gy_ = cv2.Sobel(ht, cv2.CV_32F, 0, 1) / 8
    spec = np.clip(-(gx * .75 + gy_ * .65) * 2.4 - .22, 0, 1) ** 1.6 * (T > 1.7) * np.clip((T - 1.7) / 1.5, 0, 1)                                                    # light from the upper left: a glint on the rounded edges facing it
    core = np.clip(T / 4.5, 0, 1)[..., None]; edge_c = np.array((150, 14, 18), np.float32); core_c = np.array((78, 3, 7), np.float32) * (np.array(col, np.float32) / np.array((150, 10, 16), np.float32)) ** .35
    lay = edge_c * (1 - core) + core_c * core; lay = lay * (.94 + .12 * cv2.GaussianBlur(rng.random((Hh, Wd)).astype(np.float32), (0, 0), 2.2)[..., None])
    lay = lay + np.array((255, 205, 200), np.float32) * (spec * .6)[..., None]
    al = Mf * np.clip(.7 + .3 * np.clip(T / 2.4, 0, 1), 0, 1)                                                                      # thin edges let the picture through
    y1_ = min(Hh, im.height - yb); reg_ = np.asarray(im.crop((int(x0), yb, int(x1), yb + y1_)), np.float32)
    sh_ = np.roll(np.roll(cv2.GaussianBlur(Mf, (0, 0), 2.2), 3, 0), 2, 1)[:y1_, :, None] * .38; reg_ = reg_ * (1 - sh_)                # soft shadow cast on the picture
    mm = al[:y1_, :, None]; im.paste(Image.fromarray(np.clip(reg_ * (1 - mm) + lay[:y1_] * mm, 0, 255).astype(np.uint8)), (int(x0), yb))

def build_horror(art, m, st, pal, plan, n, seed):
    """horror: art at full height, crushed toward black/red, blood drips from the top, bottom-weighted Creepster title, typewriter tagline"""
    RED = (196, 26, 28); ink = Image.new('RGB', (W, H), BLACK); d = ImageDraw.Draw(ink); rg = np.random.default_rng(seed + 5)
    A = fit_extend(art, AX1 - AX0, 872, n, seed); h, w = A.shape[:2]
    g = A.mean(2, keepdims=True); A = g + (A - g) * .55; A = np.clip((A - .5) * 1.18 + .46, 0, 1) * np.array([1.0, .9, .88], np.float32)   # desaturate, harsher contrast, cold-red cast
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); vig = 1 - .62 * np.clip(np.hypot((xx_ - w / 2) / (w * .62), (yy_ - h * .45) / (h * .62)), 0, 1) ** 2.2
    bot = 1 - .88 * np.clip((yy_ - (h - 250)) / 250, 0, 1) ** 1.3; A = A * (vig * bot)[..., None]
    ink.paste(Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)), (AX0, 0)); blood(d, AX0, AX1, 0, rg)      # the art starts at the sleeve's top edge, and so does the blood (was 8 px lower, leaving a black strip)
    ls, f = wrap2(m.title.upper(), 'creep', 440, 92, 34, 2); lh = int(f.size * .95); ty = 790 - (len(ls) - 1) * lh / 2
    for i, l in enumerate(ls):
        for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (3, 3), (-3, 3)): d.text((360 + ox, ty + i * lh + oy), l, font=f, fill=(10, 0, 0), anchor='mm')
        d.text((360, ty + i * lh), l, font=f, fill=RED, anchor='mm')
    ft = font('type', 15); tl = tags_fit(m, ft, 450, 3, ' · ') if m.tags else 'HORROR'; spaced(d, (360, 868), tl, ft, (214, 206, 190), 3, 'm')
    # spine: black, blood title
    d.rectangle([111, 0, 114, H], fill=(40, 12, 12)); blood(d, 0, 110, 0, np.random.default_rng(seed + 9), 5)
    vspine_text(ink, m.title.upper(), 'creep', 72, 26, RED, 58, 470, 520, 2)
    d.rectangle([14, 822, 100, 876], outline=(214, 206, 190), width=2); spaced(d, (58, 838), 'WARNING', font('semi', 14), (214, 206, 190), 2, 'm'); spaced(d, (58, 860), str(m.year), font('semi', 18), RED, 2, 'm')
    LAYOUT['box'] = (AX0, 8, AX1, 700); return ink

def build_obi(art, m, st, pal, plan, n, seed):
    """obi: card, a coloured obi band carrying the title (vertical on the left or right, or a horizontal band across the top), art beside / under it, caption band underneath. Colour, side, card stock and seal are drawn per game"""
    import random as _r; r = _r.Random(seed * 53 + 9); orient = r.choices(['left', 'right', 'top'], [.42, .28, .30])[0]
    OBI = [hsv_to_rgb(8, .82, .74), hsv_to_rgb(8, .82, .74), tuple(int(c * .62) for c in pal['raw_accent']), (28, 44, 92), (24, 70, 58), (36, 34, 36), (150, 30, 52)][r.randrange(7)]
    bt = m.title
    if FOCUS.get('title'): bt = (m.dev or m.publisher or ' · '.join(m.tags[:2]) or str(m.year)).upper()                          # the picture already prints the title: the obi band carries the studio instead (no second / third 'OBLIVION')
    CARD = r.choice([(255, 255, 255), (250, 246, 236), (240, 238, 232)]); seal = r.choice(['ring', 'ring', 'hanko', 'none']); DK = (30, 28, 28); TXT = (250, 244, 232)
    ink = Image.new('RGB', (W, H), CARD); d = ImageDraw.Draw(ink); d.line([112, 0, 112, H], fill=DK, width=2)
    vspine_text(ink, m.title, 'bebas', 80, 28, DK, 56, 440, 560, 3)
    d.rectangle([30, 28, 84, 82], fill=OBI); d.text((57, 55), initials(m.title), font=font('black', 24), fill=TXT, anchor='mm'); LAYOUT['vhs_rect'] = (26, 96, 88, 134); spaced(d, (57, 112), 'VHS', font('semi', 16), DK, 3, 'm')
    spaced(d, (57, 856), str(m.year), font('bebas', 26), DK, 2, 'm'); spaced(d, (57, 880), 'HI-FI STEREO', font('med', 9), DK, 1, 'm')
    def mark(cx, cy):
        if seal == 'ring': d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], outline=TXT, width=2)
        elif seal == 'hanko': d.rectangle([cx - 13, cy - 13, cx + 13, cy + 13], fill=(196, 40, 36)); d.text((cx, cy), initials(m.title)[:1], font=font('black', 18), fill=TXT, anchor='mm')
    if orient == 'top':
        d.rectangle([122, 12, 594, 96], fill=OBI); d.line([122, 102, 594, 102], fill=OBI, width=2); f, _ = fit_font('bebas', bt, 400, 62, 26, 5); spaced(d, (370, 54), bt, f, TXT, 5, 'm'); mark(150, 54)
        A = fit_extend(art, 472, 620, n, seed); ax, ay = 122, 114; ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); ah = A.shape[0]; aw = 472; by = ay + ah + 22
    else:
        ox = 122 if orient == 'left' else 540; d.rectangle([ox, 0, ox + 54, H], fill=OBI); d.line([ox + 60 if orient == 'left' else ox - 6, 0, ox + 60 if orient == 'left' else ox - 6, H], fill=OBI, width=2)
        f, _ = fit_font('bebas', bt, 520, 52, 22, 5); vtext(ink, bt, f, TXT, ox + 27, 400, True, 5); mark(ox + 27, 53)
        aw = 404; ax = 190 if orient == 'left' else 126; ay = 12; A = fit_extend(art, aw, 730, n, seed, .55 if art.height * aw / art.width < 470 else None); ah = A.shape[0]                     # short art (wide / cropped key art): invent a bit more picture ...
        ay += max(0, (730 - ah - 118) * .42)                                                                                                       # ... and centre what is left, so the empty paper is not all at the foot
        ay = int(ay); ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); by = ay + ah + 22
    x1 = ax + aw; cx = (ax + x1) // 2
    d.line([ax, by, x1, by], fill=DK, width=2); d.line([ax, by + 5, x1, by + 5], fill=DK, width=1)
    s_, f2 = tagline(m, aw - 24, 30, 16); spaced(d, (cx, by + 38), s_, f2, DK, 3, "m"); ct, f3 = credit(m, aw - 24, 13, 9, 3); spaced(d, (cx, by + 66), ct, f3, (96, 92, 90), 3, 'm')
    barcode(d, x1 - 120, by + 80, 120, 26, DK, zlib.crc32(m.title.encode())); LAYOUT['box'] = (ax, ay, x1, ay + ah)
    if 850 - (by + 112) >= 100: LAYOUT['box'] = (ax, ay, x1, 858)                                                   # a big empty foot under the caption: the bottom stickers (rating, emblem) sit down there, not on the picture
    return ink

# ---------------------------------------------------------------- shared helpers for graphic families + the unified-wrap family
def ss_layer(fn, k=3):
    """draw anti-aliased vector shapes: fn(draw, k) paints on a (W*k, H*k) RGBA layer (multiply every coordinate by k); returns RGBA at 1x"""
    im = Image.new('RGBA', (W * k, H * k), (0, 0, 0, 0)); fn(ImageDraw.Draw(im), k); bb = im.getbbox(alpha_only=False)
    if bb is None: return Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = 4 * k; x0, y0, x1, y1 = max(0, bb[0] // k * k - m), max(0, bb[1] // k * k - m), min(W * k, -(-bb[2] // k) * k + m), min(H * k, -(-bb[3] // k) * k + m)           # resize only the drawn area (+ 4px of the 3px LANCZOS support): identical pixels, empty rest stays 0
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0)); out.paste(im.crop((x0, y0, x1, y1)).resize(((x1 - x0) // k, (y1 - y0) // k), Image.LANCZOS), (x0 // k, y0 // k)); return out

def put(ink, layer): ink.paste(layer, (0, 0), layer)

def fit_window(art, w, h, n, seed, strong=False):
    """art -> ink float array exactly (h,w,3). full art when the window is close to 2:3 (small extension / crop), else a saliency-panned crop. never warped."""
    hero = ASSETS.get('hero')
    if hero is not None and LAYOUT.get('own_title') and FOCUS_ON and FOCUS.get('title') and FOCUS.get('art') is art:                          # a baked title still sits on the capsule and this family prints its own: the title-free hero instead
        HA = hero_window(hero, w, h, seed)
        if hero_ok(HA): LAYOUT['hero_used'] = True; return ink_treat(HA, n)
    ah = w * art.height / art.width
    if .72 * h <= ah <= 1.3 * h or (.7 * h <= ah <= 1.3 * h and title_clip_risk(art, w, h)): A = fit_extend(art, w, h, n, seed)
    else:
        asp = w / h; crop = crop_window(art, 0, art.height, asp); A = ink_treat(np.asarray(crop.resize((w, h), Image.LANCZOS), np.float32) / 255, n)
    return A

def paste_arr(ink, A, x, y, mask=None): ink.paste(Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)), (int(x), int(y)), mask)

def text_shadow(ink, xy, text, f, fill, shadow=(0, 0, 0), blur_r=3, off=(1, 2), alpha=.55, anchor='mm', sp=0, vertical=False):
    """text with a soft drop shadow (legibility over pictures). vertical=True rotates the whole thing 90deg (reads top->bottom)."""
    L = Image.new('RGBA', (int(swidth(text, f, sp)) + 60, f.size + 60), (0, 0, 0, 0)); sh = Image.new('L', L.size, 0); c = (L.width / 2, L.height / 2)
    spaced(ImageDraw.Draw(sh), (c[0] + off[0], c[1] + off[1]), text, f, 255, sp, 'm'); sh = sh.filter(ImageFilter.GaussianBlur(blur_r))
    L.paste(Image.new('RGBA', L.size, shadow + (255,)), (0, 0), sh.point(lambda v: int(v * alpha))); spaced(ImageDraw.Draw(L), c, text, f, fill + (255,), sp, 'm')
    if vertical: L = L.rotate(-90, expand=True)
    if CN.canvas_scale(ink):
        sw_ = swidth(text, f, sp); g_ = CN.gate((xy[0] - f.size * .375, xy[1] - sw_ / 2, xy[0] + f.size * .375, xy[1] + sw_ / 2) if vertical else (xy[0] - sw_ / 2, xy[1] - f.size * .5, xy[0] + sw_ / 2, xy[1] + f.size * .5), text, size=f.size)
        if g_ is None: return
        xy = (xy[0] + g_[0], xy[1] + g_[1])
    ink.paste(L, (int(xy[0] - L.width / 2), int(xy[1] - L.height / 2)), L)

def frosted_spine(S, sigma, target=.30, gain=(.45, 1.7), n=None, seed=1, chroma=0.):
    """turn the art strip under the spine into a frosted-glass panel: blurred, pulled to a mid-dark tone so white type is always legible, soft vertical sheen"""
    S = cv2.GaussianBlur(S, (0, 0), sigma); L = float(S.mean()); g_ = float(np.clip(target / max(L, 1e-3), *gain)); S = S * g_
    if chroma and g_ < 1: gy_ = S.mean(2, keepdims=True); S = gy_ + (S - gy_) * (1 - chroma * (1 - g_)); hv_ = cv2.cvtColor(np.clip(S, 0, 1).astype(np.float32), cv2.COLOR_RGB2HSV); hh_ = hv_[..., 0]; hv_[..., 0] = hh_ - 24. * chroma * (1 - g_) * np.exp(-((hh_ - 62.) / 22.) ** 2); S = cv2.cvtColor(hv_, cv2.COLOR_HSV2RGB)                  # darkened yellow reads olive: its hue drifts back toward gold / ochre as it dims; round 10 (FrostLabel review): a bright saturated strip pulled down to the spine tone turns olive / khaki (Cyberpunk's acid yellow, Cuphead's gold); frost scatters light, so the darker pane carries less chroma
    h, w = S.shape[:2]; yy_ = np.linspace(0, 1, h)[:, None, None]; S = S * (.86 + .26 * np.exp(-((yy_ - .5) / .28) ** 2))      # brighter belt behind the title
    S = S * (.92 + .08 * np.linspace(1, .6, w)[None, :, None]); return np.clip(S, 0, 1)

def build_wrap(art, m, st, pal, plan, n, seed):
    """unified wrap (Dark Souls III After): the picture runs across the spine. overlay = art at full 600x900 scale, spine is a frosted blur of its own left edge
    (loses ~120px of art). extend = art scaled to the front panel and the picture is INVENTED leftwards under the spine (nothing lost, art ~20% smaller)."""
    if is_wide(art): art = Image.fromarray((np.clip(wide_art(art, W, H, n, seed), 0, 1) * 255).astype(np.uint8))      # a wide source (un-letterboxed header) becomes a full 2:3 picture first
    SPW = CN.GEO.spine_w; sal = np.asarray(art.convert('L').resize((60, 90)), np.float32); gx = cv2.GaussianBlur(np.abs(cv2.Sobel(sal, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(sal, cv2.CV_32F, 0, 1)), (0, 0), 2)
    left_share = float(gx[:, :12].sum() / (gx.sum() + 1e-6)); mode = st.wrap_mode or 'extend'          # overlay hides the left 120px of the picture: only on request (no reliable way to know a title / subject is not under it)
    if mode == 'overlay':
        full = ink_treat(fit_extend_raw(art, W, H, seed), n)
        spine = frosted_spine(full[:, :SPW + 40], 16, target=st.spine_tone)[:, :SPW]
    else:
        front = fit_extend_raw(art, W - SPW, H, seed); left = XL.extend_side(front, SPW, seed + 5, 'left', 'auto'); full = ink_treat(np.concatenate([left, front], 1), n, gm=window_gmask(W - SPW, H), gm_pad=SPW)
        spine = frosted_spine(full[:, :SPW], 4, target=st.spine_tone)
    full = full.copy(); full[:, :SPW] = spine
    ink = Image.fromarray((np.clip(full, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    d.line([SPW - 1, 0, SPW - 1, H], fill=(14, 12, 10), width=2); d.line([SPW + 1, 0, SPW + 1, H], fill=(236, 230, 214), width=1)             # spine edge: dark seam + lit lip
    WH = (246, 242, 232); serif = st.serif if st.serif is not None else (zlib.crc32(m.title.encode()) % 2 == 0)
    pub = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', m.publisher or m.dev).upper().split(); half = (len(pub) + 1) // 2; lines = [' '.join(pub[:half]), ' '.join(pub[half:])] if len(pub) > 1 else [pub[0] if pub else '']
    fp, _ = fit_font('bebas', max(lines, key=len), CN.GEO.spine_label_w, 22, 11, 1)
    for i, ln in enumerate(l for l in lines if l): text_shadow(ink, (13 + swidth(ln, fp, 1) / 2, 26 + i * (fp.size + 2)), ln, fp, WH, blur_r=2, sp=1)
    key = 'serif' if serif else 'bebas'; ft, _ = fit_font(key, m.title, 600, 62 if serif else 84, 22); cx = 44 if m.subtitle else 58
    text_shadow(ink, (cx, 430), m.title, ft, WH, vertical=True, blur_r=4, off=(2, 1), alpha=.6)
    if m.subtitle: fs, _ = fit_font('med', m.subtitle, 380, 17, 10, 3); text_shadow(ink, (88, 430), m.subtitle, fs, WH, vertical=True, blur_r=2, sp=3)
    e = emblem(m.emblem or EMBLEMS[zlib.crc32((m.dev or m.title).encode()) % len(EMBLEMS)], initials(m.dev or m.title), WH, 64); stamp(ink, e, (58 - 32, 832), 'emblem', e, panel='spine')
    LAYOUT['box'] = (126, 8, 594, 892); return ink

# ---------------------------------------------------------------- graphic families (inspired by flat 80s/90s VHS sleeve templates): ribbon, bars, grid80, sunset
GROUNDS = {'cream': dict(bg=(234, 224, 192), ink=(12, 14, 20), soft=(120, 112, 92), line=(246, 240, 220)),
           'black': dict(bg=(8, 10, 14), ink=(236, 226, 196), soft=(150, 146, 136), line=(26, 28, 34)),
           'charcoal': dict(bg=(44, 44, 48), ink=(244, 234, 214), soft=(170, 164, 154), line=(54, 54, 58)),
           'paper': dict(bg=(244, 238, 222), ink=(20, 20, 24), soft=(128, 122, 108), line=(255, 252, 240))}
STRIPES = {'rainbow': [(84, 22, 170), (176, 34, 196), (244, 42, 72), (255, 112, 18), (255, 198, 12)],
           'muted': [(70, 82, 112), (82, 104, 154), (106, 126, 174), (144, 154, 144), (194, 184, 86), (230, 180, 46), (242, 124, 54), (242, 74, 94)],
           'sunset': [(250, 216, 142), (238, 134, 62), (178, 62, 52), (124, 22, 70)],
           'cool': [(20, 40, 110), (30, 90, 190), (40, 170, 220), (120, 226, 220), (240, 244, 230)]}
PAPER_CREAM = (250, 236, 214)

def hsv_hue(rgb): return float(cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0, 0, 0]) * 2

def stripe_set(name, pal):
    if name == 'art':
        h = hsv_hue(pal['raw_accent']); return [hsv_to_rgb((h + o) % 360, s_, v_) for o, s_, v_ in ((-26, .55, .98), (-13, .76, .96), (0, .88, .90), (13, .92, .74), (26, .86, .52))]          # round 7 (owner): hue-matched to the picture = ONE colour family stepped pale -> deep (it was a full rainbow centred on the hue, which matched nothing)
    return STRIPES[name]

def sunset_art_ramp(pal):
    """four sunset-stair stripes in the artwork's own hue: pale tint, light, mid, deep (the setting-sun order, same as STRIPES['sunset'] but taken from the art's accent)"""
    h = hsv_hue(pal['raw_accent']); return [hsv_to_rgb(h, .30, .98), hsv_to_rgb((h + 14) % 360, .70, .96), hsv_to_rgb((h - 6) % 360, .86, .72), hsv_to_rgb((h - 14) % 360, .92, .42)]

def ell(text, f, max_w, sp=0): return text if swidth(text, f, sp) <= max_w else ellipsize(text, f, max_w, sp)

def vhs_code(m):
    h = zlib.crc32((m.title + 'code').encode()); return ('E', 'T')[h % 2] + '-' + str((120, 160, 180, 240, 300)[(h >> 3) % 5])

def rings_logo(d, k, cx, cy, r, col, w=2.2):
    for dx in (-r * .95, 0, r * .95): d.ellipse([(cx + dx - r) * k, (cy - r) * k, (cx + dx + r) * k, (cy + r) * k], outline=col, width=int(w * k))

def boxed(d, k, box, col, w=2.2, fill=None, rad=5): d.rounded_rectangle([v * k for v in box], rad * k, outline=col, width=int(w * k), fill=fill)

def grid_bg(d, k, x0, y0, x1, y1, step, col, w=1):
    for x in range(int(x0), int(x1) + 1, step): d.line([x * k, y0 * k, x * k, y1 * k], fill=col, width=int(w * k))
    for y in range(int(y0), int(y1) + 1, step): d.line([x0 * k, y * k, x1 * k, y * k], fill=col, width=int(w * k))

def ribbon_corner(d, k, box, cols, sw, r, corner='bl'):
    """concentric rounded stripes around a panel on two sides (left+bottom or right+bottom); the other two sides run off-canvas"""
    x0, y0, x1, y1 = box; K = len(cols)
    for i, c in enumerate(cols):
        e = (K - i) * sw; rect = (x0 - e, y0 - 260, x1 + 260, y1 + e) if corner == 'bl' else (x0 - 260, y0 - 260, x1 + e, y1 + e)
        d.rounded_rectangle([v * k for v in rect], (r + e) * k, fill=c)

def tube(d, k, x0, x1, y_end, cols, sw):
    """vertical rounded 'tube' made of stripes (top of the spine): outermost first, ends in a semicircle at y_end"""
    for i, c in enumerate(cols):
        ins = i * sw; d.rounded_rectangle([(x0 + ins) * k, -80 * k, (x1 - ins) * k, (y_end - ins) * k], ((x1 - x0) / 2 - ins) * k, fill=c)

def split_title(d, x, y, text, f, c1, c2, sp=0):
    """one string in two colours (first half / second half), left aligned at x, vertical centre y"""
    cut = len(text) // 2; a, b = text[:cut], text[cut:]; wa = swidth(a, f, sp) + sp
    spaced(d, (x, y), a, f, c1, sp); spaced(d, (x + wa, y), b, f, c2, sp)

def vspine_text(ink, text, key, size_hi, size_lo, color, cx, cy, max_len, sp=0):
    lg = ASSETS.get('logo') if ASSETS.get('_lt') and LAYOUT.get('fam') not in SPINE_TYPESET_FAMS else None          # round 7 (owner, Doom Eternal): a family whose FACE prints a typeset title keeps a typeset spine title (the logo on the spine next to a lettered face was two different titles)
    if lg is not None and text.upper() == ASSETS.get('_title', ''):             # the real logo replaces the typeset spine title
        lg = LG.crisp(lg)
        sl, rot = LG.fit_spine(lg, max_len, min(92 if size_hi > 40 else 70, CN.GEO.spine_label_w)); n_pl = LG.PLATES[0]; sl = LG.recolor(sl, color) if ASSETS.get('_mono') and not LG.mixed(sl) else LG.spine_ready(sl, .08 if lum(color) > .4 else .9, color, ground=LG.bg_color(ink, (int(cx - 40), int(cy - max_len / 2), int(cx + 40), int(cy + max_len / 2))))
        stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, cy - sl.height / 2), 'spine logo', sl.split()[3], panel='spine'); LAYOUT['spine_logo_slab'] = LG.has_slab(sl); LAYOUT['spine_logo_plate'] = LG.PLATES[0] != n_pl; return                 # the spine logo is the spine's title: once, inside the 91 px label width
    f, _ = fit_font(key, text, max_len, size_hi, size_lo, sp); vtext(ink, text, f, color, cx, cy, True, sp)

def logo_title(ink, st, x_left, x_right, y_center, max_h, col, bg_lum, mir=False, shadow=0., center=False):
    """real logo instead of the typeset front title (graphic families). Returns True when drawn. center: on the middle of the span instead of its left / right edge"""
    lg = ASSETS.get('logo') if ASSETS.get('_lt') else None
    if lg is None: return False
    lgf = LG.fit_head(lg, x_right - x_left, max_h); lgf = LG.spine_ready(lgf, bg_lum, col); cx = (x_left + x_right) / 2 if center else ((x_right - lgf.width / 2) if mir else (x_left + lgf.width / 2))
    put_logo(ink, lgf, cx, y_center, shadow=shadow, blur=3, off=(2, 3)); return True

def paste_masked(ink, A, x, y, maskfn, k=3):
    """paste float art into a vector-shaped hole: maskfn(draw,k) draws white shape(s) on an L layer sized like the art"""
    h, w = A.shape[:2]; mk = Image.new('L', (w * k, h * k), 0); maskfn(ImageDraw.Draw(mk), k); mk = mk.resize((w, h), Image.LANCZOS); paste_arr(ink, A, x, y, mk)

def title_only_art(art, boxes):
    """is the capsule nothing but its baked title on a flat ground (the art outside the title boxes is almost uniform)?"""
    g = np.asarray(art.convert('L').resize((120, 180)), np.float32) / 255; m = np.ones_like(g, bool); sx, sy = 120 / art.width, 180 / art.height
    for b in boxes: m[max(0, int(b[1] * sy) - 2):int(b[3] * sy) + 3, max(0, int(b[0] * sx) - 2):int(b[2] * sx) + 3] = False
    return bool(m.sum() > 200 and float(g[m].std()) < .05)

def _title_free_pic(w, h, seed):
    """will window_art() use the title-free key art (not the capsule with its baked title) for a w x h window?"""
    hero = ASSETS.get('hero')
    if not (ASSETS.get('_lt') and hero is not None): return False
    try: return hero_ok(hero_window(hero, w, h, seed))
    except Exception: return False

def window_art(art, w, h, n, seed):
    """art -> (h,w,3) ink array: full art with invented rows when it nearly fits, saliency-panned crop otherwise"""
    hero = ASSETS.get('hero')
    if hero is not None and (ASSETS.get('_lt') or (LAYOUT.get('own_title') and FOCUS_ON and FOCUS.get('title') and FOCUS.get('art') is art)):            # the real logo (or the family's own typeset title) is printed: use the title-free key art so the name does not appear twice; a capsule whose baked title was NOT painted out counts too
        HA = hero_window(hero, w, h, seed)
        if hero_ok(HA): LAYOUT['hero_used'] = True; return ink_treat(HA, n)
    if is_wide(art): return wide_art(art, w, h, n, seed)
    ah = w * art.height / art.width
    if (.68 * h <= ah <= 1.3 * h and ah <= h * 1.16 + 30) or (.7 * h <= ah <= 1.3 * h and title_clip_risk(art, w, h)): return fit_extend(art, w, h, n, seed, .46)
    return ink_treat(np.asarray(crop_window(art, 0, art.height, w / h).resize((w, h), Image.LANCZOS), np.float32) / 255, n)

def code_chip(d, xy, text, fkey, size, fg, bg, pad=(12, 7), rad=7, outline=None):
    f = font(fkey, size); w = swidth(text, f, 1) + pad[0] * 2; h = size + pad[1] * 2; x, y = xy
    d.rounded_rectangle([x, y, x + w, y + h], rad, fill=bg, outline=outline, width=2 if outline else 0); d.text((x + w / 2, y + h / 2 + 1), text, font=f, fill=fg, anchor='mm'); return w, h

def barcode_v(d, x, y, h, w, col, seed):
    rg = np.random.default_rng(seed); cy = y
    bm_ = np.zeros((h + 1, w + 1), np.float32)
    while cy < y + h: bh = int(rg.integers(1, 4)); d.rectangle([x, cy, x + w, cy + bh - 1], fill=col); bm_[cy - y:cy - y + bh, :] = 1.; cy += bh + int(rg.integers(1, 4))
    mark_mask(x, y, bm_)
    PRINT.add('barcode', (x, y, x + w, y + h), panel='spine', tags=('barcode',))
                      # round 8 (owner): a spine mark landed against the bars barcode - it was never in the registry, so nothing kept clear of it

# ---------------------------------------------------------------- template chips (recording-time table, ULTRA COLOR, HQ) + seed sub-variants for the graphic families
def rec_mins(m): return int(re.sub(r'\D', '', m.runtime) or 120)

def rec_table(d, x, y, w, mins, fg, bg, kind='grid', title=True, fk='mont7'):
    """SP / LP / EP recording-time table (x,y = top-left, w wide, ~44 high). kind: grid (outlined cells) | pills (filled SP/LP/EP tabs over plain minutes)"""
    cw = w / 3; vals = [('SP', mins), ('LP', mins * 2), ('EP', mins * 3)]
    if title: spaced(d, (x + w / 2, y - 12), 'RECORDING TIME', font('mont7', 11), fg, 2, 'm')
    if kind == 'grid':
        d.rectangle([x, y, x + w, y + 44], outline=fg, width=2)
        for i, (lab, v_) in enumerate(vals):
            cx = x + cw * (i + .5)
            if i: d.line([x + cw * i, y, x + cw * i, y + 44], fill=fg, width=2)
            d.text((cx, y + 13), lab, font=font(fk, 13), fill=fg, anchor='mm'); fv_, _ = fit_font('mont5', f'{v_} MIN', cw - 10, 12, 8); d.text((cx, y + 31), f'{v_} MIN', font=fv_, fill=fg, anchor='mm')
    else:
        for i, (lab, v_) in enumerate(vals):
            cx = x + cw * (i + .5); d.rounded_rectangle([cx - cw * .38, y, cx + cw * .38, y + 22], 6, fill=fg); d.text((cx, y + 12), lab, font=font('mont9', 13), fill=bg, anchor='mm')
            d.text((cx, y + 35), f'{v_} min', font=font('mont5', 12), fill=fg, anchor='mm')

def ultra_chip(ink, x, y, w, h, cols, text='ULTRA COLOR', ink_col=(20, 18, 24)):
    """gradient chip (stripe colours left->right, soft) with dark condensed text"""
    g = np.zeros((h, w, 3), np.float32); cs = np.array(cols, np.float32); t = np.linspace(0, len(cs) - 1, w)
    for c in range(3): g[..., c] = np.interp(t, np.arange(len(cs)), cs[:, c])[None, :]
    mk = Image.new('L', (w * 3, h * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], 6 * 3, fill=255); mk = mk.resize((w, h), Image.LANCZOS)
    ink.paste(Image.fromarray(g.astype(np.uint8)), (int(x), int(y)), mk); d = ImageDraw.Draw(ink); f, _ = fit_font('mont9', text, w - 12, h - 8, 8, 1); spaced(d, (x + w / 2, y + h / 2 + 1), text, f, ink_col, 1, 'm')

def hq_chip(d, x, y, fg, bg, w=74, h=38):
    """HQ in notched-corner brackets + HIGH QUALITY caption"""
    d.rectangle([x, y, x + w, y + h], fill=bg, outline=fg, width=3)
    for cx_, cy_ in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)): d.rectangle([cx_ - 4, cy_ - 4, cx_ + 4, cy_ + 4], fill=bg)
    d.text((x + w / 2, y + h * .42), 'HQ', font=font('mont9', int(h * .62)), fill=fg, anchor='mm'); d.text((x + w / 2, y + h * .86), 'HIGH QUALITY', font=font('mont7', 8), fill=fg, anchor='mm')

def tail_row(ink, x0, x1, y, kind, fg, bg, mins, cols=None, seed=0):
    """bottom detail row used by several families. kind: table | pills | chips | badges"""
    d = ImageDraw.Draw(ink); w = x1 - x0
    if kind in ('table', 'pills'): rec_table(d, x0, y + 8, min(w, 250), mins, fg, bg, 'grid' if kind == 'table' else 'pills')
    elif kind == 'chips':
        ultra_chip(ink, int(x1 - 150 - 84), int(y + 8), 150, 30, cols or [(240, 120, 40), (240, 60, 100), (120, 60, 220)]); d = ImageDraw.Draw(ink); hq_chip(d, x1 - 74, y + 4, fg, bg)
    else:
        put(ink, ss_layer(lambda dd, k: (rings_logo(dd, k, x1 - 192, y + 22, 9, fg, 2), boxed(dd, k, (x1 - 150, y + 10, x1 - 108, y + 34), fg, 2.2), boxed(dd, k, (x1 - 100, y + 10, x1 - 58, y + 34), fg, 2.2)))); d = ImageDraw.Draw(ink)
        d.text((x1 - 129, y + 22), 'VHS', font=font('mont9', 13), fill=fg, anchor='mm'); d.text((x1 - 79, y + 22), 'HQ', font=font('mont9', 13), fill=fg, anchor='mm'); spaced(d, (x1 - 232, y + 22), 'HIGH', font('mont9', 10), fg, 1, 'm')

# ---- layout flags: every graphic family can be mirrored (title/art side swapped) and can run in 'full' mode (the picture dominates the whole sleeve)
def layout_flags(st, r, p_mirror=.38, p_full=.60):
    mir = _po(st.mirror, r.random() < p_mirror)
    full = (st.layout == 'full') if st.layout else (False if st.layout == 'frame' else r.random() < p_full)
    return bool(mir), bool(full)

def darken_rows(A, y0, y1, k0=1., k1=.4):
    """multiply rows y0..y1 of A by a gradient k0 -> k1 (legibility under overlaid type)"""
    A = A.copy(); y0, y1 = max(0, y0), min(A.shape[0], y1)
    if y1 > y0: A[y0:y1] *= np.linspace(k0, k1, y1 - y0)[:, None, None].astype(np.float32)
    return A

# ---- ribbon: concentric stripe ribbon curling round the picture panel (T-180 / E-340 sleeves). mirror = ribbon curls round the right side; full = tall panel, title printed ON the picture
def build_ribbon(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 31 + 7); gname = _po(st.ground, r.choice(['cream', 'cream', 'black', 'paper']), GROUNDS); G = GROUNDS[gname]; LAYOUT['ground'] = G['bg']
    cols = stripe_set(_po(st.stripes, r.choice(['rainbow', 'muted', 'art', 'sunset', 'cool'])), pal)
    K = len(cols); SW = r.choice([10, 12, 14]) if K <= 5 else r.choice([8, 9]); Y1 = r.choice([660, 700, 700, 730]); R = r.choice([30, 64, 64, 104])
    tube_kind = r.choice(['tube', 'tube', 'bands']); chip_side = r.choice(['l', 'r']); tail = r.choice(['badges', 'table', 'chips', 'pills']); mir, full = layout_flags(st, r)
    X0, X1 = (126, 600 - K * SW - 6) if mir else (119 + K * SW + 6, 600)
    if full: Y1 = r.choice([790, 812]); tail = 'badges' if tail in ('table', 'pills') else tail
    ls, f = wrap2(m.title.upper(), 'mont9', 450, 50, 22)
    if not full:
        if len(ls) > 1 and tail in ('table', 'pills'): tail = 'badges'
        if len(ls) > 1 or tail in ('table', 'pills'): Y1 = min(Y1, 660)
        if Y1 >= 720: ls, f = wrap2(m.title.upper(), 'mont9', 450, 44, 22)
    ink = Image.new('RGB', (W, H), G['bg'])
    if _po(st.grid, r.random() < .5 and gname in ('cream', 'paper')): put(ink, ss_layer(lambda dd, k: grid_bg(dd, k, 119, 0, 600, 900, 36, G['line'] + (255,), 1)))
    put(ink, ss_layer(lambda dd, k: ribbon_corner(dd, k, (X0, 0, X1, Y1), cols, SW, R, 'br' if mir else 'bl')))
    A = window_art(art, X1 - X0, Y1, n, seed)
    if full: A = darken_rows(A, Y1 - 300, Y1, 1., .42)
    if mir: paste_masked(ink, A, X0, 0, lambda dd, k: dd.rounded_rectangle([-300 * k, -R * k * 2, (X1 - X0) * k, Y1 * k], R * k, fill=255))
    else: paste_masked(ink, A, X0, 0, lambda dd, k: dd.rounded_rectangle([0, -R * k * 2, (X1 - X0) * k + 300, Y1 * k], R * k, fill=255))
    d = ImageDraw.Draw(ink); cw_ = swidth(vhs_code(m), font('orb', 20), 1) + 26; code_chip(d, ((X0 + 14) if chip_side == 'l' else (X1 - 14 - cw_), 16), vhs_code(m), 'orb', 20, G['ink'], G['bg'], pad=(12, 6))
    s_, _ = tagline(m, 300, 20, 12); s_ = tagtxt(m, s_, font('mont5', 14), 300, 2)
    if full:       # title printed on the picture's darkened foot
        ls, f = wrap2(m.title.upper(), 'mont9', X1 - X0 - 56, 56, 26); lh = int(f.size * .95); y_t = Y1 - 56 - len(ls) * lh
        if not logo_title(ink, st, X0 + 26, X1 - 26, y_t + len(ls) * lh / 2, max(40, lh * len(ls)), (250, 246, 236), .2, mir, .7):
            for i, l in enumerate(ls): text_shadow(ink, (X0 + 26 + swidth(l, f, 0) / 2, y_t + i * lh + f.size // 2), l, f, (250, 246, 236), blur_r=4, off=(2, 3), alpha=.7)
        text_shadow(ink, (X0 + 26 + swidth(s_, font('mont5', 14), 2) / 2, Y1 - 28), s_, font('mont5', 14), (232, 226, 210), blur_r=2, sp=2); d = ImageDraw.Draw(ink)
        tail_row(ink, 300, 590, 852, 'badges' if tail != 'chips' else 'chips', G['ink'], G['bg'], rec_mins(m), cols, seed) if Y1 + K * SW + 10 < 846 else None      # was y=868: the ULTRA COLOR / HQ chips ran off the bottom edge
    else:
        by = Y1 + K * SW + 10; lh = int(f.size * .95); ty = by + 20
        LT = logo_title(ink, st, 140, 590, ty + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), G['ink'], lum(G['bg'])); d = ImageDraw.Draw(ink)
        for i, l in ([] if LT else list(enumerate(ls))): spaced(d, (140, ty + i * lh), l, f, G['ink'], 0)
        ty2 = ty + (len(ls) - 1) * lh + int(f.size * .62) + 8; s_ = tags_fit(m, font('mont5', 14), 156 if (ty2 + 12 > 828 and tail not in ('table', 'pills')) else 300, 2, ' · ') if m.tags else s_; spaced(d, (140, ty2), s_, font('mont5', 14), G['soft'], 2)       # the chips row (x 300+) shares this baseline on a tall title: keep the tags clear of it
        if tail in ('table', 'pills'): rec_table(ImageDraw.Draw(ink), 140, ty2 + 30, 250, rec_mins(m), G['ink'], G['bg'], 'grid' if tail == 'table' else 'pills', title=True)
        else: tail_row(ink, 300, 590, 852, tail, G['ink'], G['bg'], rec_mins(m), cols, seed)
    d = ImageDraw.Draw(ink)
    if tube_kind == 'tube': put(ink, ss_layer(lambda dd, k: tube(dd, k, 22, 94, 150, cols, 7 if K <= 5 else 5)))
    else:
        for i, c in enumerate(cols): ImageDraw.Draw(ink).rectangle([0, 18 + i * SW, 112, 18 + (i + 1) * SW - 1], fill=c)
    d = ImageDraw.Draw(ink)
    for i, c in enumerate(cols): d.rectangle([0, Y1 + (K - 1 - i) * SW, 112, Y1 + (K - i) * SW - 1], fill=c)
    d.rectangle([112, 0, 115, H], fill=G['bg']); d.line([116, 0, 116, H], fill=G['soft'], width=1)
    top_y = 175 if tube_kind == 'tube' else 18 + K * SW + 24; vspine_text(ink, m.title.upper(), 'mont9', 56, 22, G['ink'], 58, (top_y + Y1 - 16) / 2, Y1 - 16 - top_y)
    if Y1 + K * SW + 22 <= 834: spaced(d, (58, Y1 + K * SW + 22), str(m.year), font('mont7', 16), G['ink'], 1, 'm')      # a deep stripe stack leaves no room above the VHS box: the year would print on top of it (Cult of the Lamb under the labels stress)
    LAYOUT['vhs_rect'] = (20, 842, 96, 876); put(ink, ss_layer(lambda dd, k: boxed(dd, k, (20, 842, 96, 876), G['ink'], 2.4, rad=6))); d = ImageDraw.Draw(ink); d.text((58, 859), 'VHS', font=font('mont9', 20), fill=G['ink'], anchor='mm')
    LAYOUT['box'] = (X0, 8, X1 - 8, Y1 - (250 if full else 12)); return ink

# ---- bars: dark field, split-colour title, bundle of bars, badge block (DYNAMIC sleeve). mirror = title + tag bar hang from the right
BAR_SETS = [((708, 7), (727, 10), (750, 14), (778, 20)), ((712, 10), (734, 10), (756, 10), (778, 10)), ((708, 4), (720, 8), (736, 14), (758, 22)), ((716, 20), (748, 6), (764, 6), (780, 6))]
def build_bars(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 17 + 3); hue = hue_stats(art)[0]; AC = _po(st.accent, one_colour_ink(hue) if r.random() < .7 else one_colour_ink((hue + 150) % 360)); grim = grim_level(art, m) >= .45
    if grim and not st.accent:                                                                          # a grim game: the ink is the art's own muted tone (aged gold / bone / ash), never stock red-yellow-orange
        h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1, 255, 255]); AC = hsv_to_rgb(float(h_) * 2, min(.5, .22 + float(s_) * .3), .82)
    inv = _po(st.invert, r.random() < .22 and not grim); BG, FG = ((AC, (8, 10, 14)) if inv else ((8, 10, 14), AC)); TX = (8, 10, 14) if inv else (250, 248, 240)
    bars = r.choice(BAR_SETS); frame = r.choice(['solid', 'solid', 'thin', 'none']); split_style = r.choice(['half', 'word']); low = r.random() < .35; tail = r.choice(['badges', 'chips', 'table', 'pills']); mir, _ = layout_flags(st, r, .4, 0)
    ink = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(ink)
    ls, f = wrap2(m.title.upper(), 'mont9', 428, 64, 28, 0); lh = int(f.size * 1.0); ty = 20 + f.size // 2 + 2
    LT = logo_title(ink, st, 138, 592, ty + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), TX, lum(BG), mir)
    for i, l in ([] if LT else list(enumerate(ls))):
        x_l = 592 - swidth(l, f, 0) if mir else 138; words = l.split(' ')
        if split_style == 'word' and len(words) > 1: a_ = ' '.join(words[:-1]) + ' '; wa = swidth(a_, f, 0); spaced(d, (x_l, ty + i * lh), a_, f, TX, 0); spaced(d, (x_l + wa, ty + i * lh), words[-1], f, FG, 0)
        else: split_title(d, x_l, ty + i * lh, l, f, TX, FG, 0)
    yb = ty + (len(ls) - 1) * lh + f.size // 2 + 12; s_, _ = tagline(m, 360, 22, 14); s_ = tags_fit(m, font('mont5', 17), 400, 3, ' · ') if (m.tags and not m.slogan) else tagtxt(m, s_, font('mont5', 17), 400, 3); tw = swidth(s_, font('mont5', 17), 3) + 30
    if mir: d.rectangle([600 - tw - 19, yb, 600, yb + 34], fill=FG); spaced(d, (600 - tw - 4, yb + 17), s_, font('mont5', 17), BG, 3)
    else: d.rectangle([119, yb, 138 + tw, yb + 34], fill=FG); spaced(d, (134, yb + 17), s_, font('mont5', 17), BG, 3)
    y0 = yb + 44; y1 = min(bars[0][0] - 12, 704); w_ = 452; h_ = y1 - y0; A = window_art(art, w_, h_, n, seed); wx = 137 if not mir else 600 - 3 - w_      # roomier window (was 440 x ~530): the stickers the label pass drops on it need the room
    if frame == 'solid': d.rectangle([wx - 3, y0 - 6, wx + w_ + 3, y1 + 6], fill=FG)
    elif frame == 'thin': d.rectangle([wx - 3, y0 - 3, wx + w_ + 3, y1 + 3], outline=FG, width=2)
    paste_arr(ink, A, wx, y0); LAYOUT['box'] = (wx, y0, wx + w_, y1)
    for yy, th in bars: d.rectangle([119, yy, 600, yy + th], fill=FG)
    d.rectangle([119, 806, 600, 900], fill=FG)
    if mir: d.polygon([(580, 835), (580, 861), (558, 848)], fill=BG); spaced(d, (558 - swidth(vhs_code(m), font('mont9', 30), 1) - 10, 849), vhs_code(m), font('mont9', 30), BG, 1)
    else: d.polygon([(140, 835), (140, 861), (162, 848)], fill=BG); spaced(d, (172, 849), vhs_code(m), font('mont9', 30), BG, 1)
    bx = 0 if not mir else -245          # tail block moves to the left when mirrored
    if tail == 'badges':
        put(ink, ss_layer(lambda dd, k: (rings_logo(dd, k, 400 + bx, 850, 10, BG, 2.4), boxed(dd, k, (440 + bx, 833, 506 + bx, 868), BG, 2.6, fill=BG), boxed(dd, k, (516 + bx, 833, 570 + bx, 868), BG, 2.6, fill=BG)))); d = ImageDraw.Draw(ink)
    elif tail == 'chips':
        hq_chip(d, 520 + bx, 826, BG, FG, 70, 44); spaced(d, (410 + bx, 846), 'ULTRA', font('mont9', 13), BG, 2, 'm'); spaced(d, (410 + bx, 862), 'COLOR', font('mont9', 13), BG, 2, 'm')
        for i in range(4): d.rectangle([452 + bx + i * 10, 833, 456 + bx + i * 10, 868], fill=BG)
    else: rec_table(d, 130 if mir else 340, 836, 250, rec_mins(m), BG, FG, 'grid' if tail == 'table' else 'pills', title=False)
    if tail == 'badges':
        d.text((473 + bx, 850), 'VHS', font=font('mont9', 20), fill=FG, anchor='mm'); d.text((543 + bx, 850), 'HQ', font=font('mont9', 20), fill=FG, anchor='mm')
    d.rectangle([0, 0, 112, H], fill=BG); d.rectangle([112, 0, 115, H], fill=(60, 60, 60)); LAYOUT.setdefault('mark_boxes', []).append((18, 36, 100, 86)); put(ink, ss_layer(lambda dd, k: rings_logo(dd, k, 57, 50, 10, FG, 2.6))); d = ImageDraw.Draw(ink)
    f2, _ = fit_font('mont9', m.title.upper(), 520, 60, 24); lw = int(swidth(m.title.upper(), f2, 0)) + 16
    if low:
        split = 250; d.rectangle([0, split, 112, H], fill=FG); barcode_v(d, 40, 110, 110, 40, FG, seed); tcol = BG; tcy = split + 30 + lw / 2
        if tcy + lw / 2 > 880: f2, _ = fit_font('mont9', m.title.upper(), 590, 60, 24); lw = int(swidth(m.title.upper(), f2, 0)) + 16; tcy = split + 30 + lw / 2
    else:
        tcy = 96 + lw / 2; split = int(min(tcy + lw / 2 + 34, 690)); d.rectangle([0, split, 112, H], fill=FG); barcode_v(d, 40, max(split + 24, 740), 120, 40, BG, seed); tcol = TX
    T = Image.new('RGBA', (lw, f2.size + 30), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T), (8, (f2.size + 30) // 2), m.title.upper(), f2, tcol + (255,), 0); T = T.rotate(-90, expand=True)
    reg_spine_title(T, int(58 - T.width / 2), int(tcy - T.height / 2)); ink.paste(T, (int(58 - T.width / 2), int(tcy - T.height / 2)), T); return ink

def grid80_spine(ink, m, GR, BK, gl, grid_on, nstripe):
    d = ImageDraw.Draw(ink); d.rectangle([0, 0, 115, H], fill=GR)
    if grid_on: put(ink, ss_layer(lambda dd, k: grid_bg(dd, k, 0, 0, 115, 900, 30, gl + (255,), 1)))
    d = ImageDraw.Draw(ink); d.polygon([(0, 0), (115, 0), (115, 100), (58, 150), (0, 100)], fill=BK)
    put(ink, ss_layer(lambda dd, k: boxed(dd, k, (22, 34, 94, 120), (250, 248, 240), 2.4, rad=8))); d = ImageDraw.Draw(ink); spaced(d, (58, 77), 'VHS', font('mont9', 24), (250, 248, 240), 1, 'm')
    vspine_text(ink, m.title.upper(), 'mont9', 60, 22, BK, 58, 430, 500)                  # 180..680: between the notch and the stripe set (it used to run into the stripes)
    for yy in (700, 722, 744)[:max(2, nstripe)]: d.rectangle([0, yy, 115, yy + 8], fill=BK)
    put(ink, ss_layer(lambda dd, k: rings_logo(dd, k, 44, 836, 9, BK, 2.6)))

GRID80_INKS = ((246, 214, 20), (240, 86, 58), (96, 236, 206), (236, 70, 146), (72, 132, 246), (178, 226, 52), (158, 112, 244), (250, 150, 36))      # 80s sleeve inks: yellow, red-orange, mint, hot pink, electric blue, lime, violet, amber
def grid80_ink(h, r):
    """v3: the sleeve colour. v2 used one_colour_ink (yellow on almost every picture, so every Grid80 looked the same): now one of eight period inks, drawn by seed from those at least 60 degrees of hue away from the picture's own colour, so the sleeve always contrasts with the art"""
    far = [c for c in GRID80_INKS if min(abs(hsv_hue(c) - h), 360 - abs(hsv_hue(c) - h)) >= 60] or list(GRID80_INKS); return r.choice(far)

def build_grid80_full(art, m, st, pal, plan, n, seed, r, GR, BK, INK, SH, mir, grid_on, nstripe, chips):
    """art-dominant: the picture bleeds over the whole front; graphic language shrinks to a slanted title plate, a corner wedge and a frame"""
    ink = Image.new('RGB', (W, H), GR); gl = tuple(int(c * .86) for c in GR); A = window_art(art, 481, 900, n, seed); A = darken_rows(A, 660, 900, 1., .55); paste_arr(ink, A, 119, 0)
    ls, f = wrap2(m.title.upper(), 'mont9', 430, 66, 28, 0); lh = int(f.size * .98); ph = 26 + len(ls) * lh + 38; mp = (lambda x: 719 - x) if mir else (lambda x: x)
    band = Image.new('RGB', (W, H), GR); bd = ImageDraw.Draw(band)
    if grid_on:
        for x in range(119, 601, 30): bd.line([x, 0, x, ph + 40], fill=gl, width=1)
        for y in range(0, ph + 41, 30): bd.line([119, y, 600, y], fill=gl, width=1)
    mk = Image.new('L', (W * 3, H * 3), 0); pts = [(119, 0), (600, 0), (600, ph), (119, ph + 36)] if not mir else [(119, 0), (600, 0), (600, ph + 36), (119, ph)]
    ImageDraw.Draw(mk).polygon([c * 3 for p in pts for c in p], fill=255); ink.paste(band, (0, 0), mk.resize((W, H), Image.LANCZOS)); d = ImageDraw.Draw(ink)
    d.line([c * 1 for p in ([(119, ph + 36 + 7), (600, ph + 7)] if not mir else [(119, ph + 7), (600, ph + 36 + 7)]) for c in p], fill=BK, width=5)
    LT = logo_title(ink, st, 140, 590, 22 + f.size // 2 + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), INK, lum(GR), mir, .5)
    for i, l in ([] if LT else list(enumerate(ls))):
        x_l = 590 - swidth(l, f, 0) if mir else 140; yy_ = 22 + f.size // 2 + i * lh
        spaced(d, (x_l + 4, yy_ + 4), l, f, SH, 0); spaced(d, (x_l, yy_), l, f, INK, 0)
    s_, _ = tagline(m, 440, 22, 14); s_ = tagtxt(m, s_, font('mont5', 17), 440, 4); fs = font('mont5', 17); xs = 590 - swidth(s_, fs, 4) if mir else 140; spaced(d, (xs, 26 + len(ls) * lh + 6), s_, fs, INK, 4)
    wedge = [(mp(600), 900), (mp(600), 760), (mp(330), 900)]
    put(ink, ss_layer(lambda dd, k: dd.polygon([c * k for p in wedge for c in p], fill=BK)))
    for off in (22, 44): put(ink, ss_layer(lambda dd, k, off=off: dd.polygon([c * k for p in [(mp(600), 760 - off * .9), (mp(330 - off * 1.2), 900), (mp(330 - off * 1.2 - 12), 900), (mp(600), 760 - off * .9 - 12)] for c in p], fill=BK)))
    d = ImageDraw.Draw(ink); d.rectangle([119, 0, 599, 899], outline=GR, width=8)
    fv = font('mont9', 30); vx = (mp(590) if mir else 590 - swidth('VIDEO', fv, 1)); spaced(d, (vx, 862), 'VIDEO', fv, (250, 248, 240), 1); ct, fc = credit(m, 230, 12, 9, 2); spaced(d, ((mp(590) if mir else 590 - swidth(ct, fc, 2)), 886), ct, fc, GR, 2)
    cx_ = 132 if not mir else 600 - 20 - swidth(vhs_code(m) + '-HQ', font('mont9', 24), 1) - 32; code_chip(d, (cx_, 842), vhs_code(m) + '-HQ', 'mont9', 24, (250, 248, 240), BK, pad=(16, 7), rad=0)
    grid80_spine(ink, m, GR, BK, gl, grid_on, nstripe); LAYOUT['box'] = (131, ph + 56, 589, 780); LAYOUT['no_ribbon'] = True; return ink

# ---- grid80: bright graph-paper ground, big black diagonal wedge, pop-art offset picture frame (80's sleeve). mirror = wedge rises to the left, picture + title on the right. full = see build_grid80_full
def build_grid80(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 13 + 5); hue = hue_stats(art)[0]; GR = _po(st.accent, grid80_ink(hue, r)); BK = (10, 10, 14); INK = BK if lum(GR) > .3 else (250, 248, 240); SH = tuple(int(c * .55) for c in GR); LAYOUT['ground'] = GR
    wy = r.choice([250, 298, 340]); nstripe = r.choice([2, 3, 4]); grid_on = r.random() < .8; shadow = r.choice([(12, 12), (-12, 12), (12, -12)]); chips = r.choice(['hq', 'ultra', 'none']); ax_ = r.choice([150, 150, 190]); aw_ = {150: 340, 190: 300}[ax_]; r.choice([0, 0, 0])               # v3: a bigger picture (the inset layout was mostly empty ground); the spare draw keeps the stream length
    mir, full = layout_flags(st, r)
    if full: return build_grid80_full(art, m, st, pal, plan, n, seed, r, GR, BK, INK, SH, mir, grid_on, nstripe, chips)
    mp = (lambda x: 719 - x) if mir else (lambda x: x)
    ink = Image.new('RGB', (W, H), GR); gl = tuple(int(c * .86) for c in GR); yl = 700 + (wy - 298) * .6
    if grid_on: put(ink, ss_layer(lambda dd, k: grid_bg(dd, k, 119, 0, 600, 900, 30, gl + (255,), 1)))
    put(ink, ss_layer(lambda dd, k: dd.polygon([c * k for p in [(mp(119), 900), (mp(119), yl), (mp(600), wy), (mp(600), 900)] for c in p], fill=BK)))
    for off in [20 * i for i in range(1, nstripe)]:
        y0s = yl - 10 - off * 1.2; y1s = wy - 10 - off * 1.2; pts = [(mp(119), y0s), (mp(600), y1s), (mp(600), y1s + 16), (mp(119), y0s + 16)]; put(ink, ss_layer(lambda dd, k, pts=pts: dd.polygon([c * k for p in pts for c in p], fill=BK)))
    d = ImageDraw.Draw(ink); ls, f = wrap2(m.title.upper(), 'mont9', 420, 78, 30, 0); lh = int(f.size * .98); ty = 42 + f.size // 2
    LT = logo_title(ink, st, 140, 590, ty + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), INK, lum(GR), mir, 0.)
    for i, l in ([] if LT else list(enumerate(ls))):
        x_l = 590 - swidth(l, f, 0) if mir else 140; spaced(d, (x_l + 4, ty + i * lh + 4), l, f, SH, 0); spaced(d, (x_l, ty + i * lh), l, f, INK, 0)
    yb = ty + (len(ls) - 1) * lh + f.size // 2 + 14; s_, _ = tagline(m, 440, 24, 14); s_ = tagtxt(m, s_, font('mont5', 18), 440, 4); xs = 590 - swidth(s_, font('mont5', 18), 4) if mir else 140; spaced(d, (xs, yb + 8), s_, font('mont5', 18), INK, 4)
    ctxt = vhs_code(m) + '-HQ'; cwid = swidth(ctxt, font('mont9', 26), 1) + 40; code_chip(d, (600 - cwid if mir else 119, yb + 30), ctxt, 'mont9', 26, (250, 248, 240), BK, pad=(20, 8), rad=0)
    aw, ah = aw_, 468; ax = (720 - ax_ - aw) if mir else ax_; ay = max(336, wy + 62); ay = min(ay, 824 - ah); sx, sy = shadow; sx = -sx if mir else sx
    d.rectangle([min(ax + sx, ax - 6 + sx), ay + sy, max(ax + aw + 5 + sx, ax + aw + sx), ay + ah + 5 + sy], fill=SH); d.rectangle([ax - 6, ay - 6, ax + aw + 5, ay + ah + 5], fill=BK)
    paste_arr(ink, window_art(art, aw, ah, n, seed), ax, ay); LAYOUT['box'] = (ax, ay, ax + aw, ay + ah)
    txt = (m.badge or 'HQ-RATED').upper(); fr = font('mont9', 18 if len(txt) > 6 else 24); T = Image.new('RGBA', (int(swidth(txt, fr, 3)) + 20, 44), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T), (10, 22), txt, fr, (250, 248, 240, 255), 3)
    ang = math.degrees(math.atan((yl - wy) / 481)); T = T.rotate(-ang if mir else ang, expand=True, resample=Image.BICUBIC); bx = mp(548)
    ey = wy + (yl - wy) * ((600 - bx) / 481 if not mir else (bx - 119) / 481); ink.paste(T, (int(bx - T.width / 2), int(ey + 34 - T.height / 2)), T)
    if chips == 'hq': hq_chip(d, mp(500) - (72 if mir else 0), 770, (250, 248, 240), BK, 72, 40)
    elif chips == 'ultra': ultra_chip(ink, mp(478) - (114 if mir else 0), 790, 114, 28, [GR, tuple(min(255, int(c * 1.2)) for c in GR), (250, 248, 240)]); d = ImageDraw.Draw(ink)
    fv = font('mont9', 34); ct, fc = credit(m, 300, 13, 9, 2)
    if mir: spaced(d, (mp(572), 850), 'VIDEO', fv, (250, 248, 240), 1); spaced(d, (mp(572), 878), ct, fc, GR, 2)
    else: spaced(d, (572 - swidth('VIDEO', fv, 1), 850), 'VIDEO', fv, (250, 248, 240), 1); spaced(d, (572 - swidth(ct, fc, 2), 878), ct, fc, GR, 2)
    grid80_spine(ink, m, GR, BK, gl, grid_on, nstripe); return ink

def sunset_cut(seed, stack):
    """round 7 (owner): how the stripe stairs end at the spine seam. One straight cut through the whole stack on BOTH panels, the two parallel (A px of run across the stack; 0 = square ends). Was a sawtooth of different wedges on the face against flat ends on the spine"""
    t = random.Random(seed * 37 + 3).choices([0., .5, .8], [.3, .4, .3])[0]; return int(round(min(t * stack, 90)))

def sunset_stripes(ink, cols, ys, bh, slant, A, panel):
    """the stripe stairs of a sunset cover on one panel ('face' | 'spine'), antialiased; both panels share slant and A so the cut reads as one diagonal"""
    K = len(cols); stk = float(K * bh)
    xf = lambda u: 119 + A * ((1 - u) if slant > 0 else u); xs = lambda u: 112 - A * (u if slant > 0 else (1 - u))
    def draw(dd, k):
        for i, c in enumerate(cols):
            y0, y1 = ys + i * bh, ys + (i + 1) * bh; u0, u1 = i * bh / stk, (i + 1) * bh / stk
            pts = [(xf(u0), y0), (W + 20, y0), (W + 20, y1), (xf(u1), y1)] if panel == 'face' else [(-20, y0), (xs(u0), y0), (xs(u1), y1), (-20, y1)]
            dd.polygon([(x * k, y * k) for x, y in pts], fill=tuple(c) + (255,))
    put(ink, ss_layer(draw))

def sunset_spine(ink, m, G, cols, OC, code, ys, bh, mins):
    d = ImageDraw.Draw(ink); d.rectangle([112, 0, 115, H], fill=(70, 70, 74))
    put(ink, ss_layer(lambda dd, k: boxed(dd, k, (24, 30, 92, 100), G['ink'], 2.2, rad=12))); d = ImageDraw.Draw(ink); spaced(d, (58, 65), 'HQ', font('mont9', 26), G['ink'], 1, 'm')
    cc = code + '-' + str(100 + zlib.crc32(m.title.encode()) % 80); vspine_text(ink, m.title.upper(), 'mont9', 50, 20, G['ink'], 58, 300, 330); spaced(d, (58, 120), cc, font('orb', 13), PAPER_CREAM, 0, 'm')
    sl_, A_ = LAYOUT.get('sun_cut', (1, 0)); sunset_stripes(ink, cols, ys, bh, sl_, A_, 'spine'); PRINT.add('plate', (0, ys - 4, 112, ys + len(cols) * bh + 4), tags=('flush', 'bleed')); d = ImageDraw.Draw(ink)          # the stripes are a registered print: pooled marks (Dolby / VHS ...) used to land ON them
    d.rounded_rectangle([20, 560, 96, 664], 10, outline=OC, width=2); fmn, _ = fit_font('mont9', f'{mins} min', 80, 30, 12, 1); vtext(ink, f'{mins} min', fmn, OC, 58, 612, True, 1)

def build_sunset_full(art, m, st, pal, plan, n, seed, r, G, cols, TC, OC, slant, scan, mir):
    """art-dominant: picture bleeds over the front, scanlined; outlined title floats on it; the stripe stairs form the foot"""
    ink = Image.new('RGB', (W, H), G['bg']); A = window_art(art, 481, 900, n, seed); A = darken_rows(A, 0, 300, .6, 1.); A = darken_rows(A, 610, 900, 1., .5)
    if scan: A = A.copy(); A[::4] *= .86
    paste_arr(ink, A, 119, 0); d = ImageDraw.Draw(ink); d.rectangle([119, 0, 599, 899], outline=PAPER_CREAM, width=5)
    spaced(d, (360, 30), 'SUPER HIGH QUALITY VHS', font('mont5', 15), PAPER_CREAM, 3, 'm')
    ls, f = wrap2(m.title.upper(), 'mont9', 430, 76, 30, 0); lh = int(f.size * 1.02); ty = 78 + f.size // 2
    baked_ = bool(FOCUS_ON and FOCUS.get('title') and not LAYOUT.get('hero_used'))             # the picture still carries its own title (no title-free hero): the cover says it once, in the art
    LT = None if baked_ else logo_title(ink, st, 140, 586, ty + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), PAPER_CREAM, .3, mir, .6)
    for i, l in ([] if (LT or baked_) else list(enumerate(ls))):
        x_l = 586 - swidth(l, f, 0) - 6 if mir else 140; yy_ = ty + i * lh
        d.text((x_l + 6, yy_ + 6), l, font=f, fill=OC, stroke_width=3, stroke_fill=OC, anchor='lm'); d.text((x_l, yy_), l, font=f, fill=TC, stroke_width=3, stroke_fill=PAPER_CREAM, anchor='lm')
    code = vhs_code(m); mins = rec_mins(m); ys = 722; bh = 44; K = len(cols); bh = 178 // K
    A_ = sunset_cut(seed, K * bh); LAYOUT['sun_cut'] = (slant, A_); sunset_stripes(ink, cols, ys, bh, slant, A_, 'face'); d = ImageDraw.Draw(ink)
    d.rectangle([119, ys - 6, 600, ys - 3], fill=PAPER_CREAM)
    bxs = 140 if not mir else 600 - 140 - 156; put(ink, ss_layer(lambda dd, k: boxed(dd, k, (bxs, ys + 8, bxs + 156, ys + 66), (230, 224, 210), 2, rad=12, fill=G['bg'] + (255,)))); d = ImageDraw.Draw(ink)
    d.text((bxs + 78, ys + 38), code, font=font('mont9', 28), fill=OC, anchor='mm')
    mx = 600 - 24 - 90 if not mir else 119 + 24; d.rounded_rectangle([mx, ys + 8, mx + 90, ys + 66], 8, fill=(176, 56, 50)); d.text((mx + 45, ys + 30), str(mins), font=font('mont9', 28), fill=(250, 240, 224), anchor='mm'); d.text((mx + 45, ys + 53), 'minutes', font=font('mont5', 12), fill=(250, 240, 224), anchor='mm')
    LAYOUT['box'] = (131, 170, 589, ys - 30); LAYOUT['no_ribbon'] = True; sunset_spine(ink, m, G, cols, OC, code, ys, bh, mins); return ink

# ---- sunset: charcoal ground, outlined title with colour offset, retro stripe stairs (80's MEMORIES / E-120 sleeves). mirror = picture on the left, text column on the right
def slats_collide(WA, y0, y1):
    """True when the foot band (rows y0..y1) of a window picture holds a face or a busy figure the horizon slats would cut through"""
    WA = (np.clip(np.asarray(WA), 0, 1) * 255).astype(np.uint8); band = WA[max(0, y0):y1]
    if band.size == 0: return False
    g = cv2.cvtColor(band, cv2.COLOR_RGB2GRAY); busy = float(np.abs(cv2.Laplacian(g, cv2.CV_32F)).mean())
    fc = [b for b in VS.faces(WA) if b[1] + b[3] > y0]
    SLAT_DBG.append(round(busy, 1)); return bool(fc) or busy > SLAT_BUSY
SLAT_BUSY = 8.5; SLAT_DBG = []

def build_sunset(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 29 + 11); G = dict(GROUNDS['charcoal']); ac_ = np.asarray(pal['raw_accent'], np.float32); ac_ = ac_ / max(float(ac_.max()), 1.) * 255.; G['bg'] = tuple(int(c * .84 + a * .15) for c, a in zip(G['bg'], ac_)); G['line'] = tuple(int(c * .84 + a * .15) for c, a in zip(G['line'], ac_)); LAYOUT['ground'] = G['bg']          # the charcoal carries a breath of the art's own hue, so the spine and the picture belong together
    scheme = _po(st.stripes, r.choice(['sunset', 'sunset', 'cool', 'art']), ('sunset', 'cool', 'art')); cols = {'sunset': STRIPES['sunset'], 'cool': [(240, 244, 230), (120, 226, 220), (40, 170, 220), (30, 90, 190)], 'art': sunset_art_ramp(pal)}[scheme]
    TC = {'sunset': (126, 18, 72), 'cool': (24, 60, 150), 'art': tuple(int(c * .55) for c in cols[-1])}[scheme]; OC = cols[1]
    slant = r.choice([1, -1]); scan = r.random() < .7; tail = r.choice(['minutes', 'minutes', 'chips', 'table']); mir, full = layout_flags(st, r)
    if full: return build_sunset_full(art, m, st, pal, plan, n, seed, r, G, cols, TC, OC, slant, scan, mir)
    ink = Image.new('RGB', (W, H), G['bg']); d = ImageDraw.Draw(ink)
    if scan:
        for y in range(0, 900, 6): d.line([0, y, 600, y], fill=(48, 48, 52))
    spaced(d, (360, 34), 'SUPER HIGH QUALITY VHS', font('mont5', 15), G['ink'], 3, 'm')
    for xb in (140, 560):
        for j in range(3): d.rectangle([xb + j * 5, 24, xb + j * 5 + (2 if j % 2 else 3), 44], fill=G['ink'])
    # ---- round 6 overhaul (PROTOTYPE): the picture is the SUN - a big arch window sitting on the striped horizon, slats cut through its foot (the retro setting sun), title above, one slim info row under the stripes. (v2 - a 276 px window beside an info column - is in git before round 6)
    FX0_ = CN.GEO.face_x0; K = len(cols); ys = 724; bh = 108 // K; code = vhs_code(m); mins = rec_mins(m); slats = r.random() < .65
    ct, fc = credit(m, 400, 12, 9, 1); spaced(d, (360, 57), ell(ct, fc, 400, 1), fc, G['soft'], 1, 'm')
    ls, f = wrap2(m.title.upper(), 'mont9', 450, 84, 32, 0); lh = int(f.size * 1.02); ty = 82 + f.size // 2; tb_ = ty + (len(ls) - 1) * lh / 2 + max(40, lh * len(ls)) / 2
    aw = r.choice([360, 384, 404]); ax = FX0_ + (W - FX0_ - aw) // 2; ay = max(196, min(int(tb_) + 22, 300)); ah = ys + 6 - ay
    LT = logo_title(ink, st, 134, 586, ty + (len(ls) - 1) * lh / 2, max(40, lh * len(ls)), PAPER_CREAM, .18, mir, .6, center=True); d = ImageDraw.Draw(ink)       # round 7 (owner): the title is centred on the arch (it used to hug the left or the right edge, a different one on every seed)
    for i, l in ([] if LT else list(enumerate(ls))):
        x_l = FX0_ + (W - FX0_) / 2 - swidth(l, f, 0) / 2 - 2
        d.text((x_l + 5, ty + i * lh + 5), l, font=f, fill=OC, stroke_width=3, stroke_fill=OC, anchor='lm'); d.text((x_l, ty + i * lh), l, font=f, fill=TC, stroke_width=3, stroke_fill=PAPER_CREAM, anchor='lm')
    def arch(dd, k, o, **kw): dd.ellipse([(ax - o) * k, (ay - o) * k, (ax + aw + o) * k, (ay + aw + o) * k], **kw); dd.rectangle([(ax - o) * k, (ay + aw / 2) * k, (ax + aw + o) * k, (ay + ah) * k], **kw)
    put(ink, ss_layer(lambda dd, k: (arch(dd, k, 20, fill=OC + (255,)), arch(dd, k, 17, fill=G['bg'] + (255,)), arch(dd, k, 6, fill=PAPER_CREAM + (255,)))))                           # a thin sun ring, then the cream mat
    mk = Image.new('L', (aw * 3, ah * 3), 0); md = ImageDraw.Draw(mk); md.ellipse([0, 0, aw * 3 - 1, aw * 3 - 1], fill=255); md.rectangle([0, aw * 3 // 2, aw * 3 - 1, ah * 3], fill=255); mk = mk.resize((aw, ah), Image.LANCZOS)
    WA_ = window_art(art, aw, ah, n, seed); paste_arr(ink, WA_, ax, ay, mk); d = ImageDraw.Draw(ink)
    if slats and slats_collide(WA_, ah - 130, ah): slats = False; LAYOUT['box'] = None
    if slats:
        for j, gh in enumerate((15, 10, 6)): d.rectangle([ax, ys - 22 - j * 34 - gh, ax + aw - 1, ys - 22 - j * 34], fill=G['bg'])
    A_ = sunset_cut(seed, K * bh); LAYOUT['sun_cut'] = (slant, A_); sunset_stripes(ink, cols, ys, bh, slant, A_, 'face'); d = ImageDraw.Draw(ink)
    d.rectangle([119, ys - 6, 600, ys - 3], fill=PAPER_CREAM); fy = ys + K * bh + 26
    d.text((141, fy), code, font=font('mont9', 28), fill=OC, anchor='lm'); fc_ = font('mont9', 28); tx_ = 141 + swidth(code, fc_, 0) + 16; tl_ = {'minutes': W - 130, 'table': W - 190}.get(tail, W - 204) - 12; t0 = (m.tags[0] if m.tags else 'VHS').upper()
    for sz_ in (15, 13, 12, 11):
        f7 = font('mont7', sz_)
        if swidth(t0, f7, 1) <= tl_ - tx_: break
    spaced(d, (tx_, fy), ell(t0, f7, tl_ - tx_, 1), f7, G['ink'], 1)
    if tail == 'minutes': d.rounded_rectangle([W - 22 - 108, fy - 17, W - 22, fy + 17], 8, fill=(176, 56, 50)); d.text((W - 22 - 54, fy), f'{mins} MIN', font=font('mont9', 17), fill=(250, 240, 224), anchor='mm')
    elif tail == 'table':
        for i, (lab, v_) in enumerate((('SP', mins), ('LP', mins * 2), ('EP', mins * 3))):
            xx = W - 22 - 168 + i * 57; d.rectangle([xx, fy - 15, xx + 53, fy + 15], outline=G['soft'], width=1); d.text((xx + 27, fy - 6), lab, font=font('mont9', 11), fill=OC, anchor='mm'); d.text((xx + 27, fy + 7), str(v_), font=font('mont5', 11), fill=G['ink'], anchor='mm')
    else: ultra_chip(ink, W - 22 - 64 - 10 - 108, fy - 12, 108, 24, cols); d = ImageDraw.Draw(ink); hq_chip(d, W - 22 - 64, fy - 15, PAPER_CREAM, G['bg'], 64, 30)
    LAYOUT['no_ribbon'] = True; LAYOUT['win'] = (ax - 20, ay - 20, ax + aw + 20, ys); reg('text', (140, int(ty - f.size / 2), 586, int(tb_))); LAYOUT['box'] = (ax + 12, ay + int(aw * .4), ax + aw - 12, ys - (106 if slats else 10)); sunset_spine(ink, m, G, cols, OC, code, ys, bh, mins); return ink

# ---------------------------------------------------------------- collector family (the dominant look in the user's 55 reference covers) + font bank by mood
# ASSETS (per-render logo / hero, set by render) lives in engine/state.py

MOODS = {   # tag -> mood
    'fantasy': {'rpg', 'souls-like', 'dark fantasy', 'fantasy', 'medieval', 'jrpg', 'magic', 'hack and slash', 'metroidvania', 'roguelike', 'roguelite', 'action roguelike', 'deckbuilding'},
    'military': {'fps', 'shooter', 'war', 'military', 'tactical', 'third-person shooter', 'extraction shooter', 'realistic', 'world war i', 'world war ii', 'stealth'},
    'tech': {'sci-fi', 'space', 'cyberpunk', 'futuristic', 'robots', 'mechs', 'aliens', 'physics', 'simulation', 'automobile sim'},
    'horror': {'horror', 'survival horror', 'psychological horror', 'zombies', 'gore', 'dark'},
    'cozy': {'cute', 'cozy', 'family friendly', 'farming sim', 'life sim', 'casual', 'colorful', 'cartoon', 'relaxing'}}
MOOD_FONTS = {'fantasy': ('serif', 'serif'), 'military': ('osw', 'osw'), 'tech': ('rajd', 'orb'), 'horror': ('type', 'type'), 'cozy': ('lilita', 'lilita'), 'plain': ('semi', 'bebas')}

def mood_of(m):
    tags = {t.lower() for t in tuple(m.all_tags) + tuple(m.tags)}; best, bs = 'plain', 0
    for k, s in MOODS.items():
        n_ = len(tags & s)
        if n_ > bs: best, bs = k, n_
    return best

def studio_slug(name): return re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')

def studio_asset(m):
    """optional real studio logo: Resources/studios/<slug>.png (developer, then publisher). The plugin / user can drop files there; nothing on Steam's CDN carries studio logos."""
    for nm in (m.dev, m.publisher):
        p = os.path.join(RES_DIR, 'studios', studio_slug(nm) + '.png')
        if nm and os.path.exists(p): return LG.load_logo(p)
    return None

def studio_roundel(av, size, ring=(236, 228, 206)):
    """the studio's Steam avatar (square jpg, usually its logo mark) as a round badge with a thin ring. returns RGBA"""
    S = size * 3; im = av.convert('RGB').resize((S, S), Image.LANCZOS); mk = Image.new('L', (S, S), 0); ImageDraw.Draw(mk).ellipse([0, 0, S - 1, S - 1], fill=255); o = im.convert('RGBA'); o.putalpha(mk)
    d = ImageDraw.Draw(o); d.ellipse([2, 2, S - 3, S - 3], outline=ring + (255,), width=max(3, S // 28)); return o.resize((size, size), Image.LANCZOS)

def studio_mark(m, col, max_w, max_h, bg_lum=.1, style=None):
    """the studio / publisher as a small print mark. A real logo when one is known (ASSETS['studio_logo'] or Resources/studios), else a typeset wordmark (font by mood) in one of three
    treatments: plain | bar (rules above and below) | box. returns RGBA"""
    lg = ASSETS.get('studio_logo') or studio_asset(m)
    if lg is not None: return LG.spine_ready(LG.fit(lg, max_w, max_h), bg_lum, col)
    av = ASSETS.get('studio_avatar')
    if av is not None and style != 'text': return studio_roundel(av, int(min(max_w, max_h)), col)           # Steam's own avatar for the studio (no logo file supplied)
    name = (m.dev or m.publisher or '').upper()
    if not name: return Image.new('RGBA', (2, 2), (0, 0, 0, 0))
    fsub, fbig = MOOD_FONTS[mood_of(m)]; fk = fbig if fbig in ('serif', 'osw', 'rajd', 'black', 'bebas') else 'semi'; style = style or ('plain', 'bar', 'box')[zlib.crc32(name.encode()) % 3]
    pad = 8 if style == 'box' else 0; ls, f = wrap2(name, fk, max_w - 2 * pad - 4, min(34, max_h - 14), 9, 1); lh = int(f.size * 1.05); w_ = int(max(swidth(l, f, 1) for l in ls)) + 2 * pad + 4; h_ = lh * len(ls) + 2 * pad + (10 if style == 'bar' else 4)
    im = Image.new('RGBA', (w_, h_), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(ls): spaced(d, (w_ / 2, pad + (5 if style == 'bar' else 2) + lh * i + lh / 2), l, f, col + (255,), 1, 'm')
    if style == 'bar': d.line([0, 1, w_, 1], fill=col + (255,), width=2); d.line([0, h_ - 2, w_, h_ - 2], fill=col + (255,), width=2)
    if style == 'box': d.rounded_rectangle([0, 0, w_ - 1, h_ - 1], 5, outline=col + (255,), width=2)
    return LG.fit(im, max_w, max_h, allow_up=False)

def hero_window(hero, w, h, seed=0, focus=None):
    """wide key-art -> exactly (w,h): saliency-panned crop of the right aspect, never warped"""
    n0_ = len(FOCUS['maps']) if FOCUS else 0
    def _ret(ox_, cw__):                                                                     # every early return must still tell the placement maps where the crop sits (logo / sticker avoidance)
        if FOCUS: del FOCUS['maps'][n0_:]                                                      # drop the saliency crop's own (now unused) map
        ch__ = hero.height; pr_ = [(b_, w_, kd_) for b_, w_, kd_ in focus_prot(hero)]; note_map('crop', w / h, pr_, src=(ox_, 0, cw__, ch__))
        return np.asarray(hero.crop((ox_, 0, ox_ + cw__, ch__)).resize((w, h), Image.LANCZOS), np.float32) / 255
    crop = crop_window(hero, 0, hero.height, w / h)
    if FOCUS_ON and hero.width / hero.height > 1.5:                                          # faces first: centre the window on the characters (never slice a face at the edge)
        try:
            fb = [f_[:4] for f_ in VS.faces(np.asarray(hero.convert('RGB')))]
            if fb:
                ch_ = hero.height; cw_ = int(round(ch_ * w / h)); wts = np.array([(b[2] - b[0]) * (b[3] - b[1]) for b in fb], np.float32); cx_ = float(np.average([(b[0] + b[2]) / 2 for b in fb], weights=wts))
                best_ = None
                for ox_ in range(0, max(1, hero.width - cw_ + 1), max(6, hero.width // 240)):                              # most face area fully inside, partly-cut faces penalised, ties -> nearest the faces' centre
                    sc_ = 0.
                    for b, ar_ in zip(fb, wts):
                        inter = max(0., min(b[2], ox_ + cw_) - max(b[0], ox_)) / max(1., b[2] - b[0])
                        sc_ += ar_ * (1. if inter > .97 else -.6 * (inter > .05) * (1 - inter))
                    sc_ = sc_ / float(wts.sum()) - .0004 * abs((ox_ + cw_ / 2) - cx_) / max(1, cw_) * 100
                    if best_ is None or sc_ > best_[0]: best_ = (sc_, ox_)
                ox = best_[1]
                return _ret(ox, cw_)
        except Exception: pass
    if SUBJECT_ON and hero.width / hero.height > 1.5:                                         # wide key art -> portrait window: pan so the subject mass is inside and NOT sliced by the left / right edge
        try:
            import vhs_models as VM; sa = VM.subject_alpha(np.asarray(hero.convert('RGB')))
            if sa is not None and sa[1].get('area', 0) > .03:
                al = sa[0]; ch_ = hero.height; cw_ = int(round(ch_ * w / h)); col = al.sum(0); cs = np.cumsum(col) / (col.sum() + 1e-6); x0_ = int(np.searchsorted(cs, .03)); x1_ = int(np.searchsorted(cs, .97)); cen_ = float((col * np.arange(len(col))).sum() / (col.sum() + 1e-6))
                ox = int(np.clip((x0_ + x1_) / 2 - cw_ / 2, 0, max(0, hero.width - cw_))) if (x1_ - x0_) <= cw_ * 1.05 else int(np.clip(cen_ - cw_ / 2, 0, max(0, hero.width - cw_)))      # subject fits the window: frame it whole; wider than the window: centre on its mass
                best = (0, ox)
                if best: return _ret(best[1], cw_)
        except Exception: pass
    if hero.width / hero.height > 1.5:                                                       # no faces, no clean subject mask: key art is composed around its centre, so lean on it hard (a texture at the far left beat the kneeling knight otherwise)
        g_ = cv2.GaussianBlur(cv2.cvtColor(np.asarray(hero.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2); sal_ = cv2.GaussianBlur(np.abs(cv2.Sobel(g_, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g_, cv2.CV_32F, 0, 1)), (0, 0), 9).sum(0); cw_ = int(round(hero.height * w / h))
        if cw_ < len(sal_):
            cs_ = np.concatenate([[0], np.cumsum(sal_)]); sc_ = (cs_[cw_:] - cs_[:-cw_]) * (1 - .7 * np.abs(np.linspace(-1, 1, len(cs_) - cw_)) ** 1.2); ox = int(np.argmax(sc_)); return _ret(ox, cw_)
    return np.asarray(crop.resize((w, h), Image.LANCZOS), np.float32) / 255

def subject_edges(g):
    """share of pixels (at a fixed 400 px width, so crops of any size compare) that carry a real edge: a hazy backdrop with no subject scores under .09"""
    h_, w_ = g.shape; g4 = cv2.GaussianBlur(cv2.resize(g, (400, max(1, round(400 * h_ / w_))), interpolation=cv2.INTER_AREA), (0, 0), 1.5); return float(((np.abs(cv2.Sobel(g4, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g4, cv2.CV_32F, 0, 1))) > 40).mean())

def hero_ok(A):
    """is the cropped key art strong enough to be a cover? (rejects flat / washed-out / near-empty crops; then the capsule with its baked title is used)"""
    g = cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32); gb = cv2.GaussianBlur(g, (0, 0), 1.5)
    ed = np.abs(cv2.Sobel(gb, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gb, cv2.CV_32F, 0, 1)); en = float(ed.mean()); return g.std() / 255 >= .12 and en >= 10 and subject_edges(g) >= .09 and g.mean() / 255 <= .66 and not (float((g > 184).mean()) > .35 and float((A.max(2) - A.min(2)).mean()) < .28)     # washed-out / pale desaturated crops; + a hazy backdrop with no subject (Dave the Diver's empty reef: < 9 % of the pixels carry a real edge) is no cover either

def title_logo(title, fkey, max_w, max_h, col=(244, 238, 220)):
    """typeset title as an RGBA 'logo' (used when a game has no official logo file)"""
    ls, f = wrap2(title.upper(), fkey, max_w, 120, 26, 1); lh = int(f.size * 1.0); w_ = int(max(swidth(l, f, 1) for l in ls)) + 20
    im = Image.new('RGBA', (w_, lh * len(ls) + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(ls): spaced(d, (w_ / 2, 10 + lh * i + lh / 2), l, f, col + (255,), 1, 'm')
    return LG.fit(LG.load_logo(im, min_w=10) or im, max_w, max_h)

def circle_crop(img, cx, cy, size, out):
    s = int(img.width * size); box = (int(cx * img.width - s / 2), int(cy * img.height - s / 2), int(cx * img.width + s / 2), int(cy * img.height + s / 2))
    box = (max(0, min(img.width - s, box[0])), max(0, min(img.height - s, box[1])), 0, 0); box = (box[0], box[1], box[0] + s, box[1] + s)
    c = img.crop(box).resize((out * 3, out * 3), Image.LANCZOS); mk = Image.new('L', c.size, 0); ImageDraw.Draw(mk).ellipse([0, 0, c.width - 1, c.height - 1], fill=255)
    c.putalpha(mk); return c.resize((out, out), Image.LANCZOS)

def rounded_thumb(img, w, h, rad=6):
    t = img.convert('RGB').resize((w * 3, h * 3), Image.LANCZOS); mk = Image.new('L', t.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, t.width - 1, t.height - 1], rad * 3, fill=255)
    t = t.convert('RGBA'); t.putalpha(mk); return t.resize((w, h), Image.LANCZOS)

def chip_text_fit(txt, fkey, max_w, hi, lo):
    ls, f = wrap2(txt.upper(), fkey, max_w, hi, lo, 1); return ls[:2], f

GRADES = ('natural', 'film', 'dusk', 'matte', 'vivid')
def grade_hero(A, mode, vig=.0):
    """tonal treatment of the key art so it reads as printed stock, not a screenshot. A float (h,w,3) 0..1.
    natural: untouched | film: gentle S-curve, teal shadows / warm highlights, highlight bloom | dusk: warm cast + deep vignette | matte: lifted blacks, softened colour (faded poster) | vivid: punchier"""
    A = A.copy(); h, w = A.shape[:2]; lm = A.mean(2, keepdims=True)
    if mode == 'film':
        A = np.clip((A - .5) * 1.10 + .5, 0, 1); sh = np.clip(1 - lm * 2.2, 0, 1); hi = np.clip(lm * 2 - 1, 0, 1)
        A = A + sh * np.array([-.012, .012, .03], np.float32) + hi * np.array([.03, .012, -.02], np.float32)
        bl = cv2.GaussianBlur(np.clip(A - .72, 0, 1), (0, 0), 14); A = A + bl * .55
    elif mode == 'dusk':
        A = A * np.array([1.04, .97, .90], np.float32); vig = max(vig, .35)
    elif mode == 'matte':
        g = lm; A = g + (A - g) * .86; A = .07 + .86 * A
    elif mode == 'vivid':
        g = lm; A = g + (A - g) * 1.14; A = np.clip((A - .5) * 1.06 + .5, 0, 1)
    if vig > 0:
        yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); r_ = np.hypot((xx_ - w / 2) / (w * .62), (yy_ - h * .48) / (h * .62)); A = A * (1 - vig * np.clip(r_, 0, 1) ** 2.4)[..., None]
    return np.clip(A, 0, 1)

def dominant_hue_colour(A):
    """the picture's most representative saturated colour (k-means over a thumbnail, weighted by saturation x sqrt(share)); returns rgb float 0..1"""
    t = cv2.resize(np.clip(A, 0, 1).astype(np.float32), (48, 72), interpolation=cv2.INTER_AREA).reshape(-1, 3); cv2.setRNGSeed(3)
    _, lab, cen = cv2.kmeans(t, 5, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS); cnt = np.bincount(lab.ravel(), minlength=5) / len(t); best, bs = cen[0], -1
    for c, k in zip(cen, cnt):
        hsv = cv2.cvtColor(np.float32([[c]]), cv2.COLOR_RGB2HSV)[0, 0]; sc = k * (1 if (hsv[1] > .16 and .12 < hsv[2] < .97) else .25)            # the LARGEST coloured area names the spine (sky / ground), not a small saturated accent
        if sc > bs: bs, best = sc, c
    return best

def soft_spine_colour(A):
    """light, clean spine colour from the art's dominant hue (the pastel 'lavender Peak' look): returns an rgb 0..255 tuple"""
    c = dominant_hue_colour(A); h, s_, v_ = cv2.cvtColor(np.float32([[c]]), cv2.COLOR_RGB2HSV)[0, 0]
    rgb = cv2.cvtColor(np.float32([[[h, float(np.clip(s_ * .85, .3, .55)), float(np.clip(v_ * 1.1, .66, .82))]]]), cv2.COLOR_HSV2RGB)[0, 0]
    return tuple(int(x * 255) for x in rgb)

def flat_spine_panel(col, n):
    P = np.zeros((H, 119, 3), np.float32) + np.array(col, np.float32) / 255; xs = np.linspace(0, 1, 119)[None, :, None]; P = P * (.95 + .08 * np.sin(xs * np.pi) - .03 * xs)
    return np.clip(P + (n.hf(95, .8)[:, :119, None] - .5) * .045 + (n.lf(70, 96)[:, :119, None] - .5) * .05, 0, 1)

def art_spine_panel(Aedge, n, target=.28, Aglobal=None):
    """a spine panel (H x SPW) in the colour of the art's own left edge: hue kept, saturation lifted (real sleeves use a clean, vivid spine colour), brightness set to a mid-dark tone
    for cream type, smoothed top->bottom, grain + cylindrical sheen"""
    edge = Aedge.mean(1).astype(np.float32); sm = cv2.GaussianBlur(edge[None], (0, 0), sigmaX=70, sigmaY=.1).astype(np.float32)
    if Aglobal is not None: sm = sm * .5 + Aglobal.reshape(-1, 3).mean(0)[None, None, :] * .5          # half the picture's overall colour: steadier hue than a single edge column
    hsv = cv2.cvtColor(np.clip(sm, 0, 1).astype(np.float32), cv2.COLOR_RGB2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.45 + .10, .30, .88)
    rgb = cv2.cvtColor(hsv.astype(np.float32), cv2.COLOR_HSV2RGB)[0]; l2 = (rgb * [.2126, .7152, .0722]).sum(1, keepdims=True); rgb = rgb * np.clip(target / np.maximum(l2, .03), .25, 2.2)
    P = np.repeat(np.clip(rgb, 0, 1)[:, None, :], 119, 1); xs = np.linspace(0, 1, 119)[None, :, None]; P = P * (.94 + .10 * np.sin(xs * np.pi) - .04 * xs)
    return np.clip(P + (n.hf(95, .8)[:, :119, None] - .5) * .05, 0, 1)

def subject_crop(img, size_frac=.36, avoid_top=.2, avoid_bot=.24, avoid=(), fg=None):
    """most salient square window of the (title-free) key art, away from the bands where logos print; returns RGB square"""
    im = img.convert('RGB'); sm = np.asarray(im.resize((160, max(1, round(160 * im.height / im.width)))), np.float32); h, w = sm.shape[:2]
    g = cv2.GaussianBlur(cv2.cvtColor(sm.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.2)
    sal = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)) + 1.4 * np.abs(sm - sm.reshape(-1, 3).mean(0)).sum(2); sal = cv2.GaussianBlur(sal, (0, 0), 6)
    if fg is not None: f_ = cv2.resize(np.asarray(fg, np.float32), (w, h), interpolation=cv2.INTER_AREA); sal = sal * (.35 + .65 * np.clip(cv2.GaussianBlur(f_, (0, 0), 3), 0, 1))                # round 8 (owner: 'a character's face, avoiding the title'): the depth foreground (the subject) counts for more
    for bx_ in avoid:                                                                                                                   # baked title / logo boxes (picture px): a crop never takes lettering (the spine emblems showed 'JADE', 'ETERNAL', 'MAD')
        sx_, sy_ = w / im.width, h / im.height; sal[max(int(bx_[1] * sy_) - 4, 0):int(bx_[3] * sy_) + 5, max(int(bx_[0] * sx_) - 4, 0):int(bx_[2] * sx_) + 5] = -1e6
    sq0 = max(8, int(min(w, h) * size_frac * 1.9 if im.height > im.width else w * size_frac)); sq0 = min(sq0, w, h); ii = cv2.integral(sal); best, pos, sq = -1e18, (0, 0), sq0
    for sc_ in ((1., .8, .64, .5) if avoid else (1.,)):                                                                                    # with lettering to avoid: the window shrinks (and may start at the very top) until one clean of every title box exists
        sq_ = max(8, int(sq0 * sc_)); y_hi = max(0, min(h - sq_, int(h * (1 - avoid_bot)) - sq_)); y_lo = min(int(h * (avoid_top if sc_ == 1. else 0.)), y_hi); b_, p_ = -1e18, (0, 0)
        for y in range(y_lo, y_hi + 1, 3):
            for x in range(0, w - sq_ + 1, 3):
                v = ii[y + sq_, x + sq_] - ii[y, x + sq_] - ii[y + sq_, x] + ii[y, x]; c = 1 - .35 * abs((x + sq_ / 2) / w - .5)
                if v * c > b_: b_, p_ = v * c, (x, y)
        best, pos, sq = b_, p_, sq_
        if best > -1e5: break
    k = im.width / w; x, y = pos; return im.crop((int(x * k), int(y * k), int((x + sq) * k), int((y + sq) * k)))

def make_emblem(art, m, kind, size=66):
    """round spine emblem. kind: icon (the game's own icon) | subject (tight crop of the key art, never the logo) | monogram (initials). returns RGBA"""
    icon, hero = ASSETS.get('icon'), ASSETS.get('hero'); pic = hero if hero is not None else art                 # v3: the picture crop comes from the capsule when no hero was chosen
    if kind in ('auto', None):                                     # best available: the game's icon, unless it is flat (a plain disc / solid colour says nothing), then a crop of the picture
        flat_ = icon is not None and float(np.asarray(icon.convert('RGB').resize((64, 64)), np.float32).std(axis=(0, 1)).mean()) < 14
        if flat_: note('spine emblem', 'game icon', 'picture crop', 'the icon is a flat colour')
        kind = 'icon' if (icon is not None and not flat_) else 'subject'
    if kind == 'icon' and icon is None: kind = 'subject'; note('spine emblem', 'game icon', 'picture crop', 'no icon was supplied')
    LAYOUT['emblem_kind'] = kind
    S = size * 3; mk = Image.new('L', (S, S), 0); ImageDraw.Draw(mk).ellipse([0, 0, S - 1, S - 1], fill=255)
    if kind == 'icon':
        ic = icon.convert('RGBA').resize((S, S), Image.LANCZOS); al = np.asarray(ic)[..., 3]
        if al.min() < 200:                         # transparent icon: sit it on a plate whose tone contrasts with the glyph
            gl = float((np.asarray(ic.convert('L'), np.float32) * (al / 255.)).sum() / max((al / 255.).sum(), 1)) / 255.
            im = Image.new('RGB', (S, S), (24, 22, 24) if gl > .45 else (236, 230, 214)); im.paste(ic.convert('RGB'), (0, 0), ic.split()[3])
        else: im = ic.convert('RGB')
    elif kind == 'subject': im = subject_crop(pic, avoid=(FOCUS.get('title') or []) if pic is art else (), fg=FOCUS.get('fg') if pic is art else None).resize((S, S), Image.LANCZOS)
    else:
        a = np.asarray(art.convert('RGB').resize((32, 48)), np.float32).reshape(-1, 3).mean(0); bg = tuple(int(c * .55) for c in a); im = Image.new('RGB', (S, S), bg); d = ImageDraw.Draw(im)
        f, _ = fit_font('bebas', initials(m.title), S * .62, int(S * .55), 20); d.text((S / 2, S / 2 + S * .02), initials(m.title), font=f, fill=(244, 238, 220), anchor='mm')
    e = im.convert('RGBA'); e.putalpha(mk); return e.resize((size, size), Image.LANCZOS)

def lockup_extras(ink, cx, cy, lgw, lgh, m, variant, col, place, fsub):
    """small print around the logo: tagline with rules, studio line, or a plate"""
    d = ImageDraw.Draw(ink); sl = (m.slogan or '').upper(); f = font(fsub if fsub in ('semi', 'med', 'bebas') else 'semi', 17); _sp = globals()['spaced']
    def sp_(dd, xy, text, ff, fill, sp=0, anchor='l'):
        _sp(dd, (xy[0] + 1, xy[1] + 2), text, ff, (0, 0, 0), sp, anchor); _sp(dd, (xy[0] + 2, xy[1] + 3), text, ff, (0, 0, 0), sp, anchor); _sp(dd, xy, text, ff, fill, sp, anchor)
    yy_ = cy + lgh / 2 + 24 if place == 'top' else cy - lgh / 2 - 24
    if variant == 'tagline' and sl:
        tw = swidth(sl, f, 4); sp_(d, (cx, yy_), sl, f, col, 4, 'm'); d.line([cx - tw / 2 - 56, yy_, cx - tw / 2 - 14, yy_], fill=col, width=1); d.line([cx + tw / 2 + 14, yy_, cx + tw / 2 + 56, yy_], fill=col, width=1)
    elif variant == 'studio':
        dv = (m.dev or '').upper(); t = '' if not dv else (dv + ' PRESENTS' if dv.startswith('THE ') else 'A ' + dv + ' GAME'); f2 = font('med', 14); sp_(d, (cx, yy_), t, f2, col, 5, 'm')
    elif variant == 'plate':
        y0_, y1_ = cy - lgh / 2 - 26, cy + lgh / 2 + 26; d.line([FX_PLATE, y0_, W - 10, y0_], fill=col, width=1); d.line([FX_PLATE, y1_, W - 10, y1_], fill=col, width=1)

FX_PLATE = 140

def quiet_place(A, lh, ratio=1.35):
    """'top' / 'foot' = the end of picture A (float RGB) whose logo-sized band has clearly less edge energy (calmer = more legible), None when they are alike"""
    g = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)); b = int(lh + 90)
    et, ef = float(e[:b].mean()), float(e[-b:].mean())
    return 'top' if et * ratio < ef else 'foot' if ef * ratio < et else None

def face_cover_place(lw, lh, FW, H, y_top, y_foot, pad=18):
    """'top' / 'foot' = the end of a FW x H picture window where a lw x lh logo covers fewer faces (None when no face is covered either way)"""
    pw = prot_win(FW, H) if FOCUS else []
    if not any(kd == 'face' for _, _, kd in pw): return None
    bx = lambda y: (FW / 2 - lw / 2 - pad, y - pad, FW / 2 + lw / 2 + pad, y + lh + pad)
    ov = {p: sum(w_ * _ov(bx(y), b_) for b_, w_, kd in pw if kd == 'face') for p, y in (('top', y_top), ('foot', y_foot))}
    return None if ov['top'] == ov['foot'] else min(ov, key=ov.get)

def build_collector(art, m, st, pal, plan, n, seed):
    """black collector spine (emblem / vertical logo / framed thumbnail / genre chips / studio / VHS box) + full-bleed key art with the real logo placed on it"""
    import random
    r = random.Random(seed * 41 + 9); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    gold = (214, 176, 92); d0_ = gold if r.random() < .55 else pal['accent']; d1_ = r.choice(['gold', 'gold', 'double', 'rounded', 'ornate', 'none']); chips_n = r.choice([1, 2, 2]); d2_ = r.choice(['black', 'art', 'art', 'glass']); d3_ = r.choice(['deep', 'soft', 'sky']); d4_ = r.choice(['natural', 'film', 'film', 'dusk', 'matte', 'vivid']); d5_ = r.choice(['plain', 'plain', 'tagline', 'studio', 'plate'])      # v3: every draw is made whether or not the option is pinned, so pinning one option leaves the seed's other choices where they were
    ACC = st.accent or d0_; CR = (240, 232, 212); frame = st.frame_style or d1_; spine_style = st.spine_style or ('art' if st.spine_hue else d2_); spine_hue = st.spine_hue or d3_; grade = st.grade or d4_; lockup = st.lockup or d5_                 # (a chosen spine colour implies the artwork-coloured spine: no hidden second switch)
    place = r.choices(['top', 'foot', 'center'], [.47, .53, 0])[0]; lmode = st.logo_mode or 'auto'; FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w
    ink = Image.new('RGB', (W, H), (9, 9, 11)); d = ImageDraw.Draw(ink)
    # ---- front (v3, ONE pipeline): the picture is the capsule unless the user chose the hero (render() only passes a hero then); the real logo, the grade and the print around the logo work on either.
    #      The logo is printed whenever the picture shows no title of its own (a hero, a capsule without a baked title, or one whose title was painted out)
    HA = hero_window(hero, FW, H, seed) if hero is not None else None
    use_logo_front = bool(logo is not None and (hero is not None or title_free(art)))
    if logo is not None and not use_logo_front: note('front logo', 'logo', 'the title in the picture', 'the capsule shows its own title and it could not be painted out cleanly')
    if hero is not None: A = ink_treat(HA, n); LAYOUT['hero_used'] = True
    elif is_wide(art): A = wide_art(art, FW, H, n, seed)
    elif title_clip_risk(art, FW, H): A = fit_extend(art, FW, H, n, seed, .3)         # a side crop would slice the baked title: whole art, invented rows instead
    else:                       # capsule art (title baked in): saliency-panned crop (inventing 25% of a poster showed as tiled blocks on flat / pale posters)
        A = ink_treat(np.asarray(crop_window(art, 0, art.height, FW / H).resize((FW, H), Image.LANCZOS), np.float32) / 255, n)
    A = grade_hero(np.asarray(A, np.float32), grade, .18 if grade != 'natural' else .0)
    if hero is not None and logo is None: logo = title_logo(m.title, fbig, FW - 90, 200); use_logo_front = True
    if not use_logo_front and st.lockup not in (None, 'plain'): note('print around the logo', st.lockup, 'none', 'no logo is printed on this cover')
    if use_logo_front and place != 'center':      # put the logo where the picture is quietest (top or foot band), not over the subject
        gq = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); en_ = np.abs(cv2.Sobel(gq, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gq, cv2.CV_32F, 0, 1))
        et_, ef_ = float(en_[:260].mean()), float(en_[-300:].mean()); place = 'top' if et_ * .85 < ef_ else 'foot'
        lg_ = LG.fit(logo, FW - 84, 230); fo_ = face_cover_place(lg_.width, lg_.height, FW, H, 66, H - 70 - lg_.height)
        if fo_: place = fo_                                                                                    # eyes first: the logo goes where it covers fewer faces
    if use_logo_front:
        lw_, lh_ = (FW - 84, 230) if place != 'center' else (FW - 110, 300); lg = LG.fit(logo, lw_, lh_)
        if place == 'top': A = darken_rows(A, 0, int(lg.height + 190), .52, 1.)[:, :, :]; cy_ = 66 + lg.height / 2
        elif place == 'foot': A = darken_rows(A, H - int(lg.height + 230), H, 1., .42); cy_ = H - 70 - lg.height / 2
        else: cy_ = H * .5
    paste_arr(ink, A, FX0, 0)
    if use_logo_front:
        cx_ = FX0 + FW / 2; bgl = LG.bg_luminance(ink, (int(cx_ - lg.width / 2), int(cy_ - lg.height / 2), int(cx_ + lg.width / 2), int(cy_ + lg.height / 2)))
        lg0 = lg; lg = LG.prepare(lg, bgl, lmode, ACC); weak = lg is lg0 and not LG.legible(lg0, bgl)
        if weak:                      # a coloured logo that does not contrast with the art: darken / lighten the art behind it so it keeps its own colours
            sh = Image.new('L', (W, H), 0); sh.paste(lg.split()[3].filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(14)), (int(cx_ - lg.width / 2), int(cy_ - lg.height / 2)))
            ink.paste(Image.new('RGB', (W, H), (8, 8, 10) if LG.logo_stats(lg0)['lum'] >= bgl else (245, 240, 228)), (0, 0), sh.point(lambda v_: int(v_ * .5)))
        if lockup == 'plate':
            pl = Image.new('RGBA', (FW - 24, int(lg.height + 52)), (6, 6, 8, 150)); ink.paste(Image.new('RGB', pl.size, (6, 6, 8)), (FX0 + 12, int(cy_ - pl.height / 2)), pl.split()[3])
        put_logo(ink, lg, cx_, cy_, shadow=.6, blur=5, off=(2, 4), outline=0)
        FX_PL = FX0 + 14; globals()['FX_PLATE'] = FX_PL; lockup_extras(ink, cx_, cy_, lg.width, lg.height, m, lockup, ACC, place, fsub)
    d = ImageDraw.Draw(ink)
    # ---- frame lines on the picture
    def fr(dd, k):
        x0, y0, x1, y1 = FX0 + 14, 14, W - 14, H - 14
        if frame in ('gold', 'double'): dd.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=ACC + (230,), width=int(2 * k))
        if frame == 'double': dd.rectangle([(x0 + 7) * k, (y0 + 7) * k, (x1 - 7) * k, (y1 - 7) * k], outline=ACC + (170,), width=int(1 * k))
        if frame == 'rounded': dd.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], 30 * k, outline=ACC + (230,), width=int(2.4 * k))
        if frame == 'ornate':                  # ornate game-box frame: double rule, corner brackets and diamonds, diamonds at the mid-points
            dd.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=ACC + (235,), width=int(2.2 * k)); dd.rectangle([(x0 + 6) * k, (y0 + 6) * k, (x1 - 6) * k, (y1 - 6) * k], outline=ACC + (190,), width=int(1 * k))
            for (cx_, cy_, sx_, sy_) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
                dd.line([(cx_ + sx_ * 3) * k, (cy_ + sy_ * 26) * k, (cx_ + sx_ * 3) * k, (cy_ + sy_ * 3) * k, (cx_ + sx_ * 26) * k, (cy_ + sy_ * 3) * k], fill=ACC + (235,), width=int(3 * k))
                dd.polygon([((cx_ + sx_ * 14) * k, (cy_ + sy_ * 14) * k), ((cx_ + sx_ * 20) * k, (cy_ + sy_ * 20) * k), ((cx_ + sx_ * 14) * k, (cy_ + sy_ * 26) * k), ((cx_ + sx_ * 8) * k, (cy_ + sy_ * 20) * k)], fill=ACC + (235,))
            for (mx_, my_) in (((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)):
                dd.polygon([((mx_ - 7) * k, my_ * k), (mx_ * k, (my_ - 7) * k), ((mx_ + 7) * k, my_ * k), (mx_ * k, (my_ + 7) * k)], fill=ACC + (235,))
    if frame != 'none': put(ink, ss_layer(fr)); d = ImageDraw.Draw(ink)
    # ---- spine
    SACC = ACC
    if spine_style == 'art' or spine_style == 'glass':
        if spine_style == 'art' and spine_hue in ('soft', 'sky'):
            ca = np.asarray(art.convert('RGB').resize((96, 144)), np.float32) / 255; P = flat_spine_panel(soft_spine_colour(ca[:56] if spine_hue == 'sky' else ca), n)      # sky = the top band's colour (the lavender-Peak look)       # the capsule is the artwork the user picked: its colours name the spine
        elif spine_style == 'art': P = art_spine_panel(A[:, :36], n, .27, A[::6, ::6])
        else: P = frosted_spine(A[:, :SPW + 30], 12, target=.26)[:, :SPW]
        paste_arr(ink, P, 0, 0); pm = np.array([int(x * 255) for x in P.reshape(-1, 3).mean(0)]); light_sp = lum(tuple(int(c) for c in pm)) > .34
        if light_sp: CR = (28, 22, 30)                                    # dark type on a light spine
        SACC = tuple(int(c) for c in (np.array(CR) * .82 + pm * .18))
        d = ImageDraw.Draw(ink); d.rectangle([SPW, 0, FX0 - 1, H], fill=tuple(int(c * .35) for c in P.reshape(-1, 3).mean(0) * 255))
    else: d.rectangle([0, 0, SPW, H], fill=(10, 9, 9)); d.rectangle([SPW, 0, FX0 - 1, H], fill=(4, 4, 4))
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([7 * k, 7 * k, (SPW - 7) * k, (H - 7) * k], 12 * k, outline=SACC + (200,), width=int(1.6 * k)))); d = ImageDraw.Draw(ink)
    cx = SPW // 2 + 1; y = 20
    ring = SACC if lum(SACC) > .12 else CR; em = make_emblem(art, m, st.emblem_src or 'auto', 66); put_xy = (cx - 33, y + 6)
    ink.paste(em.convert('RGB'), put_xy, em.split()[3]); LAYOUT.setdefault('emb', []).append((put_xy[0], put_xy[1], put_xy[0] + em.width, put_xy[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([(cx - 37) * k, (y + 2) * k, (cx + 37) * k, (y + 76) * k], outline=ring + (255,), width=int(2.6 * k)))); d = ImageDraw.Draw(ink); y = 112
    thumb_on = _po(st.spine_thumb, r.random() < .65 and not FOCUS.get('title'))                   # the thumbnail is the art: with a baked title in it the spine would show the title twice
    top_logo, bot_thumb, bot_chip, bot_studio, bot_vhs = y, (560 if thumb_on else 688), 700, 762, 808
    if logo is not None:
        sl, rot = LG.fit_spine(logo, bot_thumb - 12 - top_logo, min(92, CN.GEO.spine_label_w)); sl = LG.spine_ready(sl, .9, CR, None if lmode in ('auto', 'orig') else lmode, SACC) if lum(CR) < .3 else LG.prepare(sl, .05, 'auto' if lmode in ('auto', 'orig') else lmode, SACC)
        sl = sl.convert('RGBA'); stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, (top_logo + bot_thumb - 12) / 2 - sl.height / 2), 'spine logo', sl.split()[3], panel='spine'); LAYOUT.setdefault('logo_used', []).append('spine')       # round 12 (S8, Firewatch): registered like every other spine logo, so the legibility pass on the FINISHED picture can re-tone it (the spine re-ink moved the ground under a logo that was prepared for a dark one)
    else: vspine_text(ink, m.title, fbig, 74, 24, CR, cx, (top_logo + bot_thumb - 12) / 2, bot_thumb - 12 - top_logo - 10)
    d = ImageDraw.Draw(ink)
    if thumb_on: th = rounded_thumb(art, 78, 117, 7); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 44) * k, (bot_thumb - 4) * k, (cx + 44) * k, (bot_thumb + 128) * k], 10 * k, outline=SACC + (255,), width=int(2.2 * k))))                     # round 12 (owner: 'a weird black background behind the capsule on the spine'): no solid black card behind the thumbnail, the spine's own ground shows round it
    if thumb_on: ink.paste(th.convert('RGB'), (cx - 39, bot_thumb + 2), th.split()[3]); LAYOUT.setdefault('emb', []).append((cx - 44, bot_thumb - 4, cx + 44, bot_thumb + 128)); PRINT.add('plate', (cx - 44, bot_thumb - 4, cx + 44, bot_thumb + 128), panel='spine', tags=('flush', 'bleed'))      # round 12: the framed thumbnail is a printed thing, not a 'coloured design band' (its yellow made the whole row band keep the old black ground)
    d = ImageDraw.Draw(ink)
    tags = [t for t in m.tags[:4]]; cy_ = bot_chip; made = 0
    for t in tags:
        if made >= chips_n: break
        ls, f = chip_text_fit(t, fsub, 80, 14, 9)
        if len(ls) > 1 and swidth(max(ls, key=len), f, 1) > 82: continue
        hh = 16 + len(ls) * (f.size + 1)
        if cy_ + hh > bot_studio - 6: break
        put(ink, ss_layer(lambda dd, k, cy_=cy_, hh=hh: dd.rounded_rectangle([(cx - 42) * k, cy_ * k, (cx + 42) * k, (cy_ + hh) * k], 6 * k, outline=SACC + (230,), width=int(1.8 * k)))); d = ImageDraw.Draw(ink)
        for i, l in enumerate(ls): d.text((cx, cy_ + 9 + f.size // 2 + i * (f.size + 1)), l, font=f, fill=SACC if lum(SACC) > .2 else CR, anchor='mm')
        cy_ += hh + 6; made += 1
    if PRINT.once('studio'): sm_ = studio_mark(m, CR, 90, 30, .9 if lum(CR) < .3 else .1, st.studio_style); stamp(ink, sm_.convert('RGB'), (int(cx - sm_.width / 2), int(bot_studio + 2 + (30 - sm_.height) // 2)), 'studio mark', sm_.split()[3], panel='spine')
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 38) * k, bot_vhs * k, (cx + 38) * k, (bot_vhs + 44) * k], 6 * k, outline=CR + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (cx - 40, bot_vhs + 3, cx + 40, bot_vhs + 68); d.text((cx, bot_vhs + 23), 'VHS', font=font('bebas', 32), fill=CR, anchor='mm'); spaced(d, (cx, bot_vhs + 62), 'HI-FI STEREO', font('semi', 11), CR, 1, 'm')
    if use_logo_front: LAYOUT['logo_band'] = place
    LAYOUT['box'] = (FX0 + 16, 16, W - 16, H - 16 - (240 if place == 'foot' and use_logo_front else 0)); return ink

# ---------------------------------------------------------------- rental (TSR-style) + colour-spine families (types C and B of the 55-cover reference drop)
def front_art(art, hero, logo, m, st, n, seed, w, h, fbig):
    """key-art window of size (w,h): hero crop when strong enough, else saliency-cropped capsule. returns (float array, use_logo_overlay, logo_or_typeset)"""
    HA = hero_window(hero, w, h, seed) if hero is not None else None                    # (v3: a hero is only here when the user chose it)
    if hero is not None: LAYOUT['hero_used'] = True; return grade_hero(ink_treat(HA, n), random.Random(seed * 7 + 3).choice(['natural', 'film', 'film', 'dusk', 'matte', 'vivid']), .14), True, (logo if logo is not None else title_logo(m.title, fbig, w - 60, 190))
    ul_ = bool(logo is not None and title_free(art)); lg_ = logo if ul_ else None                    # v3: a capsule that shows no title of its own takes the real logo exactly like a hero does
    if logo is not None and not ul_: note('front logo', 'logo', 'the title in the picture', 'the capsule shows its own title and it could not be painted out cleanly')
    if is_wide(art): return wide_art(art, w, h, n, seed), ul_, lg_
    ah = w * art.height / art.width
    if .8 * h <= ah <= 1.3 * h: return fit_extend(art, w, h, n, seed, .3), ul_, lg_
    if .7 * h <= ah < .8 * h and title_clip_risk(art, w, h): return fit_extend(art, w, h, n, seed, .46), ul_, lg_
    return ink_treat(np.asarray(crop_window(art, 0, art.height, w / h).resize((w, h), Image.LANCZOS), np.float32) / 255, n), ul_, lg_

def overlay_logo(ink, A, x0, y0, lg, lmode, ACC, w, place, pad=44):
    """darken the art band and composite the (prepared) logo on the quietest of top / foot. mutates ink (A already pasted at x0,y0). returns the band used"""
    h = A.shape[0]; lgf = LG.fit(lg, w - 70, 210)
    gq = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); en_ = np.abs(cv2.Sobel(gq, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gq, cv2.CV_32F, 0, 1))
    if place is None:
        place = 'top' if float(en_[:260].mean()) * .85 < float(en_[-300:].mean()) else 'foot'
        pw = prot_win(w, h) if FOCUS_ON else []
        if pw:                                                                                          # a face under the logo beats a slightly busier band
            lw_, lh_ = lgf.width, lgf.height; ov = lambda r_: sum(w2 * _ov(r_, r) / max(_area(r_), 1.) for r, w2, _ in pw)
            ot, of_ = ov((w / 2 - lw_ / 2, pad, w / 2 + lw_ / 2, pad + lh_)), ov((w / 2 - lw_ / 2, h - pad - lh_, w / 2 + lw_ / 2, h - pad))
            if abs(ot - of_) > .1: place = 'top' if ot < of_ else 'foot'
    ab = int(lgf.height + 190)
    seg = A.copy(); seg = darken_rows(seg, 0, ab, .55, 1.) if place == 'top' else darken_rows(seg, h - ab - 40, h, 1., .45); paste_arr(ink, seg, x0, y0)
    cx, cy = x0 + w / 2, (y0 + pad + lgf.height / 2) if place == 'top' else (y0 + h - pad - lgf.height / 2)
    bgl = LG.bg_luminance(ink, (int(cx - lgf.width / 2), int(cy - lgf.height / 2), int(cx + lgf.width / 2), int(cy + lgf.height / 2))); l0 = lgf; lgf = LG.prepare(lgf, bgl, lmode, ACC)
    bad_ = 0.
    try:                                                                                                # a logo can pass on AVERAGE contrast and still vanish over part of the picture (Thronefall's navy logo, its tail on a navy rock): count the glyph pixels that sit on a near-equal tone
        gx0, gy0 = int(cx - lgf.width / 2), int(cy - lgf.height / 2); bg_ = cv2.GaussianBlur(np.asarray(ink.crop((gx0, gy0, gx0 + lgf.width, gy0 + lgf.height)).convert('L'), np.float32) / 255, (0, 0), 2.5); la_ = np.asarray(lgf.split()[3], np.float32) / 255; ll_ = np.asarray(lgf.convert('L'), np.float32) / 255; gp_ = la_ > .5
        if gp_.sum() > 60: rr_ = (np.maximum(bg_, ll_) + .05) / (np.minimum(bg_, ll_) + .05); bad_ = float((rr_[gp_] < 1.7).mean())
    except Exception: pass
    if lgf is l0 and (not LG.legible(l0, bgl) or bad_ > .16):
        pd_ = 40; pa_ = Image.new('L', (lgf.width + 2 * pd_, lgf.height + 2 * pd_), 0); pa_.paste(lgf.split()[3], (pd_, pd_))                      # padded, so the blur fades out instead of being cut at the logo's own bounding box (a visible plate)
        sh = Image.new('L', (W, H), 0); sh.paste(pa_.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(14)), (int(cx - lgf.width / 2) - pd_, int(cy - lgf.height / 2) - pd_))
        ink.paste(Image.new('RGB', (W, H), (8, 8, 10) if LG.logo_stats(l0)['lum'] >= bgl else (245, 240, 228)), (0, 0), sh.point(lambda v_: int(v_ * .5)))
    put_logo(ink, lgf, cx, cy, shadow=.6, blur=5, off=(2, 4)); LAYOUT['logo_band'] = place; reg('logo', (cx - lgf.width / 2, cy - lgf.height / 2, cx + lgf.width / 2, cy + lgf.height / 2)); return place

def label_box(ink, box, text, fkey, fg, bg, line, size=None, double=True, sp=3):
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(ink); d.rectangle([x0, y0, x1, y1], fill=bg)
    if x0 >= FRONT0: reg('label box', box)
    d.rectangle([x0, y0, x1, y1], outline=line, width=3)
    if double: d.rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], outline=line, width=1)
    f, _ = fit_font(fkey, text, (x1 - x0) - 26, size or (y1 - y0 - 18), 10, sp); spaced(d, ((x0 + x1) / 2, (y0 + y1) / 2 + 1), text, f, fg, sp, 'm')

def paper_ground(n, base, vig=.16):
    a = np.array(base, np.float32)[None, None, :] * (.93 + .09 * n.lf(60, 5)[..., None] + .04 * n.hf(6, 2.5)[..., None] - .02)
    de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); a = a * (1 - vig * np.exp(-de / 40.)[..., None]); return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def build_rental(art, m, st, pal, plan, n, seed):
    """TSR-style rental sleeve: aged parchment or black card, ruled double border, RENTAL label boxes, framed picture window (or big logo + round art badge), red VHS spine blocks"""
    import random
    r = random.Random(seed * 53 + 17); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    scheme = _po(st.ground, r.choice(['parchment', 'black', 'black']), ('parchment', 'black')); dv_ = r.choices(['window', 'badge'], [.72, .28])[0]; variant = dv_ if (logo is not None and (hero is not None or title_free(art))) else 'window'            # v3: the badge variant needs the logo, not the hero
    mark = r.choice(['TSR VHS', 'TSR VHS', 'VHS']); foot = r.choice(['VHS FORMAT', 'VIDEOCASSETTE', 'HI-FI STEREO']); lbl_top = r.choice(['RENTAL', 'RENTAL', 'RENTAL', 'VIDEOCASSETTE']); lbl_bot = r.choice(['RENTAL', 'RENTAL', 'VHS FORMAT'])
    if lbl_bot == foot: foot = 'HI-FI STEREO' if foot != 'HI-FI STEREO' else 'VIDEOCASSETTE'                       # the same words must not print twice on one sleeve
    if scheme == 'parchment': BG, INK, RED, CARD = (212, 186, 138), (44, 30, 20), (168, 44, 38), (232, 214, 170)
    else: BG, INK, RED, CARD = (14, 14, 14), (236, 226, 200), (172, 50, 40), (206, 194, 160)
    ink = paper_ground(n, BG); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    # ---- ruled border
    def rules(dd, k):
        dd.rectangle([(FX0 + 10) * k, 10 * k, (W - 10) * k, (H - 10) * k], outline=INK + (255,), width=int(3 * k)); dd.rectangle([(FX0 + 17) * k, 17 * k, (W - 17) * k, (H - 17) * k], outline=INK + (255,), width=int(1 * k))
    put(ink, ss_layer(rules)); d = ImageDraw.Draw(ink)
    top_lbl = (FX0 + 24, 28, W - 26, 80) if r.random() < .5 else (W - 26 - 190, 28, W - 26, 80)
    label_box(ink, top_lbl, lbl_top, 'black', INK if scheme == 'parchment' else BG, CARD, INK if scheme == 'parchment' else BG, 40)
    bx0, by0 = FX0 + 28, 100; bw, bh = FW - 56, 640; LAYOUT['no_ribbon'] = True; LAYOUT['box'] = (bx0, by0, bx0 + bw, by0 + bh)
    if variant == 'window':
        A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, bw, bh, fbig)
        rnd = _po(st.round_window, r.random() < .45); rad = r.choice([22, 34, 48])
        if use_lg and lg is not None: overlay_logo(ink, A, bx0, by0, lg, st.logo_mode or 'auto', RED, bw, None); A = np.asarray(ink.crop((bx0, by0, bx0 + bw, by0 + bh)), np.float32) / 255
        if rnd:
            mk = Image.new('L', (bw * 3, bh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, bw * 3 - 1, bh * 3 - 1], rad * 3, fill=255); mk = mk.resize((bw, bh), Image.LANCZOS)
            ink.paste(Image.new('RGB', (bw + 16, bh + 16), CARD), (bx0 - 8, by0 - 8)); paste_arr(ink, A, bx0, by0, mk)
            put(ink, ss_layer(lambda dd, k: (dd.rounded_rectangle([(bx0 - 4) * k, (by0 - 4) * k, (bx0 + bw + 4) * k, (by0 + bh + 4) * k], (rad + 4) * k, outline=INK + (255,), width=int(3 * k)))))
        else:
            paste_arr(ink, A, bx0, by0)
            put(ink, ss_layer(lambda dd, k: (dd.rectangle([(bx0 - 4) * k, (by0 - 4) * k, (bx0 + bw + 4) * k, (by0 + bh + 4) * k], outline=INK + (255,), width=int(3 * k)))))
    else:       # badge: big logo on the card + round crop of the art
        lg = logo; lgf = LG.fit(lg, bw - 20, 170); bgl = lum(BG); lgp = LG.prepare(lgf, bgl, 'auto', RED); put_logo(ink, lgp, bx0 + bw / 2, by0 + 20 + lgf.height / 2, shadow=0)
        dia = min(bw - 30, bh - lgf.height - 80); cc = circle_crop(hero, .5, .5, .9 * hero.height / hero.width, dia) if hero is not None else circle_crop(art, .5, .42, .8, dia); cy_ = by0 + lgf.height + 60 + dia / 2
        put(ink, ss_layer(lambda dd, k: (dd.ellipse([(bx0 + bw / 2 - dia / 2 - 10) * k, (cy_ - dia / 2 - 10) * k, (bx0 + bw / 2 + dia / 2 + 10) * k, (cy_ + dia / 2 + 10) * k], fill=CARD + (255,), outline=INK + (255,), width=int(3 * k))))); ink.paste(cc.convert('RGB'), (int(bx0 + bw / 2 - dia / 2), int(cy_ - dia / 2)), cc.split()[3]); d = ImageDraw.Draw(ink)
    d = ImageDraw.Draw(ink)
    label_box(ink, (FX0 + 24, 770, FX0 + 24 + 190, 822), lbl_bot, 'black', INK if scheme == 'parchment' else BG, CARD, INK if scheme == 'parchment' else BG, 38)
    d.rectangle([W - 26 - 210, 770, W - 26, 822], outline=INK, width=3); fs, _ = fit_font('semi', foot, 190, 26, 11, 3); spaced(d, (W - 26 - 105, 797), foot, fs, INK, 3, 'm')
    ct, fc = credit(m, 430, 14, 9, 2); spaced(d, (FX0 + FW / 2, 850), ell(ct, fc, 430, 2), fc, INK, 2, 'm')
    # ---- spine
    d.rectangle([119, 0, 122, H], fill=INK if scheme == 'black' else (70, 50, 30))
    mk = (15, 18, 101, 80); d.rectangle(list(mk), fill=RED); fm, _ = fit_font('black', 'TSR', 70, 30, 10, 2)                      # round 12 (owner: 'is the rental spine centred?'): the red blocks sat 1-4 px left of the 58 px axis every other spine print uses; all three are centred on it now
    if mark == 'TSR VHS': spaced(d, (58, 36), 'TSR', fm, (250, 240, 222), 2, 'm'); spaced(d, (58, 64), 'VHS', font('black', 24), (250, 240, 222), 2, 'm')
    else: spaced(d, (58, 49), 'VHS', font('black', 30), (250, 240, 222), 2, 'm')
    tc = INK if scheme == 'parchment' else CARD
    if logo is not None:
        sl, rot = LG.fit_spine(logo, 470, 84); sl = LG.spine_ready(sl, lum(BG), tc, st.logo_mode, RED)
        ink.paste(sl.convert('RGB'), (int(58 - sl.width / 2), int(360 - sl.height / 2)), sl.split()[3])
    else: vspine_text(ink, m.title, fbig, 78, 26, tc, 58, 360, 470)
    stud = (m.publisher or m.dev).upper(); fz, stud = fit_name('semi', stud, 90, 16, 9, 1); spaced(d, (58, 628), ell(stud, fz, 92, 1), fz, tc, 1, 'm')
    label_box(ink, (15, 660, 101, 724), 'RENTAL', 'black', (250, 240, 222), RED, tc, 26, double=False, sp=1)
    d.line([20, 748, 96, 748], fill=tc, width=2); spaced(d, (58, 768), str(m.year), font('bebas', 26), tc, 2, 'm'); spaced(d, (58, 788), catno(m), font('med', 13), tc, 1, 'm')
    LAYOUT['vhs_rect'] = (15, 806, 101, 868); d.rectangle([15, 806, 101, 868], fill=RED); d.rectangle([21, 812, 95, 862], outline=(250, 240, 222), width=2); spaced(d, (58, 837), 'VHS', font('black', 30), (250, 240, 222), 2, 'm'); return ink

def spine_colour(art, pal, soft=False):
    """a saturated, mid-dark spine colour taken from the art's own accent"""
    if soft: return soft_spine_colour(np.asarray(art.convert('RGB').resize((96, 144)), np.float32) / 255)
    h, s, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.])
    return hsv_to_rgb(float(h) * 2, float(np.clip(s * 1.15, .5, .9)), float(np.clip(v_ * 1.05, .42, .78)))

def build_colorspine(art, m, st, pal, plan, n, seed):
    """colour-spine sleeve: spine = a colour of the art, giant vertical logo/title, rating box, barcode, VHS box; front = full-bleed key art with the real logo; optional foot band"""
    import random
    r = random.Random(seed * 67 + 23); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    SC = _po(st.accent, spine_colour(art, pal, _po(st.spine_hue, r.choice(['deep', 'soft'])) == 'soft')); light = lum(SC) > .22; TX = (20, 18, 18) if light else (248, 244, 234); band = r.random() < .4; barcode_ = r.random() < .6; FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = Image.new('RGB', (W, H), SC); d = ImageDraw.Draw(ink)
    g = (n.hf(7, 1.2)[..., None] - .5) * 20; ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) + g, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    fh = H - (70 if band else 0); A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, fh, fbig)
    paste_arr(ink, A, FX0, 0)
    if use_lg and lg is not None: overlay_logo(ink, A, FX0, 0, lg, st.logo_mode or 'auto', SC, FW, None)
    d = ImageDraw.Draw(ink); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .55) for c in SC)); d.line([FX0, 0, FX0, H], fill=tuple(min(255, int(c * 1.25)) for c in SC), width=1)
    if band:
        d.rectangle([FX0, fh, W, H], fill=SC); d.line([FX0, fh, W, fh], fill=TX, width=2); pass
    # ---- spine stack: publisher chip, giant title, rating / barcode, VHS box
    stud = (m.publisher or m.dev).upper(); fz, stud = fit_name('semi', stud, 80, 16, 9, 1); cx = 60
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([14 * k, 16 * k, 106 * k, 62 * k], 7 * k, outline=TX + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink); spaced(d, (cx, 40), ell(stud, fz, 82, 1), fz, TX, 1, 'm')
    top_y, bot_y = 84, (690 if m.rating or barcode_ else 760)
    if logo is not None:
        sl, rot = LG.fit_spine(logo, bot_y - top_y, min(92, CN.GEO.spine_label_w)); sl = LG.spine_ready(sl, lum(SC), TX, st.logo_mode, TX)
        stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, (top_y + bot_y) / 2 - sl.height / 2), 'spine logo', sl.split()[3], panel='spine')
    else: vspine_text(ink, m.title, fbig, 90, 28, TX, cx, (top_y + bot_y) / 2, bot_y - top_y - 10)
    d = ImageDraw.Draw(ink); y = bot_y + 14
    if m.rating and PRINT.once('rating'): rb = rating_box(m.rating, 48); stamp(ink, rb.convert('RGB'), (cx - rb.width // 2, y), 'rating box', rb.split()[3], panel='spine'); y += rb.height + 10
    if barcode_ and y < 790: barcode(d, cx - 36, y + 2, 72, 28, TX, zlib.crc32(m.title.encode())); spaced(d, (cx, y + 40), 'COMPACT DISC' if band else catno(m), font('med', 10), TX, 1, 'm'); y += 52
    LAYOUT['vhs_rect'] = (cx - 40, 810, cx + 40, 862); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 40) * k, 810 * k, (cx + 40) * k, 862 * k], 7 * k, outline=TX + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((cx, 836), 'VHS', font=font('bebas', 36), fill=TX, anchor='mm'); spaced(d, (cx, 880), 'HI-FI STEREO', font('semi', 11), TX, 1, 'm')
    if band:                                                                                           # the foot band's credit line + rating are printed AFTER the spine stack: the spine owns the studio chip / rating, the band gets what is left
        ct, fc = credit(m, 300, 14, 9, 2); spaced(d, (FX0 + 16, fh + 35), ell(ct, fc, 300, 2), fc, TX, 2)
        if m.rating and PRINT.once('rating'): rb = rating_box(m.rating, 44); stamp(ink, rb.convert('RGB'), (W - 16 - rb.width, fh + 10), 'rating box', rb.split()[3])
    LAYOUT['no_ribbon'] = True; LAYOUT['box'] = (FX0 + 12, 12, W - 12, fh - 12); return ink

# ---------------------------------------------------------------- noir (Portal 2 reference), sleeve (numeral / fan / ring from real tape sleeves), rounded rental windows
def light_leak(ink, x0, x1, col, strength=.8, seed=0):
    """warm vertical light leak along the spine seam (as on printed black sleeves): additive gradient fading out to the right, soft vertical variation"""
    a = np.asarray(ink, np.float32); gx = np.clip(1 - (np.arange(W)[None, :, None] - x0) / (x1 - x0), 0, 1) ** 1.8; vy = (.78 + .22 * np.sin(np.linspace(0, 6.3, H) + seed))[:, None, None]
    glow = np.array(col, np.float32)[None, None, :] * gx * vy * strength; msk = (np.arange(W)[None, :, None] >= x0).astype(np.float32); a = a + glow * msk
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def build_noir(art, m, st, pal, plan, n, seed):
    """minimal black sleeve: key art full bleed (or the capsule), warm light leak at the spine seam, big logo bottom-left, plain black spine with a vertical logo + a tiny circular mark"""
    import random
    r = random.Random(seed * 83 + 29); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0
    A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, H, fbig)
    A = np.asarray(A, np.float32); A = A * (.86 + .14 * np.linspace(1, .55, H)[:, None, None])           # darker toward the foot
    ink = Image.new('RGB', (W, H), (8, 8, 9)); paste_arr(ink, A, FX0, 0)
    leak = r.choice([(255, 196, 96), (255, 150, 70), (255, 226, 150), tuple(int(c) for c in np.clip(np.array(pal['raw_accent']) * 1.2 + 40, 0, 255))])
    ink = light_leak(ink, FX0, FX0 + r.choice([70, 110, 150]), leak, r.choice([.55, .8, 1.0]), seed)
    d = ImageDraw.Draw(ink)
    if lg is None and not (FOCUS.get('title') and FOCUS.get('art') is art and not use_lg): lg = title_logo(m.title, fbig, FW - 70, 150)      # a capsule that already shows its title IS the title: no typeset second one under it (Prototype)
    side = r.choice(['l', 'l', 'r'])
    if lg is not None:
        lgf = LG.fit(lg, FW - 70, 150 if lg.width / lg.height > 2.2 else 190); lgf = LG.prepare(lgf, .12, 'auto', (244, 238, 220)); cx_ = (FX0 + 36 + lgf.width / 2) if side == 'l' else (W - 36 - lgf.width / 2)
        put_logo(ink, lgf, cx_, H - 60 - lgf.height / 2, shadow=.7, blur=6, off=(2, 4))
    d.rectangle([0, 0, 119, H], fill=(9, 9, 10)); d.rectangle([119, 0, 122, H], fill=(3, 3, 4)); d = ImageDraw.Draw(ink)
    TXC = (238, 232, 218)
    if logo is not None:
        sl, rot = LG.fit_spine(logo, 540, 84); sl = LG.spine_ready(sl, .05, TXC); stamp(ink, sl.convert('RGB'), (int(58 - sl.width / 2), int(358 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')       # centred on the spine (58 like the studio mark / emblem / VHS box), not parked at 46
    else: vspine_text(ink, m.title, fbig, 70, 26, TXC, 58, 358, 540)
    if PRINT.once('studio'): sm_ = studio_mark(m, TXC, 92, 40, .06); stamp(ink, sm_.convert('RGB'), (int(58 - sm_.width / 2), 22), 'studio mark', sm_.split()[3], panel='spine')
    em = make_emblem(art, m, st.emblem_src or 'auto', 44); ink.paste(em.convert('RGB'), (36, 768), em.split()[3]); LAYOUT.setdefault('emb', []).append(((36, 768)[0], (36, 768)[1], (36, 768)[0] + em.width, (36, 768)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([34 * k, 766 * k, 82 * k, 814 * k], outline=TXC + (255,), width=int(2 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (16, 836, 100, 878); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([16 * k, 836 * k, 100 * k, 878 * k], 6 * k, outline=TXC + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink); d.text((58, 858), 'VHS', font=font('bebas', 30), fill=TXC, anchor='mm')
    LAYOUT['box'] = (FX0 + 12, 12, W - 12, H - 220); return ink

def stripes_text(ink, text, key, size, cx, cy, cols, ground, sp=-2, top_col=None):
    """big numeral filled with horizontal stripes (Recoton-style): the upper quarter stays solid, the rest is cut into the stripe colours"""
    f2 = font(key, size * 2); w_ = int(swidth(text, f2, sp * 2)) + 80; h_ = int(size * 2.6); m_ = Image.new('L', (w_, h_), 0); spaced(ImageDraw.Draw(m_), (w_ / 2, h_ / 2), text, f2, 255, sp * 2, 'm')
    bb = m_.getbbox()
    if not bb: return 0, 0
    m_ = m_.crop(bb); m_ = m_.resize((m_.width // 2, m_.height // 2), Image.LANCZOS); fill = Image.new('RGB', m_.size, top_col or ground); fd = ImageDraw.Draw(fill); hh = m_.height; K = len(cols); top = int(hh * .26)
    for i, c in enumerate(cols): fd.rectangle([0, top + int((hh - top) * i / K), m_.width, top + int((hh - top) * (i + 1) / K)], fill=c)
    ink.paste(fill, (int(cx - m_.width / 2), int(cy - m_.height / 2)), m_); return m_.width, m_.height

def ink_on(ink, box, dark, light):
    """whichever of two inks reads better over the picture region `box` of `ink` (mean luminance of what is already printed there)"""
    a = np.asarray(ink.crop(tuple(int(v_) for v_ in box)).convert('L'), np.float32) / 255.
    return light if a.size and float(a.mean()) < .5 else dark

def build_sleeve(art, m, st, pal, plan, n, seed):
    """real-tape-sleeve language (Recoton numerals, JVC fans, Hitachi rings) wrapped round the game: motif zone up top, title band, rounded picture window, credits; spine = ground + stripe stack"""
    import random
    r = random.Random(seed * 71 + 37); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]
    motif = _po(st.motif, r.choice(['numeral', 'fan', 'ring'])); gname = _po(st.ground, r.choice(['cream', 'black', 'paper', 'cream']), GROUNDS); G = dict(GROUNDS[gname]); G['ink'] = tuple(int(c * (.80 if lum(G['bg']) > .3 else .95) + b * (.20 if lum(G['bg']) > .3 else .05)) for c, b in zip(G['ink'], G['bg'])); LAYOUT['ground'] = G['bg']        # soft ink: the type sits in the paper instead of cutting it
    cols = stripe_set(_po(st.stripes, r.choice(['rainbow', 'rainbow', 'muted', 'art', 'sunset', 'cool'])), pal); K = len(cols); FX0 = CN.GEO.face_x0; FW = W - FX0; mins = rec_mins(m)
    ink = Image.new('RGB', (W, H), G['bg']); rr = r.choice([20, 34, 46])
    tn_ = np.linspace(-1, 1, H, dtype=np.float32)[:, None, None] * (3. if gname == 'black' else -5.); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) + (n.hf(97, 1.0)[..., None] - .5) * (10 if gname == 'black' else 6) + tn_, 0, 255).astype(np.uint8))
    cx0, cy0, mw, mh = FX0 + 20, 22, FW - 40, 430
    if motif == 'numeral':
        d = ImageDraw.Draw(ink); spaced(d, (cx0, 38), 'VIDEO CASSETTE', font('mont9', 16), G['ink'], 3)
        num = str(mins if mins >= 100 else 120); sz = 118 if len(num) <= 3 else 100
        stripes_text(ink, num, 'mont9', sz, W - 30 - .31 * sz * len(num), 84, cols, G['bg'], top_col=G['ink']); d = ImageDraw.Draw(ink)
        spaced(d, (cx0, 67), 'ULTRA COLOR', font('mont7', 15), G['ink'], 3); spaced(d, (cx0, 88), 'HIGH GRADE TAPE', font('mont7', 15), G['ink'], 3)
        d.rectangle([cx0, 105, cx0 + 118, 129], outline=G['soft'], width=2); spaced(d, (cx0 + 59, 117), 'HQ RATED', font('mont7', 13), G['soft'], 2, 'm')
    elif motif == 'fan':
        def fan(dd, k):
            ox, oy = FX0 - 40, 152; sw_ = 34
            for i, c in enumerate(cols):
                a0 = np.radians(8 + i * 8.5); a1 = np.radians(8 + (i + 1) * 8.5); L = 900
                dd.polygon([(ox * k, oy * k), ((ox + L * np.cos(a0)) * k, (oy - L * np.sin(a0)) * k), ((ox + L * np.cos(a1)) * k, (oy - L * np.sin(a1)) * k)], fill=c + (255,))
        lay = ss_layer(fan); mk = Image.new('L', (W, H), 0); ImageDraw.Draw(mk).rectangle([FX0, 0, W, 152], fill=255); ink.paste(lay.convert('RGB'), (0, 0), Image.fromarray(np.minimum(np.asarray(lay.split()[3]), np.asarray(mk))))
        d = ImageDraw.Draw(ink); d.rectangle([FX0, 0, W, 6], fill=G['ink']); f1 = font('mont9', 58); hq_ = ink_on(ink, (W - 130, 24, W - 20, 120), G['ink'], G['bg']); spaced(d, (W - 24 - swidth('HQ', f1, 2), 56), 'HQ', f1, hq_, 2); spaced(d, (W - 24 - swidth(f'{mins} MIN', font('mont7', 18), 3), 100), f'{mins} MIN', font('mont7', 18), hq_, 3)
    else:
        d = ImageDraw.Draw(ink); R_ = 60; cx_, cy_ = FX0 + FW / 2, 82 + max(0, K - 5) * 4                                   # a tall stripe set needs the ring lower so the free part under the stripes still holds 'VHS'
        def ring(dd, k):
            dd.ellipse([(cx_ - R_) * k, (cy_ - R_) * k, (cx_ + R_) * k, (cy_ + R_) * k], fill=G['bg'] + (255,), outline=G['ink'] + (255,), width=int(5 * k))
        put(ink, ss_layer(ring)); disc = Image.new('L', (W * 3, H * 3), 0); ImageDraw.Draw(disc).ellipse([(cx_ - R_ + 14) * 3, (cy_ - R_ + 14) * 3, (cx_ + R_ - 14) * 3, (cy_ + R_ - 14) * 3], fill=255); disc = disc.resize((W, H), Image.LANCZOS)
        bands = Image.new('RGB', (W, H), G['bg']); bd = ImageDraw.Draw(bands)
        for i, c in enumerate(cols): bd.rectangle([0, 18 + i * 12, W, 18 + (i + 1) * 12 - 1], fill=c)                    # round 12 (owner): the stripes in the ring are the SPINE's stripes carried across (same rows, same height), seen through the round window
        ink.paste(bands, (0, 0), disc); d = ImageDraw.Draw(ink); fy0_, fy1_ = max(18 + K * 12, cy_ - R_ + 14) + 4, cy_ + R_ - 14 - 3; vs_ = int(min(22, (fy1_ - fy0_) * .9)); vy_ = (fy0_ + fy1_) / 2          # 'VHS' sits in the free part of the ring, under the stripes (it used to straddle the top stripe and lose its top)
        if vs_ >= 12: spaced(d, (cx_, vy_), 'VHS', font('mont9', vs_), G['ink'], 3, 'm')
        else: spaced(d, (cx_, cy_ + R_ * .5), 'VHS', font('mont9', 14), ink_on(ink, (cx_ - 40, cy_ + R_ * .5 - 14, cx_ + 40, cy_ + R_ * .5 + 14), G['ink'], G['bg']), 2, 'm')
        spaced(d, (cx_, cy_ + R_ + 16), '', font('mont7', 1), G['ink'], 0, 'm'); spaced(d, (cx0, 82), 'HIGH QUALITY', font('mont7', 12), G['ink'], 2); spaced(d, (W - 22 - swidth('VIDEO CASSETTE', font('mont7', 12), 2), 82), 'VIDEO CASSETTE', font('mont7', 12), G['ink'], 2)          # round 7: 14 px / 3 px tracking ran under the ring (the V was hidden)
    # ---- title band
    ty0 = 154 if motif == 'numeral' else 160; lgf = None; reg('text', (FX0 + 10, 14, W - 10, 236)); LAYOUT['win'] = (FX0 + 14, 240, W - 14, 806)                               # round 6 overhaul (PROTOTYPE): the motif zone is a 150 px header and the picture is the hero (window 316 -> 562 px tall); v2 had a 430 px motif over a letterbox window
    if logo is not None: lgf = LG.spine_ready(LG.fit_head(logo, FW - 56, 64), lum(G['bg']), G['ink'])
    if lgf is not None: ink.paste(lgf.convert('RGB'), (int(FX0 + FW / 2 - lgf.width / 2), int(ty0 + 32 - lgf.height / 2)), lgf.split()[3])
    else:
        tt_ = m.title.upper(); spaced(ImageDraw.Draw(ink), (FX0 + FW / 2, ty0 + 32), tt_, fit_font('mont9', tt_, FW - 36, 58, 20, 1)[0], G['ink'], 1, 'm')
    # ---- rounded picture window
    sy0 = 820 if K <= 5 else 800; wx, wy, ww, wh = FX0 + 18, 244, FW - 36, sy0 - 18 - 244; A = window_art(art, ww, wh, n, seed)
    mk = Image.new('L', (ww * 3, wh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, ww * 3 - 1, wh * 3 - 1], rr * 3, fill=255); mk = mk.resize((ww, wh), Image.LANCZOS)
    shd_ = np.zeros((H, W), np.float32); shd_[wy + 8:wy + 8 + wh, wx + 3:wx + 3 + ww] = np.asarray(mk, np.float32) / 255; shd_ = cv2.GaussianBlur(shd_, (0, 0), 8); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) * (1 - .30 * shd_[..., None]), 0, 255).astype(np.uint8))
    paste_arr(ink, A, wx, wy, mk)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 3) * k, (wy - 3) * k, (wx + ww + 3) * k, (wy + wh + 3) * k], (rr + 3) * k, outline=G['soft'] + (255,), width=int(2. * k)))); d = ImageDraw.Draw(ink)
    ct, fc = credit(m, FW - 40, 12, 9, 2); spaced(d, (FX0 + FW / 2, ty0 + 72), ell(ct, fc, FW - 40, 2), fc, G['soft'], 2, 'm')
    # ---- spine
    d.rectangle([0, 0, 112, H], fill=G['bg']); d.rectangle([112, 0, 115, H], fill=G['soft']); d.line([116, 0, 116, H], fill=G['ink'], width=1)
    for i, c in enumerate(cols): d.rectangle([0, 18 + i * 12, 111, 18 + (i + 1) * 12 - 1], fill=c)
    for i, c in enumerate(cols): d.rectangle([0, 820 + i * 10, 111, 820 + i * 10 + 6], fill=c) if K <= 5 else d.rectangle([0, 800 + i * 8, 111, 800 + i * 8 + 4], fill=c)
    for i, c in enumerate(cols): d.rectangle([117, 820 + i * 10, W, 820 + i * 10 + 6], fill=c) if K <= 5 else d.rectangle([117, 800 + i * 8, W, 800 + i * 8 + 4], fill=c)
    y_top = 24 + K * 12 + 14; vspine_text(ink, m.title.upper(), 'mont9', 68, 22, G['ink'], 58, (y_top + 790) / 2, 790 - y_top - 20)
    LAYOUT['box'] = (wx + 8, wy + 8, wx + ww - 8, wy + wh - 8); return ink

# ---------------------------------------------------------------- paperprint (Metal Gear / Prototype references): art printed straight onto bright paper, bold colour spine with a giant outlined logo
def edge_feather(h, w, px, sides=('l', 't', 'b', 'r')):
    m = np.ones((h, w), np.float32); yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32)
    for sd in sides:
        d_ = {'l': xx_, 'r': w - 1 - xx_, 't': yy_, 'b': h - 1 - yy_}[sd]; t = np.clip(d_ / px, 0, 1); m = np.minimum(m, t * t * (3 - 2 * t))
    return m

def outlined(logo, col, outline_col, px=3, keep=False, bg=None):
    """RGBA logo recoloured to `col` with a hard `outline_col` outline px wide (reads on any colour)"""
    if not keep and LG.logo_stats(logo)['tone_sd'] > .2: logo = LG.plates(logo)                    # a flat one-ink print of a logo with a dark plate behind its lettering (Doom's ETERNAL banner) was a solid blob: only the lettering is kept
    a = logo.split()[3]; aa_ = np.asarray(a, np.uint8); dt_ = cv2.distanceTransform((aa_ > 128).astype(np.uint8), cv2.DIST_L2, 3); core_ = dt_[dt_ > 1.]
    stroke_ = 2. * float(np.percentile(core_, 75)) if core_.size else 8.; px = int(max(1, min(px, round(stroke_ / 2.6))))
    if bg is not None and stroke_ < 9. and not keep:                                                                                          # thin lettering: no keyline at all - it prints in whichever of the two inks contrasts more with the ground
        lb_ = lum(tuple(bg)); col = outline_col if abs(lum(outline_col) - lb_) > abs(lum(col) - lb_) else col; px = 0                       # a hair-thin wordmark (Hades' serifs) drowned in a 3 px keyline and printed as a dark smudge: the keyline never exceeds ~40 % of the stroke
    pad = px + 2; big = Image.new('L', (logo.width + pad * 2, logo.height + pad * 2), 0); big.paste(a, (pad, pad)); ol = big.filter(ImageFilter.MaxFilter(px * 2 + 1)) if px > 0 else big
    out = Image.new('RGBA', big.size, outline_col + (0,)); out.putalpha(ol)
    if keep: fg = Image.new('RGBA', big.size, (0, 0, 0, 0)); fg.paste(logo, (pad, pad)); out.alpha_composite(fg); return out                  # the logo keeps its own colours (coloured / multi-colour wordmarks)
    fg = Image.new('RGBA', big.size, col + (0,)); fg.putalpha(big); out.alpha_composite(fg); return out

def build_paperprint(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 89 + 31); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0
    paper = r.choice([(246, 243, 236), (244, 240, 228), (250, 248, 244)]); acc = st.accent or (pal['raw_accent'] if lum(pal['raw_accent']) > .05 else (200, 40, 36))
    h_, s_, v_ = cv2.cvtColor(np.uint8([[acc]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); acc = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * 1.1, .6, .92)), float(np.clip(v_, .62, .88))); AINK = (250, 246, 238) if lum(acc) < .3 else (20, 18, 18)
    ink = paper_ground(n, paper, .08)
    A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, H, fbig); A = np.asarray(A, np.float32)
    msk = edge_feather(H, FW, r.choice([18, 30, 46]), ('l', 't', 'b') if r.random() < .5 else ('l', 't', 'b', 'r')); P = np.asarray(ink, np.float32)[:, FX0:] / 255
    mix = P * (1 - msk[..., None]) + A * msk[..., None]                                                    # art over paper, feathered into it
    paste_arr(ink, np.clip(mix, 0, 1), FX0, 0)
    if lg is None and logo is not None: lg = logo
    if use_lg is False and logo is not None and hero is None: lg = None            # capsule art already carries its title
    d = ImageDraw.Draw(ink)
    if lg is not None:
        lgf = LG.fit(lg, FW - 60, 150 if lg.width / lg.height > 2.2 else 200); mono_ = LG.logo_stats(lgf)['tone_sd'] < .3 and not LG.mixed(lgf); lp = outlined(lgf, (250, 248, 244), (16, 14, 14), 4, keep=LG.logo_stats(lgf)['sat'] > .33) if mono_ else lgf
        cx_ = FX0 + FW / 2; cy_ = H - 70 - lgf.height / 2
        put_logo(ink, lp, cx_, cy_, shadow=.35, blur=3, off=(1, 3))
    # ---- spine: bold colour, giant outlined logo, emblem, disc / VHS boxes, barcode
    d = ImageDraw.Draw(ink); d.rectangle([0, 0, 119, H], fill=acc); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .6) for c in acc))
    noise = (n.hf(98, .8)[:, :119, None] - .5) * 16; sp = np.asarray(ink, np.float32); sp[:, :119] += noise; ink = Image.fromarray(np.clip(sp, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    em = make_emblem(art, m, st.emblem_src or 'auto', 56); ink.paste(em.convert('RGB'), (31, 16), em.split()[3]); LAYOUT.setdefault('emb', []).append(((31, 16)[0], (31, 16)[1], (31, 16)[0] + em.width, (31, 16)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([29 * k, 14 * k, 89 * k, 74 * k], outline=AINK + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    top_y, bot_y = 92, 700
    if logo is not None:
        sl, rot = LG.fit_spine(LG.crisp(logo), bot_y - top_y, min(104, CN.GEO.spine_label_w))
        if LG.logo_stats(sl)['sat'] > .5 and LG.near_ground(sl, acc): sl = LG.plated(sl, lum(acc)); LAYOUT['spine_logo_slab'] = LG.has_slab(sl) or (.08 if lum(acc) >= .5 else .92); LAYOUT['spine_logo_plate'] = True                     # round 12 (Cyberpunk): a yellow logo on a yellow spine keeps its colours on a plate (the plate is its own tile for spine_logo_fix)
        else: sl = outlined(sl, AINK, (16, 14, 14) if lum(acc) < .3 else (250, 246, 238), 3, keep=LG.mixed(sl) or LG.logo_stats(sl)['sat'] > .33, bg=acc)
        stamp(ink, sl.convert('RGB'), (int(60 - sl.width / 2), int((top_y + bot_y) / 2 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')
    else: vspine_text(ink, m.title, fbig, 90, 28, AINK, 60, (top_y + bot_y) / 2, bot_y - top_y - 10)
    d = ImageDraw.Draw(ink)
    if PRINT.once('studio'): sm_ = studio_mark(m, AINK, 96, 34, lum(acc)); stamp(ink, sm_.convert('RGB'), (int(60 - sm_.width / 2), 708), 'studio mark', sm_.split()[3], panel='spine')
    LAYOUT['vhs_rect'] = (20, 748, 100, 790); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 748 * k, 100 * k, 790 * k], 4 * k, outline=AINK + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 769), 'VHS', font=font('bebas', 30), fill=AINK, anchor='mm')
    barcode(d, 24, 810, 72, 40, AINK, zlib.crc32(m.title.encode())); spaced(d, (60, 868), 'COMPACT DISC' if r.random() < .5 else catno(m), font('med', 10), AINK, 1, 'm')
    LAYOUT['box'] = (FX0 + 16, 16, W - 16, (H - 240) if lg is not None else (H - 60)); return ink

# ---------------------------------------------------------------- overprint (Mini Motorways reference): the user's artwork stays whole; only a vertical title, emblem and VHS mark are printed on it
def left_content(A, w=120):
    """how much 'design' (edges / text) sits in the leftmost w px, relative to the rest of the picture. >1.1 = the left strip carries real content"""
    g = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0); e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return float(e[:, :w].mean() / (e[:, w:].mean() + 1e-3))

def build_overprint(art, m, st, pal, plan, n, seed):
    """the picture IS the cover (artwork already designed, e.g. a SteamGridDB pick) and stays WHOLE. layouts:
       inset : artwork scaled to the right 480 px (nothing hidden, vertical room invented), a real spine strip beside it            [default]
       bleed : artwork full 600 px, type printed straight on its left edge, no strip. Only when that edge is quiet (low design content)
    strip looks (inset): dark | tint | paper | glass"""
    import random
    r = random.Random(seed * 97 + 41); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]; SPW = 120
    full = np.asarray(art.resize((W, H), Image.LANCZOS), np.float32) / 255 if not is_wide(art) else None
    quiet = full is not None and left_content(full) < .55 and abs(W * art.height / art.width - H) < 40
    if quiet and any(b_[0] < SPW + 10 and b_[2] > 20 and _ov(b_, (0, 0, SPW + 10, art.height)) > .02 * _area(b_) for b_ in (FOCUS.get('title') or []) for b_ in [tuple(c_ * W / art.width if i_ % 2 == 0 else c_ * H / art.height for i_, c_ in enumerate(b_))]): quiet = False          # a baked title running into the strip's 120 px would be sliced by the spine (The Finals: 'HE FINALS')
    layout = _po(st.overprint_layout, 'bleed' if (r.random() < .6 and quiet) else 'inset')
    mode = _po(st.strip, r.choice(['dark', 'dark', 'tint', 'paper', 'glass']))
    if layout == 'bleed' and not quiet: layout = 'inset'                # never print on an edge that carries the picture's own design or r.choice(['dark', 'dark', 'tint', 'paper', 'glass'])
    FW = W - SPW
    if layout == 'bleed': A = ink_treat(full, n)
    else: A = np.concatenate([np.zeros((H, SPW, 3), np.float32), window_art(art, FW, H, n, seed)], 1) if not is_wide(art) else np.concatenate([np.zeros((H, SPW, 3), np.float32), wide_art(art, FW, H, n, seed)], 1)
    if layout == 'inset':
        pic = A[:, SPW:]; c = dominant_hue_colour(pic)
        if mode == 'dark': P = np.zeros((H, SPW, 3), np.float32) + np.array([20, 18, 20], np.float32) / 255
        elif mode == 'tint': P = np.zeros((H, SPW, 3), np.float32) + np.clip(np.array(c, np.float32) * .34 + .04, 0, 1)
        elif mode == 'paper': P = np.zeros((H, SPW, 3), np.float32) + np.array([232, 224, 200], np.float32) / 255
        else: P = frosted_spine(np.concatenate([pic[:, :SPW + 10]] * 1, 1)[:, :SPW], 10, target=.26); P = P * (.33 / np.maximum(P.max(2, keepdims=True), .33)) ** 1.0      # a frosted panel is a flat mid-dark tone: no bright smear from a baked title's first letter (it swallowed Undertale's spine title)
        xs = np.linspace(0, 1, SPW)[None, :, None]; P = np.clip(P * (.95 + .08 * np.sin(xs * np.pi)) + (n.hf(94, .8)[:, :SPW, None] - .5) * .04, 0, 1); A[:, :SPW] = P
        TXC = (28, 24, 26) if mode == 'paper' else (248, 244, 232)
    else:
        TXC = (250, 248, 242) if float(A[:, :60].mean()) < .5 else (24, 22, 24)
        if TXC[0] > 200:                                                                                                 # light type on the picture's own left edge: bright detail there (Undertale's baked title row) would swallow letters; a soft scrim pulls just those spots down
            lm_ = cv2.GaussianBlur(A[:, :SPW].mean(2), (0, 0), 10); A[:, :SPW] *= (1 - .88 * np.clip((lm_ - .24) / .22, 0, 1))[..., None]
    ink = Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink); cx = 58 if layout == 'inset' else 36; sh = (layout == 'bleed')
    if layout == 'inset': d.line([SPW, 0, SPW, H], fill=(0, 0, 0), width=2); d.line([SPW + 2, 0, SPW + 2, H], fill=(236, 230, 214), width=1)
    esz = 56 if layout == 'inset' else 40; em = make_emblem(art, m, st.emblem_src or 'auto', esz); ink.paste(em.convert('RGB'), (cx - esz // 2, 24), em.split()[3]); LAYOUT.setdefault('emb', []).append(((cx - esz // 2, 24)[0], (cx - esz // 2, 24)[1], (cx - esz // 2, 24)[0] + em.width, (cx - esz // 2, 24)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([(cx - esz // 2 - 3) * k, 21 * k, (cx + esz // 2 + 3) * k, (24 + esz + 3) * k], outline=TXC + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink)
    top_y, bot_y = 24 + esz + 28, 758; thick = CN.GEO.spine_label_w if layout == 'inset' else 44
    if logo is not None and logo.width / logo.height >= 2.6:
        sl, rot = LG.fit_spine(LG.crisp(logo), bot_y - top_y, thick); sl = LG.spine_ready(sl, LG.bg_luminance(ink, (int(cx - thick / 2), top_y, int(cx + thick / 2), bot_y)), TXC, ground=LG.bg_color(ink, (int(cx - thick / 2), top_y, int(cx + thick / 2), bot_y)))          # round 12 (Cyberpunk): the REAL ground under the logo, and no baked glow (a yellow logo on a yellow spine was darkened for a white ground and printed with a black halo)
        if sh: put_logo(ink, sl, cx, (top_y + bot_y) / 2, shadow=.75 if lum(TXC) > .4 else 0., blur=4, off=(2, 3))
        else: stamp(ink, sl.convert('RGB'), (int(cx - sl.width / 2), int((top_y + bot_y) / 2 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')
    else:
        f, _ = fit_font(fbig, m.title, bot_y - top_y, 74 if layout == 'inset' else 40, 22, 1); T = Image.new('RGBA', (int(swidth(m.title, f, 1)) + 10, f.size + 24), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T), (5, (f.size + 24) // 2), m.title, f, TXC + (255,), 1); T = T.rotate(-90, expand=True)
        if sh:
            sm_ = Image.new('L', T.size, 0); sm_.paste(T.split()[3]); sm_ = sm_.filter(ImageFilter.GaussianBlur(4)).point(lambda v_: int(v_ * .75)); ink.paste(Image.new('RGB', T.size, (0, 0, 0)), (int(cx - T.width / 2) + 2, int((top_y + bot_y) / 2 - T.height / 2) + 3), sm_)
        reg_spine_title(T, int(cx - T.width / 2), int((top_y + bot_y) / 2 - T.height / 2)); ink.paste(Image.new('RGB', T.size, TXC), (int(cx - T.width / 2), int((top_y + bot_y) / 2 - T.height / 2)), T.split()[3])
    bw = 72 if layout == 'inset' else 56
    d = ImageDraw.Draw(ink); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - bw / 2) * k, 800 * k, (cx + bw / 2) * k, 846 * k], 6 * k, outline=TXC + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (cx - bw / 2, 800, cx + bw / 2, 846); d.text((cx, 824), 'VHS', font=font('bebas', 34 if layout == 'inset' else 28), fill=TXC, anchor='mm')
    if layout == 'inset': spaced(d, (cx, 866), 'HI-FI STEREO', font('semi', 10), TXC, 1, 'm')
    if ASSETS.get('_lt') and ASSETS.get('logo') is not None and ((layout == 'inset' and _title_free_pic(FW, H, seed)) or not FOCUS.get('title')):          # (bleed prints the capsule itself, baked title and all) the picture carries no title of its own (title-free hero / nothing detected): print the real logo on the foot, over a soft dark gradient
        x0_ = (SPW + 24) if layout == 'inset' else 76; ga = np.asarray(ink, np.float32); fy = np.clip((yy[:, :1] - (H - 250)) / 250, 0, 1)[..., None] ** 1.4; ga[:, x0_ - 24:] *= (1 - .62 * fy); ink = Image.fromarray(np.clip(ga, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
        logo_title(ink, st, x0_, W - 26, H - 112, 112, (250, 246, 236), .15, False, .75)
    LAYOUT['box'] = ((SPW + 14) if layout == 'inset' else 70, 14, W - 14, H - 14); return ink

# ---------------------------------------------------------------- tsrposter (No Man's Sky / Bokura references): rental-sleeve language around a rounded poster window
def build_tsrposter(art, m, st, pal, plan, n, seed):
    """cream or kraft sleeve, red VHS VIDEOCASSETTE header strip, a rounded poster window with a double red border, heavy title banner + caption, red RENTAL band with a round badge; spine = red/cream blocks with a vertical title"""
    import random
    r = random.Random(seed * 101 + 43); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]; scheme = _po(st.ground, r.choice(['cream', 'kraft', 'white']), ('cream', 'kraft', 'white'))
    BG = {'cream': (236, 222, 186), 'kraft': (206, 170, 118), 'white': (240, 236, 224)}[scheme]; RED = (180, 44, 38); DK = (44, 30, 24); FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = paper_ground(n, BG, .14); d = ImageDraw.Draw(ink); rr = r.choice([26, 40, 54]); spine_light = scheme == 'white' or r.random() < .35
    # header strip
    d.rectangle([FX0 + 10, 12, W - 10, 52], fill=RED); d.text((FX0 + 24, 33), 'VHS', font=font('black', 22), fill=(250, 240, 222), anchor='lm'); spaced(d, (FX0 + 92, 33), 'VIDEOCASSETTE', font('semi', 14), (250, 240, 222), 2)
    d.text((W - 24, 33), 'Rental', font=font('black', 20), fill=(250, 240, 222), anchor='rm')
    # rounded poster window with double border
    wx, wy, ww, wh = FX0 + 18, 70, FW - 36, 600; A = window_art(art, ww, wh, n, seed)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 14) * k, (wy - 14) * k, (wx + ww + 14) * k, (wy + wh + 14) * k], (rr + 14) * k, outline=RED + (255,), width=int(6 * k), fill=(240, 232, 208, 255))))
    mk = Image.new('L', (ww * 3, wh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, ww * 3 - 1, wh * 3 - 1], rr * 3, fill=255); mk = mk.resize((ww, wh), Image.LANCZOS); paste_arr(ink, A, wx, wy, mk)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 4) * k, (wy - 4) * k, (wx + ww + 4) * k, (wy + wh + 4) * k], (rr + 4) * k, outline=RED + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    # title banner + caption
    ty = wy + wh + 46; ls, f = wrap2(m.title.upper(), 'osw', FW - 40, 50, 26, 1); lh = int(f.size * 1.0)
    for i, l in enumerate(ls[:2]): spaced(d, (FX0 + FW / 2, ty + i * lh), l, f, DK, 1, 'm')
    cy = ty + (min(len(ls), 2) - 1) * lh + int(f.size * .62) + 14; cap = (m.slogan or ' / '.join(t for t in m.tags[:3])).upper(); fc, _ = fit_font('type', cap, FW - 50, 15, 9, 1); spaced(d, (FX0 + FW / 2, cy), cap, fc, DK, 1, 'm')
    ct, f3 = credit(m, FW - 50, 13, 9, 2); spaced(d, (FX0 + FW / 2, cy + 22), ell(ct, f3, FW - 50, 2), f3, tuple(int(c * 1.5) for c in DK), 2, 'm')
    # bottom band with round badge
    d.rectangle([FX0 + 10, 826, W - 10, 884], fill=RED); d.text((FX0 + 28, 855), 'Rental', font=font('black', 30), fill=(250, 240, 222), anchor='lm')
    bx = W - 70; put(ink, ss_layer(lambda dd, k: (dd.ellipse([(bx - 30) * k, 828 * k, (bx + 30) * k, 888 * k], fill=(240, 232, 208, 255), outline=DK + (255,), width=int(2.4 * k))))); d = ImageDraw.Draw(ink)
    d.text((bx, 850), str(rec_mins(m)), font=font('black', 22), fill=DK, anchor='mm'); d.text((bx, 870), 'MIN', font=font('semi', 11), fill=DK, anchor='mm')
    # spine
    sbg = (244, 240, 230) if spine_light else RED; stx = DK if spine_light else (250, 240, 222); d.rectangle([0, 0, 119, H], fill=sbg); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .7) for c in sbg))
    if spine_light:
        em = make_emblem(art, m, st.emblem_src or 'auto', 50); ink.paste(em.convert('RGB'), (35, 22), em.split()[3]); LAYOUT.setdefault('emb', []).append(((35, 22)[0], (35, 22)[1], (35, 22)[0] + em.width, (35, 22)[1] + em.height)); d = ImageDraw.Draw(ink); top_y = 100
    else:
        d.rectangle([12, 18, 108, 84], fill=DK); spaced(d, (60, 36), 'TSR', font('black', 24), (250, 240, 222), 2, 'm'); spaced(d, (60, 64), 'VHS', font('black', 26), (250, 240, 222), 2, 'm'); top_y = 100
    vspine_text(ink, m.title.upper(), 'osw', 74, 24, stx, 60, (top_y + 700) / 2, 700 - top_y, 1)
    d = ImageDraw.Draw(ink)
    if spine_light: spaced(d, (60, 736), 'Hi-Fi', font('black', 22), DK, 0, 'm'); spaced(d, (60, 760), 'STEREO', font('black', 18), DK, 1, 'm')
    else: d.rectangle([12, 724, 108, 776], fill=DK); d.text((60, 750), 'Rental', font=font('black', 26), fill=(250, 240, 222), anchor='mm')
    LAYOUT['vhs_rect'] = (14, 800, 106, 868); d.rectangle([14, 800, 106, 868], outline=stx, width=3); d.text((60, 834), 'VHS', font=font('black', 34), fill=stx, anchor='mm')
    LAYOUT['box'] = (wx + 6, wy + 6, wx + ww - 6, wy + wh - 6); return ink

# ---------------------------------------------------------------- memphis / brandblock / arcs (real tape-sleeve vocabulary: 80s geometric stamps, brand colour blocks, Philips-style arcs)
def memphis_shapes(dd, k, rng, cols, avoid, n_sh=26):
    """scatter Memphis-style shapes (triangle, squiggle, dots, half-circle, zigzag, ring) in the palette, skipping the `avoid` rectangles"""
    placed = 0; tries = 0
    while placed < n_sh and tries < 400:
        tries += 1; x, y = rng.uniform(130, 590), rng.uniform(10, 890); sz = rng.uniform(16, 44)
        if any(a0 - sz < x < a1 + sz and b0 - sz < y < b1 + sz for a0, b0, a1, b1 in avoid): continue
        c = tuple(cols[int(rng.integers(0, len(cols)))]) + (255,); kind = int(rng.integers(0, 6)); X, Y, S = x * k, y * k, sz * k
        if kind == 0: dd.polygon([(X, Y - S / 2), (X + S / 2, Y + S / 2), (X - S / 2, Y + S / 2)], fill=c)
        elif kind == 1:
            pts = [(X + i * S / 6, Y + (S / 5 if i % 2 else -S / 5)) for i in range(7)]; dd.line(pts, fill=c, width=int(max(3, S / 7)), joint='curve')
        elif kind == 2:
            for i in range(3):
                for j in range(2): dd.ellipse([X + i * S / 3 - S / 12, Y + j * S / 3 - S / 12, X + i * S / 3 + S / 12, Y + j * S / 3 + S / 12], fill=c)
        elif kind == 3: dd.pieslice([X - S / 2, Y - S / 2, X + S / 2, Y + S / 2], 180, 360, fill=c)
        elif kind == 4:
            for i in range(3): dd.line([X - S / 2 + i * S / 3, Y + S / 3, X + i * S / 3, Y - S / 3, X + S / 3 + i * S / 3, Y + S / 3], fill=c, width=int(max(3, S / 9)))
        else: dd.ellipse([X - S / 2, Y - S / 2, X + S / 2, Y + S / 2], outline=c, width=int(max(3, S / 8)))
        placed += 1

def build_memphis(art, m, st, pal, plan, n, seed):
    """80s geometric sleeve: pale ground scattered with Memphis shapes in the art's palette, picture window with a hard offset shadow, heavy title block, spine continues the pattern"""
    import random
    r = random.Random(seed * 113 + 47); rng = np.random.default_rng(seed + 211); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]
    BGc = r.choice([(244, 238, 224), (250, 246, 236), (238, 244, 246), (28, 28, 34)]); dark = lum(BGc) < .2; INK = (240, 234, 220) if dark else (24, 22, 30)
    base = [hsv_to_rgb((hsv_hue(pal['raw_accent']) + o) % 360, .72, .95) for o in (0, 55, 150, 210, 290)]; cols = r.sample(base, 4) if len(base) >= 4 else base
    ink = paper_ground(n, BGc, .06) if not dark else Image.new('RGB', (W, H), BGc); FX0 = CN.GEO.face_x0; wx, wy, ww, wh = FX0 + 22, 132, 440, 584
    put(ink, ss_layer(lambda dd, k: memphis_shapes(dd, k, rng, cols, [(wx - 20, wy - 20, wx + ww + 26, wy + wh + 26), (FX0 + 10, 20, W - 10, 130), (FX0 + 10, 706, W - 10, 800), (FX0 + 10, 786, W - 10, 892)], 24)))
    d = ImageDraw.Draw(ink); sx_, sy_ = r.choice([(14, 14), (-14, 14), (14, -14)]); sc = cols[0]
    d.rectangle([wx + sx_ - (0 if sx_ > 0 else 0), wy + sy_, wx + ww + sx_, wy + wh + sy_], fill=sc); d.rectangle([wx - 5, wy - 5, wx + ww + 5, wy + wh + 5], fill=INK)
    paste_arr(ink, window_art(art, ww, wh, n, seed), wx, wy); LAYOUT['box'] = (wx, wy, wx + ww, wy + wh)
    if ASSETS.get('_lt') and logo is not None: put_logo(ink, LG.spine_ready(LG.fit(logo, W - FX0 - 40, 96), lum(BGc), INK), FX0 + (W - FX0) / 2, 76, shadow=0)
    else:
        ls, f = wrap2(m.title.upper(), 'mont9', W - FX0 - 50, 62, 26, 0)
        if len(ls) > 1 and f.size > 44: ls, f = wrap2(m.title.upper(), 'mont9', W - FX0 - 50, 44, 22, 0)      # two lines must clear the picture window (top 132)
        lh = int(f.size * .98)
        for i, l in enumerate(ls[:2]): spaced(d, (FX0 + (W - FX0) / 2, 62 + i * lh - (len(ls[:2]) - 1) * lh / 2 + 14), l, f, INK, 0, 'm')
    d.rectangle([FX0 + 40, 726, W - 40, 732], fill=cols[1]); s_, f2 = tagline(m, 400, 24, 14); spaced(d, (FX0 + (W - FX0) / 2, 764), tagtxt(m, s_, font('mont5', 18), 420, 3), font('mont5', 18), INK, 3, 'm')
    ct, fc = credit(m, 420, 13, 9, 2); spaced(d, (FX0 + (W - FX0) / 2, 862), ell(ct, fc, 420, 2), fc, tuple(int(c * (1.0 if dark else .6)) for c in INK), 2, 'm')
    code_chip(d, (FX0 + 40, 800), vhs_code(m), 'mont9', 22, BGc, INK, pad=(14, 6), rad=0)
    d.rectangle([0, 0, 119, H], fill=BGc); put(ink, ss_layer(lambda dd, k: memphis_shapes(dd, k, np.random.default_rng(seed + 5), cols, [], 0))) if False else None
    sp = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp); rr_ = np.random.default_rng(seed + 9)
    for _ in range(9):
        x = rr_.uniform(14, 100); y = rr_.uniform(20, 880)
        if 150 < y < 700 and 36 < x < 84: continue
        sd.polygon([(x, y - 9), (x + 9, y + 9), (x - 9, y + 9)], fill=tuple(cols[int(rr_.integers(0, 4))]) + (255,)) if rr_.random() < .5 else sd.ellipse([x - 7, y - 7, x + 7, y + 7], fill=tuple(cols[int(rr_.integers(0, 4))]) + (255,))
    ink.paste(sp.convert('RGB'), (0, 0), sp.split()[3]); d = ImageDraw.Draw(ink); d.rectangle([119, 0, 122, H], fill=INK)
    vspine_text(ink, m.title.upper(), 'mont9', 60, 22, INK, 60, 440, 560); LAYOUT['vhs_rect'] = (14, 806, 106, 868); d.rectangle([14, 806, 106, 868], outline=INK, width=3); d.text((60, 837), 'VHS', font=font('mont9', 30), fill=INK, anchor='mm'); return ink

def build_brandblock(art, m, st, pal, plan, n, seed):
    """tape-brand colour block (Kodak yellow/black, Agfa red/white, BASF blue/white, TDK black/rainbow): one loud colour ground, diagonal second-colour wedge, heavy title, picture window, HQ + recording table"""
    import random
    r = random.Random(seed * 127 + 53); fsub, fbig = MOOD_FONTS[mood_of(m)]; logo = ASSETS.get('logo')
    A_, B_ = ((tuple(st.accent), (16, 16, 18)) if isinstance(st.accent[0], (int, float)) else st.accent) if st.accent else r.choice([((250, 202, 20), (16, 16, 18)), ((200, 30, 38), (246, 244, 238)), ((20, 70, 168), (246, 244, 238)), ((16, 16, 18), (250, 202, 20)), ((244, 244, 238), (200, 30, 38)), ((12, 120, 84), (246, 244, 238))]) if not st.accent else (st.accent, (16, 16, 18))
    ink = Image.new('RGB', (W, H), A_); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    put(ink, ss_layer(lambda dd, k: dd.polygon([(FX0 * k, 640 * k), (W * k, 470 * k), (W * k, H * k), (FX0 * k, H * k)], fill=B_ + (255,))))
    for i, off in enumerate((26, 52)): put(ink, ss_layer(lambda dd, k, off=off: dd.polygon([(FX0 * k, (640 - off) * k), (W * k, (470 - off) * k), (W * k, (462 - off) * k), (FX0 * k, (632 - off) * k)], fill=B_ + (255,))))
    d = ImageDraw.Draw(ink); tt = B_ if lum(A_) > .3 else (250, 248, 240); tt = (16, 16, 18) if lum(A_) > .3 else (250, 248, 240)
    if ASSETS.get('_lt') and logo is not None: put_logo(ink, LG.spine_ready(LG.fit(logo, FW - 50, 110), lum(A_), tt), FX0 + FW / 2, 76, shadow=0)
    else:
        ls, f = wrap2(m.title.upper(), 'osw', FW - 50, 72, 30, 1); lh = int(f.size * 1.0)
        for i, l in enumerate(ls[:2]): spaced(d, (FX0 + 26, 44 + i * lh + f.size // 2), l, f, tt, 1)
    wx, wy, ww, wh = FX0 + 18, 150, 286, 560; d.rectangle([wx - 6, wy - 6, wx + ww + 6, wy + wh + 6], fill=B_); paste_arr(ink, window_art(art, ww, wh, n, seed), wx, wy); LAYOUT['box'] = (wx, wy, wx + ww, wy + wh)
    hq = (B_ if lum(A_) > .3 else A_); hq_chip(d, W - 106, 160, tt, A_, 86, 44); s_, _ = tagline(m, 240, 22, 13); xs = W - 20
    for i, t in enumerate([x for x in (s_.replace('//', '\u00b7').split(' \u00b7 ') if '\u00b7' in s_.replace('//', '\u00b7') else s_.split(' // '))[:4]]): d.text((xs, 232 + i * 24), ell(t.upper(), font('mont7', 14), 150, 0), font=font('mont7', 14), fill=tt, anchor='rm')
    rec_table(d, W - 20 - 150, 372, 150, rec_mins(m), tt, A_, 'grid', title=True, fk='mont7')
    wtxt = (250, 248, 240) if lum(B_) < .3 else (16, 16, 18); ct, fc = credit(m, 330, 14, 9, 2); spaced(d, (FX0 + 26, 778), ell(ct, fc, 330, 2), fc, wtxt, 2); spaced(d, (FX0 + 26, 826), 'HIGH GRADE  VIDEO CASSETTE', font('mont9', 15), wtxt, 2)
    code_chip(d, (W - 122, 812), vhs_code(m), 'mont9', 22, B_, wtxt, pad=(10, 5), rad=0)
    d.rectangle([0, 0, 119, H], fill=B_); d.rectangle([119, 0, 122, H], fill=A_); vspine_text(ink, m.title.upper(), 'osw', 74, 24, A_, 60, 440, 640, 1)
    LAYOUT['vhs_rect'] = (14, 18, 106, 70); d.rectangle([14, 18, 106, 70], outline=A_, width=3); d.text((60, 44), 'VHS', font=font('black', 28), fill=A_, anchor='mm'); spaced(d, (60, 800), str(m.year), font('mont9', 22), A_, 1, 'm'); spaced(d, (60, 836), catno(m), font('mont5', 12), A_, 1, 'm'); return ink

def build_arcs(art, m, st, pal, plan, n, seed):
    """rainbow-arc sleeve v3 (round 6 overhaul, PROTOTYPE): a 70s supergraphic - one fat rainbow band runs up the side of the cover, TURNS the corner round the picture and runs off the far edge; the picture panel is the innermost shape of that turn (one big rounded corner, white mat, soft shadow), title in the clear zone above the turn, format plate in the foot. Mirrored on half the seeds; band width, corner radius and panel top are seeded. (v2 - a fan of arcs behind an arch / round window + a corner echo - is in git before round 6)"""
    import random
    r = random.Random(seed * 131 + 59); fsub, fbig = MOOD_FONTS[mood_of(m)]; logo = ASSETS.get('logo'); cols = stripe_set(_po(st.stripes, r.choice(['rainbow', 'cool', 'sunset', 'muted', 'art'])), pal); K = len(cols)
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); tint = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * .5, .12, .5)), .16)
    g0, g1 = r.choice([((226, 226, 224), (150, 152, 156)), ((240, 234, 222), (186, 176, 160)), ((60, 62, 68), (16, 16, 20)), (tuple(int(c * 1.5) for c in tint), tint), ((244, 232, 204), (222, 196, 150)), ((38, 44, 74), (12, 14, 30)), ((232, 214, 190), (196, 150, 120)), (tuple(int(c * 1.5) for c in tint), tint)]); dark = lum(g0) < .2; INK = (236, 230, 220) if dark else (58, 52, 54)                                      # softened inks: no pure black / white type on the sleeve        # v3: + warm cream, deep navy, clay, and the art-tinted ground twice (the two pale greys made most Arcs sleeves look washed out; they stay as two of eight)
    cols = [tuple(int(c * .90 + g * .10) for c, g in zip(cc, g1)) for cc in cols]                                        # the bands sit in the paper, a touch of the ground in every colour
    t = np.linspace(0, 1, H)[:, None, None]; base = (np.array(g0, np.float32) * (1 - t) + np.array(g1, np.float32) * t) * np.ones((1, W, 1), np.float32); base = base + (n.hf(99, .9)[..., None] - .5) * 10
    ink = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)); FX0 = CN.GEO.face_x0; FW = W - FX0; left = r.random() < .5                         # which foot corner the arcs rise from
    sw = r.choice([11, 13, 15]) if K <= 5 else r.choice([9, 11]); T = K * sw; R = r.choice([110, 140, 170]); x0, y0, x1, y1 = FX0 + 10 + T, r.choice([240, 254, 268]), W - 24, H - 66; ww, wh = x1 - x0, y1 - y0
    def bands(dd, k):
        for i, c in enumerate(cols): o = T - i * sw; dd.rounded_rectangle([(x0 - o) * k, (y0 - o) * k, (W + 400) * k, (H + 400) * k], (R + o) * k, fill=c + (255,))
        dd.rounded_rectangle([x0 * k, y0 * k, (W + 400) * k, (H + 400) * k], R * k, fill=(0, 0, 0, 0))
    lay = ss_layer(bands)
    def pm(w_, h_, R_):
        a = Image.new('L', (w_ * 3, h_ * 3), 0); ImageDraw.Draw(a).rounded_rectangle([0, 0, (w_ + R_ * 2) * 3, (h_ + R_ * 2) * 3], R_ * 3, fill=255); b = Image.new('L', (w_ * 3, h_ * 3), 0); ImageDraw.Draw(b).rounded_rectangle([0, 0, w_ * 3 - 1, h_ * 3 - 1], 60, fill=255)
        mk_ = Image.fromarray(np.minimum(np.asarray(a), np.asarray(b))).resize((w_, h_), Image.LANCZOS); return mk_ if left else mk_.transpose(Image.FLIP_LEFT_RIGHT)
    if not left: f_ = lay.crop((FX0, 0, W, H)).transpose(Image.FLIP_LEFT_RIGHT); lay = Image.new('RGBA', lay.size, (0, 0, 0, 0)); lay.paste(f_, (FX0, 0)); x0, x1 = FX0 + W - x1, FX0 + W - x0
    put(ink, lay); mat = pm(ww, wh, R); sh = np.zeros((H, W), np.float32); sh[y0 + 12:y0 + 12 + wh, x0 + 5:x0 + 5 + ww] = (np.asarray(mat, np.float32) / 255)[:H - y0 - 12, :W - x0 - 5]; sh = cv2.GaussianBlur(sh, (0, 0), 10); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) * (1 - .36 * sh[..., None]), 0, 255).astype(np.uint8))
    ink.paste(Image.new('RGB', (ww, wh), (246, 242, 232)), (x0, y0), mat); paste_arr(ink, window_art(art, ww - 18, wh - 18, n, seed), x0 + 9, y0 + 9, pm(ww - 18, wh - 18, R - 9)); LAYOUT['no_ribbon'] = True; LAYOUT['win'] = (x0 - T if left else x0, y0 - T, x1 if left else x1 + T, y1); LAYOUT['box'] = (x0 + 16, y0 + 16 + int(R * .42), x1 - 16, y1 - 16)
    d = ImageDraw.Draw(ink); zone_ = y0 - T - 14; Ht = int(np.clip(zone_ - 24 - 52, 62, 104)); lgA = LG.fit(logo, FW - 70, Ht + 16) if (ASSETS.get('_lt') and logo is not None) else None          # round 7 (owner): the title takes the room above the band's turn (it was a fixed 62-78 px)
    tt_ = m.title.upper(); ftt_ = None if lgA is not None else fit_font('mont9', tt_, FW - 80, Ht, 24, 2)[0]; tw_ = lgA.width if lgA is not None else swidth(tt_, ftt_, 2)
    se_ = 6; Re_ = 24 + K * se_; free_ = FW / 2 - tw_ / 2; sh_ = float(np.clip(min(Re_ + 14 - free_, free_ - 22), 0, 30)); hx_ = FX0 + FW / 2 + (-sh_ if left else sh_)                        # a title too wide for the corner echo slides (as a block) away from it
    ty = 30 + Ht / 2; sy_ = ty + Ht / 2 + 14; tgy_ = sy_ + 24; reg('text', (FX0 + 14, 24, W - 14, tgy_ + 8))
    if lgA is not None: put_logo(ink, LG.spine_ready(lgA, lum(g0), INK), hx_, ty, shadow=0)
    else: spaced(d, (hx_, ty), tt_, ftt_, INK, 2, 'm')
    ex_ = W if left else FX0                                                                                                    # the corner echo: the band's turn answered in small at the free top corner (v2 had one), only where it clears the title
    if free_ + sh_ > Re_ + 14:
        def echo(dd, k):
            for i, c in enumerate(cols): o = Re_ - i * se_; dd.ellipse([(ex_ - o) * k, -o * k, (ex_ + o) * k, o * k], fill=c + (255,))
            dd.ellipse([(ex_ - 24) * k, -24 * k, (ex_ + 24) * k, 24 * k], fill=tuple(int(c) for c in g0) + (255,))
        put(ink, ss_layer(echo)); d = ImageDraw.Draw(ink)
    for i, c in enumerate(cols): d.rectangle([hx_ - K * 22 + i * 44, sy_, hx_ - K * 22 + (i + 1) * 44 - 4, sy_ + 5], fill=c)
    s_t, _ = tagline(m, 360, 22, 13); spaced(d, (hx_, tgy_), tagtxt(m, s_t, font('mont5', 14), 380, 4), font('mont5', 14), INK, 4, 'm')
    px_ = W - 26 - 128 if left else FX0 + 26; py_ = H - 52; pw_ = 128
    d.rounded_rectangle([px_, py_, px_ + pw_, py_ + 38], 10, outline=INK, width=2); spaced(d, (px_ + pw_ / 2, py_ + 14), 'HI-FI  STEREO', font('mont9', 12), INK, 2, 'm'); spaced(d, (px_ + pw_ / 2, py_ + 28), f'{rec_mins(m)} MIN  *  HQ', font('mont5', 11), tuple(int(c * .6 + g * .4) for c, g in zip(INK, g0)), 2, 'm')
    d.rectangle([0, 0, 119, H], fill=tuple(int(c * .97) for c in g0)); sb = np.asarray(ink, np.float32); sb[:, :119] += (n.hf(97, .8)[:, :119, None] - .5) * 10; ink = Image.fromarray(np.clip(sb, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    for i, c in enumerate(cols): d.rectangle([0, 24 + i * 11, 111, 24 + (i + 1) * 11 - 1], fill=c)
    d.rectangle([112, 0, 115, H], fill=(90, 90, 94)); vspine_text(ink, m.title.upper() if r.random() < .5 else m.title, 'mont5', 54, 22, INK, 58, 450, 640, 1)
    LAYOUT['vhs_rect'] = (18, 800, 98, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([18 * k, 800 * k, 98 * k, 852 * k], 8 * k, outline=INK + (255,), width=int(2.6 * k)))); d = ImageDraw.Draw(ink); d.text((58, 826), 'VHS', font=font('mont9', 28), fill=INK, anchor='mm')
    spaced(d, (58, 872), f'{rec_mins(m)} MIN', font('mont7', 13), INK, 2, 'm'); return ink

def mask_to_window(mask, bw, bh):
    """art-sized float mask (the depth subject) -> the picture window of size bw x bh, through the crop / fit that built the window (same pairing as prot_win). None when unknown"""
    if mask is None or not FOCUS or not FOCUS.get('maps'): return None
    mp = min(FOCUS['maps'], key=lambda m_: abs(math.log(m_['asp'] / (bw / bh))))
    if abs(math.log(mp['asp'] / (bw / bh))) > .25: return None
    if mp['kind'] == 'crop': ox, oy, cw, ch = mp['src']; Mx = np.float32([[bw / cw, 0, -ox * bw / cw], [0, bh / ch, -oy * bh / ch]])
    else: k = mp['s']; kx = bw / mp['sw']; Mx = np.float32([[k * kx, 0, 0], [0, k, mp['ty']]])
    return np.clip(cv2.warpAffine(mask, Mx, (bw, bh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0), 0, 1)

def stripe_bands(bw, bh, kind, ncol, wid, th_deg, p0):
    """(band index, coverage 0..1) of ncol parallel colour bands, each `wid` px across, starting at offset p0 along the normal. kind: 'diag' runs up-right at th_deg, 'horiz' is horizontal"""
    yy_, xx_ = np.mgrid[0:bh, 0:bw].astype(np.float32); th = np.deg2rad(th_deg if kind == 'diag' else 0.)
    P = xx_ * np.sin(th) + yy_ * np.cos(th) - p0; idx = np.floor(P / wid); cov = np.clip(P + .8, 0, 1) * np.clip(ncol * wid - P + .8, 0, 1); return np.clip(idx, 0, ncol - 1).astype(np.int32), cov

def stripe_layer(bw, bh, kind, cols, wid, th_deg, p0):
    """premultiplied colour (bh,bw,3) and coverage (bh,bw) of the stripe set, drawn at 2x and averaged down so the diagonal edges are smooth"""
    idx, cov = stripe_bands(bw * 2, bh * 2, kind, len(cols), wid * 2, th_deg, p0 * 2); C = np.asarray(cols, np.float32)[idx] / 255 * cov[..., None]
    return cv2.resize(C, (bw, bh), interpolation=cv2.INTER_AREA), cv2.resize(cov, (bw, bh), interpolation=cv2.INTER_AREA)

def build_layered(art, m, st, pal, plan, n, seed):
    """full-bleed picture + a VHS stripe set printed OVER it + (when a depth map is available) the subject cut out and put back IN FRONT of the stripes: three layers of depth.
    No depth: the stripes are placed where they do not cross faces / baked titles. The baked title is never covered."""
    r = random.Random(seed * 67 + 5); FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink); d.rectangle([119, 0, W, H], fill=BLACK); spine_classic(ink, d, m, st, pal)
    hero, logo = ASSETS.get('hero'), ASSETS.get('logo'); HA = hero_window(hero, FW, H, seed) if hero is not None and logo is not None else None; use_hero = HA is not None and hero_ok(HA) and ASSETS.get('depth') is None            # with a depth map the capsule path wins: its subject can stand in front of the stripes
    if use_hero: A = np.clip(HA, 0, 1)                                                                  # title-free key art; the real logo is composited IN FRONT of the stripes afterwards
    elif is_wide(art): A = np.asarray(wide_art(art, FW, H, n, seed), np.float32); A = np.clip(A, 0, 1)
    else:
        A = fit_extend_raw(art, FW, H, seed)
        if A.shape[0] < H: A = np.concatenate([A, XL.extend_side(A, H - A.shape[0], seed + 3, 'bottom', 'soft')], 0)
        A = A[:H]
    fg0_ = (FOCUS.get('fg') if FOCUS.get('fg') is not None else FOCUS.get('fg_soft')) if FOCUS and FOCUS.get('art') is art else (FOCUS.get('fg') if FOCUS else None)
    fg = mask_to_window(fg0_, FW, H) if FOCUS and not use_hero else None; pw = prot_win(FW, H) if FOCUS else []; lplace = r.choice(['top', 'foot'])
    use_logo = bool(use_hero or (logo is not None and title_free(art)))                                    # v3: a capsule with no title of its own takes the real logo too (no hero needed)
    if use_logo:
        lgf = LG.fit(logo, FW - 70, 190); bx_ = lambda top_: (FW / 2 - lgf.width / 2 - 14, (44 if top_ else H - 44 - lgf.height) - 14, FW / 2 + lgf.width / 2 + 14, (44 + lgf.height if top_ else H - 44) + 14)
        ovs_ = {t_: sum(w_ * _ov(bx_(t_), b_) for b_, w_, kd_ in pw if kd_ == 'face') for t_ in (True, False)}
        if ovs_[True] != ovs_[False]: lplace = 'top' if ovs_[True] < ovs_[False] else 'foot'                  # the logo goes where it covers fewer faces
        else: lplace = quiet_place(A, lgf.height) or lplace                                                    # no face decides: the logo goes on the calmer band (a title over foliage / debris is unreadable)
    if use_logo: lgf = LG.fit(logo, FW - 70, 190); pw = list(pw) + [((FW / 2 - lgf.width / 2 - 14, (44 if lplace == 'top' else H - 44 - lgf.height) - 14, FW / 2 + lgf.width / 2 + 14, (44 + lgf.height if lplace == 'top' else H - 44) + 14), 3., 'title')]
    gm = mask_to_window(VS.glyph_mask(np.asarray(art.convert('RGB')), FOCUS['title']), FW, H) if FOCUS and FOCUS.get('title') and FOCUS.get('art') is art and not use_hero else None       # the baked title's own pixels
    if gm is not None: fg = gm if fg is None else np.maximum(fg, gm)
    am = cv2.cvtColor(np.uint8([[np.clip(A.reshape(-1, 3).mean(0) * 255, 0, 255)]]), cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32); sc_ = []
    for nm_ in ('rainbow', 'sunset', 'cool', 'art'):                                                    # the stripe set that stands out most from the picture's overall colour
        cs_ = cv2.cvtColor(np.uint8([stripe_set(nm_, pal)]), cv2.COLOR_RGB2LAB)[0].astype(np.float32); sc_.append((float(np.linalg.norm(cs_ - am, axis=1).min()) + r.uniform(0, 14), nm_))
    name = max(sc_)[1]; cols = stripe_set(name, pal); ncol = min(len(cols), r.choice([3, 3, 4, 4, 5])); cols = cols[:ncol] if r.random() < .5 else cols[-ncol:]
    kind = r.choices(['diag', 'horiz'], [.62, .38])[0]; th = r.choice([34, 40, 46, 52]); wid = r.uniform(15, 25) * (FW / 477.)
    th_r = np.deg2rad(th if kind == 'diag' else 0.); lo = -(ncol * wid); hi = FW * np.sin(th_r) + H * np.cos(th_r) + wid
    sal_q = None
    if fg is None:                                                                                      # no subject mask: keep the stripes off the busiest (= most important) part of the picture
        g_ = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2); sal_q = cv2.GaussianBlur(np.abs(cv2.Sobel(g_, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g_, cv2.CV_32F, 0, 1)), (0, 0), 14); sal_q = cv2.resize(sal_q, (FW // 4, H // 4)); sal_q = sal_q / (float(sal_q.sum()) + 1e-6)
    lum_ = cv2.cvtColor(np.clip(A, 0, 1).astype(np.float32), cv2.COLOR_RGB2GRAY); brm = cv2.resize(cv2.dilate(((lum_ > .72) & (cv2.GaussianBlur(np.abs(cv2.Sobel(lum_, cv2.CV_32F, 1, 0)), (0, 0), 2) > .02)).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (FW // 4, H // 4), interpolation=cv2.INTER_AREA)       # pale, contrasty pixels = lettering / emblems that a pale stripe set would swallow
    gq = brm if float(brm.sum()) > 4 else None
    def search(kind, th):
        th_r = np.deg2rad(th if kind == 'diag' else 0.); lo = -(ncol * wid); hi = FW * np.sin(th_r) + H * np.cos(th_r) + wid
        cands = np.arange(lo + ncol * wid * .5, hi - ncol * wid * .5, 9.); best = (1e9, cands[len(cands) // 2], 0.)
        for p0 in cands:                                                                                    # place the set where it hurts the fewest titles / faces and sits in the lower half
            idx, cov = stripe_bands(FW // 4, H // 4, kind, ncol, wid / 4, th, p0 / 4); band = cov > .5; cost = 0.; hit = 0.
            for (x0, y0, x1, y1), w_, kd in pw:
                if kd == 'face' and fg is not None: continue                                               # the subject will stand in front of the stripes anyway
                cx0, cy0, cx1, cy1 = [max(0, int(v_ / 4)) for v_ in (x0, y0, x1, y1)]; box = band[cy0:cy1 + 1, cx0:cx1 + 1]
                cost += (9. if kd == 'title' else 1.5) * float(box.mean()) if box.size else 0.      # titles stay clear (x3 stronger: a pale stripe under pale baked lettering ate 'PRIME TIME' on The Finals)
                if kd == 'title' and box.size: hit = max(hit, float(box.mean()))
            if gq is not None: gh = float((gq * band).sum()) / (float(gq.sum()) + 1e-3); cost += 12. * gh; hit = max(hit, gh * 1.6)                  # the baked lettering's own pixels: stripes may sit behind them but a pale set under pale glyphs eats them
            if sal_q is not None: cost += 6. * float((sal_q * band[:sal_q.shape[0], :sal_q.shape[1]]).sum())
            yc = (p0 + ncol * wid / 2 - (FW / 2) * np.sin(th_r)) / max(np.cos(th_r), .3) if kind == 'diag' else p0 + ncol * wid / 2; cost += .0016 * abs(yc - .70 * H) / max(1., H / 900)
            if cost < best[0]: best = (cost, p0, hit)
        return best
    best = search(kind, th)
    if kind == 'diag' and best[2] > .08: kind, th = 'horiz', 0; best = search(kind, th)             # no diagonal clears the lettering (a title at the top AND the foot): a flat band between them instead
    Cp, cov = stripe_layer(FW, H, kind, cols, wid, th, best[1]); cov = cov * .96
    out = A * (1 - cov[..., None]) + Cp * .96
    if fg is not None: f_ = np.clip(fg, 0, 1)[..., None] * (cov[..., None] > .02); out = out * (1 - f_) + A * f_                       # layer 3: the subject, in front of the stripes
    out = ink_treat(np.clip(out, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink); LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['layered'] = (kind, fg is not None)
    if use_logo: overlay_logo(ink, out, FX0, 0, logo, st.logo_mode or 'auto', cols[len(cols) // 2], FW, lplace); d = ImageDraw.Draw(ink)
    WH = (250, 248, 240); lines = [('VHS', 'bebas', 50), (vhs_code(m), 'bebas', 40), (r.choice(['2-4-6 HRS.', 'HI-FI STEREO', 'HIGH GRADE']), 'semi', 20)]; wmax = max(swidth(t, font(k, sz), 1) for t, k, sz in lines); hh = sum(sz + 4 for _, _, sz in lines)
    rc = slot(int(wmax) + 20, hh + 12, ['br', 'bl', 'tr', 'tl'], drop_at=.06)
    if rc:
        y = rc[1] + 8
        for t, k, sz in lines: text_shadow(ink, (rc[2] - 10 - swidth(t, font(k, sz), 1) / 2, y + sz / 2), t, font(k, sz), WH, blur_r=3, off=(1, 2), alpha=.7, sp=1); y += sz + 4
    return ink

def build_cutposter(art, m, st, pal, plan, n, seed):
    """the character CUT OUT of the picture and worked into a graphic VHS cover: paper (or bold, subject-coloured) ground, a giant tape code and a stripe set in the subject's own hues behind, the subject big in front (bleeding off the bottom), a soft shadow / offset plate,
    the title (real logo, else the baked title's own pixels) in front at the top. Needs a depth map (assets.depth: the cut-out); without one it falls back to the `layered` family."""
    fgA = _subject_gate(art)                                                                            # is the main blob a CHARACTER (compact, whole, not a ground strip / a fragment; spans most of the picture's height: legs only is a fragment)? one gate for cutposter / atari / noirpanel
    if fgA is None:                                                                                     # v3: no clean character. A family the user picked is still printed (looser cut-out, else a die-cut window of the picture); an auto draw is drawn again
        if not (st.pin or st.allowed) or _logo_card(art): return _subject_redraw(art, m, st, pal, plan, n, seed)
        fgA = _loose_subject(art, 'cutposter')
    r = random.Random(seed * 73 + 9); FX0 = CN.GEO.face_x0; FW = W - FX0; ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
    A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .12) / .75, 0, 1); sub = A[by0:by1, bx0:bx1]
    sm = (sub * al[..., None]).reshape(-1, 3).sum(0) / max(float(al.sum()), 1.); hh_, ss_, vv_ = cv2.cvtColor(np.uint8([[np.clip(sm * 255, 0, 255)]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); hue = float(hh_) * 2
    glyph = None; tb = FOCUS.get('title') or []
    tlum = float((A * (glyph[..., None] if glyph is not None else 0)).sum() / max(float(glyph.sum() * 3), 1.)) if glyph is not None else .1
    bold = (glyph is not None and tlum > .55) or r.random() < .35
    G = np.array(hsv_to_rgb(hue, min(.75, .35 + .5 * ss_), .26 if bold else .92), np.float32) / 255 if bold else np.array([244, 238, 222], np.float32) / 255
    if not bold and ss_ < .12: G = np.array([244, 238, 222], np.float32) / 255
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink); d.rectangle([119, 0, W, H], fill=BLACK); spine_classic(ink, d, m, st, pal)
    base = np.ones((H, FW, 3), np.float32) * G; lay = Image.new('RGBA', (FW, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay); code = vhs_code(m); fcode, _ = fit_font('bebas', code, FW * .95, 420, 120); tc = (G * 255 * (1.08 if bold else .93)).clip(0, 255).astype(int)
    ld.text((FW / 2, H * r.uniform(.34, .46)), code, font=fcode, fill=tuple(int(x_) for x_ in tc) + (255,), anchor='mm')                    # the giant tape code behind the subject (low contrast, printed in a tone of the ground)
    base = base * (1 - np.asarray(lay.split()[3], np.float32)[..., None] / 255) + np.asarray(lay.convert('RGB'), np.float32) / 255 * (np.asarray(lay.split()[3], np.float32)[..., None] / 255)
    cols = [hsv_to_rgb((hue + o) % 360, .88, .96) for o in (-36, -18, 0, 18, 36)]; ncol = r.choice([3, 4, 5]); cols = cols[(5 - ncol) // 2:(5 - ncol) // 2 + ncol]; kind = r.choice(['diag', 'horiz']); wid = r.uniform(18, 30)
    sh = FW * np.sin(np.deg2rad(40)) + H * np.cos(np.deg2rad(40)); p0 = (r.uniform(.45, .62) * H if kind == 'horiz' else r.uniform(.30, .50) * sh); Cp, cov = stripe_layer(FW, H, kind, cols, wid, 40, p0)
    base = base * (1 - cov[..., None]) + Cp
    scl = r.uniform(.70, .88) * H / sub.shape[0]; scl = min(scl, .98 * FW / sub.shape[1]); scl = max(scl, min(r.uniform(.5, .62) * H / sub.shape[0], 1.25 * FW / sub.shape[1]));
    sw_, sh_ = max(8, int(sub.shape[1] * scl)), max(8, int(sub.shape[0] * scl))
    S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
    ox = int(FW / 2 - sw_ / 2 + r.uniform(-.08, .08) * FW); oy = int(H - sh_ + r.uniform(0, .05) * H)                                         # bleeds slightly off the foot
    Ca = np.zeros((H, FW), np.float32); Cr = np.zeros((H, FW, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, FW), min(oy + sh_, H)
    Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
    shd = cv2.GaussianBlur(np.roll(np.roll(Ca, 12, 0), 8, 1), (0, 0), 7) * (1 - Ca); base = base * (1 - .38 * shd[..., None])                       # soft shadow on the graphic
    pl = np.roll(np.roll(Ca, -4, 1), 3, 0); pl = np.clip(cv2.dilate(pl, np.ones((3, 3), np.uint8)) - Ca, 0, 1); pcol = np.asarray(hsv_to_rgb(hue, .72, .30 if not bold else .62), np.float32) / 255; pl = cv2.GaussianBlur(pl, (0, 0), 1.1); base = base * (1 - .62 * pl[..., None]) + pcol * .62 * pl[..., None]   # round 12 (owner: 'a greenish-blueish outline around the characters is not going to pass'): the offset plate is a DARK TONE OF THE FIGURE'S OWN HUE, soft, a printed shadow - never a fixed complementary spot colour (teal / pink)
    base = base * (1 - Ca[..., None]) + Cr * Ca[..., None]
    if glyph is not None and tb:                                                                                       # the baked title's own pixels, scaled up, in front at the top
        tx0, ty0, tx1, ty1 = min(b[0] for b in tb), min(b[1] for b in tb), max(b[2] for b in tb), max(b[3] for b in tb); tx0, ty0, tx1, ty1 = int(tx0), int(ty0), int(tx1), int(ty1); tc_ = A[ty0:ty1, tx0:tx1]; ta = glyph[ty0:ty1, tx0:tx1]
        k_ = min((FW - 60) / max(tx1 - tx0, 1), 1.7); tw_, th_ = int((tx1 - tx0) * k_), int((ty1 - ty0) * k_); tc2 = cv2.resize(tc_, (tw_, th_), interpolation=cv2.INTER_CUBIC); ta2 = cv2.resize(ta, (tw_, th_), interpolation=cv2.INTER_LINEAR); px_, py_ = int(FW / 2 - tw_ / 2), 40
        reg_ = base[py_:py_ + th_, px_:px_ + tw_]; hh2, ww2 = reg_.shape[:2]; base[py_:py_ + hh2, px_:px_ + ww2] = reg_ * (1 - ta2[:hh2, :ww2, None]) + tc2[:hh2, :ww2] * ta2[:hh2, :ww2, None]
    out = ink_treat(np.clip(base, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink); LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['cutposter'] = bold
    if ASSETS.get('logo') is not None or glyph is None:                                                                # real logo (else typeset) as the title, over the top of the graphic
        lg = ASSETS.get('logo') if ASSETS.get('logo') is not None else title_logo(m.title, MOOD_FONTS[mood_of(m)][1], FW - 70, 150, (20, 20, 22) if not bold else (244, 238, 220)); lgf = LG.fit(lg, FW - 70, 170); cx_, cy_ = FX0 + FW / 2, 48 + lgf.height / 2
        bgl = LG.bg_luminance(ink, (int(cx_ - lgf.width / 2), int(cy_ - lgf.height / 2), int(cx_ + lgf.width / 2), int(cy_ + lgf.height / 2))); put_logo(ink, LG.prepare(lgf, bgl, st.logo_mode or 'auto', cols[len(cols) // 2]), cx_, cy_, shadow=.3, blur=4, off=(2, 3)); reg('logo', (cx_ - lgf.width / 2, cy_ - lgf.height / 2, cx_ + lgf.width / 2, cy_ + lgf.height / 2))
    return ink

ATARI_SETS = (((112, 212, 204), (248, 226, 68), (242, 150, 40), (226, 62, 52)),                 # Atari 2600 / Arc Raiders: cyan, yellow, orange, red
              ((126, 206, 112), (248, 222, 72), (240, 138, 46), (214, 54, 70)),
              ((84, 170, 232), (250, 230, 104), (244, 142, 92), (200, 60, 112)),
              ((250, 232, 96), (244, 160, 52), (226, 70, 58), (150, 40, 90)))

def atari_loop(w, h, cols, wd, gap, cx, cy, r_in, k=2):
    """a bundle of parallel stripes that drops down from the top edge, turns through a quarter circle and runs out to the right edge (the retro-space-age 'tube'): RGBA float (h, w, 4) in 0..1. Inner stripe first; supersampled"""
    L = Image.new('RGBA', (w * k, h * k), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    for i, c in enumerate(cols):
        R = r_in + i * (wd + gap); pts = [(cx - R, -30)] + [(cx + R * np.cos(t), cy + R * np.sin(t)) for t in np.linspace(np.pi, np.pi / 2, 28)] + [(w + 30, cy + R)]
        d.line([(x * k, y * k) for x, y in pts], fill=tuple(c) + (255,), width=int(wd * k), joint='curve')
    return np.asarray(L.resize((w, h), Image.LANCZOS), np.float32) / 255

def build_atari(art, m, st, pal, plan, n, seed):
    """Arc Raiders style (roadmap V2): a dark, paper-grained ground with a bundle of rainbow stripes that drops from the top, turns a rounded elbow and runs out to the edge; the character CUT OUT of the picture stands over the stripes (shadow + a thin offset keyline); the title is typeset small in the foot, the spine carries the big stacked title between two stripe stacks. Needs the subject cut-out (like cutposter), else falls back to `layered`"""
    fgA = _subject_gate(art)
    if fgA is None:                                                                                     # v3: as cutposter
        if not (st.pin or st.allowed) or _logo_card(art): return _subject_redraw(art, m, st, pal, plan, n, seed)
        fgA = _loose_subject(art, 'atari')
    r = random.Random(seed * 83 + 21); FX0 = CN.GEO.face_x0; FW = W - FX0; fsub, fbig = MOOD_FONTS[mood_of(m)]
    ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
    A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .28) / .4, 0, 1); al = al * al * (3 - 2 * al); sub = A[by0:by1, bx0:bx1]                              # a firm cut (a soft depth map made Stalker's soldier see-through)
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); hue = float(h_) * 2
    sl_ = float((np.clip(sub, 0, 1) @ np.array([.299, .587, .114], np.float32) * al).sum() / max(float(al.sum()), 1.))                    # a dark character (Stalker's gas-mask soldier) vanishes into a near-black ground: lift the ground to a mid tone
    G = hsv_to_rgb(hue, float(np.clip(s_ * .35, .06, .22)), r.uniform(.15, .24)) if sl_ > .3 else hsv_to_rgb(hue, float(np.clip(s_ * .4, .12, .3)), r.uniform(.46, .56)); TX = (250, 244, 230)                       # a dark, only faintly tinted ground
    cols = [tuple(c) for c in r.choice(ATARI_SETS)]; wd = r.choice([16, 18, 20]); gap = r.choice([12, 14, 16]); flip = r.random() < .5
    ink = paper_ground(n, G, .1); d = ImageDraw.Draw(ink); base = np.asarray(ink, np.float32)[:, FX0:] / 255
    nb = len(cols); pitch = wd + gap; r_in = r.uniform(40, 70); xl = r.uniform(.12, .2) * FW; cx_ = xl + r_in + (nb - 1) * pitch; cy_ = r.uniform(.56, .72) * H - r_in - (nb - 1) * pitch
    Lp = atari_loop(FW, H, cols, wd, gap, cx_, cy_, r_in)
    if flip: Lp = Lp[:, ::-1].copy()
    base = base * (1 - Lp[..., 3:4]) + (Lp[..., :3] * 1.0) * Lp[..., 3:4]
    scl = r.uniform(.86, .98) * H / sub.shape[0]; scl = min(scl, 1.08 * FW / sub.shape[1]); scl = max(scl, min(r.uniform(.62, .78) * H / sub.shape[0], 1.45 * FW / sub.shape[1]));           # v3 (owner): a wide figure (Doom Eternal's pair) was held small by the width cap: it now fills 62-78 % of the height and may run off the sides
    sw_, sh_ = max(8, int(sub.shape[1] * scl)), max(8, int(sub.shape[0] * scl))
    S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
    ox = int((FW - sw_ - r.uniform(0, .05) * FW) if not flip else r.uniform(0, .05) * FW); ox = int(np.clip(ox, 0, max(FW - sw_, 0))); oy = int(H - sh_ + r.uniform(0, .05) * H)
    Ca = np.zeros((H, FW), np.float32); Cr = np.zeros((H, FW, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, FW), min(oy + sh_, H)
    Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
    shd = cv2.GaussianBlur(np.roll(np.roll(Ca, 10, 0), 8 if not flip else -8, 1), (0, 0), 8) * (1 - Ca); base = base * (1 - .5 * shd[..., None])
    kl = np.clip(cv2.dilate(np.roll(Ca, 3 if not flip else -3, 1), np.ones((3, 3), np.uint8)) - Ca, 0, 1); base = base * (1 - .8 * kl[..., None]) + np.array([.04, .03, .05], np.float32) * .8 * kl[..., None]
    base = base * (1 - Ca[..., None]) + Cr * Ca[..., None]
    out = ink_treat(np.clip(base, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink)
    ls_, f_ = wrap2(m.title.upper(), 'mont9', FW * .52, 50, 24, 1); lh = int(f_.size * 1.02); ly = H - 40 - lh * len(ls_) - 26; tw_ = 0
    covl = float(Ca[int(ly):int(ly + lh * len(ls_)), :int(FW * .55)].mean()); covr = float(Ca[int(ly):int(ly + lh * len(ls_)), int(FW * .45):].mean())           # the title goes to the foot corner the character does not stand in
    if covl > covr + .03: flip_t = True
    elif covr > covl + .03: flip_t = False
    else: flip_t = flip
    lx = (FX0 + 30) if not flip_t else (W - 30)
    lg_a = ASSETS.get('logo') if _po(st.logo_title, random.Random(seed * 77 + 5).random() < .5) else None             # v3 (owner): the game's real logo is one of the Atari title variants (half the seeds when a logo exists; `logo_title` pins it either way)
    if lg_a is not None:
        lgf = LG.fit(trim_logo(lg_a), FW * .56, 150); cxl = lx + lgf.width / 2 if not flip_t else lx - lgf.width / 2; cyl = ly + lh * len(ls_) - lgf.height / 2
        put_logo(ink, LG.prepare(lgf, LG.bg_luminance(ink, (int(cxl - lgf.width / 2), int(cyl - lgf.height / 2), int(cxl + lgf.width / 2), int(cyl + lgf.height / 2))), st.logo_mode or 'auto', cols[1]), cxl, cyl, shadow=.6, blur=3, off=(3, 4)); reg('logo', (cxl - lgf.width / 2, cyl - lgf.height / 2, cxl + lgf.width / 2, cyl + lgf.height / 2)); d = ImageDraw.Draw(ink); ls_ = []
    for i, l in enumerate(ls_):
        fl, _ = fit_font('mont9', l, FW * .52, 52, 22, 1); tw_ = max(tw_, int(swidth(l, fl, 1)))
        xl_ = lx if not flip_t else lx - swidth(l, fl, 1)                                                      # (spaced() knows only 'l' / 'm': right-align by hand)
        for dx_, dy_, c_ in ((3, 4, (10, 8, 12)), (-1, 2, (10, 8, 12)), (0, 0, TX)): spaced(d, (xl_ + dx_, ly + lh * i + lh / 2 + dy_), l, fl, c_, 1)                  # a hard offset shadow: the title crosses the character's lighter parts
    reg('text', (lx - (0 if not flip_t else tw_), ly, lx + (tw_ if not flip_t else 0), ly + lh * len(ls_)))
    cr_, fcr = credit(m, FW * .5, 13, 9, 2); spaced(d, (lx if not flip_t else lx - swidth(cr_, fcr, 2), H - 38), cr_, fcr, tuple(int(c * .72) for c in TX), 2); reg('text', (lx - (0 if not flip_t else 160), H - 48, lx + (160 if not flip_t else 0), H - 28))
    # ---- spine: dark slab, a stripe stack at each end, the big stacked title between them
    gm_ = (Ca < .01) & (Lp[..., 3] < .01); gt_ = np.median(out[gm_], 0) if int(gm_.sum()) > 2000 else np.asarray(G, np.float32) / 255      # the spine slab takes the tone the FACE ground actually ends up at after ink_treat (Dave the Diver: a dark face beside an olive spine)
    d.rectangle([0, 0, 119, H], fill=tuple(int(np.clip(c * 255 * .86, 0, 255)) for c in gt_)); d.rectangle([119, 0, 122, H], fill=(10, 8, 10)); sw_ = 14; sg_ = 8
    t0, t1 = 24, r.choice([250, 270, 290]); b0 = r.choice([790, 810])
    for i, c in enumerate(cols):
        x = 18 + i * (sw_ + sg_); d.rectangle([x, -2, x + sw_ - 1, t1], fill=c); d.rectangle([x, b0, x + sw_ - 1, H + 2], fill=c)
    scx = 18 + ((nb - 1) * (sw_ + sg_) + sw_) / 2                                                                # the stripe stacks' centre line: title and VHS box sit ON it (the box used to sit 22 px right of it and run into the title)
    marks_ = vhs_stack(seed, TX, .9); hs_ = sum(g_.height + 12 for g_ in marks_) - 12; tend_ = b0 - 22 - hs_ - 14
    if tend_ - t1 - 36 < 300: marks_ = [glyph_mark('vhs_box', TX, w=44) or marks_[-1]]; hs_ = marks_[0].height; tend_ = b0 - 22 - hs_ - 14
    vspine_text(ink, m.title.upper(), 'mont9', 62, 24, TX, scx, (t1 + 36 + tend_) / 2, tend_ - t1 - 36, 1)
    stamp_stack(ink, marks_, scx, b0 - 22); d = ImageDraw.Draw(ink)
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['atari'] = True; LAYOUT['hero_used'] = True;      # only the cut-out character is shown: the capsule's baked title stays behind
    key_ = tuple(int(v_) for v_ in LAYOUT['box'])
    so = np.zeros((H, W), np.float32); so[:, FX0:] = Ca; FOCUS['_so'] = (key_, so)
    return ink

def build_frostlabel(art, m, st, pal, plan, n, seed):
    """roadmap V2, the second blurred-bleed-spine family: the picture runs across the whole sleeve and the spine is a frosted-glass blur of its own left edge (like `wrap`), but the print is a RENTAL-SHELF one: a cream paper label is stuck down the frosted spine (ruled, studio at the head, vertical title, VHS mark at the foot, a colour tick from the art) and a cream title plate with a double rule closes the foot of the face. The plate carries the typeset title only when the capsule has no baked one"""
    if is_wide(art): art = Image.fromarray((np.clip(wide_art(art, W, H, n, seed), 0, 1) * 255).astype(np.uint8))
    r = random.Random(seed * 97 + 13); SPW = CN.GEO.spine_w; fsub, fbig = MOOD_FONTS[mood_of(m)]
    has_baked = bool(FOCUS.get('title')); ph = r.choice([86, 96, 108]) if has_baked else r.choice([150, 170, 190])                  # the capsule already shows its title: the plate shrinks to a credit strip
    front = fit_extend_raw(art, W - SPW, H, seed); left = XL.extend_side(front, SPW, seed + 5, 'left', 'auto'); full = ink_treat(np.concatenate([left, front], 1), n, gm=window_gmask(W - SPW, H), gm_pad=SPW)
    spine = frosted_spine(full[:, :SPW], 4, target=st.spine_tone, chroma=.6); full = full.copy(); full[:, :SPW] = spine * .86
    ink = Image.fromarray((np.clip(full, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    if FOCUS_ON:                                                                                                          # a baked title / face in the foot: the plate may not cover it - it shrinks to what is left below it, or goes
        tb_ = [(b[1], b[3]) for b, _w, kd in prot_win(W - SPW, H) if b[3] > H - ph - 4 and b[1] > H * .45]
        if tb_: ph = max(0, min(ph, H - int(max(t[1] for t in tb_)) - 10))
        if ph < 56: ph = 0
    d.line([SPW - 1, 0, SPW - 1, H], fill=(14, 12, 10), width=2); d.line([SPW + 1, 0, SPW + 1, H], fill=(236, 230, 214), width=1)
    PAP = r.choice([(240, 234, 216), (246, 242, 230), (232, 224, 200)]); DK = (30, 26, 24); ac = pal['accent'] if lum(pal['accent']) < .6 else (170, 40, 40)
    # ---- spine label
    lx0, lx1, ly0, ly1 = 21, SPW - 21, 34, H - 44; paper = np.asarray(paper_ground(n, PAP, .05), np.uint8)[ly0:ly1, lx0:lx1]; msk = Image.new('L', (lx1 - lx0, ly1 - ly0), 0); ImageDraw.Draw(msk).rounded_rectangle([0, 0, lx1 - lx0 - 1, ly1 - ly0 - 1], 6, fill=255)
    sh_ = Image.new('L', (lx1 - lx0 + 14, ly1 - ly0 + 14), 0); sh_.paste(msk, (7, 7)); sh_ = sh_.filter(ImageFilter.GaussianBlur(3)).point(lambda v_: int(v_ * .5)); ink.paste(Image.new('RGB', sh_.size, (6, 6, 8)), (lx0 - 5, ly0 - 3), sh_)
    ink.paste(Image.fromarray(paper), (lx0, ly0), msk); d = ImageDraw.Draw(ink)
    for yy_ in range(ly0 + 108, ly1 - 120, 26): d.line([lx0 + 8, yy_, lx1 - 8, yy_], fill=tuple(int(c * .82) for c in PAP), width=1)
    d.rectangle([lx0 + 8, ly0 + 90, lx1 - 8, ly0 + 94], fill=ac)                                                                       # the colour tick under the head
    if PRINT.once('studio'): sm_ = studio_mark(m, DK, 58, 34, .9); stamp(ink, sm_.convert('RGB'), (int((lx0 + lx1) / 2 - sm_.width / 2), ly0 + 22), 'studio mark', sm_.split()[3], panel='spine')
    marks_ = vhs_stack(seed, DK, .86); hs_ = sum(g_.height + 12 for g_ in marks_) - 12
    if (ly1 - 72 - hs_ - 10) - (ly0 + 108) < 260: marks_ = [glyph_mark('vhs_box', DK, w=52)] if glyph_mark('vhs_box', DK, w=52) is not None else marks_[-1:]; hs_ = sum(g_.height + 12 for g_ in marks_) - 12
    top_y, bot_y = ly0 + 108, ly1 - 72 - hs_ - 10
    if ASSETS.get('logo') is not None and ASSETS.get('_lt'): vspine_text(ink, m.title.upper(), 'bebas', 62, 24, DK, 59, (top_y + bot_y) / 2, bot_y - top_y - 6, 1)
    else: vspine_text(ink, m.title.upper(), fbig if fbig in ('bebas', 'osw', 'mont9') else 'bebas', 58, 22, DK, 59, (top_y + bot_y) / 2, bot_y - top_y - 6, 1)
    stamp_stack(ink, marks_, (lx0 + lx1) / 2, ly1 - 72)
    d = ImageDraw.Draw(ink); spaced(d, ((lx0 + lx1) / 2, ly1 - 30), str(m.year), font('bebas', 24), DK, 2, 'm'); spaced(d, ((lx0 + lx1) / 2, ly1 - 56), catno(m)[:9], font('med', 12), tuple(int(c * .5) for c in DK), 1, 'm')
    # ---- face plate
    py0 = H - ph; blk = np.asarray(paper_ground(n, PAP, .05), np.uint8)[py0:H, FX0:]
    if ph == 0: LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['frostlabel'] = True; return ink                           # no room for a plate: the spine label alone
    ink.paste(Image.fromarray(blk), (FX0, py0)); d = ImageDraw.Draw(ink); d.line([FX0, py0, W, py0], fill=DK, width=4); d.line([FX0, py0 + 9, W, py0 + 9], fill=DK, width=1)
    sh2 = np.asarray(ink.crop((FX0, py0 - 14, W, py0)), np.float32) * .82; ink.paste(Image.fromarray(sh2.astype(np.uint8)), (FX0, py0 - 14))
    cx = FX0 + FW / 2
    if not has_baked:
        key = 'bebas' if fbig in ('bebas', 'osw', 'mont9') or r.random() < .55 else fbig; ls_, f_ = wrap2(m.title.upper(), key, FW - 60, 86, 34, 2); lh = int(f_.size * .96); ty = py0 + 30 + (ph - 100 - lh * len(ls_)) / 2
        for i, l in enumerate(ls_): fl, _ = fit_font(key, l, FW - 60, 90, 30, 2); spaced(d, (cx, ty + lh * i + lh / 2), l, fl, DK, 2, 'm')
    s2, f2 = tagline(m, FW - 60, 25, 15) if m.tags else ('', None)
    if s2 and not has_baked: spaced(d, (cx, H - 64), s2, f2, ac, 3, 'm')
    fill_ = has_baked and ph >= 76; compact_ = ph < 120                                                                          # a plate with only a credit line is bare paper: a light spec strip gives it a purpose (the owner 2026-11-05)
    ct, fc = credit(m, FW - 60, 17, 12, 3); spaced(d, (cx, H - (16 if (fill_ and compact_) else 30 if (not has_baked or fill_) else ph // 2 + 4)), ct, fc, tuple(int(c * .45) for c in DK), 3, 'm')
    if fill_:
        rf = random.Random(seed * 29 + 5); x0f, x1f = FX0 + 30, W - 30; y0f = py0 + (16 if compact_ else 26); y1f = H - (32 if compact_ else 56); lab = tuple(int(c * .5) for c in DK); fL = font('med', 13); fV = font('bebas', 28); code = vhs_code(m); gen = (m.tags[0] if m.tags else 'VIDEO').upper()
        if compact_ or rf.random() < .62:                                                                                  # three ruled spec cells: label over value
            cells_ = [('RUNNING TIME', code.split('-')[1] + ' MIN'), ('RELEASED', str(m.year)), rf.choice([('SOUND', 'HI-FI STEREO'), ('SOUND', 'NTSC STEREO'), ('FORMAT', 'VHS HQ'), ('GENRE', min([t_.upper() for t_ in m.tags] or ['VIDEO'], key=len)[:14])])]
            cw_ = (x1f - x0f) / 3; yc_ = (y0f + y1f) / 2; ly_, vy_, vh_ = (-10, 11, 25) if compact_ else (-15, 14, 29)
            for i, (lb_, vl_) in enumerate(cells_):
                xc_ = x0f + cw_ * (i + .5); spaced(d, (xc_, yc_ + ly_), lb_, fL, lab, 2, 'm'); fv_, _ = fit_font('bebas', vl_, cw_ - 18, vh_, 14, 1); spaced(d, (xc_, yc_ + vy_), vl_, fv_, DK, 1, 'm')
                if i: d.line([x0f + cw_ * i, yc_ - (20 if compact_ else 26), x0f + cw_ * i, yc_ + (22 if compact_ else 28)], fill=lab, width=1)
            if not compact_: d.line([x0f, yc_ - 40, x1f, yc_ - 40], fill=lab, width=1); d.line([x0f, yc_ + 42, x1f, yc_ + 42], fill=lab, width=1)
        else:                                                                                                  # a barcode + catalogue number on the left, the tag line and year on the right
            bh_ = min(46, y1f - y0f - 24); by_ = (y0f + y1f) / 2 - bh_ / 2 - 6; barcode(d, x0f + 4, int(by_), 118, bh_, DK, seed); spaced(d, (x0f + 63, by_ + bh_ + 14), catno(m)[:11], font('med', 12), lab, 2, 'm')
            d.line([x0f + 150, by_ - 2, x0f + 150, by_ + bh_ + 20], fill=lab, width=1); tg_, ft_ = tagline(m, x1f - x0f - 190, 27, 15) if m.tags else (gen, font('bebas', 25)); spaced(d, ((x0f + 160 + x1f) / 2, by_ + 10), tg_, ft_, ac, 3, 'm'); spaced(d, ((x0f + 160 + x1f) / 2, by_ + bh_ - 6), str(m.year) + '  ·  ' + code, font('bebas', 27), DK, 2, 'm')
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['frostlabel'] = True; PRINT.add('plate', (FX0, py0, W, H), tags=('flush', 'bleed')); LAYOUT.setdefault('rects', []).append(('cutout', (FX0, py0, W, H))); return ink                    # the picture runs under the plate (full panel box = the real fit); the plate is a registered print so stickers keep off it

def _flat_ground(art, region, share=.85):
    """True when the pixels of `region` (bool mask in art pixels) are one flat colour (>= `share` within 22 levels of their median): a ground, not a figure"""
    try:
        px = np.asarray(art.convert('RGB'))[region].astype(np.float32)
        if len(px) < 200: return False
        med = np.median(px, 0); return float((np.abs(px - med).max(1) < 22).mean()) >= share
    except Exception: return False

def _logo_card(art):
    """round 12 (S4, Stray): is the capsule a LOGO CARD (a flat ground whose only content is the baked title: white cat + lettering on black)? Then there is no figure to cut out and painting the title out would leave an empty field: the cut-out families cannot be honoured, even when pinned"""
    try:
        if not (FOCUS and FOCUS.get('art') is art and FOCUS.get('title')): return False
        if 'logo_card' in FOCUS: return FOCUS['logo_card']
        src_ = np.asarray(art.convert('RGB').resize((200, 300))).astype(np.float32); ct_ = np.abs(src_ - np.median(src_.reshape(-1, 3), 0)).max(2) > 45; sx, sy = 200 / art.width, 300 / art.height
        tm_ = np.zeros(ct_.shape, bool)
        for b in FOCUS['title']: tm_[max(0, int(b[1] * sy) - 3):int(b[3] * sy) + 4, max(0, int(b[0] * sx) - 3):int(b[2] * sx) + 4] = True
        FOCUS['logo_card'] = bool(.004 < float(ct_.mean()) < .30 and float((ct_ & tm_).sum()) >= .6 * float(ct_.sum()))
        return FOCUS['logo_card']
    except Exception: return False

SUBJECT_FAMS = FS.flag_tuple('subject')      # families designed around a cut-out character
def _loose_subject(art, fam):
    """v3, for a cut-out family the USER picked on a capsule with no clean character: the best cut-out there is (the one the strict gate refused, then the raw model mask), else a die-cut window of the picture (rounded, bleeding off the foot) so the family keeps its own design. Always returns a mask"""
    h, w = art.height, art.width
    if FOCUS and FOCUS.get('art') is art and FOCUS.get('title') and 'art_clean' not in FOCUS:             # round 12 (S2): these families print their OWN title; a rough cut-out / die-cut window of a picture that still carries its baked title shows it twice (Obra Dinn): paint it out of what they cut from
        FOCUS['art_clean'] = inpaint_baked(art, FOCUS['title'], max_hole=.4, gate=False, soften=True) or False
    for key in ('fg_main', 'fg_raw'):
        a = FOCUS.get(key) if FOCUS and FOCUS.get('art') is art else None
        if a is not None and a.shape[:2] == (h, w):
            b8 = (a > .5).astype(np.uint8); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); fr_ = stt[big, 4] / float(h * w)
                if .04 <= fr_ <= .8 and stt[big, 3] >= .3 * h and not _flat_ground(art, lab == big):                       # round 12 (S4, Stray): a 'character' that is one flat colour is the GROUND (the black field of a logo card), not a figure
                    note('cut-out character', 'clean character', 'rough cut-out', "the game's title is printed across the character in this picture, so it is cut out with it" if FOCUS.get('fg_title_on') else 'the picture has no single clear character: edges may be rough'); return (a * cv2.dilate((lab == big).astype(np.uint8), np.ones((7, 7), np.uint8))).astype(np.float32)
    mk = Image.new('L', (w, h), 0); ImageDraw.Draw(mk).rounded_rectangle([int(w * .12), int(h * .10), int(w * .88), h + 80], int(w * .22), fill=255)
    note('cut-out character', 'character', 'die-cut picture window', 'no character could be cut out of this picture'); return cv2.GaussianBlur(np.asarray(mk, np.float32) / 255, (0, 0), 1.2)

def _subject_redraw(art, m, st, pal, plan, n, seed):
    """v3, for an AUTO draw that landed on a cut-out family on a capsule with no clean character: the art director draws again (seeded, by the usual weights and tone rules) among the families that suit the capsule. v2 always printed `layered` here, which made layered much more common than its weight"""
    tone = tone_mult(art, m); pool_ = [f for f in (FAMILY_WEIGHTS if title_free(art) else TITLE_SAFE_FAMS) if f not in SUBJECT_FAMS and f in BUILDERS]; ws_ = [FAMILY_WEIGHTS.get(f, .05) * tone.get(f, 1.) for f in pool_]
    alt = random.Random(seed * 157 + 11).choices(pool_, ws_)[0] if sum(ws_) > 0 else 'layered'
    note('cover type', st.family, alt, 'this capsule is only a logo: there is no character to cut out' if _logo_card(art) else 'no clean character could be cut out of this picture'); LAYOUT['family'] = LAYOUT['fam'] = alt; LAYOUT['own_title'] = alt in OWN_TITLE_FAMS
    return BUILDERS[alt](art, m, replace(st, family=alt), pal, plan, n, seed)

def _subject_art(art):
    """the picture the cut-out character is taken from: the art with a title that lay across the character painted out, when _subject_gate made one"""
    c_ = FOCUS.get('art_clean') if FOCUS and FOCUS.get('art') is art else None
    return c_ if c_ else art

def _subject_gate(art):
    """the cut-out character of `art` if it is a real, whole character (same gate as cutposter / atari), else None"""
    fgA = FOCUS.get('fg_main') if FOCUS and FOCUS.get('art') is art else None
    if fgA is None: return None
    fr_ = float((fgA > .5).mean()); ys0, xs0 = np.nonzero(fgA > .5)
    if not len(ys0): return None
    dep_ = FOCUS.get('fg_by') in ('depth', 'hq')                                                                # v3: a depth cut-out is the WHOLE figure, which on most key art runs off the bottom of the picture (and these families let it bleed off the bottom anyway): the bottom edge does not count as 'cut off', and a full figure may fill a little more of the frame
    touch = int(xs0.min() <= 2) + int(ys0.min() <= 2) + int(xs0.max() >= fgA.shape[1] - 3) + (0 if dep_ else int(ys0.max() >= fgA.shape[0] - 3)); ext_ = float(ys0.max() - ys0.min()) / fgA.shape[0]
    tm_ = np.zeros(fgA.shape, bool)                                                                     # v3: a baked title lying ACROSS the character (Kingdom Come, Hades) would be cut out with it and printed a second time: not a clean character
    for b_ in FOCUS.get('title') or []: tm_[max(0, int(b_[1])):int(b_[3]), max(0, int(b_[0])):int(b_[2])] = True
    ton_ = float(((fgA > .5) & tm_).sum()) / max(1., float((fgA > .5).sum()))
    if ton_ > .025:                                                                                     # ... so the title is painted OUT of the character first (MI-GAN, ungated: on a cut-out figure a soft patch of cloth is far better than a second title). FOCUS['art_clean'] is what the cut-out families cut from (see _subject_art)
        if 'art_clean' not in FOCUS: FOCUS['art_clean'] = inpaint_baked(art, FOCUS.get('title') or [], max_hole=.4, gate=False, soften=True) or False
        if FOCUS['art_clean']: ton_ = 0.
    FOCUS['fg_title_on'] = ton_ > .025
    if 'flat_fg' not in FOCUS: FOCUS['flat_fg'] = _flat_ground(art, fgA > .5, .72)                                    # round 12 (S4, Stray): a 'character' that is mostly one flat colour is the black ground of a logo card, not a figure
    return fgA if (.05 <= fr_ <= (.66 if dep_ else .6) and touch < 2 and FOCUS.get('fg_comp', 0) >= .3 and ext_ >= .45 and ton_ <= .025 and not FOCUS['flat_fg']) else None

VHS_COMBOS = ((.30, (('vhs_box', 58),)), (.14, (('fmt_vhsc', 64),)), (.12, (('hifi_vhs_stereo', 48),)), (.14, (('dolby_box', 60), ('vhs_box', 58))), (.10, (('hifi_stack_vhs', 54),)), (.08, (('fmt_hi8', 60),)), (.06, (('dolby_dd', 34), ('vhs_box', 56))), (.06, (('hifi_block', 44), ('vhs_box', 56))))      # (weight, [(glyph, width px), ...] stacked bottom-up) - the format marks the owner asked to see varied

def vhs_stack(seed, col, scale=1.):
    """the spine's format mark: a seeded combination from VHS_COMBOS (boxed VHS, VHS-C, Hi-Fi, Dolby over VHS ...) as a list of tinted RGBA glyphs, top to bottom; shared by the families that carry one"""
    out = []
    for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]:
        g_ = glyph_mark(nm_, col, w=int(wg_ * scale))
        if g_ is not None: out.append(g_)
    return out or [vhs_box(col)]

def stamp_stack(ink, marks, cx, y_bottom, gap=12):
    """stamp `marks` (top to bottom) centred on cx with the last one's bottom edge at y_bottom; returns the top y of the stack"""
    y = y_bottom
    for g_ in reversed(marks): y -= g_.height; stamp(ink, g_.convert('RGB'), (int(cx - g_.width / 2), y), 'spine glyph', g_.split()[3], panel='spine'); y -= gap
    return y + gap

def build_noirpanel(art, m, st, pal, plan, n, seed):
    """roadmap V2 experiment (Max Payne 3 sleeve): a black, chipped sleeve; a blank white panel carrying the SUBJECT as a hard two-tone ink print (the backdrop is left as paper); a small white header over it, the title below in the accent colour (a trailing numeral in white), the credit line above the title; the spine is black with the studio mark, a big vertical accent title and the VHS box. Needs the cut-out character (like cutposter / atari), else falls back to `layered`"""
    fgA = _subject_gate(art)
    import art_styles as AS
    r = random.Random(seed * 79 + 17); FX0 = CN.GEO.face_x0; FW = W - FX0; BLK = (15, 14, 15); TX = (244, 242, 236); PAP = np.array(r.choice([(244, 242, 236), (240, 238, 228), (247, 246, 242)]), np.float32) / 255; INK = np.array([13, 12, 14], np.float32) / 255
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); RED = hsv_to_rgb(float(h_) * 2, .86, .86) if (s_ > .42 and v_ > .3 and (float(h_) * 2 < 52 or float(h_) * 2 > 349)) else (206, 38, 46)                      # accent only when it is already red / orange / gold; any other hue -> the sleeve's red
    px0, px1, py0, py1 = FX0 + 34, W - 34, 128, 668; pw, ph = px1 - px0, py1 - py0
    if fgA is None:                                                                                            # no clean character: a flat, graphic picture (a poster-like key art) can still be inked whole; a busy / painterly one falls back to `layered`
        A_ = np.clip(np.asarray(fit_window(art, pw, ph, n, seed), np.float32), 0, 1)
        if A_.shape[:2] != (ph, pw):                                                                            # fit_window may return a shorter picture (short art): cover the panel, centred (it crashed here on Doom Eternal)
            k_ = max(ph / A_.shape[0], pw / A_.shape[1]); A_ = cv2.resize(A_, (max(pw, int(round(A_.shape[1] * k_))), max(ph, int(round(A_.shape[0] * k_)))), interpolation=cv2.INTER_CUBIC); y_ = (A_.shape[0] - ph) // 2; x_ = (A_.shape[1] - pw) // 2; A_ = np.clip(A_[y_:y_ + ph, x_:x_ + pw], 0, 1)
        paper = AS.mono_ink(A_, None, seed, keep=.46, outline=0); blk_ = paper < .5; ne_ = int((cv2.Canny((paper * 255).astype(np.uint8), 50, 150) > 0).sum())                                  # the ink must read as a few clear shapes: not mostly black, not a net of fine edges (a dark painterly capsule - BioShock, Cairn - turns to noise)
        if not (.12 <= float(blk_.mean()) <= .5 and ne_ <= 19800):                                              # v3: a picked family is printed anyway (the whole picture inked), with a note; an auto draw is drawn again
            if not (st.pin or st.allowed) or _logo_card(art): LAYOUT.pop('hero_used', None); return _subject_redraw(art, m, st, pal, plan, n, seed)
            note('cut-out character', 'character', 'whole picture inked', 'no clean character could be cut out and the picture is busy: the ink print may read as noise')
        Ca = np.ones((ph, pw), np.float32); flat_ = True
    else:
        flat_ = False
        ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
        A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .28) / .4, 0, 1); al = al * al * (3 - 2 * al); sub = A[by0:by1, bx0:bx1]
        sc = min(pw * .96 / sub.shape[1], r.uniform(1.0, 1.14) * ph / sub.shape[0]); sw_, sh_ = max(8, int(sub.shape[1] * sc)), max(8, int(sub.shape[0] * sc))
        S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
        ox = int((pw - sw_) / 2 + r.uniform(-.06, .06) * pw); oy = ph - sh_ + int(r.uniform(0, .03) * ph)
        Ca = np.zeros((ph, pw), np.float32); Cr = np.zeros((ph, pw, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, pw), min(oy + sh_, ph)
        Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
        paper = AS.mono_ink(Cr, Ca, seed, keep=r.uniform(.4, .52), outline=r.choice([2, 3, 3]))
    panel = INK + (PAP - INK) * paper[..., None]; panel = panel * (.975 + .05 * cv2.resize(n.hf(63, .6), (pw, ph))[..., None])
    ink = paper_ground(n, BLK, .1); paste_arr(ink, panel, px0, py0); d = ImageDraw.Draw(ink); cx = FX0 + FW / 2
    d.rectangle([px0 - 1, py0 - 1, px1, py1], outline=(30, 28, 30), width=1)
    s2, f2 = tagline(m, FW - 90, 38, 22)
    for dx_, c_ in ((1, (120, 118, 116)), (0, TX)): spaced(d, (cx + dx_, 74), s2, f2, c_, 3, 'm')
    reg('text', (cx - swidth(s2, f2, 3) / 2, 56, cx + swidth(s2, f2, 3) / 2, 92))
    ls_, f_ = wrap2(m.title.upper(), 'bebas', FW - 66, 104, 44, 1); lh = int(f_.size * .98); ty = 724 + (150 - lh * len(ls_)) / 2 + (12 if len(ls_) == 1 else 4)
    for i, l in enumerate(ls_):
        fl, _ = fit_font('bebas', l, FW - 66, 106, 40, 1); toks = l.split(' '); tail = toks[-1] if (len(toks) > 1 and (toks[-1].isdigit() or toks[-1] in ('II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'))) else None
        wtot = swidth(l, fl, 1); x = cx - wtot / 2; yy_ = ty + lh * i + lh / 2
        for j, tk in enumerate(toks):
            col = (232, 230, 226) if (tail is not None and j == len(toks) - 1) else RED; spaced(d, (x, yy_), tk, fl, col, 1); x += swidth(tk, fl, 1) + fl.getlength(' ') + 1
    reg('text', (cx - (FW - 66) / 2, ty, cx + (FW - 66) / 2, ty + lh * len(ls_)))
    cr_, fcr = credit(m, FW - 110, 13, 9, 3); spaced(d, (cx, 688), cr_, fcr, (150, 148, 146), 3, 'm'); reg('text', (cx - swidth(cr_, fcr, 3) / 2, 678, cx + swidth(cr_, fcr, 3) / 2, 698))
    # ---- spine
    if PRINT.once('studio'): sm_ = studio_mark(m, TX, 70, 36, .1); stamp(ink, sm_.convert('RGB'), (int(59 - sm_.width / 2), 34), 'studio mark', sm_.split()[3], panel='spine')
    vspine_text(ink, m.title.upper(), 'bebas', 96, 40, RED, 60, 400, 600, 1)
    stamp_stack(ink, vhs_stack(seed, (232, 230, 226)), 59, H - 56)                                                       # the format mark: one of several real-sleeve combinations
    LAYOUT['box'] = (px0, py0, px1, py1); LAYOUT['noirpanel'] = True; LAYOUT['hero_used'] = True; key_ = tuple(int(v_) for v_ in LAYOUT['box'])
    so = np.zeros((H, W), np.float32); so[py0:py1, px0:px1] = Ca; FOCUS['_so'] = (key_, so)
    return ink

def _text_mask(text, fkey, w, h, size_hi, size_lo, rot=0, sp=1, anchor='mm'):
    f, _ = fit_font(fkey, text, w, size_hi, size_lo, sp); im = Image.new('L', (int(w + 30), int(f.size * 1.5)), 0); dd = ImageDraw.Draw(im); spaced(dd, (im.width / 2, im.height / 2), text, f, 255, sp, 'm')
    return im.rotate(rot, expand=True) if rot else im

EXPOSED_TEX = True      # exposed paper everywhere gets the felted fibre texture + dirt tone + leftover-ink streaks of `edgewear` (False = the old flat paper colour; A/B)
DOT_SPINE_PLATE = 0.      # dotmatrix: opacity of the dark plate behind the spine title (was .78; owner B1 2026-11-21: not needed)
def build_dotmatrix(art, m, st, pal, plan, n, seed):
    """roadmap V2 experiment (the 'Dot Art' refs): the whole sleeve is a grid of round LED dots on a near-black ground - the picture's cells light dots whose size follows brightness, the title (and the spine's title + VHS box) are cream dots on the same grid. Keeps a baked title when there is no title-free hero; otherwise the title is typeset as dots at the foot"""
    import art_styles as AS
    r = random.Random(seed * 53 + 19); FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w; pitch = r.choice([6, 7, 7, 8]); GD = (12, 12, 15); CREAM = (.97, .95, .88)
    A = wide_art(art, FW, H, n, seed) if (is_wide(art) and ASSETS.get('hero') is None) else fit_window(art, FW, H, n, seed); A = np.clip(np.asarray(A, np.float32), 0, 1); has_baked = bool(FOCUS.get('title')) and not LAYOUT.get('hero_used')
    tl_ = None; tb_ = []
    if not has_baked:
        LAYOUT['own_title'] = True; ls_, f_ = wrap2(m.title.upper(), 'bebas', FW - 90, 120, 56, 2); lh = int(f_.size * .98); ty = H - 74 - lh * len(ls_); top_ = obstacle_pen((FX0 + 30, ty, W - 30, ty + lh * len(ls_))) > .04 and obstacle_pen((FX0 + 30, 64, W - 30, 64 + lh * len(ls_))) < obstacle_pen((FX0 + 30, ty, W - 30, ty + lh * len(ls_)))      # a face sits in the foot: the title goes to the head instead
        if top_: ty = 64
        g_ = np.clip((np.arange(H)[:, None] - (H - 330)) / 330., 0, 1) ** 1.2; g_ = g_[::-1] if top_ else g_; A = A * (1 - .62 * g_[..., None]); tl_ = (ls_, ty, lh); reg('text', (FX0 + 30, ty, W - 30, ty + lh * len(ls_)))
    else:
        LAYOUT['own_title'] = False; tb_ = win_boxes(FOCUS.get('title') or [], FW, H)
    face = AS.dot_matrix(A, pitch=pitch, ground=GD, dot=r.choice([.42, .44, .46]), glow=r.choice([0., 0., .12]))
    if tb_:                                                                                                       # legibility: the baked title's own glyph pixels are laid CRISP over the dots (a dark halo under them), not dotted
        bn_ = np.zeros((H, FW), np.float32)
        for x0_, y0_, x1_, y1_ in tb_: bn_[max(int(y0_) - 8, 0):min(int(y1_) + 8, H), max(int(x0_) - 10, 0):min(int(x1_) + 10, FW)] = 1       # a dark banner behind the lettering (the owner's idea): a feathered plate that mutes the dots under the title
        bn_ = cv2.GaussianBlur(bn_, (0, 0), 7) * .72; face = face * (1 - bn_[..., None]) + np.asarray(GD, np.float32) / 255 * bn_[..., None]
        tmk_ = AS.title_overlay(A, tb_); face = face * (1 - tmk_[..., None]) + np.clip(A * 1.12, 0, 1) * tmk_[..., None]
    if tl_ is not None:                                                                                           # legibility: the typeset title + credit are crisp cream type with a hard shadow over the dots
        fi_ = Image.fromarray((np.clip(face, 0, 1) * 255).astype(np.uint8)); dd = ImageDraw.Draw(fi_); ls_, ty, lh = tl_
        for i, l in enumerate(ls_):
            fl, _ = fit_font('bebas', l, FW - 90, 122, 52, 2)
            for dx_, dy_, c_ in ((4, 5, (6, 6, 8)), (0, 0, (250, 246, 232))): spaced(dd, (FW / 2 + dx_, ty + lh * i + lh / 2 + dy_), l, fl, c_, 2, 'm')
        cr_, fcr = credit(m, FW - 120, 14, 10, 3); spaced(dd, (FW / 2, H - 38), cr_, fcr, (214, 208, 192), 3, 'm'); face = np.asarray(fi_, np.float32) / 255; cw_ = swidth(cr_, fcr, 3) / 2; reg('text', (FX0 + FW / 2 - cw_, H - 50, FX0 + FW / 2 + cw_, H - 26))
    strip = A[:, :SPW] if A.shape[1] >= SPW else np.zeros((H, SPW, 3), np.float32); strip = cv2.GaussianBlur(np.ascontiguousarray(strip[:, ::-1]), (0, 0), 14) * .62                       # the spine: a soft, darker echo of the picture's left edge
    sp_ = AS.dot_matrix(strip, pitch=pitch, ground=GD, dot=.44)
    ink = Image.new('RGB', (W, H), GD); paste_arr(ink, sp_, 0, 0); paste_arr(ink, face, FX0, 0); d = ImageDraw.Draw(ink); d.line([FX0 - 1, 0, FX0 - 1, H], fill=(6, 6, 8), width=2)
    ft_, _ = fit_font('bebas', m.title.upper(), 600, 96, 40, 1); Lt = min(640, int(swidth(m.title.upper(), ft_, 1)) + 70); ya_, yb2_ = int(400 - Lt / 2), int(400 + Lt / 2)               # the spine title is crisp cream type on a dark plate (dots made it hard to read)
    if DOT_SPINE_PLATE > 0:                                                                                   # round 13 (owner B1, Cuphead): the crisp cream letters read fine over the dots, the plate is not needed (0 = none)
        pl_ = np.zeros((H, W), np.float32); pl_[max(ya_, 0):yb2_, 12:SPW - 12] = 1; pl_ = cv2.GaussianBlur(pl_, (0, 0), 6) * DOT_SPINE_PLATE; ar_ = np.asarray(ink, np.float32); ar_ = ar_ * (1 - pl_[..., None]) + np.asarray(GD, np.float32) * pl_[..., None]; ink = Image.fromarray(np.clip(ar_, 0, 255).astype(np.uint8))
    vspine_text(ink, m.title.upper(), 'bebas', 96, 40, (250, 246, 232), 60, 400, 600, 1)
    yb_ = H - 56                                                                                              # the format mark stays CRISP (dots turned it to mush): the same seeded combos as noirpanel, on a dark plate that hides the dots behind
    marks_ = [(glyph_mark(nm_, (240, 236, 224), w=wg_)) for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]]; marks_ = [g_ for g_ in marks_ if g_ is not None]
    if marks_:
        ph_ = sum(g_.height + 12 for g_ in marks_) + 8; pl_ = Image.new('RGB', (SPW - 16, ph_), GD); ink.paste(pl_, (8, H - 48 - ph_)); yb_ = H - 56
        for g_ in reversed(marks_): yb_ -= g_.height; stamp(ink, g_.convert('RGB'), (int(SPW / 2 - g_.width / 2) - 1, yb_), 'spine glyph', g_.split()[3], panel='spine'); yb_ -= 12
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['dotmatrix'] = True
    return ink

def build_pixelart(art, m, st, pal, plan, n, seed):
    """v3 (owner's idea): the whole sleeve redrawn as PIXEL ART - the picture reduced to chunky cells, snapped to a small palette with ordered dithering and dark edge pixels (art_styles.pixel_art), full bleed like `dotmatrix`.
    The title is laid over it as chunky pixels at half the cell size so it stays legible: the real logo when there is one, else pixel lettering; a baked title is kept and redrawn at the finer grid. Spine: a dark pixel echo of the picture, crisp title and format mark on a plate.
    Options: pixel_size (small | medium | large), pixel_palette (art = the picture's own colours | pico8 | c64 | gameboy)"""
    import art_styles as AS
    r = random.Random(seed * 61 + 23); FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w; GD = (12, 12, 15)
    d_cell = r.choice([6, 8, 8, 10]); d_pal = r.choices(['art', 'pico8', 'c64', 'gameboy'], [.64, .16, .12, .08])[0]; d_cols = r.choice([10, 14, 18]); d_dith = r.choice([.0, .3, .3, .55]); d_grid = r.choice([0., 0., .07]); d_out = r.choice([.3, .45, .6])
    cell = {'fine': 4, 'small': 6, 'medium': 8, 'large': 10, 'huge': 14}.get(st.pixel_size, d_cell); palette = _po(st.pixel_palette, d_pal, ('art',) + tuple(AS.PIX_PALETTES)); hc = min(4, max(2, cell // 2))                    # the title's own pixels stop at 4 px: at the Huge size a half-cell title was unreadable
    A = wide_art(art, FW, H, n, seed) if (is_wide(art) and ASSETS.get('hero') is None) else fit_window(art, FW, H, n, seed); A = np.clip(np.asarray(A, np.float32), 0, 1); has_baked = bool(FOCUS.get('title')) and not LAYOUT.get('hero_used'); lg = ASSETS.get('logo'); tl_ = None; tb_ = []           # round 12 (S6, Stray): a wide trimmed capsule was cropped to a third of its width = a giant detail; it is shown whole (haze grown above and below) like every other full-bleed family
    if not has_baked:
        LAYOUT['own_title'] = True
        if lg is not None:
            k_ = min((FW - 84) / lg.width, 210. / lg.height); lw_, lh_ = max(hc, int(lg.width * k_)), max(hc, int(lg.height * k_)); th_ = lh_
        else:
            ls_, f_ = wrap2(m.title.upper(), 'black', FW - 96, 92, 40, 1); lhh_ = int(f_.size * 1.06); th_ = lhh_ * len(ls_)
        ty = H - 78 - th_; top_ = obstacle_pen((FX0 + 30, ty, W - 30, ty + th_)) > .04 and obstacle_pen((FX0 + 30, 60, W - 30, 60 + th_)) < obstacle_pen((FX0 + 30, ty, W - 30, ty + th_))            # a face sits in the foot: the title goes to the head
        if not top_:                                                                                                    # a subject standing in the foot of a flat ground (Cuphead): the title goes to the empty head, not over the shoes
            bgc_ = np.median(A.reshape(-1, 3), 0); mk_ = cv2.GaussianBlur((np.abs(A - bgc_).max(2) > .14).astype(np.float32), (0, 0), 3) > .3
            if mk_.mean() < .6:
                of_ = float(mk_[max(ty, 0):ty + th_, 30:FW - 30].mean()); oh_ = float(mk_[60:60 + th_, 30:FW - 30].mean())
                if of_ > .08 and oh_ < of_ * .5: top_ = True
        if top_: ty = 60
        g_ = np.clip((np.arange(H)[:, None] - (H - 320)) / 320., 0, 1) ** 1.2; g_ = g_[::-1] if top_ else g_; A = A * (1 - .5 * g_[..., None]); tl_ = ty
    else:
        LAYOUT['own_title'] = False; tb_ = win_boxes(FOCUS.get('title') or [], FW, H)
    face, PAL = AS.pixel_art(A, cell, palette, d_cols, d_dith, d_out, d_grid)
    if tb_:                                                                                                       # the baked title redrawn at the finer grid (half cells): pixel art too, but readable
        tm0_ = AS.title_overlay(A, tb_); b0_ = (tm0_ > .5).astype(np.uint8); per_ = max(float((b0_ - cv2.erode(b0_, np.ones((3, 3), np.uint8))).sum()), 1.); sw_ = 2. * float(b0_.sum()) / per_       # mean stroke width of the baked lettering
        hct_ = int(max(1, min(hc, sw_ / 2.6)))                                                                        # thin lettering (Gris) cannot survive 3-4 px cells: its cell follows its strokes
        fine, _ = AS.pixel_art(A, hct_, palette, d_cols, 0., 0., 0., pal=PAL) if hct_ >= hc else (A, None); tm_ = tm0_; tm_ = cv2.dilate((tm_ > .25).astype(np.uint8), np.ones((2 * cell + 1, 2 * cell + 1), np.uint8))
        tm_ = cv2.resize(cv2.resize(tm_, (FW // cell, H // cell), interpolation=cv2.INTER_AREA), (FW, H), interpolation=cv2.INTER_NEAREST) > 0; face = np.where(tm_[..., None], fine, face)
    if tl_ is not None:
        lit = PAL[int(np.argmax(PAL @ np.array([.299, .587, .114], np.float32)))]; lit = np.clip(lit * .5 + np.array([.98, .95, .86], np.float32) * .5, 0, 1); drk = tuple(float(c_) for c_ in PAL[int(np.argmin(PAL.sum(1)))] * .35)
        if lg is not None:
            L4 = np.asarray(lg.convert('RGBA').resize((lw_, lh_), Image.LANCZOS), np.float32) / 255.; lx_ = int((FW - lw_) / 2); wl_ = np.array([.299, .587, .114], np.float32)
            bg_ = face[max(tl_, 0):tl_ + lh_, max(lx_, 0):lx_ + lw_]; al_ = L4[..., 3]
            if bg_.size and al_.sum() > 1:                                                                            # the logo keeps its own colours unless they sink into the face behind it (Cult of the Lamb's dark logo on a dark pixel ground): then it takes the light / dark ink
                Lb_ = float((bg_ @ wl_).mean()); Ll_ = float(((L4[..., :3] @ wl_) * al_).sum() / al_.sum())
                Ls_ = float(np.sqrt((((L4[..., :3] @ wl_) - Ll_) ** 2 * al_).sum() / al_.sum()))                         # only a one-tone logo is recoloured; a logo with its own light fill and dark outline (Cuphead) keeps both
                if abs(Ll_ - Lb_) < .3 and Ls_ < .18: L4[..., :3] = lit if Lb_ < .5 else np.array(drk, np.float32)
            b1_ = (L4[..., 3] > .5).astype(np.uint8); sw1_ = 2. * float(b1_.sum()) / max(float((b1_ - cv2.erode(b1_, np.ones((3, 3), np.uint8))).sum()), 1.)                 # a thin hand-drawn logo (Gris) snapped to 3-4 px cells turns to noise: its cell follows its strokes
            bx = AS.pixel_stamp(face, L4, (FW - lw_) / 2, tl_, int(max(1, min(hc, sw1_ / 2.6))), drk)
        else:
            T = Image.new('L', (FW, th_ + 8), 0); td = ImageDraw.Draw(T)
            for i, l in enumerate(ls_):
                fl, _ = fit_font('black', l, FW - 96, 92, 40, 1); spaced(td, (FW / 2, 4 + lhh_ * i + lhh_ / 2), l, fl, 255, 1, 'm')
            ta = np.asarray(T, np.float32) / 255.; L4 = np.dstack([np.ones(ta.shape + (3,), np.float32) * lit, ta]); bx = AS.pixel_stamp(face, L4, 0, tl_ - 4, hc, drk)
            ys_, xs_ = np.nonzero(ta > .4); bx = (int(xs_.min()), tl_, int(xs_.max()), tl_ + th_) if len(ys_) else bx
        reg('text', (FX0 + bx[0], bx[1], FX0 + bx[2], bx[3]))
        fi_ = Image.fromarray((np.clip(face, 0, 1) * 255).astype(np.uint8)); dd = ImageDraw.Draw(fi_); cr_, fcr = credit(m, FW - 120, 14, 10, 3); cy_ = H - 38 if tl_ > 200 else tl_ + th_ + 30
        for dx_, dy_, c_ in ((1, 2, (8, 8, 10)), (0, 0, (236, 230, 212))): spaced(dd, (FW / 2 + dx_, cy_ + dy_), cr_, fcr, c_, 3, 'm')
        face = np.asarray(fi_, np.float32) / 255; cw_ = swidth(cr_, fcr, 3) / 2; reg('text', (FX0 + FW / 2 - cw_, cy_ - 12, FX0 + FW / 2 + cw_, cy_ + 12))
    strip = A[:, :SPW] if A.shape[1] >= SPW else np.zeros((H, SPW, 3), np.float32); strip = cv2.GaussianBlur(np.ascontiguousarray(strip[:, ::-1]), (0, 0), 10) * .42                       # the spine: a darker pixel echo of the picture's left edge, in the same palette
    sp_, _ = AS.pixel_art(strip, cell, palette, d_cols, d_dith, 0., d_grid, pal=PAL)
    ink = Image.new('RGB', (W, H), GD); paste_arr(ink, sp_, 0, 0); paste_arr(ink, face, FX0, 0); d = ImageDraw.Draw(ink); d.line([FX0 - 1, 0, FX0 - 1, H], fill=(6, 6, 8), width=2)
    ft_, _ = fit_font('black', m.title.upper(), 600, 60, 26, 1); Lt = min(640, int(swidth(m.title.upper(), ft_, 1)) + 70); ya_, yb2_ = int(400 - Lt / 2), int(400 + Lt / 2)
    pl_ = np.zeros((H, W), np.float32); pl_[max(ya_, 0):yb2_, 12:SPW - 12] = 1; pl_ = (pl_ > 0) * 0.; ar_ = np.asarray(ink, np.float32); ar_ = ar_ * (1 - pl_[..., None]) + np.asarray(GD, np.float32) * pl_[..., None]; ink = Image.fromarray(np.clip(ar_, 0, 255).astype(np.uint8))      # a hard-edged plate (a soft one would break the pixel look)
    sa_ = np.asarray(ink, np.float32) / 255.; lgs_ = ASSETS.get('logo')                                                       # round 12 (owner): the pixel-art title works so well on the face that the spine gets it too: the logo (or the lettering) stamped as chunky pixels with the same dark outline
    if lgs_ is not None and lgs_.width / max(lgs_.height, 1) >= 2.6:                                                            # a one-line wordmark; a stacked / subtitled logo (Cuphead) is too small and garbled at spine size: the lettering is typeset instead
        sl_, rot_ = LG.fit_spine(LG.crisp(lgs_), 600, min(76, SPW - 18)); sl_ = LG.spine_ready(sl_, .1, (250, 246, 232)); rg_ = np.asarray(sl_.convert('RGBA'), np.float32) / 255.
    else:
        ft2_, _ = fit_font('black', m.title.upper(), 600, 60, 26, 1); T2_ = Image.new('RGBA', (int(swidth(m.title.upper(), ft2_, 1)) + 10, ft2_.size + 24), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T2_), (5, (ft2_.size + 24) // 2), m.title.upper(), ft2_, (250, 246, 232, 255), 1); rg_ = np.asarray(T2_.rotate(-90, expand=True), np.float32) / 255.
    b2_ = (rg_[..., 3] > .5).astype(np.uint8); sw2_ = 2. * float(b2_.sum()) / max(float((b2_ - cv2.erode(b2_, np.ones((3, 3), np.uint8))).sum()), 1.)
    bs_ = AS.pixel_stamp(sa_, rg_, 60 - rg_.shape[1] / 2, 400 - rg_.shape[0] / 2, int(max(1, min(hc, sw2_ / 2.6))), (.05, .05, .07)); ink = Image.fromarray((np.clip(sa_, 0, 1) * 255).astype(np.uint8)); reg('text', (bs_[0], bs_[1], bs_[2], bs_[3]))
    marks_ = [(glyph_mark(nm_, (240, 236, 224), w=wg_)) for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]]; marks_ = [g_ for g_ in marks_ if g_ is not None]
    if marks_:
        ph_ = sum(g_.height + 12 for g_ in marks_) + 8; yb_ = H - 56
        for g_ in reversed(marks_): yb_ -= g_.height; stamp(ink, g_.convert('RGB'), (int(SPW / 2 - g_.width / 2) - 1, yb_), 'spine glyph', g_.split()[3], panel='spine'); yb_ -= 12
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); return ink

def build_grindhouse(art, m, st, pal, plan, n, seed):
    """grindhouse / exploitation xerox: one spot colour + black on cheap stock, the picture reduced to a coarse halftone, a huge slab title block, typewriter tagline, billing block, 'NOW ON VIDEO' burst"""
    rg = np.random.default_rng(seed + 31); import random as _r; r = _r.Random(seed * 41 + 7)
    GR = r.choice([((226, 208, 160), (176, 36, 30)), ((236, 206, 52), (184, 30, 34)), ((196, 40, 34), (240, 226, 190)), ((222, 214, 190), (30, 60, 150))]); PAPER, SPOT = GR; K = (22, 20, 22)
    ink = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(ink)
    ah = 636; A = fit_extend_raw(art, AX1 - AX0, ah, seed); A = A if A.shape[0] <= ah else A[:ah]; h_, w_ = A.shape[:2]
    g = (A * np.array([.30, .59, .11], np.float32)).sum(2); g0_ = g.copy()
    rgx = _r.Random(seed * 17 + 5); gfx = st.grind_fx if st.grind_fx in ('faint', 'light', 'standard', 'heavy') else rgx.choices(['standard', 'light', 'faint', 'heavy'], [.66, .14, .08, .12])[0]                   # round 12 (owner): the screen's strength is a variable: standard about two covers in three, two lighter levels and one harder
    GA_, GP_, GC_, GG_ = {'standard': (1., 1., 1.45, 260), 'light': (.62, 1., 1.3, 200), 'faint': (.34, 1., 1.2, 140), 'heavy': (1., 1.3, 1.9, 560)}[gfx]; LAYOUT['grind_fx'] = gfx; g = np.clip((g0_ - g0_.mean()) * GC_ + .52, 0, 1)
    ang = np.deg2rad(r.choice([45, 22, 67])); per = r.choice([5., 6., 7.]) * GP_; y_, x_ = np.mgrid[0:h_, 0:w_].astype(np.float32); u = x_ * np.cos(ang) + y_ * np.sin(ang); v_ = -x_ * np.sin(ang) + y_ * np.cos(ang)
    scr = .5 + .5 * np.sin(2 * np.pi * u / per) * np.sin(2 * np.pi * v_ / per); cover = (1 - g); dots = (cover > scr * .92 + .04) | (g < .16)
    tone = np.where(dots[..., None], np.array(K, np.float32), np.array(PAPER, np.float32)); spot = (cover > .38) & (cover < .62) & (~dots) & (rg.random((h_, w_)) < .5)
    tone = np.where(spot[..., None], np.array(SPOT, np.float32), tone)
    if GA_ < 1.:                                                                                                  # a lighter screen: the picture's own colours, printed on the stock, show through the dots
        und_ = np.clip(A * 255 * (np.array(PAPER, np.float32) / 255.) * 1.08 + 8, 0, 255); tone = tone * GA_ + und_ * (1 - GA_)
    tone = cv2.GaussianBlur(tone, (0, 0), .55); T = Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8))
    ink.paste(T, (AX0, 0)); d.rectangle([AX0, 0, AX1, ah], outline=K, width=3)
    # photocopier grit: speckles + a few long scratches over the picture
    for _ in range(GG_): x, y, rr = int(rg.integers(AX0, AX1)), int(rg.integers(0, ah)), int(rg.integers(1, 3)); d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=K)
    for _ in range(3): x = int(rg.integers(AX0 + 20, AX1 - 20)); y0_ = int(rg.integers(0, ah - 160)); d.line([x, y0_, x + int(rg.integers(-6, 6)), y0_ + int(rg.integers(60, 160))], fill=PAPER, width=1)
    # title block: black slab, paper-coloured condensed title with a spot-colour offset shadow
    by0, by1 = ah + 10, ah + 150; d.rectangle([AX0, by0, AX1, by1], fill=K)
    ls, f = wrap2(m.title.upper(), 'bebas', 440, 118, 44, 3); lh = int(f.size * .92); ty = (by0 + by1) / 2 - (len(ls) - 1) * lh / 2
    for i, l in enumerate(ls):
        d.text((360 + 4, ty + i * lh + 4), l, font=f, fill=SPOT, anchor='mm'); d.text((360, ty + i * lh), l, font=f, fill=PAPER, anchor='mm')
    ft = font('type', 17); tg = [t.upper() for t in m.tags if t] or ['VHS']; tl = next(('  *  '.join(tg[:k]) for k in range(len(tg), 0, -1) if swidth('  *  '.join(tg[:k]), ft, 2) <= 420), ellipsize(tg[0], ft, 420, 2)); spaced(d, (360, by1 + 24), tl, ft, K, 2, 'm')
    cr, fc = credit(m, 440, 13, 10, 2); spaced(d, (360, by1 + 52), cr, fc, K, 2, 'm'); d.line([AX0 + 4, by1 + 70, AX1 - 4, by1 + 70], fill=K, width=2)
    fr_ = font('semi', 15); rl_ = f'{m.year}    *    NTSC STEREO' if ('rating' in st.labels and m.rating) else f'RATED {m.rating or "R"}    *    {m.year}    *    NTSC STEREO'[:70]     # the rating box already says it: the billing line must not run under the box's corner slot
    spaced(d, (max(360, 215 + swidth(rl_, fr_, 3) / 2) if 'rating' in st.labels and m.rating else 360, 884), rl_, fr_, K, 3, 'm')
    # 'NOW ON VIDEO' burst, tipped, over the picture's corner: the family's look of the 'burst' label (optional, one badge per cover, keeps off faces / baked titles / other stickers)
    if 'burst' in st.labels and PRINT.once('badge'):
        c1_, c2_ = ((AX1 - 90, 90), (AX0 + 90, 94)) if r.random() < .6 else ((AX0 + 90, 94), (AX1 - 90, 90)); cx_, cy_ = corner_pick([c1_, c2_, (AX0 + 90, ah - 84), (AX1 - 90, ah - 84)], (132, 132), AX0, 0, AX1 - AX0, ah); pts = []        # 90 px in: the 132 px burst keeps the sleeve's safe margin
        for i in range(28): a_ = i * np.pi / 14; rr = 66 if i % 2 == 0 else 50; pts.append((cx_ + rr * np.cos(a_), cy_ + rr * np.sin(a_)))
        d.polygon(pts, fill=SPOT, outline=K); bw_ = m.badge.upper() if m.badge and m.badge != '1 PLAYER' else ''; l1_, l2_ = ('NOW ON', 'VIDEO!') if not bw_ else ((bw_.split(' ', 1) + [''])[0], (bw_.split(' ', 1) + [''])[1])
        bt = Image.new('RGBA', (130, 70), (0, 0, 0, 0)); bd = ImageDraw.Draw(bt); fb = fit_font('bebas', l1_, 100, 27, 14, 0)[0]; bd.text((65, 20 if l2_ else 35), l1_, font=fb, fill=K + (255,), anchor='mm')
        if l2_: bd.text((65, 48), l2_, font=fit_font('bebas', l2_, 100, 34, 14, 0)[0], fill=K + (255,), anchor='mm')
        bt = bt.rotate(r.choice([-12, 10]), expand=True, resample=Image.BICUBIC); ink.paste(bt, (int(cx_ - bt.width / 2), int(cy_ - bt.height / 2)), bt); reg('burst', (cx_ - 66, cy_ - 66, cx_ + 66, cy_ + 66))
    # spine: spot-colour slab, black type, hatching
    d.rectangle([0, 0, 115, H], fill=SPOT); d.rectangle([112, 0, 115, H], fill=K)
    for y in range(0, H, 14): d.line([0, y + 10, 18, y], fill=K, width=1); d.line([96, y + 10, 112, y], fill=K, width=1)
    LAYOUT['vhs_rect'] = (22, 28, 92, 84); d.rectangle([22, 28, 92, 84], fill=K); spaced(d, (57, 56), 'VHS', font('bebas', 40), PAPER, 2, 'm')
    vspine_text(ink, m.title.upper(), 'bebas', 92, 36, K, 58, 460, 600, 3); d.rectangle([22, 836, 92, 876], outline=K, width=3); spaced(d, (57, 856), str(m.year), font('semi', 20), K, 2, 'm')
    LAYOUT['box'] = (AX0, 0, AX1, ah); return ink

def build_paperback(art, m, st, pal, plan, n, seed):
    """vintage paperback (Penguin-style banding, from the SGDB fan covers' typographic-card mood): a colour band top and foot taken from the picture's own accent, a cream middle with the title set big in the mood's serif, the picture in an arched window under it, a hairline credit and a tape code; spine = the band colour with the title and a small VHS box"""
    import random
    r = random.Random(seed * 191 + 17); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); C = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * .9, .42, .78)), float(np.clip(v_ * .95, .5, .74))); CT = (246, 240, 224); DK = (36, 30, 28)
    ink = paper_ground(n, (244, 238, 222), .1); d = ImageDraw.Draw(ink)
    top_h, foot_y = 96, 820; d.rectangle([FX0, 0, W, top_h], fill=C); d.rectangle([FX0, foot_y, W, H], fill=C)
    for y_ in (top_h + 8, foot_y - 8): d.line([FX0 + 18, y_, W - 18, y_], fill=C, width=2)
    spaced(d, (cx, 34), (m.publisher or m.dev or 'VHS').upper(), font('semi', 18), CT, 5, 'm'); spaced(d, (cx, 64), 'VIDEO CASSETTE   *   ' + str(m.year), font('med', 12), CT, 4, 'm')
    bleed = (st.family == 'paperback' and r.random() < .5)                                                       # 'bleed' cut: the picture runs the whole window edge to edge, the title sits on a cream cartouche laid over it (more picture, still a paperback)
    if bleed:
        py0, py1 = top_h + 14, foot_y - 14; A = fit_window(art, FW - 28, py1 - py0, n, seed); paste_arr(ink, A, FX0 + 14, py0); d = ImageDraw.Draw(ink); d.rectangle([FX0 + 13, py0 - 1, W - 14, py1], outline=C, width=3)
        ls, f = wrap2(m.title.upper() if r.random() < .6 else m.title, fbig, FW - 130, 56, 28, 1); lh = int(f.size * 1.02); s2, f2 = tagline(m, FW - 150, 24, 15); ph = lh * len(ls) + 78; pw_ = FW - 76
        pwl = prot_win(FW - 28, py1 - py0) if FOCUS_ON else []; ovr = lambda y0_, y1_: sum(w2 * _ov((0, y0_, FW - 28, y1_), r_) / max(_area(r_), 1.) for r_, w2, _ in pwl)
        top_pl = ovr(14, 14 + ph) + .05 < ovr(py1 - py0 - ph - 14, py1 - py0 - 14); y0p = (py0 + 14) if top_pl else (py1 - ph - 14); x0p = cx - pw_ // 2
        d.rounded_rectangle([x0p, y0p, x0p + pw_, y0p + ph], 6, fill=(244, 238, 222), outline=C, width=3); d.rounded_rectangle([x0p + 6, y0p + 6, x0p + pw_ - 6, y0p + ph - 6], 3, outline=C, width=1)
        for i, l in enumerate(ls): spaced(d, (cx, y0p + 22 + lh * i + lh / 2), l, f, DK, 1, 'm')
        spaced(d, (cx, y0p + ph - 24), s2, f2, tuple(int(c * .55) for c in C), 3, 'm'); ax, ya, aw, ah = FX0 + 14, py0, FW - 28, py1 - py0
        LAYOUT['box'] = (ax + 6, (py0 + ph + 20) if top_pl else py0 + 6, ax + aw - 6, py1 - 6 if top_pl else y0p - 8)
    else:
        ls, f = wrap2(m.title.upper() if r.random() < .6 else m.title, fbig, FW - 60, 64, 30, 1); lh = int(f.size * 1.02); ty = top_h + 34 + lh / 2
        for i, l in enumerate(ls): spaced(d, (cx, ty + i * lh), l, f, DK, 1, 'm')
        ya = int(ty + (len(ls) - 1) * lh + lh / 2 + 22); aw = FW - 36; ah = min(foot_y - 84 - ya, 640); ax = cx - aw // 2
        A = fit_window(art, aw, ah, n, seed); rad = aw // 2
        def arch(dd, k): dd.rectangle([0, rad * k, aw * k, ah * k], fill=255); dd.ellipse([0, 0, aw * k - 1, 2 * rad * k], fill=255)
        paste_masked(ink, A, ax, ya, arch); d = ImageDraw.Draw(ink); d.rounded_rectangle([ax - 8, ya - 8, ax + aw + 7, ya + ah + 7], 0, outline=C, width=0)
        put(ink, ss_layer(lambda dd, k: (dd.arc([(ax - 7) * k, (ya - 7) * k, (ax + aw + 7) * k, (ya + 2 * rad + 7) * k], 180, 360, fill=C + (255,), width=int(3 * k)), dd.line([(ax - 7) * k, (ya + rad) * k, (ax - 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k)), dd.line([(ax + aw + 7) * k, (ya + rad) * k, (ax + aw + 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k)), dd.line([(ax - 7) * k, (ya + ah + 7) * k, (ax + aw + 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k))))); d = ImageDraw.Draw(ink)
        s2, f2 = tagline(m, FW - 90, 26, 16); spaced(d, (cx, min(ya + ah + 38, foot_y - 38)), s2, f2, tuple(int(c * .55) for c in C), 3, 'm')
    LAYOUT['label_zone'] = dict(rating=(FX0 + 22, foot_y + 50), score=(W - 22, foot_y + 50))                                  # the foot band has room: rating box left, score stamp right, off the picture
    spaced(d, (cx, foot_y + 34), vhs_code(m), font('bebas', 34), CT, 3, 'm'); spaced(d, (cx, foot_y + 68), 'NTSC   HI-FI STEREO   ' + (m.rating or ''), font('med', 12), CT, 4, 'm')
    d.rectangle([0, 0, 119, H], fill=C); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .55) for c in C))
    for y_ in (22, 28, H - 28, H - 22): d.line([14, y_, 106, y_], fill=CT, width=1)
    vspine_text(ink, m.title.upper(), fbig, 74, 28, CT, 60, 430, 560, 2)
    LAYOUT['vhs_rect'] = (20, 806, 100, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 806 * k, 100 * k, 852 * k], 5 * k, outline=CT + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 829), 'VHS', font=font('bebas', 32), fill=CT, anchor='mm')
    if not bleed: LAYOUT['box'] = (ax, ya, ax + aw, ya + ah); LAYOUT['no_ribbon'] = True      # an arched window has no top corners for a ribbon to wrap
    return ink

def stack_fit(ls, key, width, maxsz, minsz, budget):
    """stacked lettering: every line is set as large as the width allows, then the stack is shrunk until its OWN line heights (not one shared height) fit `budget` px. returns ([font], [line height])"""
    cap = maxsz
    for _ in range(6):
        fs = [fit_font(key, l, width, cap, minsz, 0)[0] for l in ls]; hs = [int(f.size * .95) for f in fs]
        if sum(hs) <= budget: break
        cap = max(minsz, int(cap * budget / sum(hs) * .98))
    return fs, hs

def build_typecard(art, m, st, pal, plan, n, seed):
    """type card (the SGDB fan covers that are all lettering on a flat colour: Banana Shooter, Thronefall, People Playground): a bright or deep flat ground from the picture's accent, the title STACKED and set huge edge to edge, a small picture tile under it and a thin credit line; spine = dark slab with the title in the ground colour"""
    import random
    r = random.Random(seed * 211 + 37); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); deep = r.random() < .35
    G = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * 1.05 + .1, .55, .9)), .34 if deep else .95); TX = (250, 246, 236) if deep else (24, 20, 20); SUB = tuple(int(c * .7 + (250 if deep else 0) * .3) for c in G)
    ink = paper_ground(n, G, .1); d = ImageDraw.Draw(ink)
    bleed = r.random() < .45                                                                                      # 'bleed' cut: the picture fills the whole face and the flat-colour lettering block sits over its quieter end (top or foot)
    words = m.title.upper().split(); key = 'bebas' if fbig in ('bebas', 'osw', 'mont9') or r.random() < .6 else fbig
    if bleed:
        ls, f = wrap2(m.title.upper(), key, FW - 44, 120, 50, 0); fs_, hs_ = stack_fit(ls, key, FW - 44, 130, 36, 300); s2, f2 = tagline(m, FW - 60, 24, 15); bh = sum(hs_) + 96
        A = window_art(art, FW, H, n, seed); paste_arr(ink, A, FX0, 0); d = ImageDraw.Draw(ink)
        pwl = prot_win(FW, H) if FOCUS_ON else []; ovr = lambda y0_, y1_: sum(w2 * _ov((0, y0_, FW, y1_), r_) / max(_area(r_), 1.) for r_, w2, _ in pwl)
        top_b = ovr(0, bh) + .04 < ovr(H - bh, H); by0 = 0 if top_b else H - bh; blk = np.asarray(paper_ground(n, G, .1), np.uint8)[by0:by0 + bh, FX0:]; ink.paste(Image.fromarray(blk), (FX0, by0)); d = ImageDraw.Draw(ink)
        d.line([FX0, by0 + bh if top_b else by0, W, by0 + bh if top_b else by0], fill=TX, width=4)
        yy_ = by0 + 22
        for l, fl, h_l in zip(ls, fs_, hs_): spaced(d, (cx, yy_ + h_l / 2), l, fl, TX, 0, 'm'); yy_ += h_l
        spaced(d, (cx, by0 + bh - 30), s2, f2, TX, 3, 'm'); ax, ay, aw, ah = FX0, (bh if top_b else 0), FW, H - bh
        LAYOUT['box'] = (ax + 8, ay + 8, W - 8, ay + ah - 8)
    else:
        ls, f = wrap2(m.title.upper(), key, FW - 44, 150, 54, 0); fs_, hs_ = stack_fit(ls, key, FW - 44, 200, 40, 340); top = 38; yy_ = top
        for l, fl, h_l in zip(ls, fs_, hs_): spaced(d, (cx, yy_ + h_l / 2), l, fl, TX, 0, 'm'); yy_ += h_l
        ty = top + sum(hs_) + 34; d.line([FX0 + 22, ty, W - 22, ty], fill=TX, width=3)
        aw = FW - 44; ay = ty + 22; ax = FX0 + 22; ah = max(150, min(810 - ay, 640))
        A = window_art(art, aw, ah, n, seed); mk = lambda dd, k: dd.rounded_rectangle([0, 0, aw * k - 1, ah * k - 1], 14 * k, fill=255); paste_masked(ink, A, ax, ay, mk); d = ImageDraw.Draw(ink); d.rounded_rectangle([ax - 1, ay - 1, ax + aw, ay + ah], 14, outline=TX, width=3)
    if not bleed: s2, f2 = tagline(m, FW - 60, 26, 16); spaced(d, (cx, ay + ah + 34), s2, f2, TX, 3, 'm')
    ct, fc = credit(m, FW - 60, 14, 10, 3); spaced(d, (cx, 868), ct, fc, TX, 3, 'm') if not bleed else None
    d.rectangle([0, 0, 119, H], fill=(22, 20, 22)); d.rectangle([119, 0, 122, H], fill=G)
    SG = G if contrast(G, (22, 20, 22)) >= 6. else readable(tuple(min(255, int(c * 1.0 + (255 - c) * .55)) for c in G), (22, 20, 22), 7.)                    # the spine slab is near-black: a deep ground colour (Zomboid's slate, The Invincible's rust) is lifted until its title reads
    vspine_text(ink, m.title.upper(), key, 80, 28, SG, 60, 430, 580, 2); LAYOUT['vhs_rect'] = (20, 806, 100, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 806 * k, 100 * k, 852 * k], 5 * k, outline=SG + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 829), 'VHS', font=font('bebas', 32), fill=SG, anchor='mm')
    spaced(d, (60, 60), str(m.year), font('bebas', 26), SG, 2, 'm')
    LAYOUT['box'] = (ax, ay, ax + aw, ay + ah); return ink

def build_gigposter(art, m, st, pal, plan, n, seed):
    """screenprint gig poster: the picture is graded INTO the poster's two or three spot inks (ART_FX ramp, same as the print), printed on the stock those inks leave; huge condensed title in the dark ink with a misregistered spot-colour shadow, small-caps details, a ticket-stub foot. Spine = dark-ink slab"""
    import random
    r = random.Random(seed * 173 + 29); ramp = ART_FX.get('ramp') or gen_ramp(hue_stats(art)[0], r); c0, c1, c2 = [tuple(int(v_) for v_ in c) for c in ramp]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    paper = tuple(int(v_) for v_ in (np.array(c2, np.float32) * .93 + np.array([246, 240, 226], np.float32) * .07)); INK = c0; SPOT = c1 if contrast(c1, paper) >= 2.6 else tuple(int(v_ * .7) for v_ in c1)
    ink = paper_ground(n, paper, .12); d = ImageDraw.Draw(ink); fsub, fbig = MOOD_FONTS[mood_of(m)]
    ls, f = wrap2(m.title.upper(), 'bebas', FW - 36, 124, 44, 2); lh = int(f.size * .93); blk = lh * len(ls)
    # header strip
    d.line([FX0 + 14, 22, W - 14, 22], fill=INK, width=2); d.line([FX0 + 14, 27, W - 14, 27], fill=INK, width=1); spaced(d, (FX0 + 16, 46), 'VHS  PRESENTS', font('semi', 15), INK, 4)
    yr = str(m.year or ''); fy = font('bebas', 22); spaced(d, (W - 16 - swidth(yr, fy, 3), 46), yr, fy, SPOT, 3, 'l')
    wy = 60; wh = min(560, 676 - blk); ww = FW - 28; wx = FX0 + 14
    A = window_art(art, ww, wh, n, seed); d.rectangle([wx - 5, wy - 5, wx + ww + 4, wy + wh + 4], fill=INK); paste_arr(ink, A, wx, wy); d = ImageDraw.Draw(ink); LAYOUT['box'] = (wx + 6, wy + 6, wx + ww - 6, wy + wh - 6)
    ty = wy + wh + 22
    for i, l in enumerate(ls):
        yy_ = ty + lh * i + lh // 2
        spaced(d, (cx + 4, yy_ + 4), l, f, SPOT, 2, 'm'); spaced(d, (cx, yy_), l, f, INK, 2, 'm')
    y2 = ty + blk + 14; s_, _ = tagline(m, FW - 40, 26, 15); ft = font('semi', 16); d.line([FX0 + 14, y2 - 8, W - 14, y2 - 8], fill=INK, width=2)
    spaced(d, (cx, y2 + 14), tagtxt(m, s_, ft, FW - 40, 4), ft, SPOT if contrast(SPOT, paper) >= 3 else INK, 4, 'm')
    ct, f3 = credit(m, FW - 40, 14, 9, 2); spaced(d, (cx, y2 + 40), ct, f3, INK, 2, 'm')
    sy = 836                                                                                                 # ticket stub
    d.rectangle([FX0 + 14, sy, W - 14, 880], outline=INK, width=2); d.line([FX0 + 150, sy, FX0 + 150, 880], fill=INK, width=1)
    spaced(d, (FX0 + 82, sy + 16), 'ADMIT', font('bebas', 22), INK, 3, 'm'); spaced(d, (FX0 + 82, sy + 33), 'ONE', font('bebas', 16), SPOT, 5, 'm'); spaced(d, (FX0 + 164, sy + 12), 'ALL AGES  ·  ' + catno(m), font('semi', 12), INK, 3)
    barcode(d, FX0 + 164, sy + 26, W - 14 - 12 - (FX0 + 164), 14, INK, zlib.crc32(m.title.encode()))
    # spine: dark-ink slab, spot rule, light type
    d.rectangle([0, 0, 115, H], fill=INK); d.rectangle([108, 0, 115, H], fill=SPOT)
    for i in range(3): d.rectangle([14, 26 + i * 12, 94, 31 + i * 12], fill=SPOT if i != 1 else paper)
    PRINT.add('plate', (14, 24, 94, 62), panel='spine', tags=('flush', 'bleed'))                                   # round 8 (owner: the Steam mark overlapped the baked-in bars): the three rules are a registered print, so spine marks keep clear of them
    vspine_text(ink, m.title.upper(), 'bebas', 92, 36, paper, 56, 440, 560, 3); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (20, 748, 96, 790); d.rounded_rectangle([20, 748, 96, 790], 4, outline=paper, width=3); d.text((58, 769), 'VHS', font=font('bebas', 30), fill=paper, anchor='mm'); spaced(d, (58, 826), str(m.year or ''), font('bebas', 26), paper, 2, 'm'); spaced(d, (58, 868), 'SCREENPRINT', font('med', 10), SPOT, 2, 'm')
    return ink

BUILDERS = {'grindhouse': build_grindhouse, 'poster': build_poster, 'budget': build_budget, 'retro': build_retro, 'euro': build_euro, 'kids': build_kids, 'horror': build_horror, 'obi': build_obi, 'wrap': build_wrap, 'ribbon': build_ribbon, 'bars': build_bars, 'grid80': build_grid80, 'sunset': build_sunset, 'layered': build_layered, 'cutposter': build_cutposter, 'atari': build_atari, 'frostlabel': build_frostlabel, 'noirpanel': build_noirpanel, 'dotmatrix': build_dotmatrix, 'pixelart': build_pixelart, 'collector': build_collector, 'rental': build_rental, 'colorspine': build_colorspine, 'noir': build_noir, 'sleeve': build_sleeve, 'paperprint': build_paperprint, 'overprint': build_overprint, 'tsrposter': build_tsrposter, 'memphis': build_memphis, 'brandblock': build_brandblock, 'arcs': build_arcs, 'gigposter': build_gigposter, 'paperback': build_paperback, 'typecard': build_typecard}
FAMILY_TAGS = FS.values('tags')      # tag -> weight toward a family. score = sum(weight / (1 + .35 * rank)) over the store's tags in vote order; family wins at >= .55
def tag_scores(meta):
    tags = [t.lower() for t in (tuple(meta.all_tags) or tuple(meta.tags))][:10]
    return {f: sum(tb.get(t, 0) / (1 + .35 * i) for i, t in enumerate(tags)) for f, tb in FAMILY_TAGS.items()}

def choose_family_scored(art, st, plan, meta):
    """(family, {tag family: score}): the best tag-driven family above the .55 cutoff, else 'budget' for busy edges + an extractable wordmark, else 'poster'"""
    if st.family != 'auto': return st.family, {}
    sc = tag_scores(meta); best, bs = None, .55
    for f, s_ in sc.items():
        if s_ >= bs: best, bs = f, s_
    if best: return best, sc
    if plan['et'] >= QUIET and plan['eb'] >= QUIET and find_logo(art): return 'budget', sc
    return 'poster', sc

def choose_family(art, st, plan, meta): return choose_family_scored(art, st, plan, meta)[0]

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
    r = random.Random(seed * 59 + 3); fray = (n.hf(77, .8) - .5)[..., None]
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

_STEAM = {}
def platform_mark(col, size=54):
    """the official Steam mark (SVG from thesvg.org, baked to Assets/steam_mark.png by svg_mark.py; the SGDB fan covers print it above the VHS box) as a one-colour RGBA mark; falls back to a plain ring if the asset is missing"""
    if 'm' not in _STEAM:
        try: _STEAM['m'] = Image.open(os.path.join(ASSET_DIR, 'steam_mark.png')).convert('L')
        except Exception: _STEAM['m'] = None
    m = _STEAM['m']; a = (m.resize((size, size), Image.LANCZOS) if m is not None else Image.new('L', (size, size), 0))
    if m is None: ImageDraw.Draw(a).ellipse([2, 2, size - 3, size - 3], outline=255, width=3)
    return Image.merge('RGBA', (*[Image.new('L', (size, size), c) for c in col], a))

_GLY = {}
def glyph_mask(name):
    """a pooled single-ink logo (Assets/glyphs/<name>.png, white on alpha, built by Scipts/build_glyphs.py) as an 'L' mask, None when the asset is missing"""
    if name not in _GLY:
        try: _GLY[name] = Image.open(os.path.join(ASSET_DIR, 'glyphs', name + '.png')).split()[3]
        except Exception: _GLY[name] = None
    return _GLY[name]

def glyph_mark(name, col, w=None, h=None):
    """the pooled logo `name` tinted one colour as RGBA, fitted to width w (or height h)"""
    a = glyph_mask(name)
    if a is None: return None
    LAYOUT.setdefault('glyphs', []).append(name); sc = (w / a.width) if w else (h / a.height); a = a.resize((max(2, round(a.width * sc)), max(2, round(a.height * sc))), Image.LANCZOS)
    return Image.merge('RGBA', (*[Image.new('L', a.size, c) for c in col], a))

SPINE_STEAM = (('circle', .34), ('glyph', .26), ('stack', .26), ('tile', .14))                                  # which Steam mark a spine gets: the round badge, the bare claw (no circle), claw over the wordmark, the app tile
SPINE_FMT = (('dolby_box', 70, .24), ('dolby_modern', 64, .16), ('dolby_dd', 34, .16), ('hifi_block', 44, .14), ('hifi_vhs_stereo', 56, .1), ('hifi_vhs_dolby', 58, .07), ('vhs_box', 62, .06),
            ('hifi_stack', 72, .3), ('hifi_stack_vhs', 62, .2), ('fmt_vhsc', 66, .05), ('fmt_hi8', 62, .04), ('fmt_betacam', 70, .03), ('fmt_beta', 36, .02), ('fmt_8', 34, .02),
            ('gl_crosshair', 36, .03), ('gl_striped_circle', 38, .03), ('gl_globe', 38, .02), ('gl_orbit', 62, .02), ('gl_dotgrid', 34, .02), ('gl_sparkle', 34, .02), ('gl_arrows4', 34, .02), ('gl_wave', 66, .03), ('gl_pill_dots', 66, .02), ('gl_halftone_ring', 40, .02))      # (glyph, width px on the 91 px spine label, weight)

def spine_patch(ink, w, h, ys, std=.045, gap=8):
    """first quiet spot (x centred on the spine, y from `ys`) of size w x h: flat enough, clear of every protected / registered print on either panel; (x, y, mean tone) or None"""
    a = np.asarray(ink.convert('L'), np.float32) / 255; x = int(CN.GEO.spine_x1 / 2 - w / 2) if hasattr(CN.GEO, 'spine_x1') else 34; x = max(8, min(x, 119 - w - 8))
    fixed_ = [tuple(b_) for b_ in LAYOUT.get('emb', ())] + ([tuple(LAYOUT['vhs_rect'])] if LAYOUT.get('vhs_rect') else [])                  # round 12 (owner: the little circle and the glyph beside it were jammed together): the pasted emblems / thumbnail and the VHS box are not in the registry, so a mark used to land touching them; keep the same breathing room as to any other print
    for y in ys:
        if any(_ov((x - gap - 6, y - gap - 6, x + w + gap + 6, y + h + gap + 6), b_) > 0 for b_ in fixed_): continue
        p = a[y:y + h, x:x + w]; pp = a[max(y - 10, 0):y + h + 10, max(x - 10, 0):x + w + 10]                                  # round 8: the padded rect must be quiet too (an unregistered print - a barcode, a rule - right beside the mark)
        if p.size == 0 or y + h > H - 12 or float(p.std()) > std or float(pp.std()) > std * 1.5 or obstacle_pen((x - 14, y - 14, x + w + 14, y + h + 14)) > .0 or any(it_.panel == 'spine' and _ov((x - gap - (18 if it_.kind in ('spine glyph', 'platform mark') else 0), y - gap - (18 if it_.kind in ('spine glyph', 'platform mark') else 0), x + w + gap + (18 if it_.kind in ('spine glyph', 'platform mark') else 0), y + h + gap + (18 if it_.kind in ('spine glyph', 'platform mark') else 0)), it_.box) > 0 for it_ in PRINT.items): continue
        return x, y, float(p.mean())
    return None

SPINE_BASE = FS.values('spine_base')      # round 6: how many extra spine marks a family carries at a medium busy (.45); every other family 1.2. Tuned by eye per family, scaled by `busy`
def mark_groups(name):
    """what a pooled mark SAYS (for the owner's no-repeat rule: nothing twice within the spine, nothing twice within the face): Dolby / Hi-Fi / VHS / Steam, else the glyph itself"""
    g = {k for k in ('dolby', 'hifi', 'vhs', 'steam') if k in name}
    return g or {name}
def spine_marks(ink, m, seed, st):
    """round 6 (owner): every family's spine pools from the same marks - the Steam platform marks (badge, claw, claw + wordmark, tile) and the format / sound / ornament glyphs of SPINE_FMT. How many = SPINE_BASE[family] x busy / .45 (0 at busy 0, up to 3); each lands in a quiet patch of the spine clear of every other print (low cluster above the VHS box, or up top), and nothing that is already on the spine is said twice. Replaces spine_platform (~22 %) + spine_format (~34 %), which ignored `busy`"""
    b = .45 if st.busy is None else float(st.busy); r_ = random.Random(seed * 59 + 3); n = min(3, int(SPINE_BASE.get(st.family, 1.2) * b / .45 + r_.random())); LAYOUT['spine_n'] = 0
    if n <= 0: return
    taken = set()
    for g_ in LAYOUT.get('glyphs', []): taken |= mark_groups(g_)
    pool = [('steam:' + k, w * 1.5) for k, w in SPINE_STEAM] + [(nm, wt) for nm, _, wt in SPINE_FMT]; wd = {nm: w for nm, w, _ in SPINE_FMT}; sizes = {'circle': (50, 50), 'glyph': (62, 25), 'stack': (54, 40), 'tile': (46, 46)}
    lo = tuple(range(770, 400, -20)); hi = tuple(range(14, 330, 20)); zone0 = r_.random() < .65
    while pool and LAYOUT['spine_n'] < n:
        name = r_.choices([p[0] for p in pool], [p[1] for p in pool])[0]; pool = [p for p in pool if p[0] != name]; steam = name.startswith('steam:'); gs = {'steam'} if steam else mark_groups(name)
        if gs & taken: continue
        if steam: kind = name[6:]; w, h = sizes[kind]
        else:
            a = glyph_mask(name)
            if a is None: continue
            w = wd[name]; h = max(12, round(a.height * w / a.width))
        pt = None; zi_ = LAYOUT['spine_n'] + (0 if zone0 else 1)                                                                              # round 7 (owner: 'that symbol placement SUCKS'): marks bracket the title - one low, the next high - instead of piling up in the low cluster against the info box; 26 px clear of every other spine print
        for ys in ((lo, hi) if zi_ % 2 == 0 else (hi, lo)):
            pt = spine_patch(ink, w, h, ys, std=.05, gap=26)
            if pt: break
        if pt is None: continue
        x, y, mean = pt; col = (246, 240, 224) if mean < .5 else (24, 20, 20)
        im = platform_mark(col, 50) if (steam and kind == 'circle') else glyph_mark({'glyph': 'steam_glyph', 'stack': 'steam_stack', 'tile': 'steam_tile'}[kind] if steam else name, col, w=w)
        if im is None: continue
        if steam: stamp(ink, im.convert('RGB'), (x + (w - im.width) // 2, y + (h - im.height) // 2), 'platform mark', im.split()[3], tags=('platform',), panel='spine')
        else: stamp(ink, im.convert('RGB'), (x, y), 'spine glyph', im.split()[3], panel='spine')
        taken |= gs; LAYOUT['spine_n'] += 1

VHS_SWAP = (('vhs_box', .30), ('fmt_vhsc', .20), ('fmt_hi8', .12), ('hifi_vhs_stereo', .16), ('stack', .22))      # what replaces a family's hand-drawn boxed VHS mark (owner 2026-11-05: every family pools from the glyph variables)

def ground_fill(ink, x0, y0, x1, y1, skip=(), feather=3):
    """round 12 (owner: 'there is ALWAYS a square around the VHS glyph'): an old boxed mark is painted out with the GROUND ITSELF, not a flat rectangle of one colour. The fill is the spine's own ground colour read from the strips ABOVE and BELOW the box (median, so a stripe or the emblem beside it cannot bias it) and blended down the box, plus ONLY the fine texture (grain / wear) of a quiet patch of the same spine; its edge is feathered and it never covers another registered print (the emblem just above the box). In place."""
    a = np.asarray(ink, np.float32).copy(); ih, iw = a.shape[:2]; x0, y0, x1, y1 = max(int(x0) - 2, 0), max(int(y0) - 2, 0), min(int(x1) + 2, iw), min(int(y1) + 2, ih); rw, rh = x1 - x0, y1 - y0
    if rw < 4 or rh < 4: return
    oth = np.zeros((ih, iw), np.uint8); blk_ = [tuple(b_) for b_ in LAYOUT.get('emb', ())]
    boxes_ = [tuple(it_.box) for it_ in PRINT.items if it_.panel == 'spine' and it_ not in skip and it_.kind != 'cutout'] + blk_
    for bx_ in boxes_: oth[max(int(bx_[1]) - 3, 0):max(int(bx_[3]) + 4, 0), max(int(bx_[0]) - 3, 0):max(int(bx_[2]) + 4, 0)] = 1
    def strip(ya, yb, xa, xb):
        ya, yb, xa, xb = max(ya, 0), min(yb, ih), max(xa, 0), min(xb, iw)
        if yb <= ya or xb <= xa: return None
        px = a[ya:yb, xa:xb][oth[ya:yb, xa:xb] == 0]
        return np.median(px, 0) if len(px) >= 24 else None
    top, bot = strip(y0 - 9, y0 - 2, x0, x1), strip(y1 + 2, y1 + 9, x0, x1); lef, rig = strip(y0, y1, x0 - 9, x0 - 2), strip(y0, y1, x1 + 2, x1 + 9)
    ys_ = np.linspace(0, 1, rh, dtype=np.float32)[:, None, None]
    if top is not None and bot is not None: smooth = (top * (1 - ys_) + bot * ys_) * np.ones((1, rw, 1), np.float32)
    elif top is not None or bot is not None: smooth = np.ones((rh, rw, 1), np.float32) * (top if top is not None else bot)
    elif lef is not None and rig is not None: smooth = np.ones((rh, 1, 1), np.float32) * (lef * (1 - np.linspace(0, 1, rw, dtype=np.float32)[None, :, None]) + rig * np.linspace(0, 1, rw, dtype=np.float32)[None, :, None])
    else:
        mk = np.zeros((ih, iw), np.uint8); mk[y0:y1, x0:x1] = 255; smooth = cv2.GaussianBlur(cv2.inpaint(np.clip(a, 0, 255).astype(np.uint8), mk, 6, cv2.INPAINT_TELEA).astype(np.float32), (0, 0), 6)[y0:y1, x0:x1]
    smooth = np.broadcast_to(smooth, (rh, rw, 3)).astype(np.float32); hf = None
    for dy in (-(rh + 14), rh + 14, -(rh + 50), rh + 50, -(rh + 96), rh + 96, -(rh + 150), rh + 150):
        sy = y0 + dy
        if sy < 6 or sy + rh > ih - 6 or oth[max(sy - 4, 0):sy + rh + 4, max(x0 - 4, 0):x1 + 4].any(): continue
        src = a[sy:sy + rh, x0:x1]
        if float(src.std((0, 1)).mean()) > 22: continue
        hf = src - cv2.GaussianBlur(src, (0, 0), 4); break
    if hf is None: hf = (np.random.default_rng(7).normal(0, 4.5, smooth.shape)).astype(np.float32)
    m = np.zeros((rh + 2 * feather * 3, rw + 2 * feather * 3), np.float32); m[feather * 3:-feather * 3, feather * 3:-feather * 3] = 1.; m = cv2.GaussianBlur(m, (0, 0), feather)[feather * 3:-feather * 3, feather * 3:-feather * 3]
    m = (m * (1 - cv2.GaussianBlur(oth[y0:y1, x0:x1].astype(np.float32), (0, 0), 1.5)))[..., None]; a[y0:y1, x0:x1] = (smooth + hf) * m + a[y0:y1, x0:x1] * (1 - m)
    ink.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))

def vhs_pass(ink, seed):
    """roadmap V2: the older families draw their own boxed 'VHS' mark and register its rect in LAYOUT['vhs_rect']; ~70 % of covers swap it for a pooled mark - the plain / VHS-C / Hi8 / Hi-Fi stereo glyph or a Dolby-over-VHS stack - drawn in the box's own place (the old box is painted out with its own background first)"""
    rc = LAYOUT.get('vhs_rect'); r_ = random.Random(seed * 43 + 11)
    if not rc or r_.random() >= .7: return
    x0, y0, x1, y1 = (int(round(v)) for v in rc); a = np.asarray(ink); ih, iw = a.shape[:2]
    if x0 < 6 or y0 < 8 or x1 > iw - 6 or y1 > ih - 8: return
    inner = a[y0 + 5, x0 + 5].astype(np.float32); ring = np.median(np.concatenate([a[y0 - 6, x0:x1], a[min(y1 + 6, ih - 1), x0:x1]]).astype(np.float32), 0)
    filled = float(np.abs(inner - ring).max()) > 40; pad = 3; bg = tuple(int(v) for v in ring); L_ = float(np.asarray(bg, np.float32) @ np.array([.299, .587, .114], np.float32)) / 255                  # round 12: a filled plate is painted out too (the new mark sits on the spine's own ground, never on a square)
    col = (246, 240, 224) if L_ < .52 else (24, 20, 20); rw, rh = x1 - x0, y1 - y0; cx = (x0 + x1) / 2
    kind = r_.choices([k for k, _ in VHS_SWAP], [w_ for _, w_ in VHS_SWAP])[0]
    if kind == 'hifi_vhs_stereo' and rh < 44: kind = 'fmt_vhsc'
    marks = []
    if kind == 'stack':
        g1 = glyph_mark('dolby_box', col, w=rw - 14); g2 = glyph_mark('vhs_box', col, w=int((rw - 14) * .8))
        marks = [g for g in (g1, g2) if g is not None]
    else:
        wg = {'vhs_box': min(rw - 8, 66), 'fmt_vhsc': min(rw - 4, 72), 'fmt_hi8': min(rw - 24, 56), 'hifi_vhs_stereo': min(int(.838 * (rh + 6)), 52)}[kind]; g = glyph_mark(kind, col, w=max(wg, 24)); marks = [g] if g is not None else []
    own_ = [it_ for it_ in PRINT.items if it_.panel == 'spine' and it_.kind == 'text' and _ov(it_.box, (x0 - 3, y0 - 3, x1 + 3, y1 + 3)) >= .8 * max((it_.box[2] - it_.box[0]) * (it_.box[3] - it_.box[1]), 1)]       # the old mark's own registered text (a plain 'VHS' line, its HI-FI caption): painted out below, so it must not block its replacement
    def place(mk):
        tt = sum(g.height for g in mk) + 10 * (len(mk) - 1)
        if y0 > 380 and tt > rh: yt = y1 - tt
        elif tt > rh: yt = y0
        else: yt = y0 + (rh - tt) // 2
        bx = (cx - max(g.width for g in mk) / 2 - 3, yt - 3, cx + max(g.width for g in mk) / 2 + 3, yt + tt + 3)
        ok = 4 <= yt and yt + tt <= ih - 4 and not any(_ov((bx[0], bx[1] - 8, bx[2], bx[3]), (e_[0] - 8, e_[1] - 8, e_[2] + 8, e_[3] + 8)) > 0 for e_ in LAYOUT.get('emb', ())) and not any(it_.panel == 'spine' and it_.kind != 'cutout' and it_ not in own_ and _ov((bx[0] + 2, bx[1] + 2, bx[2] - 2, bx[3] - 2), it_.box) > 0 for it_ in PRINT.items)       # never into the spine title / another print
        return ok, yt, tt
    ok, ytop, tot = place(marks) if marks else (False, 0, 0)
    if not ok:                                                                                                   # too tall for the room: the single boxed mark, else keep the hand-drawn one
        g = glyph_mark('vhs_box', col, w=min(rw - 8, 66)); marks = [g] if g is not None else []
        ok, ytop, tot = place(marks) if marks else (False, 0, 0)
    if not ok: return
    for it_ in own_: PRINT.items.remove(it_)
    ground_fill(ink, x0 - pad, y0 - pad, x1 + pad, y1 + pad, skip=own_)
    if tot > rh: ground_fill(ink, x0 - pad, min(ytop - 3, y0 - pad), x1 + pad, max(y1 + pad, ytop + tot + 3), skip=own_)        # a taller mark grows the ground downward too (top-aligned: it used to hang out of the box and vanish on the paper)
    y = ytop
    for g in marks: stamp(ink, g.convert('RGB'), (int(cx - g.width / 2), y), 'spine glyph', g.split()[3], panel='spine'); y += g.height + 10

def build_ink(art, m, st, pal, plan, n, seed):
    LAYOUT.clear(); LAYOUT['family'] = st.family; LAYOUT['own_title'] = st.family in OWN_TITLE_FAMS; LAYOUT['fam'] = st.family; LAYOUT['busy_n'] = len(st.labels or ()); LAYOUT['sloppy'] = random.Random(seed * 131 + 7).random() < SLOP.get(st.profile, 0.); PRINT.reset(m, sloppy=LAYOUT['sloppy']); ink = BUILDERS[st.family](art, m, st, pal, plan, n, seed)
    if st.cutout in ('face', 'spine'):                                                                  # the notch goes where it cuts no face / baked title / earlier print, and keeps ~30px clear of them (the owner: 'spawn a bit further away from the edge title'); spine arch: fixed spot; none if every try would
        sp_ex_ = [it_.box for it_ in PRINT.items if it_.panel == 'spine' and it_.kind != 'cutout'] + ([tuple(LAYOUT['vhs_rect'])] if LAYOUT.get('vhs_rect') else []) if st.cutout == 'spine' else []                       # a spine arch keeps off the spine's own prints (hand-drawn VHS box included)
        n_try = 14; rcs = [cutout_geom(st.cutout, seed + 97 * t, rect_only=True)[1] for t in range(n_try)]                  # rank the spots by their rects (cheap); build only the winner's mask
        pens = [obstacle_pen((rc_[0] - 34, rc_[1] - 26, rc_[2] + 34, rc_[3] + 26) if st.cutout == 'face' else (rc_[0] - 3, rc_[1] - 6, rc_[2] + 3, rc_[3]), sp_ex_) for rc_ in rcs]; k_ = int(np.argmin(pens)); tries = [None] * n_try; tries[k_] = cutout_geom(st.cutout, seed + 97 * k_)      # (14 spots: a big baked title - Balatro's - leaves few clear ones)
        if pens[k_] < .05 or (LAYOUT.get('sloppy') and pens[k_] < .75): LAYOUT['cutout'] = tries[k_][0]; reg('cutout', tries[k_][1]); LAYOUT['cutout_seed'] = seed + 97 * k_
    vhs_pass(ink, seed); bx_ = LAYOUT.get('box'); LAYOUT['inset'] = bool(bx_ is not None and (bx_[2] - bx_[0] < 440 or bx_[3] - bx_[1] < .8 * H)); LAYOUT['pic'] = tuple(bx_) if bx_ is not None else None; apply_labels(ink, m, st, pal); place_extras(ink, m, st, pal); spine_marks(ink, m, seed, st); return ink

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

def rental_sticker(n, rng, wr, yellow, box=None, avoid_right=False, band=None, base=None):
    """peeling store label as a SURFACE layer (sits on the print, has its own shadow). returns rgb (H,W,3) 0..255, alpha (H,W)"""
    w_, h_ = 132, 58; im = Image.new('RGBA', (w_ + 40, h_ + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 20 + w_, 20 + h_], fill=(246, 244, 236, 255)); d.rectangle([20, 20, 20 + w_, 36], fill=(196, 48, 44, 255))
    spaced(d, (20 + w_ / 2, 28), 'RENTAL', font('bebas', 17), (250, 246, 238), 3, 'm')
    spaced(d, (20 + w_ / 2, 50), 'DUE BACK', font('semi', 13), (40, 38, 36), 2, 'm')
    for i in range(3): d.line([30, 62 + i * 6, 30 + int(rng.integers(50, 100)), 62 + i * 6], fill=(60, 58, 56, 255), width=1)
    im = im.rotate(rng.uniform(-4, 4), expand=False, resample=Image.BICUBIC)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0)); bx0, by0, bx1, by1 = box or (AX0, AY0, AX1, AY0 + 700); xr = (bx0 + 16, bx0 + int((bx1 - bx0) * .45)) if avoid_right else (bx0 + int((bx1 - bx0) * .32), bx1 - w_ - 18)
    xr = (max(xr[0], FRONT0 + MARGIN), max(xr[0], FRONT0 + MARGIN) + 1 if xr[1] <= xr[0] else min(xr[1], W - MARGIN - w_))                                  # stay inside the front panel margins
    def pick(): return int(rng.integers(xr[0], max(xr[0] + 1, xr[1]))), (int(rng.integers(by0 + 44, by0 + 84)) if band != 'top' else int(rng.integers(by1 - 330, by1 - 270)))        # a real logo owns the top band: the sticker goes lower
    en = None                                                                                           # picture detail under the label: a sticker on a character's helmet / collar reads as a mistake, on sky / haze / ground it reads as a store label
    if base is not None:
        g_ = cv2.cvtColor(np.clip(base, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32); gm_ = cv2.GaussianBlur(np.abs(cv2.Sobel(g_, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g_, cv2.CV_32F, 0, 1)), (0, 0), 5); en = np.clip(gm_ / (float(np.percentile(gm_[by0:by1, bx0:bx1], 92)) + 1e-3), 0, 1.4)
    def cost(x, y):
        pn = obstacle_pen((x, y, x + w_, y + h_)); return pn, pn * 3 + .35 * subject_cov((x, y, x + w_, y + h_)) + (.2 * float(en[y:y + h_, x:x + w_].mean()) if en is not None and 0 <= y and y + h_ <= H and 0 <= x and x + w_ <= W else 0.)
    x, y = pick(); bp, bc = cost(x, y); bxy_ = (x, y)
    for _ in range(14 if en is not None else 10):                                                      # off faces / baked title / other print / busy subject detail: keep the best spot found
        if bc < .05: break
        x, y = pick(); pn, pc = cost(x, y)
        if pc < bc: bp, bc, bxy_ = pn, pc, (x, y)
    if bc > .12:                                                                      # every spot of the usual top strip sits on the character / busy detail: look anywhere on the picture (a store label can be stuck on any corner)
        for _ in range(24):
            x, y = int(np.clip((xr[0] + rng.integers(0, 36)) if rng.random() < .5 else (xr[1] - rng.integers(0, 36)), xr[0], max(xr[0], xr[1]))), int(rng.integers(by0 + 40, max(by0 + 41, by1 - h_ - 110))); pn, pc = cost(x, y)       # round 6: along a side edge, not the middle of the picture
            if pc < bc: bp, bc, bxy_ = pn, pc, (x, y)
    x, y = bxy_; drop = bp > .1                                                                      # nowhere clear to put it: the sticker is optional, leave it off
    if not drop: reg('rental sticker', (x, y, x + w_, y + h_)); L.alpha_composite(im, (x - 20, y - 20))
    a = np.asarray(L, np.float32) / 255; rgb, al = a[..., :3] * 255, a[..., 3]
    erode = (n.hf(80, .9) + .35 * n.lf(9, 81)) / 1.35; al = al * blur(erode > .42 - .08 * min(wr, 2), .5)                 # ragged, partly lifted
    rgb = rgb * (1 - yellow * np.array([0, .04, .16], np.float32)) * (.93 + .07 * n.hf(82, .6)[..., None])
    return rgb, al

HERO_OWN_FAMS = FS.flag_set('hero_own')      # own-title families whose picture goes through window_art / fit_window (the title-free hero replaces a capsule with a baked title)
OWN_TITLE_FAMS = FS.flag_set('own_title')      # families that always print their own typeset title (measured: Docs/guides/CONSTRAINTS-AUDIT.md)
SPINE_TYPESET_FAMS = FS.flag_set('spine_typeset')      # the face never prints the official logo, so neither does the spine
LOGO_PRINT_FAMS = FS.flag_set('logo_print')      # families that print the official logo on the face
def _safe_pool(style):
    return [f for f in TITLE_SAFE_FAMS if f in style.allowed] if style.allowed else list(TITLE_SAFE_FAMS)      # a restricted draw (a group) swaps only inside it; none left -> crop the title off instead
TITLE_SAFE_FAMS = FS.rank_list('title_safe')      # full-art families: the baked title IS the title
INPAINT_ON = os.environ.get('VHS_INPAINT', '1') != '0'
def _glyph_hole(art, boxes, shape):
    """round 12 (S4): the fill hole for a baked title as the LETTERS (the logo asset's alpha matched on the capsule, `_logo_gm`) grown ~6 px, instead of the whole text rectangles; a box the logo does not cover (a subtitle the detector found) stays a rectangle. None when no logo matched this picture"""
    m = _LOGO_GM.get('m') if _LOGO_GM.get('art') is art else None
    if m is None or m.shape != shape[:2]: return None
    g = (cv2.dilate((m > .5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0); h_, w_ = g.shape; hole = np.zeros((h_, w_), np.uint8); cov = False
    for b in boxes:
        x0, y0, x1, y1 = max(0, int(b[0]) - 8), max(0, int(b[1]) - 8), min(w_, int(b[2]) + 8), min(h_, int(b[3]) + 8)
        if x1 <= x0 or y1 <= y0: continue
        if float(g[y0:y1, x0:x1].mean()) >= .08: hole[y0:y1, x0:x1] |= g[y0:y1, x0:x1].astype(np.uint8); cov = True
        else: hole[y0:y1, x0:x1] = 1
    return hole if cov else None

def inpaint_baked(art, boxes, max_hole=.21, gate=True, soften=False):
    """the capsule art with its baked title painted out (MI-GAN through vhs_models, gated), or None when onnxruntime / the model is missing or the result would smear.
    The owner's idea (2026-11-02): when the 1x fill is rejected for a seam / ghost letters / busy ring, retry on an UPSCALED copy (2x, then 3x: finer mask edges and more pixels around the glyphs) and downsample the result; measured 3 of 12 stubborn capsules rescued (Palia, Prototype, House Flipper); a hole the gate calls too large or a smear is never retried"""
    try:
        import vhs_models as VM; rgb = np.asarray(art.convert('RGB')); bx = [tuple(int(v_) for v_ in b) for b in boxes]; info = {}; gh_ = _glyph_hole(art, bx, rgb.shape)
        res = VM.inpaint_title(rgb, bx, pad=8, max_hole=max_hole, info=info, gate=gate, mask=gh_)
        if res is None and info.get('reason') in ('seam', 'residual_text', 'busy_ring'):
            for sc in (2, 3):
                up = cv2.resize(rgb, None, fx=sc, fy=sc, interpolation=cv2.INTER_LANCZOS4); r2 = VM.inpaint_title(up, [tuple(int(v_ * sc) for v_ in b[:4]) for b in boxes], pad=8 * sc, feather=6 * sc, max_hole=max_hole, mask=cv2.resize(gh_, (up.shape[1], up.shape[0]), interpolation=cv2.INTER_NEAREST) if gh_ is not None else None)
                if r2 is not None: res = cv2.resize(r2, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_AREA); m_ = (cv2.dilate(gh_, np.ones((17, 17), np.uint8)) > 0) if gh_ is not None else VM._boxes_mask(rgb.shape, bx, 8 + 6 + 2) > 0; res = np.where(m_[..., None], res, rgb); break      # downsampling touches every pixel: only the repaired region (+ its feather) is taken, the rest stays bit-identical
        if res is not None and soften and info.get('model') != 'lama':                                  # a cut-out SOURCE: whatever MI-GAN invented under the lettering (Hades: a ghost face at the hips) is a colour wash, not detail. LaMa (v3, optional model) continues the figure instead of inventing objects, so its fill is kept sharp
            df_ = (np.abs(res.astype(np.int16) - rgb.astype(np.int16)).max(2) > 14).astype(np.uint8)
            if df_.any():
                w_ = cv2.GaussianBlur(cv2.dilate(df_, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 2.0)[..., None]; bl_ = cv2.GaussianBlur(res, (0, 0), 5.0)
                res = np.clip(res * (1 - w_) + bl_ * w_, 0, 255).astype(np.uint8)
        return Image.fromarray(res) if res is not None else None
    except Exception: return None

def crop_clear_title(art, boxes, keep_min=.5):
    """the pinned-family fallback when the baked title cannot be painted out (hole too large / smear): crop the picture to the band BETWEEN its baked lettering - titles in the top third are cropped off the head, titles in the bottom third off the foot. None when a title sits mid-picture or too little would remain"""
    H_ = art.height; top_ = 0; bot_ = H_
    for b in boxes:
        y0, y1 = b[1], b[3]
        if y1 <= .40 * H_: top_ = max(top_, y1 + 6)
        elif y0 >= .58 * H_: bot_ = min(bot_, y0 - 6)
        else: return None
    top_, bot_ = int(max(top_, 0)), int(min(bot_, H_))
    if bot_ - top_ < keep_min * H_ or (top_ == 0 and bot_ == H_): return None
    return art.crop((0, top_, art.width, bot_))

def trim_logo(lg, pad=3):
    """crop a logo to its visible pixels (alpha > 24): library_logo files carry large transparent borders that shrink every fit (spine, title)"""
    try:
        a = np.asarray(lg.split()[3]); ys, xs = np.nonzero(a > 24)
        if len(ys) and (xs.max() - xs.min() < lg.width * .96 or ys.max() - ys.min() < lg.height * .96): return lg.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(lg.width, xs.max() + pad + 1), min(lg.height, ys.max() + pad + 1)))
    except Exception: pass
    return lg

def mask_edge_ratio(rgb, a):
    """mean gradient along the mask's boundary / mean gradient of the picture: a real object outline is crisper than the picture's average, a glow is not"""
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (0, 0), 1.0).astype(np.float32); gm = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    b = (a > .5).astype(np.uint8); ring = cv2.dilate(b, np.ones((7, 7), np.uint8)) - cv2.erode(b, np.ones((7, 7), np.uint8)); ring[:6] = 0; ring[-6:] = 0; ring[:, :6] = 0; ring[:, -6:] = 0
    return float(gm[ring > 0].mean() / (gm.mean() + 1e-3)) if ring.sum() else 0.

CUTOUT_MODEL = os.environ.get('VHS_CUTOUT', 'standard')      # v3: 'best' = the optional BiRefNet cut-out (Models/birefnet_lite_fp16.onnx, ~10 s a cover on CPU); the sidecar sets it per job
DEPTH_ON = os.environ.get('VHS_DEPTHMODEL', '1') != '0'      # v3: use Models/depth_anything_v2_small_q.onnx when present (VHS_DEPTHMODEL=0 = off, for A/B)
def _find_subject(art):
    """the shipped U-2-Netp cut-out supplies the subject (no depth map ships), gated by its own quality check; the ungated mask is kept as FOCUS['fg_raw'] (see _loose_subject)"""
    if not (SUBJECT_ON and FOCUS and FOCUS.get('fg') is None and FOCUS.get('art') is art): return                  # no depth map (the dev-only depth model never ships): the shipped U-2-Netp cut-out supplies the subject, gated by its own quality check
    try:
        import vhs_models as VM; sa = VM.subject_alpha(np.asarray(art.convert('RGB')), [tuple(int(v_) for v_ in b) for b in FOCUS.get('title') or []])
        if sa is not None: FOCUS['fg_raw'] = np.asarray(sa[0], np.float32)
        rgb_ = np.asarray(art.convert('RGB')); dm_ = VM.depth_map(rgb_) if DEPTH_ON else None                    # v3: the depth model (optional file). It sees the whole figure where the saliency model sees the bright part (Selaco: head + chest only), so when it is confident it decides; otherwise the saliency cut-out below is used as before
        if CUTOUT_MODEL == 'best':
            hq_ = VM.cutout_hq(rgb_)
            if hq_ is None:
                if not FOCUS.get('hq_noted'): FOCUS['hq_noted'] = True; note('cut-out model', 'best quality', 'standard', 'the best-quality cut-out model is not installed')
            elif .04 <= float((hq_ > .5).mean()) <= .72:
                if dm_ is not None: FOCUS['depth'] = dm_
                sd_ = VM.subject_depth(rgb_, dm_, None) if dm_ is not None else None; hq_ = hq_.copy()                      # this model also cuts out a title printed on the picture: inside the title boxes keep only what the depth model calls the figure
                for b_ in FOCUS.get('title') or []:
                    x0_, y0_, x1_, y1_ = [int(v_) for v_ in b_[:4]]; y0_, x0_ = max(y0_ - 6, 0), max(x0_ - 6, 0); hq_[y0_:y1_ + 6, x0_:x1_ + 6] *= (sd_[0][y0_:y1_ + 6, x0_:x1_ + 6] if sd_ is not None else 0.)
                FOCUS['fg'] = hq_; FOCUS['fg_main'] = hq_; FOCUS['fg_comp'] = .6; FOCUS['fg_by'] = 'hq'; return
        if dm_ is not None:
            FOCUS['depth'] = dm_; sd = VM.subject_depth(rgb_, dm_, np.asarray(sa[0], np.float32) if sa is not None else None)
            if sd is not None and sd[2]['ok']: FOCUS['fg'] = sd[0]; FOCUS['fg_main'] = sd[1]; FOCUS['fg_comp'] = max(.3, float(sd[2]['comp'])); FOCUS['fg_by'] = 'depth'; return
            if sd is not None and sd[2]['layer_ok']: FOCUS['fg_soft'] = sd[0]; FOCUS['fg_by'] = 'depth'
        if sa is not None and sa[1].get('ok') and mask_edge_ratio(np.asarray(art.convert('RGB')), sa[0]) >= 1.75:                    # a glow / haze taken as 'subject' has a soft boundary (Tunic's fox + its yellow glow: 1.69): the outline must be as sharp as the picture's detail
            al = np.clip((sa[0] - .5) / .3, 0, 1); b8 = (al > .5).astype(np.uint8); b8 = cv2.morphologyEx(b8, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)      # glow / smoke and stray glyph bits out: keep the main blob and anything over a quarter of it
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); keep = [k_ for k_ in range(1, nl) if stt[k_, 4] >= .25 * stt[big, 4]]; al = cv2.GaussianBlur(al * cv2.dilate(np.isin(lab, keep).astype(np.uint8), np.ones((9, 9), np.uint8)), (0, 0), 1.4)
                FOCUS['fg'] = al; FOCUS['fg_main'] = al; FOCUS['fg_comp'] = max(.3, float(sa[1].get('solidity', .5)))
        elif sa is not None:                                                                                # v3: the strict gate said no (fragmented / soft outline / big). `layered` only needs to know what stands IN FRONT of its stripes, and a firm cut of the same mask does that on most of these (BioShock, Tunic, Palia, Project Zomboid: measured on the 26 rejected capsules of the reference set)
            al = np.clip((np.asarray(sa[0], np.float32) - .6) / .25, 0, 1); b8 = cv2.morphologyEx((al > .5).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); keep = [k_ for k_ in range(1, nl) if stt[k_, 4] >= .25 * stt[big, 4]]; km = np.isin(lab, keep); fr_ = float(km.mean())
                if .06 <= fr_ <= .75 and FOCUS.get('fg_soft') is None: FOCUS['fg_soft'] = cv2.GaussianBlur(al * cv2.dilate(km.astype(np.uint8), np.ones((5, 5), np.uint8)), (0, 0), 1.2)
    except Exception: pass

def preflight(capsule, meta=None, assets=None):
    """v3: what this capsule + data can do, WITHOUT rendering (title detection + the subject cut-out only, a few hundred ms): the sidecar turns it into per-control / per-family availability so a UI never has to guess"""
    meta = meta or Meta(); cap = capsule.convert('RGB'); art = unletterbox(cap); focus_reset(cap, art, assets or {}); tb = list(FOCUS.get('title') or []); _find_subject(art); plan = plan_fit(art, Style())
    return dict(baked_title=bool(tb), subject=_subject_gate(art) is not None, grim=round(float(grim_level(art, meta)), 2), short_art=bool(plan['band'] == 'tape' and plan['slot'][1] < 560))

def render(capsule, meta=None, seed=1, style=None, assets=None):
    ASSETS.clear(); ASSETS.update({k: v for k, v in (assets or {}).items() if v is not None}); NOTES.clear()
    if ASSETS.get('logo') is not None: ASSETS['logo'] = trim_logo(ASSETS['logo'].convert('RGBA'))
    meta = meta or Meta(); style = style or Style()
    if style.art_source != 'hero': ASSETS.pop('hero', None)                  # v3: the cover is made from the capsule. The hero is an override the user chooses (art_source = 'hero'), never a hidden condition: a supplied-but-unchosen hero changes nothing, so the same seed + style gives the same cover whether or not one was downloaded
    elif ASSETS.get('hero') is None: note('artwork source', 'hero', 'capsule', 'no hero picture was supplied')
    if style.logo_title is False and ASSETS.get('logo') is not None: ASSETS.pop('logo')        # 'Plain text' title: no family prints the logo (v2: 8 families ignored the switch)
    ASSETS['_lt'] = ASSETS.get('logo') is not None; ASSETS['_title'] = (meta.title or '').upper(); LG.TITLE_WORDS = len(re.findall(r"[A-Za-z0-9']+", re.split(r'[:–—\-]|\s™', meta.title or '')[0]))        # (round 12: how many words the game's own name has before any subtitle: LG.headline may only drop a subtitle when the name is ONE word)  v3: a supplied logo is the title wherever the family can print it (v2 tossed a hidden 80 % coin here; the art director now makes that draw openly, in style.logo_title)
    n = Noise(seed); rng = np.random.default_rng(seed); wr = style.wear
    art = unletterbox(capsule.convert('RGB')); tbx = title_boxes_art(capsule, art, assets)
    if style.depth_fx and ASSETS.get('depth') is not None:        import depth_fx as DFX; dp = ASSETS['depth'].convert('L'); y0_ = (unletterbox_box(capsule.convert('RGB')) or (0, 0))[0]; art = DFX.apply(art, dp.crop((0, y0_, dp.width, y0_ + art.height)), style.depth_fx, seed, keep=tbx)
    elif style.depth_fx and DEPTH_ON:                                                                          # v3: no depth picture supplied: the shipped depth model makes one (when its file is present), so the depth print effects work for every game
        try:
            import depth_fx as DFX, vhs_models as VM; dm_ = VM.depth_map(np.asarray(art.convert('RGB')))
            if dm_ is not None: art = DFX.apply(art, dm_, style.depth_fx, seed, keep=tbx)
            else: note('depth effect', style.depth_fx, 'none', 'the depth model is not installed')
        except Exception: pass
    focus_reset(capsule, art, assets, tbx)
    def _depth_fg():
        if ASSETS.get('depth') is not None:                                                                 # depth known: crops centre on the subject, not on the busiest texture
            import depth_fx as DFX; dp = ASSETS['depth'].convert('L'); y0_ = (unletterbox_box(capsule.convert('RGB')) or (0, 0))[0]; fg_ = DFX.fg_alpha(cv2.resize(np.asarray(dp.crop((0, y0_, dp.width, y0_ + art.height)), np.float32) / 255., (art.width, art.height), interpolation=cv2.INTER_CUBIC))
            if fg_ is not None: FOCUS['fg'] = fg_[0]; FOCUS['fg_main'] = fg_[1]; FOCUS['fg_comp'] = fg_[2]
    _depth_fg()
    style_auto = style.family == 'auto'; pal = palette(art); plan = plan_fit(art, style); style = replace(style, family=choose_family(art, style, plan, meta)); pf = PROFILES[style.profile]
    sc_ = surround_crop(art, FOCUS.get('title') or []) if ASSETS.get('depth') is None else None                       # white-background key art with a small subject: zoom to the subject (what remains of a baked title is inpainted below)
    if sc_ is not None:
        own_ = style.family in OWN_TITLE_FAMS or (style.family in LOGO_PRINT_FAMS and ASSETS.get('logo') is not None); inside_ = all(_ov(b_, sc_) >= .9 * _area(b_) for b_ in FOCUS.get('title') or [])
        if own_ or inside_:
            nb_ = [(max(b_[0] - sc_[0], 0.), max(b_[1] - sc_[1], 0.), min(b_[2] - sc_[0], sc_[2] - sc_[0]), min(b_[3] - sc_[1], sc_[3] - sc_[1])) for b_ in FOCUS.get('title') or []]; nb_ = [b_ for b_ in nb_ if b_[2] - b_[0] > 4 and b_[3] - b_[1] > 4]
            art0_, ttl0_ = art, list(FOCUS.get('title') or []); art = art.crop(tuple(int(round(v_)) for v_ in sc_)); focus_reset(capsule, art, assets, nb_); pal = palette(art); plan = plan_fit(art, style)
            if style.family == 'poster' and plan['band'] == 'tape' and plan['slot'][1] < 600:                      # the zoomed subject is too wide for the poster's tall slot (it would leave a big black block under it): keep the whole capsule
                art = art0_; focus_reset(capsule, art, assets, ttl0_); pal = palette(art); plan = plan_fit(art, style)
    def _title_free_hero():
        h_ = ASSETS.get('hero')
        try: return h_ is not None and hero_ok(hero_window(h_, 400, 600))
        except Exception: return False
    if FOCUS.get('title') and INPAINT_ON and not (style.family in SUBJECT_FAMS and _logo_card(art)) and (style.family in OWN_TITLE_FAMS or (style.family in LOGO_PRINT_FAMS and ASSETS.get('logo') is not None and not _title_free_hero())):       # (a family that prints the REAL logo on the capsule, with no title-free hero to use instead, doubles the title just the same)      # a family that prints its OWN title must not sit on a capsule that still shows its baked one (19% of covers): paint it out (MI-GAN, gated) or, if that fails, use a family whose title IS the artwork's
        art2 = None if title_only_art(art, FOCUS['title']) else inpaint_baked(art, FOCUS['title'])                   # a capsule that IS just its title (Undertale: white logo on black) would be painted into an empty black window
        if art2 is not None: art = art2; focus_reset(capsule, art, assets, []); FOCUS['inpainted'] = True; _depth_fg(); pal = palette(art); plan = plan_fit(art, style)
        elif not style.pin and _safe_pool(style) and not (style.family in HERO_OWN_FAMS and _title_free_hero()): style = replace(style, family=random.Random(seed * 211 + 3).choice(_safe_pool(style))); plan = plan_fit(art, style)
        elif (style.pin or style.allowed) and not (style.family in HERO_OWN_FAMS and _title_free_hero()):                                  # the user pinned this family, so it cannot be swapped: crop the baked title off instead
            art3 = crop_clear_title(art, FOCUS['title']) or inpaint_baked(art, FOCUS['title'], .5)                     # last resort for a pinned family: a bigger fill (a title across the middle of the picture) rather than a doubled title
            if art3 is not None: art = art3; focus_reset(capsule, art, assets, []); FOCUS['inpainted'] = True; _depth_fg(); pal = palette(art); plan = plan_fit(art, style)      # (a family whose picture window can take the title-free hero keeps its look: window_art / fit_window swap the hero in)
    _find_subject(art)
    if style.family == 'gigposter' and style.art_fx is None: style = replace(style, art_fx=random.Random(seed * 131 + 23).choices(['stencil', 'engrave', 'riso', 'comic', 'pop', 'gradmap'], [3, 2 * (ENGRAVE_FLAT_W if flat_share(art) > FLAT_SHARE_T else 1.), 2, 1, 1, 1])[0])        # the poster's inks ARE the picture's inks
    set_art_fx(style, seed, art, soft_only=bool(FOCUS.get('inpainted')))
    T = np.asarray(build_ink(art, meta, style, pal, plan, n, seed), np.float32) / 255
    if LAYOUT.get('family') and LAYOUT['family'] != style.family: style = replace(style, family=LAYOUT['family'])            # a redrawn family (see _subject_redraw): the spine match, fade and frame rules follow the family that was printed
    T = spine_match(T, style, seed, art)
    T = T * (.95 + .05 * n.hf(5, .6)[..., None])
    if pf['fade'] > 0:                                                                                  # sun: cyan/magenta ink fades first -> warm, pale; spine side worst
        sw = (FADE_BASE + FADE_SLOPE * (1 - xx / W) ** 1.5) * (.8 + .4 * n.lf(80, 90)); f = np.clip(pf['fade'] * min(wr, 2.2) * .55 * sw * FADE_CAP.get(style.family, 1.), 0, .85)[..., None]      # ONE smooth field across spine and face (a hard +.30 step at the seam, and a 62 % cut over the picture only, browned the flat grounds and the spine while the picture kept its colour: the owner's 2026-11-06 spine / face mismatch)
        g_ = T.mean(2); det_ = np.abs(g_ - cv2.GaussianBlur(g_, (0, 0), 7)); keep_ = cv2.GaussianBlur(cv2.dilate((det_ > .13).astype(np.float32), np.ones((5, 5), np.uint8)), (0, 0), 3.)       # sun fades the big flat grounds first; lettering and fine detail keep most of their contrast (the owner: 'make the sun-faded items more legible, across the board')
        fl = f * (1 - FADE_KEEP * keep_[..., None])                                                     # the lift (ink -> paper) is shielded by detail; the colour DRIFT below is not, so picture, grounds and spine all drift the same way
        cool_ = np.clip((T[..., 2:3] - T[..., 0:1]) / .30, 0, 1) * FADE_COOL_KEEP                      # blue / teal / violet inks: the uniform warm cast (B x .66) turned them olive green (Hades 63 layered); a cool ink keeps its hue and just pales, like a real faded dye (owner 2026-11-19: recurring odd-coloured titles under sun fade)
        T = T + (1 - T) * fl * FADE_LIFT; T = T * (1 + f * FADE_WARM * (1 - cool_)); gy_ = T.mean(2, keepdims=True); T = gy_ + (T - gy_) * (1 - .35 * f); T = np.clip(T, 0, 1)
    paper = np.array([246, 242, 230], np.float32)[None, None, :] * (.95 + .08 * n.hf(2, .7)[..., None] + .03 * n.lf(8, 3)[..., None])
    paper = paper * (1 - np.array([0, .04, .14], np.float32) * pf['paper'])
    de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); cream = eff_frame(style) == 'cream'
    cr = [crease(n, (119, 0), (119, H), 2.4, 10, False, 1.6, True, True)] + [crease(n, p0, p1, amp, 20 + 10 * i, tp, w_, False, True) for i, (p0, p1, amp, tp, w_) in enumerate(fold_plan(rng, wr, pf))]
    wet = ring = None
    if pf['stain'] > 0:                                                                                 # water: tide-line contour + tint + cockled board
        fld = .65 * n.lf(110, 60) + .35 * n.lf(40, 61); fld = (fld - fld.min()) / (fld.max() - fld.min()); th = .60 - .08 * min(wr, 2)
        wet = blur(fld > th, 4.0); ring = np.exp(-((fld - th) / .011) ** 2) * (.45 + .55 * n.hf(64, .8))
    Hm = np.zeros((H, W), np.float32)
    fk = pf['fold']                                                                                      # big folds / stray creases show by the profile's fold amount (0 under plastic); the spine hinge (cr[0]) is the sleeve's own structure and always stays
    for i_, c in enumerate(cr):
        if i_ == 0 or fk > 0: Hm[c[0]] += c[1] * (1. if i_ == 0 or fk == 1. else fk)                                # in place, in the same order as the old sum -> bit-identical
    Hm = Hm + 7 * n.lf(90, 7) + 1.5 * n.lf(20, 8)
    if wet is not None: Hm = Hm + 1.6 * wet * n.lf(24, 62)
    gy, gx = np.gradient(Hm); g = gx * .75 + gy * .65; shade = np.clip(1 + .42 * wr ** .5 * g, .45, 1.55)
    spec = np.clip(g - .30, 0, None) * 16 * wr ** .5                                                    # gloss catch-light on fold crests
    e = np.exp(-de / 6.); sc = e * (.4 + 1.1 * n.lf(25, 11)) + .5 * (n.hf(12, 1.1) - .5) + .1
    if pf['edge'] > 0:                                                                                  # worn edge = graded fade + fibre fuzz, not ink -> flat white in one pixel (owner 2026-11-20; constants in wear_decals.EDGE_*)
        EF_ = WD.edge_fields(seed); tb_ = np.minimum(yy, H - 1 - yy) < np.minimum(xx, W - 1 - xx); sc = sc + WD.EDGE_STREAK * np.where(tb_, EF_[0], EF_[1]) * np.exp(-de / 14.)
        sch_ = np.exp(-de / WD.EDGE_HALO_R) * (.4 + 1.1 * n.lf(25, 11)) + .5 * (n.hf(12, 1.1) - .5) + .1 + WD.EDGE_STREAK * np.where(tb_, EF_[0], EF_[1]) * np.exp(-de / 30.)
        edge = blur(WD.edge_grade(sc, .62 + (.10 if cream else 0) - .10 * (wr * pf['edge'] - 1), np.clip(.5 + (n.hf(13, EDGE_STIP_S) - .5) * EDGE_STIP_K, .1, 1.), sch_), .6) * min(1, .4 + pf['edge'])
    else: edge = np.zeros((H, W), np.float32)
    crack = np.zeros((H, W), np.float32); rub = np.zeros((H, W), np.float32)
    for i, c in enumerate(cr): np.maximum(crack[c[0]], c[2] * (1 if i == 0 else .9), out=crack[c[0]]); np.maximum(rub[c[0]], c[3], out=rub[c[0]])
    crack = blur(crack, .45) * min(.95, .6 * wr * pf['crack']); rub = rub * .30 * min(1.3, wr) * pf['rub']
    aniso = cv2.resize(cv2.resize(n.lf(3, 15), (W, H // 6), interpolation=cv2.INTER_CUBIC), (W, H), interpolation=cv2.INTER_CUBIC)
    scuff = blur(((aniso > .80) & (n.lf(40, 16) > .62)), .6) * (.15 + .85 * np.exp(-de / 70.)) * (.35 if cream else .6) * wr * pf['scuff']
    parts = [edge * (.7 if cream else 1.), crack, scuff, rub]
    wid = 2.0 + 4.5 * n.lf(12, 91); rimm = blur(((de < wid) * np.clip((n.hf(90, SPECK_S) - .40) / SPECK_W + .5, 0, 1)), .7) * min(1., pf['rim'] * wr); parts.append(rimm)
    gate = (noise1d(np.random.default_rng(seed + 5), H) > .36)[:, None]; seam = np.exp(-((xx - 120.5) / 1.4) ** 2) * gate * min(.9, pf['seam'] * wr * .75); parts.append(seam)
    capd = np.minimum(yy, H - 1 - yy); capm = np.exp(-capd / 15.) * (xx < 121) * np.clip((n.hf(92, SPECK_S) - .46) / SPECK_W + .5, 0, 1); parts.append(blur(capm, .5) * min(1., pf['cap'] * wr))
    if ring is not None: parts.append(ring * .22 * pf['stain'])
    corner_loss, board, outside = corner_wear(n, rng, pf['corner'], wr); parts.append(corner_loss)
    Lm = np.clip(np.maximum.reduce(parts), 0, 1)[..., None]
    _exc = []
    def _ex():                                                                                          # ONE exposed paper (fibre grain, dirt tone, leftover-ink streaks) for the base edge / crease / tear / corner layers: the same felted texture `edgewear` shows (owner B2 2026-11-21)
        if not _exc: _exc.append(WD.exposed_paper(seed))
        return _exc[0]
    exb_ = (pf['edge'] > 0 or pf['tear'] > 0 or pf['corner'] > 0 or style.tear is True) and EXPOSED_TEX
    if exb_ and float(Lm.max()) > .05: Lm = Lm * (1 - WD.EXPOSED_REMNANT * _ex()[2][..., None] * np.clip((Lm - .30) / .5, 0, 1))      # a little of the old ink stays in streaks inside the exposed paper
    if pf['edge'] > 0: T = WD.ink_shift(T, seed, de, wr * pf['edge'])
    grime = 1 - .16 * wr * pf['grime'] * np.exp(-de / 30.)[..., None] * (.5 + n.lf(30, 17)[..., None])
    out = paper * grime * (Lm + (1 - Lm) * T) * shade[..., None] + spec[..., None]                      # subtractive print model
    if exb_ and float(Lm.max()) > .05: E_ = np.clip((Lm - .30) / .5, 0, 1); fb_, tn_, _ = _ex(); out = out * (1 + E_ * (tn_ - 1)) + E_ * fb_            # exposed paper: dirt / yellow patches (many shades of white) and fibre grain
    if wet is not None:
        k = pf['stain'] * min(wr, 2) / 1.3
        out = out * (1 - np.clip(wet * .30 * k, 0, .8)[..., None] * np.array([.10, .18, .34], np.float32))         # brown/yellow stain
        out = out * (1 - np.clip(ring * .40 * k, 0, .8)[..., None] * np.array([.28, .40, .60], np.float32))        # darker tide line
        mold = (n.hf(65, .6) > .978) & (blur(wet, 3) > .3); out = out * (1 - .55 * blur(mold, .6)[..., None] * np.array([.5, .3, .6], np.float32))
    out += 255 * (np.clip(1 - np.abs(xx + yy * .55 - 430) / 230, 0, 1) ** 2 * .06 * (xx > 120))[..., None]
    out += 255 * .05 * (np.exp(-(W - 1 - xx) / 1.5) + np.exp(-yy / 1.5))[..., None]
    out *= (1 - .35 * pf['fold'] * (n.hf(33, .5) > .988)[..., None]); out += 40 * pf['fold'] * (n.hf(34, .5) > .99)[..., None]      # dust specks: none under plastic
    out += (n.hf(21, .5)[..., None] - .5) * 14
    if pf.get('pristine', 0) > 0:                                                                       # factory paper: crisp die-cut edge, a bevel catch-light on the top / left edges, fine fibre grain, faint satin sheen
        fib = (cv2.GaussianBlur(np.random.default_rng(seed + 31).standard_normal((H, W)).astype(np.float32), (0, 0), .7) * .5 + cv2.GaussianBlur(np.random.default_rng(seed + 32).standard_normal((H, W)).astype(np.float32), (0, 0), 2.2) * 1.3)
        out = out * (1 + .012 * fib[..., None]) + 255 * .035 * (np.exp(-np.minimum(xx, yy) / 1.1))[..., None] - 255 * .05 * (np.exp(-np.minimum(W - 1 - xx, H - 1 - yy) / 1.3))[..., None]
        out = out + 255 * .035 * np.clip(1 - np.abs(xx * .6 + yy - 520) / 190, 0, 1)[..., None] ** 2 * (xx > 123)[..., None]
    if style.tear is True or (style.tear is None and rng.random() < min(.9, pf['tear'] * wr)):
        hole, lip, dist, dep, ins = tear_masks(rng, n, wr)
        card = np.array([158, 138, 108] if style.board else [238, 233, 218], np.float32) * (.8 + .35 * n.hf(50, 1.4)[..., None] + (n.hf(51, .5)[..., None] - .5) * .25) * (.72 + .28 * np.clip(dist / np.maximum(dep, 1), 0, 1))[..., None]
        fbt_, tnt_, _ = _ex() if EXPOSED_TEX else (0., 1., None); card = card * tnt_ + fbt_; out = out * (1 - lip[..., None]) + (np.array([250, 247, 238], np.float32) * (.93 + .07 * n.hf(53, .5)[..., None]) * tnt_ + fbt_) * lip[..., None]
        fr_ = np.clip(blur(hole, 4.2) * (1 - hole) * 1.6, 0, 1) ** 1.4 * .70 * np.clip(.5 + (n.hf(55, .6) - .5) * 2.4, .1, 1.)[...]; out = out * (1 - fr_[..., None]) + card * fr_[..., None]       # the torn hole fades out with ink flecks like the worn edge
        ha_ = hole * (1 - WD.EDGE_INK_KEEP * .9); out = out * (1 - ha_[..., None]) + card * ha_[..., None]
    if board.max() > 0:                                                                                 # corner tips: exposed board + thin lit rim
        bc = np.array([168, 146, 114] if style.board else [228, 222, 206], np.float32) * (.8 + .3 * n.hf(72, 1.2)[..., None] + (n.hf(73, .5)[..., None] - .5) * .3)
        rim = np.clip(blur(board, 1.4) - board, 0, 1)[..., None]
        if EXPOSED_TEX: fbc_, tnc_, _ = _ex(); bc = bc * tnc_ + fbc_
        out = out * (1 - board[..., None]) + bc * board[..., None]; out = out + 38 * rim
    if outside.max() > 0: out = out * (1 - outside[..., None]) + np.array([22, 22, 24], np.float32) * outside[..., None]
    WD.LAST.clear()
    if pf['dmg'] > 0 or FORCE_DAMAGE: out = WD.apply(out, seed, pf, wr, np.array([158, 138, 108] if style.board else [238, 233, 218], np.float32), FORCE_DAMAGE or ([k_ for k_ in style.wear_kinds if k_ in WD.FUNCS] if style.wear_kinds else None), paper=paper * grime, shade=shade, avoid=lambda r_: (obstacle_pen(r_), subject_cov(r_)), hooks=dict(crease=lambda p0, p1, amp, k, tp, w_: crease(n, p0, p1, amp, k, tp, w_, False, True), fold_plan=lambda r_: fold_plan(r_, wr, pf), wr=wr, pf=pf, family=style.family, bias=style.wear_bias is not False, pinned=not FORCE_DAMAGE))      # shared damage decals (every family, one pool)
    out = spine_logo_fix(out)
    if style.cutout in ('face', 'spine') and LAYOUT.get('cutout') is not None: out = apply_cutout(out, n, LAYOUT['cutout'], style.cutout, seed, .94)      # last of the paper layers: tears, torn corners and edge loss never print over the tape seen through the notch
    if pf.get('film', 0) > 0: out = apply_film(out, n, seed, pf['film'])
    bxy = LAYOUT.get('box')
    if RENTAL_STICKER and 'rental' in style.labels and not (bxy and bxy[2] - bxy[0] < 340):     # a sticker would bury a small picture window
        srgb, sal = rental_sticker(n, rng, wr, pf['paper'], LAYOUT.get('box'), 'burst' in style.labels, LAYOUT.get('logo_band'), base=out); shd = blur(np.roll(np.roll(sal, 3, 0), 2, 1), 2.4) * .5 if not pf.get('film', 0) > 0 else blur(np.roll(np.roll(sal, 5, 0), 3, 1), 3.2) * .55
        out = out * (1 - shd[..., None] * (1.5 if pf.get('film', 0) > 0 else 1.)); sm = (1 + (shade - 1) * .6)[..., None]; out = out * (1 - sal[..., None]) + srgb * sm * sal[..., None]

    if LAYOUT.get('over_film') is not None and pf.get('film', 0) > 0: out = composite_over_film(out, LAYOUT['over_film'])      # the tape-label sticker rides on top of the wrap
    LINT[:] = lint_findings()
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

def _S(group, field, kind, values, families, label, hint='', labels=None, tier='main', **kw):
    d = dict(group=group, field=field, kind=kind, values=values, families=families, label=label, hint=hint, tier=tier)
    if labels: d['value_labels'] = labels
    d.update(kw); return d
_LOGO_T = 'arcs atari bars brandblock cutposter pixelart frostlabel grid80 layered memphis overprint poster ribbon sleeve sunset'      # MEASURED 2026-11-06 (Build/rm2/applic_sweep.py: the pixels change when the option changes); round 7: euro / gigposter / grindhouse / horror / noirpanel / obi / paperback / retro / tsrposter / typecard / dotmatrix left (their face is typeset, so the spine is too, `SPINE_TYPESET_FAMS`); collector / noir / paperprint always print the real logo when one is supplied, budget / kids / rental / colorspine / wrap never swap
_FX_FAMS = 'arcs atari bars budget collector colorspine cutposter dotmatrix euro frostlabel gigposter grid80 horror kids layered memphis noir noirpanel obi overprint paperback paperprint poster rental retro ribbon tsrposter typecard wrap'
STYLE_SCHEMA = [   # what a UI can offer; unset / 'auto' = random per seed. group -> field -> kind / values. families: the families a control changes ('*' = all) - measured by rendering every value on every family, not guessed. label = short UI text (print only this); hint = the longer explanation (tooltip); value_labels = friendly names for the values; tier: main | advanced
    _S('Layout', 'family', 'multi', 'families', '*', 'Cover types'),
    _S('Layout', 'cutout', 'choice', ['none', 'face', 'spine'], '*', 'Tape cutout', 'A notch to grab the tape: on the front edge or on the spine, never both.', labels=dict(none='None', face='Front edge', spine='Spine edge')),
    _S('Layout', 'mirror', 'bool', [True, False], 'bars grid80 ribbon sunset', 'Mirror layout'),
    _S('Layout', 'layout', 'choice', ['frame', 'full'], 'grid80 ribbon sunset', 'Artwork presence', 'Picture framed by the design, or full bleed.', labels=dict(frame='Framed', full='Full bleed')),
    _S('Layout', 'band', 'choice', ['tape', 'bleed'], 'poster', 'Poster artwork', 'Inset above a tape band, or stretched to the full height.', labels=dict(tape='Inset', bleed='Full height')),
    _S('Layout', 'round_window', 'bool', [True, False], 'rental', 'Rounded picture window'),
    _S('Layout', 'motif', 'choice', ['numeral', 'fan', 'ring'], 'sleeve', 'Sleeve motif', labels=dict(numeral='Big number', fan='Fan', ring='Ring')),
    _S('Artwork', 'grind_fx', 'choice', ['faint', 'light', 'standard', 'heavy'], 'grindhouse', 'Screen strength', 'How heavy the photocopy screen over the picture is. Standard is the usual look; Faint and Light let more of the picture through; Heavy is coarser and harder.', labels=dict(faint='Faint', light='Light', standard='Standard', heavy='Heavy')),
    _S('Layout', 'pixel_size', 'choice', ['fine', 'small', 'medium', 'large', 'huge'], 'pixelart', 'Pixel size', 'How coarse the pixels of the Pixel Art cover are. Fine and Huge are never drawn at random.', labels=dict(fine='Fine', small='Small', medium='Medium', large='Large', huge='Huge')),
    _S('Layout', 'pixel_palette', 'choice', ['art', 'pico8', 'c64', 'gameboy'], 'pixelart', 'Pixel palette', "The colours the picture is reduced to: its own, or a fixed palette of an old machine.", labels=dict(art="Picture's own colours", pico8='16-colour console', c64='Home computer', gameboy='Green handheld')),
    _S('Layout', 'frame', 'choice', ['black', 'cream'], 'atari cutposter dotmatrix frostlabel layered noirpanel poster', 'Border colour', 'The sleeve border / paper edge.', labels=dict(black='Black', cream='Cream')),
    _S('Layout', 'frame_style', 'choice', ['gold', 'double', 'rounded', 'ornate', 'none'], 'collector', 'Picture frame', 'The frame drawn round the key art on the front.', labels=dict(gold='Gold line', double='Double line', rounded='Rounded', ornate='Ornate', none='No frame')),
    _S('Layout', 'wrap_mode', 'choice', ['overlay', 'extend'], 'wrap', 'Picture across the spine', 'Overlay: the picture runs under frosted lettering. Extend: the picture is stretched across the spine.', labels=dict(overlay='Overlay', extend='Extend')),
    _S('Layout', 'strip', 'choice', ['none', 'dark', 'tint', 'paper'], 'overprint', 'Title strip', 'The strip behind the vertical title.', labels=dict(none='None', dark='Dark', tint='Tinted', paper='Paper')),
    _S('Spine', 'spine_style', 'choice', ['black', 'art', 'glass'], 'collector', 'Spine colour', labels=dict(black='Dark', art='Matches artwork', glass='Frosted')),
    _S('Spine', 'spine_hue', 'choice', ['deep', 'soft', 'sky'], 'collector colorspine', 'Spine colour from the artwork', 'Colours the spine from the picture: a deep vivid tone, a soft pastel, or the colour of the top of the picture. On Collector, choosing one switches the spine to the artwork colour.', labels=dict(deep='Deep', soft='Soft', sky='Sky')),
    _S('Spine', 'spine_thumb', 'bool', [True, False], 'collector', 'Thumbnail on spine'),
    _S('Spine', 'emblem_src', 'choice', ['auto', 'icon', 'subject', 'monogram'], 'collector noir overprint paperprint tsrposter', 'Spine emblem', 'The round mark at the top of the spine. Best available = the game icon, or a crop of the picture when the icon is a flat colour.', labels=dict(auto='Best available', icon='Game icon', subject='Picture crop', monogram='Letter')),
    _S('Spine', 'spine', 'choice', ['classic', 'mono', 'tint', 'bone', 'stripe'], 'poster', 'Spine design', labels=dict(classic='Classic', mono='Mono', tint='Tinted', bone='Bone', stripe='Stripe')),
    _S('Spine', 'spine_match', 'choice', ['match', 'contrast'], '*', 'Spine colours', 'Auto: the spine follows the face on 13 families always (Arcs, Bars, Grid 80, Retro, Ribbon, Sleeve, Sunset, TSR Poster, Type Card, Memphis, Kids, Brand Block, Gig Poster), on about 80 % of covers for the others, and never on the 7 with a fixed spine design (Wrap, Overprint, Colour Spine, Atari, Frost Label, Noir Panel, Dot Matrix). Pinning a value applies to every family.', labels=dict(match='Follow the face', contrast='Stand apart')),
    _S('Title', 'logo_title', 'bool', [True, False], _LOGO_T + ' budget collector colorspine noir paperprint rental', 'Title', "The game's own logo, or its name set in a period typeface.", labels={True: 'Game logo', False: 'Plain text'}),
    _S('Title', 'logo_mode', 'choice', ['auto', 'orig', 'mono', 'accent', 'duo'], 'atari collector colorspine cutposter layered noirpanel rental', 'Logo colours', labels=dict(auto='Auto', orig='Original', mono='One colour', accent='Accent', duo='Two colours')),
    _S('Title', 'lockup', 'choice', ['plain', 'tagline', 'studio', 'plate'], 'collector', 'Print around the logo', labels=dict(plain='Logo only', tagline='With tagline', studio='With studio', plate='On a plate')),
    _S('Artwork', 'grade', 'choice', ['natural', 'film', 'dusk', 'matte', 'vivid'], 'collector', 'Artwork grade', labels=dict(natural='Natural', film='Film', dusk='Dusk', matte='Matte', vivid='Vivid')),
    _S('Artwork', 'art_fx', 'choice', ['none', 'gradmap', 'posterize', 'riso', 'pop', 'stencil', 'engrave', 'comic'], _FX_FAMS, 'Printed-art look', 'The picture is re-inked as a printing process. Auto picks one on about 14 % of picture covers; "None" forces the plain picture.', labels=dict(none='Plain', gradmap='Colour map', posterize='Screenprint', riso='Two-ink halftone', pop='Pop dots', stencil='Stencil', engrave='Engraving', comic='Comic')),
    _S('Artwork', 'art_source', 'choice', ['capsule', 'hero'], 'arcs atari bars brandblock budget collector colorspine cutposter gigposter grid80 layered memphis noir noirpanel overprint paperprint rental ribbon sleeve sunset tsrposter typecard', 'Artwork source', 'Covers are made from the capsule picture. Choose the hero to use the wide library picture instead (it has no title on it).', labels=dict(capsule='Capsule (default)', hero='Hero picture'), default='capsule'),
    _S('Colour', 'ground', 'choice', 'grounds', 'rental ribbon sleeve tsrposter', 'Background', labels=dict(cream='Cream', black='Black', charcoal='Charcoal', paper='Paper')),
    _S('Colour', 'stripes', 'choice', 'stripes', 'arcs ribbon sleeve sunset', 'Stripe colours', 'Rainbow, muted, sunset or cool sets, or the colours of the artwork itself (hue-matched to the picture).', labels=dict(rainbow='Rainbow', muted='Muted', sunset='Sunset', cool='Cool', art='Artwork colours')),
    _S('Colour', 'accent', 'color', None, 'bars brandblock collector colorspine grid80 paperprint', 'Accent colour', 'One RGB colour. (Brand Block pairs it with a dark ink.)'),
    _S('Wear', 'profile', 'multi', 'profiles', '*', 'Wear style', 'What kind of damage: mint, nearmint, rental, sunned, basement, sealed. Sealed / mint are in their plastic and carry NO damage; nearmint is unsleeved but near-perfect.'),
    _S('Wear', 'wear', 'range', [.3, 2.5], '*', 'Wear amount', '0.3 barely touched .. 2.5 wrecked.'),
    _S('Wear', 'tear', 'bool', [True, False], '*', 'Allow torn edges'),
    _S('Wear', 'wear_kinds', 'multi', ['fray', 'edgewear', 'creases', 'scratches', 'residue', 'ring', 'tide', 'strip', 'sharpie', 'chips'], '*', 'Damage kinds', 'Pin which kinds of damage this cover gets. Empty = the art director chooses by cover type and tone. Sleeved (mint / sealed) copies carry none whatever is chosen.', tier='advanced'),
    _S('Wear', 'wear_bias', 'bool', [True, False], '*', 'Art director picks damage', 'On (default): the art director weights the damage kinds by cover type and tone. Off: a flat random mix.', tier='advanced'),
    _S('Print', 'labels', 'multi', ['rental', 'burst', 'new', 'rating', 'emblem', 'score', 'tape'], '*', 'Stickers / marks'),
    _S('Print', 'labels_max', 'range', [0, 5], '*', 'Sticker count', 'Caps the base stickers; the extras (price tags, seals, banners ...) come from Busy-ness and are not counted here.'),
    _S('Print', 'busy', 'range', [0, 1], '*', 'Busy-ness', 'How many extras, stickers and marks. A single number pins it; the Busy cards send a range.'),
    _S('Data', 'meta_use', 'multi', ['title', 'subtitle', 'developer', 'publisher', 'year', 'tags', 'rating', 'score', 'badge', 'tagline', 'runtime'], '*', 'Use store data', 'UI: toggles; the plugin passes only the enabled fields in `meta`.'),
    _S('Layout', 'invert', 'bool', [True, False], 'bars', 'Inverted bars', tier='advanced'),
    _S('Layout', 'serif', 'bool', [True, False], 'wrap', 'Serif title', tier='advanced'),
    _S('Layout', 'grid', 'bool', [True, False], 'ribbon', 'Graph-paper grid', tier='advanced'),
    _S('Title', 'duo', 'bool', [True, False], 'budget', 'Two-colour wordmark', tier='advanced')]
_REQ = {      # MEASURED (Build/rm2/dep_sweep.py): a control that does nothing unless another control (or a supplied picture) is set. requires = {family: {gate field: [values where it is live]}}; a UI dims the control when EVERY selected family has a requirement that is not met (families not listed have none). needs_assets = pictures that must be supplied for it to show; value_needs = per-value asset needs
    'lockup': dict(needs_assets=['logo'], value_needs=dict(tagline='tagline text in the store data', studio='developer name')),                # v3: grade / lockup / spine_hue no longer hang on the hero or on another switch
    'logo_mode': dict(needs_assets=['logo']), 'logo_title': dict(needs_assets=['logo']), 'emblem_src': dict(value_needs=dict(icon='icon')), 'art_source': dict(value_needs=dict(hero='hero'))}
for _c in STYLE_SCHEMA: _c.update(_REQ.get(_c['field'], {}))

FAMILY_WEIGHTS = FS.values('weight')
FAMILY_WEIGHTS = {f_: round(w_ ** .5, 3) for f_, w_ in FAMILY_WEIGHTS.items()}      # v3 (owner, 2026-11-13: 'the art director picks certain families FAR more often than others'): the spread is square-rooted. Measured on 1,200 draws: the most common family went from 11.8 % (about 20 % counting the old silent fallbacks to layered) to 7 %, the rarest from 0.3 % to 0.6 %; an even draw would be 3 %. The full-art lean the owner asked for earlier is kept, only gentler
GRIM_TAGS = {'souls-like', 'soulslike', 'dark fantasy', 'horror', 'survival horror', 'psychological horror', 'gore', 'post-apocalyptic', 'war', 'military', 'zombies', 'dark', 'grimdark', 'blood', 'cyberpunk', 'noir'}
PLAYFUL_F = FS.values('playful')      # loud / cheerful families: wrong tone for a grim dark game (the owner: bright yellow bars on Elden Ring)
SERIOUS_F = FS.values('serious')
def grim_level(art, meta):
    """0..1: how grim the game is (dark + muted art and/or grim tags)"""
    g = np.asarray(art.convert('RGB').resize((60, 90)), np.float32) / 255; la = float(g.mean()); sat = float((g.max(2) - g.min(2)).mean())
    tags = {t.lower() for t in tuple(meta.all_tags) + tuple(meta.tags)}; gr = float(np.clip((.34 - la) / .18, 0, 1)) * .55 + (.45 if tags & GRIM_TAGS else 0.) + (.15 if sat < .16 else 0.); return min(gr, 1.)

LOUD_OFF = FS.values('loud_off')      # on a grim game these cartoon looks switch off completely (the owner: Dark Souls III on a children's-colouring-book cover)
def tone_mult(art, meta):
    """{family: draw-weight factor}: grim = dark + muted art and/or grim tags -> serious families up, playful ones down (0 = no effect)"""
    gr = grim_level(art, meta)
    if gr < .45: return {}
    gr = min(1., gr * 1.35); out = {**{f: 1 - gr * (1 - k * .6) for f, k in PLAYFUL_F.items()}, **{f: 1 + gr * (k - 1) for f, k in SERIOUS_F.items()}}
    for f, th in LOUD_OFF.items():
        if gr >= th: out[f] = 0.
    return out

NOASSET = FS.values('noasset')      # weight factor of the logo-hungry families when no logo + hero were supplied (was x.2 for all three)
TAG_P = (.15, .20, .40)     # a tag-driven family (horror for 'Horror' games ...) is used with probability min(.60, .20 + .25 * tag score) instead of always, and boosts its draw weight otherwise
NEEDS_LOGO = FS.flag_set('needs_logo')      # families that only really shine with a real logo + key art

WEAR_BANDS = {                                       # preset wear bands: (profile, wear lo, wear hi, weight) - Pristine = the top ~25 % of the quality range, Average the middle, Poor the bottom
    'pristine': (('sealed', .4, .7, .30), ('mint', .5, .9, .20), ('nearmint', .4, .8, .33), ('nearmint', 1.0, 1.5, .17)),      # ~50 % still in plastic, ~33 % unsleeved but perfect, the rest near-perfect (a soft corner, a hairline crease); never rental / sunned damage
    'average': (('rental', .6, 1.1, .50), ('sunned', .6, 1.1, .30), ('mint', .9, 1.1, .20)),
    'poor': (('rental', 1.1, 1.6, .35), ('basement', 1.2, 1.8, .35), ('sunned', 1.1, 1.5, .30))}

def art_direct(capsule, meta, seed, assets=None, pool=None):
    """the 'art director': picks family, wear profile, spine, frame and which labels to print, from the art + metadata, deterministic per seed (use the appid).
    Every choice is weighted, not random-uniform, so output stays plausible while neighbours on the shelf differ.
    `pool` narrows / steers the draw (all keys optional; anything left out stays random):
        families: [..] allowed families | profiles: [..] | wear: [lo, hi] | labels: [..] allowed labels | labels_max: int | frames: [..] | lock: {Style field: value} applied last (user's fixed choices)"""
    import random
    pool = pool or {}; r = random.Random(seed * 7919 + 13); art = capsule.convert('RGB'); base = Style(); plan = plan_fit(art, base); fam, SC = choose_family_scored(art, base, plan, meta)
    wch = lambda opts: r.choices([o for o, _ in opts], [w for _, w in opts])[0]
    have = bool(assets and assets.get('logo') is not None)                                              # v3: the logo alone (the hero is an override, not a condition)
    allowed = [f for f in (pool.get('families') or list(FAMILY_WEIGHTS)) if f in BUILDERS]
    tone = tone_mult(art, meta)
    short_art = plan['band'] == 'tape' and plan['slot'][1] < 560                                      # a letterboxed / wide capsule (Prototype: 600x280): the tall poster would leave a black block under it
    if fam == 'budget' and r.random() >= .15: fam = 'poster'                # choose_family's budget rule fires on many busy capsules: keep it only now and then
    elif fam not in ('poster', 'budget') and r.random() >= min(TAG_P[2], TAG_P[0] + TAG_P[1] * min(SC.get(fam, 0), 1.)): fam = 'poster'         # tag-driven family: theme-leaning, not a lock (Subnautica was 100% horror)
    if fam == 'poster' or pool.get('families'):      # no tag-driven family (or the user restricted the set): weighted draw from the allowed library
        opts = [(f, FAMILY_WEIGHTS.get(f, .05) * (1. + 2. * min(SC.get(f, 0), 1.)) * ((1. if have else NOASSET.get(f, .2)) if f in NEEDS_LOGO else 1.) * (1.3 if f == 'budget' and find_logo(art) else 1.) * tone.get(f, 1.) * (0. if f == 'poster' and short_art else 1.)) for f in allowed]
        if pool.get('curve') == 'flat': opts = [(f_, 1. if w_ > 0 else 0.) for f_, w_ in opts]                 # v3 (owner): 'curve disabled' = every cover type that can be printed has the same odds; the default ('director') weighs them by the artwork
        if opts and sum(w_ for _, w_ in opts) <= 0: opts = [(f_, 1.) for f_, _ in opts]                      # every allowed family weighted 0 (tone / letterbox rules): the user's own choice stands
        fam = wch(opts) if opts else 'poster'
    profiles = [p for p in (pool.get('profiles') or ['rental', 'mint', 'sunned', 'basement', 'sealed', 'nearmint']) if p in PROFILES]; profile = wch([(p, {'rental': .5, 'mint': .12, 'sunned': .22, 'basement': .16, 'sealed': .12, 'nearmint': .10}[p]) for p in profiles])
    lo, hi = {'mint': (.5, .9), 'rental': (.8, 1.5), 'sunned': (.8, 1.4), 'basement': (1.1, 1.8), 'sealed': (.4, .7), 'nearmint': (.4, 1.2)}[profile]
    if pool.get('wear'): lo, hi = float(pool['wear'][0]), float(pool['wear'][1])
    wear = r.uniform(lo, hi)
    if pool.get('band') in WEAR_BANDS:                                                                          # preset wear band: its own draw, so every other choice of the seed stays put
        rw_ = random.Random(seed * 53 + 7); ops_ = [o_ for o_ in WEAR_BANDS[pool['band']] if not pool.get('profiles') or o_[0] in pool['profiles']] or list(WEAR_BANDS[pool['band']])      # the band's choices narrowed to the pool's profiles (when any remain)
        pk_ = rw_.choices(ops_, [o_[3] for o_ in ops_])[0]; profile = pk_[0]; w0_, w1_ = pk_[1], pk_[2]
        if pool.get('wear'): a_, b_ = max(w0_, float(pool['wear'][0])), min(w1_, float(pool['wear'][1])); w0_, w1_ = (a_, b_) if a_ <= b_ else (w0_, w1_)      # ... and its amount to the overlap with the pool's wear range (no overlap: the band's own)
        wear = rw_.uniform(w0_, w1_)
    spine = wch([('auto', .45), ('classic', .15), ('bone', .15), ('stripe', .13), ('mono', .12)]) if fam == 'poster' else 'auto'
    frames = pool.get('frames') or ['black'] * 78 + ['cream'] * 22; frame = r.choice(frames)
    try: age = int(re.search(r'\d+', meta.rating).group(0)) if meta.rating else 0
    except Exception: age = 0
    lab = []
    if meta.rating and (age >= 16 or r.random() < .3): lab.append('rating')
    if meta.year.isdigit() and int(meta.year) >= 2024 and r.random() < .7: lab.append('new')
    if meta.badge and meta.badge != '1 PLAYER' and r.random() < .55: lab.append('burst')
    elif fam == 'grindhouse' and r.random() < .5: lab.append('burst')                                    # grindhouse's own 'NOW ON VIDEO' burst is its look of the burst label: optional like every sticker (it used to be baked in, stacked with the badge burst and over faces)
    if meta.score and r.random() < .5: lab.append('score')
    if r.random() < .35: lab.append('emblem')
    rl_ = r.random()                                                                                       # drawn for EVERY profile: a draw made only for 'rental' shifted the rest of the stream (label shuffle, tape cut-out ...) with the wear profile
    rental_on = profile == 'rental' and rl_ < .4                                                           # added AFTER the shuffle / truncation below: it never displaces or reorders another label
    if r.random() < .12: lab.append('tape')
    if (meta.dev or meta.publisher) and r.random() < .28: lab.append('studio')
    if pool.get('labels') is not None: lab = [l for l in lab if l in pool['labels']] + [l for l in pool['labels'] if l not in lab and r.random() < .25]
    r.shuffle(lab); labels = tuple(lab[:int(pool.get('labels_max', 3))])
    if rental_on and (pool.get('labels') is None or 'rental' in pool['labels']): labels = labels + ('rental',)
    rb = random.Random(seed * 37 + 11); busy = pool.get('busy'); base_b = {'sealed': .75, 'mint': .65, 'nearmint': .6, 'rental': .45, 'sunned': .4, 'basement': .35}.get(profile, .45)
    g_ = rb.gauss(0, .22) if busy is None else 0.                                                          # ONE gauss shared by both crowding values below (same stream position as before)
    busy_s = float(np.clip(base_b + g_, 0, 1)) if busy is None else (float(rb.uniform(busy[0], busy[1])) if isinstance(busy, (list, tuple)) else float(busy))         # stickers: follow the wear profile (a sealed tape carries more seals, a beaten one fewer)
    busy = float(np.clip(.5 + g_, 0, 1)) if pool.get('busy') is None else busy_s                          # glyphs / badges / spine marks: NEVER move with the wear profile (owner 2026-11-18: wear on / off must not change them)

    glyph_pool = ['hifi', 'ntsc', 'diamond', 'banner', 'laurel', 'vhsbox', 'credits', 'vhsbox', 'credits', 'tile', 'globe', 'gridbadge', 'tagband']; stick_pool = ['seal', 'holo', 'price', 'barcode'] if profile in ('mint', 'sealed', 'nearmint') else ['price', 'lowprice', 'strip', 'stamp', 'barcode'] if profile in ('rental', 'sunned', 'basement') else []
    rs_ = random.Random(seed * 43 + 5); mult_ = FACE_BASE.get(fam, 1.) * float(pool.get('extras_mult', 1.))
    n_g = max(0, int(round(busy * 2.2 * mult_ + rb.uniform(-.5, .5)))); n_s = max(0, int(round(busy_s * 1.0 * mult_ + rs_.uniform(-.4, .4)))); extras = (tuple(rb.sample(glyph_pool, min(n_g, len(glyph_pool)))) if n_g else ()) + (tuple(rs_.sample(stick_pool, min(n_s, len(stick_pool)))) if n_s and stick_pool else ()); labels = labels + tuple(e_ for e_ in dict.fromkeys(extras) if e_ not in labels)

    ra = random.Random(seed * 31 + 7); la = float(np.asarray(art.convert('L').resize((60, 90)), np.float32).mean()) / 255                      # separate stream: earlier draws of the seed stay put
    if not pool.get('frames'):
        if la < .30 and frame == 'cream' and ra.random() < .8: frame = 'black'
        elif la > .62 and frame == 'black' and ra.random() < .4: frame = 'cream'
    gnd = 'black' if (la < .30 and fam in ('ribbon', 'sleeve', 'rental') and ra.random() < .8) else None
    cut_r = random.Random(seed * 61 + 9).random(); cutout = 'face' if cut_r < .17 else 'spine' if cut_r < .24 else 'none'            # ~24% of covers; the owner: 'be careful not to overdo their usage'
    fam_pool = tuple(f_ for f_ in (pool.get('families') or ()) if f_ in BUILDERS)
    lt_ = (random.Random(seed * 97 + 5).random() < .8) if (assets and assets.get('logo') is not None) else None            # the title: the game's logo on ~80 % of covers, a period typeface on the rest (own stream; reported in the style, so the UI shows which it was)
    st = Style(logo_title=lt_, allowed=fam_pool, pin=len(set(fam_pool)) == 1, frame=frame, spine=spine, wear=round(wear, 2), profile=profile, labels=labels, family=fam, cutout=cutout, ground=gnd, busy=round(busy, 2))
    lock = pool.get('lock') or {}
    names = set(Style.__dataclass_fields__)
    return replace(st, **{k: (tuple(v) if k == 'labels' else v) for k, v in lock.items() if k in names})

def nice_title(stem):
    toks = []
    for t in re.split(r'[_-]', stem):
        if t.lower() in ('before', 'after') or t.isdigit(): break
        toks.append(t)
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', ' '.join(toks)).strip()

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('inputs', nargs='+'); ap.add_argument('-o', '--out', default='vhs_out')
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--title'); ap.add_argument('--dev', default='Studio Name'); ap.add_argument('--year', default='2026')
    ap.add_argument('--tags', default='Action,Adventure'); ap.add_argument('--badge', default=''); ap.add_argument('--slogan', default=''); ap.add_argument('--mirror', choices=['on', 'off']); ap.add_argument('--layout', choices=['frame', 'full']); ap.add_argument('--rating', default=''); ap.add_argument('--emblem', default=''); ap.add_argument('--family', default='auto', choices=['auto', 'typecard', 'paperback', 'poster', 'budget', 'retro', 'euro', 'kids', 'horror', 'grindhouse', 'obi', 'wrap', 'ribbon', 'bars', 'grid80', 'sunset', 'collector', 'rental', 'colorspine', 'noir', 'sleeve', 'paperprint', 'overprint', 'tsrposter', 'memphis', 'brandblock', 'arcs', 'layered', 'cutposter', 'atari', 'frostlabel', 'noirpanel', 'dotmatrix', 'pixelart']); ap.add_argument('--duo', choices=['on', 'off']); ap.add_argument('--wear', type=float, default=1.3, help='0.5 light .. 2.5 wrecked')
    ap.add_argument('--profile', default='rental', choices=list(PROFILES)); ap.add_argument('--labels', default='', help='comma list: rental,burst,new,rating,emblem')
    ap.add_argument('--frame', default='black', choices=['black', 'cream']); ap.add_argument('--spine', default='auto', choices=['auto', 'classic', 'mono', 'tint', 'bone', 'stripe'])
    ap.add_argument('--band', default='auto', choices=['auto', 'tape', 'bleed']); ap.add_argument('--sheet', action='store_true'); ap.add_argument('--board', action='store_true', help='thick card stock (box sets)'); ap.add_argument('--tear', choices=['on', 'off'])
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); outs = []
    for p in a.inputs:
        stem = os.path.splitext(os.path.basename(p))[0]
        m = Meta(title=(a.title or nice_title(stem)).upper(), dev=a.dev, year=a.year, tags=tuple(t.strip() for t in a.tags.split(',')), badge=a.badge, slogan=a.slogan, rating=a.rating, emblem=a.emblem)
        st = Style(frame=a.frame, spine=a.spine, band=a.band, wear=a.wear, profile=a.profile, tear=None if a.tear is None else a.tear == 'on', labels=tuple(x for x in a.labels.split(',') if x),
                   board=a.board, mirror=None if a.mirror is None else a.mirror == 'on', layout=a.layout, family=a.family, pin=a.family != 'auto', duo=None if a.duo is None else a.duo == 'on')
        r = render(Image.open(p), m, a.seed, st); fp = os.path.join(a.out, stem + '_vhs.png'); r.save(fp); outs.append(r); print('wrote', fp)
    if a.sheet or len(outs) > 1:
        s = Image.new('RGB', (610 * len(outs), 900), (30, 30, 30))
        for i, r in enumerate(outs): s.paste(r, (i * 610, 0))
        s.save(os.path.join(a.out, 'contact_sheet.png'))
