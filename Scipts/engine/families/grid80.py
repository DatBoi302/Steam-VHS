"""Family "grid80": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import math
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, swidth, hue_stats
from engine.focus import _po
from engine.parts import (
    credit, tagtxt, tagline, wrap2, ss_layer, put, paste_arr, hsv_hue, vhs_code, rings_logo, boxed, grid_bg, vspine_text, logo_title, window_art,
    code_chip, ultra_chip, hq_chip, layout_flags, darken_rows)

def grid80_spine(ink, m, GR, BK, gl, grid_on, nstripe):
    d = ImageDraw.Draw(ink); d.rectangle([0, 0, 119, H], fill=GR)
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
