"""Label library and the label pass: rating, ribbons, score stamps, stickers, slot placement, extras, rental sticker.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random, re, zlib
from dataclasses import replace
import numpy as np, cv2
from PIL import Image, ImageFilter
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, AX0, AX1, AY0, FRONT0, MARGIN, FOCUS_ON
from engine.family_tables import ROUGH_FAMS, OWN_TITLE_FAMS
from engine.draw import font, blur, lum, spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import _area, _ov, prot_out, subject_cov, PRINT, reg, obstacle_pen
from engine.spine import glyph_mask, glyph_mark, mark_groups
from engine.parts import initials, fit_dev_short, smart_title, starburst, vhs_box, credits_block, tagband, peak_hue_rgb, retint, ell, studio_asset, studio_mark
from engine.style import PROFILES
import engine.decide as DC
import engine.dice as DI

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
    if s_ < .22:                                                                                  # live test 2026-11-26: a grey / dark cover got a stock yellow band that matched nothing: take the cover's own lettering ink, else a warm cream / near-black
        li_ = LAYOUT.get('label_ink')
        if li_ is not None and (max(li_) - min(li_)) > 50 and (lum(li_) > .45) == dark: return tuple(int(c) for c in li_), ((24, 22, 20) if lum(li_) > .35 else (244, 236, 214))
        return ((228, 218, 190), (30, 26, 24)) if dark else ((30, 26, 24), (236, 228, 206))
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

# ---- stuck-on vs printed (owner 2026-11-26, Review/Item4c sort): a STICKER is paper laid on top - its own shadow, a hand-applied
# tilt and a few px off its spot, and it rides on the plastic wrap; a GLYPH is ink printed with the art - square, on its spot, and it
# wears with the picture. The tilt / nudge are mini-modifiers: pure dice no factor would change (each item its own stream).
def hand_tilt(kind, tilt=(1., 4.5)):
    """(angle, stream) of one hand-applied item; the same stream then gives its nudge"""
    r = DI.item('render.hand applied', LAYOUT.get('seed', 0), kind); return r.choice((-1, 1)) * r.uniform(*tilt), r

def hand_applied(im, kind, tilt=(1., 4.5)):
    """a stuck-on item turned a few degrees by hand. returns (image, its stream)"""
    ang, r = hand_tilt(kind, tilt); return im.convert('RGBA').rotate(ang, expand=True, resample=Image.BICUBIC), r

def nudge(rc, r, reach=10., reach_y=None):
    """moves a placed sticker up to `reach` px off its slot (never onto another mark, a title or more of the character, never off the panel); one draw, so the stream stays fixed"""
    dx, dy = r.uniform(-reach, reach), r.uniform(-(reach_y if reach_y is not None else reach), reach_y if reach_y is not None else reach)
    used = [r_ for n_, r_ in LAYOUT.get('rects', []) if n_ != 'cutout']; p0, s0 = obstacle_pen(rc), subject_cov(rc)
    for k in (1., .5):
        nr = (rc[0] + dx * k, rc[1] + dy * k, rc[2] + dx * k, rc[3] + dy * k)
        if nr[0] < FRONT0 + 6 or nr[1] < 6 or nr[2] > W - 6 or nr[3] > H - 6: continue
        if any(_ov(nr, u) > 0 for u in used) or obstacle_pen(nr) > p0 + .01 or subject_cov(nr) > s0 + .02: continue
        return nr
    return rc

def stick(ink, im, x, y, film):
    """paste a stuck-on item: on the wrap's top layer when the copy is sealed in film, else onto the card with a soft drop shadow"""
    a_ = im.split()[3]
    if film:
        ol = LAYOUT.get('over_film') or Image.new('RGBA', ink.size, (0, 0, 0, 0)); ol.alpha_composite(im.convert('RGBA'), (x, y)); LAYOUT['over_film'] = ol; return
    sh_ = Image.new('L', (im.width + 12, im.height + 12), 0); sh_.paste(a_, (6, 6)); sh_ = sh_.filter(ImageFilter.GaussianBlur(1.6)).point(lambda v_: int(v_ * .38)); ink.paste(Image.new('RGB', sh_.size, (0, 0, 0)), (x - 6 + 1, y - 6 + 2), sh_)
    ink.paste(im.convert('RGB'), (x, y), a_)

ROW_GLYPHS = {'vhsbox', 'hifi', 'ntsc'}                  # LT63 (owner): the HQ diamond is no row mark, it takes a corner of its own, never a seat beside the age rating; printed format logos: they line up BESIDE a printed mark (a sleeve's format strip) before taking a corner of their own
ROW_MARKS = ('rating box', 'emblem', 'studio mark'); ROW_GAP = 14    # (> place_extras' 12 px crowding ring)
def row_spots(w, h):
    """spots for a w x h printed glyph right / left of a printed mark already on the face, centred on that mark's middle line (prototype 4b, owner-passed 2026-11-26)"""
    x0, y0, x1, y1 = LAYOUT.get('_cbox') or LAYOUT['box']; ix0, ix1, iy0, iy1 = max(x0 + 10, FRONT0 + MARGIN), min(x1 - 10, W - MARGIN), max(y0 + 10, MARGIN), min(y1 - 10, H - MARGIN)
    out = []
    for n_, r_ in LAYOUT.get('rects', []):
        if not (n_ in ROW_MARKS or (n_.startswith('extra ') and n_[6:] in ROW_GLYPHS)): continue
        y = min(max((r_[1] + r_[3]) / 2 - h / 2, iy0), iy1 - h)
        out += [(r_[2] + ROW_GAP, y), (r_[0] - ROW_GAP - w, y)]
    return [p for p in out if ix0 <= p[0] and p[0] + w <= ix1]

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

def apply_labels(ink, m, st, pal):
    if not st.labels or 'box' not in LAYOUT: return
    LAYOUT['_ink_ref'] = ink
    try: _apply_labels(ink, m, st, pal)
    finally: LAYOUT.pop('_ink_ref', None)

def _apply_labels(ink, m, st, pal):
    x0, y0, x1, y1 = LAYOUT['box']; ac = pal['raw_accent']; acr = pal['accent']; film_ = PROFILES[st.profile].get('film', 0) > 0
    if st.family == 'bars': st = replace(st, labels=tuple(l for l in st.labels if l in ('rating', 'score', 'emblem'))[:2])             # bars already carry their own chips / badges in the foot: only small corner marks may ride on the picture
    if x1 - x0 < 340:                                                                                   # small picture window: big stickers would bury it
        st = replace(st, labels=tuple(l for l in st.labels if l in ('rating', 'score', 'emblem'))[:2])
    if 'burst' in st.labels and PRINT.once('badge'):                                                    # duplicate rules live in CN.DUP_RULES: a badge (burst XOR ribbon), studio, rating, emblem, score once per cover, spine included (replaces the hand-written DUP table)
        gl_ = float(np.asarray(ink.crop((int(x0), int(y0), int(x1), int(y1))).resize((24, 36)).convert('L'), np.float32).mean()) / 255.; bac_ = ac                       # LT51: a deep-red burst on near-black art vanished: on a dark picture the burst takes a lifted shade of the same hue
        if gl_ < .30 and lum(ac) < .40: k_ = .40 / max(lum(ac), .06); bac_ = tuple(int(min(255, c_ * k_ + 6)) for c_ in ac)
        b, hr_ = hand_applied(starburst(m.badge or (m.tags[0] if m.tags else 'NEW'), bac_), 'burst'); LAYOUT['phys'] = True; rc = slot(b.width, b.height, ['tr', 'tl', 'br'], kind='burst'); LAYOUT['phys'] = False      # owner 2026-11-26: the burst is a STICKER (shadow, tilt, on the wrap)
        if rc: rc = nudge(rc, hr_); stick(ink, b, int(rc[0]), int(rc[1]), film_); reg('burst', rc)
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
            r = new_ribbon(m.badge.upper() if m.badge and 'burst' not in st.labels and (m.badge != '1 PLAYER' or DI.item('render.ribbon text', LAYOUT.get('seed', 0), 'new').random() < .4) else 'NEW RELEASE', ribbon_colors(pal, dark)[0], LAYOUT['box'], txt=ribbon_colors(pal, dark)[1], ang=45 if side == 'tl' else -45); lay = Image.new('RGBA', ink.size, (0, 0, 0, 0))
            lay.alpha_composite(r, (int(cx - r.width / 2), int(by0 + 46 - r.height / 2))); msk = Image.new('L', ink.size, 0); ImageDraw.Draw(msk).rectangle([bx0, by0, bx1, y1], fill=255)
            a_ = np.minimum(np.asarray(lay.split()[3]), np.asarray(msk)); lay.putalpha(Image.fromarray(a_)); ink.paste(lay, (0, 0), lay); reg('ribbon', CN.ribbon_box(side, bx0, bx1, by0))             # the registry gets the band's real footprint (the 96 px probe missed ~28 % of it)
    if 'tape' in st.labels and not (FOCUS.get('title') and st.family not in OWN_TITLE_FAMS):                  # (a baked title that stays on the art IS the title: a handwritten copy of it would print it twice) masking-tape strip with marker handwriting across a corner of the picture (home-recorded / rental feel)
        txt = (smart_title(m.title) if len(m.title) < 22 else smart_title(m.title.split(':')[0]))
        if st.family in OWN_TITLE_FAMS: txt = ['DO NOT ERASE!', 'Taped off TV', 'Rec. ' + str(m.year), 'Watch again', 'Keep!', 'Watch first', (fit_dev_short(m.dev) if m.dev else 'Mine')][zlib.crc32((m.title + 'tp').encode()) % 7]      # the face already prints the title: a handwritten copy would be a second one
        f = font('hand', 30); tw = int(swidth(txt, f, 0)) + 44; tw = min(max(tw, 130), 250)
        T = Image.new('RGBA', (tw, 46), (0, 0, 0, 0)); td = ImageDraw.Draw(T); td.polygon([(2, 3), (tw - 5, 0), (tw, 12), (tw - 4, 24), (tw - 1, 40), (3, 46), (0, 30), (4, 14)], fill=(236, 228, 196, 232))
        td.text((tw / 2, 24), ell(txt, f, tw - 26, 0), font=f, fill=(34, 30, 140, 255), anchor='mm'); T = T.rotate(-5 + (zlib.crc32(m.title.encode()) % 11) - 5, expand=True, resample=Image.BICUBIC)
        c_ = _corners(T.width, T.height); LAYOUT['phys'] = True; rc = slot(T.width, T.height, [(c_['tl'][0], c_['tl'][1] + 16), (c_['tr'][0], c_['tr'][1] + 16), 'bl', 'br'])
        if rc and any(n_ in ('ribbon', 'burst', 'rating box', 'score stamp', 'emblem', 'studio mark') and _ov(r_, tuple(rc)) > .04 * max(_area(r_), 1.) for n_, r_ in LAYOUT.get('rects', [])): LAYOUT['phys'] = False; rc = slot(T.width, T.height, [(c_['tl'][0], c_['tl'][1] + 16), (c_['tr'][0], c_['tr'][1] + 16), 'bl', 'br'])      # LT59 (owner: 'this does look bad'): a stuck-on note may sit over the art, never over another printed mark (it hid the CO-OP ribbon)
        LAYOUT['phys'] = False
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
        ht_, hr_ = hand_tilt('score'); cant_ = cant_ or ht_        # owner 2026-11-26: the score is a STICKER: always a hand-applied tilt (rough covers keep their bigger cant)
        zs_ = LAYOUT.get('label_zone', {}).get('score'); ssz_ = 54 if zs_ else 74                                  # LT26: a family's foot band is ~80 px tall: the stamp must fit INSIDE it (it straddled the rule and covered the tagline)
        b = score_stamp(m.score, ac, size=ssz_, ang=cant_); LAYOUT['phys'] = True; rc = (zs_[0] - b.width, min(zs_[1], H - 20 - b.height / 2) - b.height / 2, zs_[0], min(zs_[1], H - 20 - b.height / 2) + b.height / 2) if zs_ else slot(b.width, b.height, ['br', 'bl', 'tr'], kind='score stamp'); LAYOUT['phys'] = False
        if rc:
            rc = nudge(rc, hr_); lc_ = LAYOUT['label_ink'] if LAYOUT.get('label_ink') is not None else label_col(ink, rc, ac); g_ = np.asarray(ink.crop(tuple(int(v_) for v_ in rc)).convert('RGB'), np.float32).reshape(-1, 3).mean(0) if rc[2] > rc[0] and rc[3] > rc[1] else None
            b = meld(score_stamp(m.score, tuple(int(v_) for v_ in lc_), size=ssz_, ang=cant_, ground=g_), ink, rc[0], rc[1], .16); stick(ink, b, int(rc[0]), int(rc[1]), film_); reg('score stamp', rc)

MELD_K = {'diamond': .24, 'seal': .16, 'holo': .1, 'laurel': .14, 'hifi': .14, 'vhsbox': .12, 'ntsc': .14, 'tile': .18, 'globe': .14, 'gridbadge': .18, 'stamp': .1, 'price': .08, 'lowprice': .08}      # how much ground colour each printed sticker takes
EXTRA_W = {'vhsbox': 76, 'credits': 330, 'price': 96, 'seal': 84, 'holo': 82, 'laurel': 118, 'barcode': 98, 'hifi': 74, 'strip': 150, 'stamp': 150, 'banner': 150, 'diamond': 78, 'ntsc': 66, 'lowprice': 108, 'tagband': 340, 'tile': 70, 'globe': 88, 'gridbadge': 104}
FACE_HOMES = ['tl', 'tr', 'bl', 'br', 'tm', 'bm']                                              # step 5 item 4 (AD3): the corner spots any printed mark may take once its preferred ones are full (~1 planned mark in 4 found none)
EXTRA_PHYS = {'price', 'holo', 'barcode', 'strip', 'lowprice', 'seal', 'gridbadge', 'globe', 'tile'}     # stuck-on stickers (ride above the plastic on a wrapped copy; owner's sort 2026-11-26 added grid badge / globe / tile); the rest are printed on the card
CANTED_PRINTS = {'stamp'}                                                                      # owner 2026-11-26: the promo stamp is INK (wears like a glyph) but stamped by hand: canted and off its spot, no shadow
EXTRA_PREF = {'vhsbox': ['bl', 'br'], 'credits': ['bm'], 'price': ['tr', 'tl', 'br'], 'seal': ['tr', 'tl'], 'holo': ['bl', 'br', 'tr'], 'laurel': ['bm'], 'barcode': ['br', 'bl'], 'hifi': ['bl', 'br'], 'strip': ['tl', 'tr', 'bm'], 'stamp': ['tm', 'bm', 'tr'], 'banner': ['bm', 'tm'], 'diamond': ['tr', 'br', 'tl'], 'ntsc': ['tl', 'tr', 'bl'], 'lowprice': ['tr', 'tl'], 'tagband': ['bm', 'tm'], 'tile': ['tr', 'br', 'tl'], 'globe': ['bl', 'br', 'tl'], 'gridbadge': ['tr', 'bl', 'br']}
CENTER_ONLY = {'banner', 'laurel'}                                                                # owner 2026-11-28 (LT30): ribbons and laurels sit on the centre line (top / bottom middle), never a left / right corner; the fall-back pass may not move them either
def true_award(m):
    """LT18 (owner: awards must be REAL metadata): the laurel may only say what the Steam data supports; '' = print no laurel"""
    if re.search(r'game of the year|goty', f'{m.title} {getattr(m, "subtitle", "")}', re.I): return 'GAME OF THE YEAR'
    s = str(getattr(m, 'score', '') or '').split('|')
    if len(s) == 2 and s[0].isdigit() and 'CRITIC' in s[1] and int(s[0]) >= 80: return "CRITICS' CHOICE"
    if len(s) == 2 and s[0].rstrip('%').isdigit() and 'USER' in s[1] and int(s[0].rstrip('%')) >= 90: return "PLAYERS' CHOICE"
    return ''

def corner_detail(ink, rc):
    """share of strong edge pixels under rect: high = art with its own small logo / text / fine drawing (a sticker would hide it)"""
    x0, y0, x1, y1 = [int(v_) for v_ in rc]; g = np.asarray(ink.crop((x0, y0, x1, y1)).convert('L'), np.float32)
    if g.size < 100: return 0.
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1); return float((np.hypot(gx, gy) > 140).mean())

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
    hifi_said_ = bool({'hifi', 'vhsbox'} & set(ex)) or 'hifi' in fgr_                                              # the grid badge never says HI-FI next to a Hi-Fi / VHS hi-fi logo (owner: nothing twice on the face)
    float_bottom_ = y1 < H - 120 and any(it_.panel == 'face' and it_.kind in ('title', 'logo', 'text') and it_.box[1] >= y1 - 10 for it_ in PRINT.items)
    def _laurel():
        rr.choice([0, 1, 2]); sd_ = rr.randint(0, 99); t_ = true_award(m)                                       # the same two draws as before, so no other mark's dice move
        if not t_: raise ValueError('no true award for this game')                                                 # caught below: no laurel
        return SK.laurel_badge(t_, (m.year if str(m.year).isdigit() else ''), col=(240, 232, 210), seed=sd_)
    jobs = [(k, False) for k in ex]; built = {}                                                                   # step 5 item 4 (AD3): pass 1 = each mark on its own corners (as before); a mark left over gets pass 2 on the other free corners, so a fallback never takes a corner another mark prefers
    for k, fall in jobs:
        if k == 'tagband' and LAYOUT.get('tags_printed'): continue
        if k == 'credits' and LAYOUT.get('credit_printed'): continue
        if not PRINT.once('extra ' + k): continue
        if fall:
            im, gname, kg_, hr_ = built[k]
            if kg_ and kg_ & fgr_: continue                                                                     # a Hi-Fi / VHS mark printed since pass 1: no repeat on the face
        else:
            fn = {'price': lambda: SK.price_sticker(rr.choice(['$3.99', '$4.99', '$9.99', '$14.99', '$19.99']), seed=rr.randint(0, 99)), 'seal': lambda: SK.gold_seal(rr.choice(['SPECIAL EDITION', "COLLECTOR'S", 'LIMITED']), seed=rr.randint(0, 99)), 'holo': lambda: SK.hologram_sticker(rr.choice(['OFFICIAL', 'GENUINE', 'LICENSED']), seed=rr.randint(0, 99)),
                  'laurel': lambda: _laurel(), 'barcode': lambda: SK.barcode_sticker(seed=rr.randint(0, 999)), 'hifi': lambda: SK.hifi_box(), 'strip': lambda: SK.rewind_strip(seed=rr.randint(0, 99)),
                  'stamp': lambda: SK.promo_stamp(rr.choice(['PROMO COPY - NOT FOR RESALE', 'PREVIEW COPY', 'RENTAL ONLY']), col=rr.choice([(176, 40, 40), (40, 56, 130)]), seed=rr.randint(0, 99)), 'banner': lambda: SK.banner_ribbon(rr.choice(["COLLECTOR'S EDITION", 'LIMITED RUN', "DIRECTOR'S CUT"]), col=ac, seed=rr.randint(0, 99)), 'diamond': lambda: SK.diamond_badge('HQ', 'HIGH GRADE', col=ground_dark),
                  'ntsc': lambda: SK.ntsc_corner('NTSC'), 'tile': lambda: SK.retro_tile(initials(m.title)[:1], seed=rr.randint(0, 99)), 'globe': lambda: SK.wire_globe(rr.choice(['VIDEO SYSTEM', 'HI-FI VIDEO', 'WORLD WIDE']), seed=rr.randint(0, 99)), 'gridbadge': lambda: SK.grid_badge(rr.choice(['STEREO' if hifi_said_ else 'HI-FI', 'STEREO', 'VIDEO']), rr.choice(['VIDEO SYSTEM', 'HIGH GRADE', 'PLAY BACK']), seed=rr.randint(0, 99)), 'lowprice': lambda: SK.new_lower_price(seed=rr.randint(0, 99))}.get(k)
            if k in ('vhsbox', 'credits', 'tagband'): fn = (lambda k=k: vhs_box(col_l) if k == 'vhsbox' else credits_block(m, col_l) if k == 'credits' else tagband(m, ac if lum(ac) > .25 else (236, 206, 90), rr))
            try: im = fn()
            except Exception: continue
            gname = None
            if k in ('vhsbox', 'hifi'):                                                                                 # roadmap V2: the pooled real logos stand in for the hand-drawn box, picked from a stream of their own (the other rolls stay put)
                rg = random.Random(zlib.crc32(m.title.encode()) + 29 + len(k)); pool_ = (('vhs_box', 76, .3), ('hifi_vhs_stereo', 54, .2), ('fmt_vhsc', 96, .06), ('fmt_hi8', 80, .03), (None, 0, .5)) if k == 'vhsbox' else (('dolby_box', 104, .26), ('dolby_modern', 96, .12), ('dolby_digital_stack', 100, .16), ('hifi_block', 52, .1), ('hifi_stack', 66, .14), ('hifi_stack_vhs', 58, .1), (None, 0, .26))
                gname, gw, _w = rg.choices(pool_, [p[2] for p in pool_])[0]
                if gname and (mark_groups(gname) & fgr_): gname, gw = next(((p[0], p[1]) for p in pool_ if p[0] and not (mark_groups(p[0]) & fgr_)), (None, 0))          # round 6 (owner): nothing repeats on the face - a second Hi-Fi / VHS / Dolby becomes another mark
                if gname and glyph_mask(gname) is not None: im = glyph_mark(gname, col_l, w=gw)
                else: gname = None
                kg_ = mark_groups(gname) if gname else {'vhs' if k == 'vhsbox' else 'hifi'}
                if kg_ & fgr_: continue
            if k in ('price', 'lowprice', 'diamond', 'stamp', 'globe', 'gridbadge') and ac is not None and lum(ac) > .02 and max(ac) - min(ac) > 40 and rr.random() < .8: im = retint(im, [peak_hue_rgb(ink)])       # a stock red / navy / orange sticker takes the cover's accent hue
            w_ = EXTRA_W[k]
            if not gname: im = im.resize((w_, max(8, int(im.height * w_ / im.width))), Image.LANCZOS)
            hr_ = None
            if k in EXTRA_PHYS: im, hr_ = hand_applied(im, k)
            elif k in CANTED_PRINTS: im, hr_ = hand_applied(im, k, tilt=(3., 8.))
            built[k] = (im, gname, kg_ if k in ('vhsbox', 'hifi') else None, hr_)
        phys = k in EXTRA_PHYS
        if phys: LAYOUT['phys'] = True
        rc = None; used = [r_ for n_, r_ in LAYOUT.get('rects', []) if n_ in ('ribbon', 'burst', 'tape', 'rental', 'rating box', 'emblem', 'score stamp', 'logo') or n_.startswith('extra')]
        for sj_ in (.22, 2.):                                                                                      # first corner that is free, not crowded by another label, not sitting on in-art detail and (first pass) not on the character; the second pass accepts the character
            for bx_, pref in [(b_, p_) for b_ in boxes_ for p_ in (['row'] if k in ROW_GLYPHS else []) + EXTRA_PREF[k] +([c_ for c_ in FACE_HOMES if c_ not in EXTRA_PREF[k]] if fall and k not in CENTER_ONLY else []) + (['mr', 'ml', 'ur', 'ul', 'lr', 'll'] if sj_ < 1 and im.width <= 160 and k in EXTRA_PHYS else [])]:      # step 5 item 4 (AD3): pass 2: every other corner / mid-top / mid-bottom (printed marks keep to corners, round 6) before a mark is left off      # round 6: corners taken -> a STUCK-ON sticker (price, barcode, seal ...) may sit on a side edge, never on the character; printed marks keep to the corners
                if bx_ is box0_ and float_bottom_ and pref in ('bl', 'bm', 'br', 'll', 'lr'): continue          # live test 2026-11-26 (noir): the picture ends above a title band - its bottom corners float in mid-cover on top of the title
                LAYOUT['_cbox'] = bx_; LAYOUT['unit_off'] = True; rc0 = slot(im.width, im.height, row_spots(im.width, im.height) if pref == 'row' else [pref], kind='extra ' + k, drop_at=.12); LAYOUT['unit_off'] = False; LAYOUT['_cbox'] = None      # 'row': beside a printed mark already on the face (format strip) before a corner of its own
                if rc0 and not any(_ov((rc0[0] - 12, rc0[1] - 12, rc0[2] + 12, rc0[3] + 12), u) > 0 for u in used) and corner_detail(ink, rc0) < (.16 if bx_ is box0_ else .07) and (bx_ is box0_ or _ov(rc0, tuple(LAYOUT.get('win', box0_))) <= .55 * _area(rc0)) and subject_cov(rc0) < sj_: rc = rc0; break
            if rc: break
        LAYOUT['phys'] = False; LAYOUT['box'] = box0_
        if not rc:
            if not fall: jobs.append((k, True))
            continue
        if hr_ is not None: rc = nudge(rc, hr_, reach=24. if k in CANTED_PRINTS else 10., reach_y=10.)     # hand-applied: a few px off the slot (a hand stamp further off centre)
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

MARK_KIND = {'rating': ('rating box',), 'score': ('score stamp',), 'studio': ('studio mark',), 'emblem': ('emblem',), 'burst': ('burst',), 'new': ('ribbon', 'burst'), 'tape': ('tape',)}
def log_missed(st):
    """step 5 Phase B item 4 (Issues AD3): one render-time AD-log line with the face marks the director planned that did not print, so the
    plan / print gap is visible in `lab.py why` (log only: nothing is drawn or moved). The rental sticker prints later (pipeline) and is left out"""
    face = {it.kind for it in PRINT.items if it.panel == 'face'}
    miss = [l for l in st.labels if l != 'rental' and not (set(MARK_KIND.get(l, ('extra ' + l,))) & face)]
    if miss: DC.note('face marks', 'planned marks with no free spot (each would bury the title, a face, the printed text or another mark), a family that prints the item itself (studio line), or an inset picture that already carries two', reads='family', planned=len([l for l in st.labels if l != 'rental']), dropped=miss)
