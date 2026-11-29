"""Family "bars": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.ad_factors import grim_level
from engine.draw import font, lum, spaced, swidth, fit_font, hsv_to_rgb, hue_stats
from engine.focus import _po, PRINT, mark_mask
from engine.parts import (
    reg_spine_title, tags_fit, tagtxt, tagline, one_colour_ink, wrap2, ss_layer, put, paste_arr, vhs_code, rings_logo, boxed, logo_title, window_art,
    rec_mins, rec_table, hq_chip, layout_flags)

def split_title(d, x, y, text, f, c1, c2, sp=0):
    """one string in two colours (first half / second half), left aligned at x, vertical centre y"""
    cut = len(text) // 2; a, b = text[:cut], text[cut:]; wa = swidth(a, f, sp) + sp
    spaced(d, (x, y), a, f, c1, sp); spaced(d, (x + wa, y), b, f, c2, sp)

def barcode_v(d, x, y, h, w, col, seed):
    rg = np.random.default_rng(seed); cy = y
    bm_ = np.zeros((h + 1, w + 1), np.float32)
    while cy < y + h: bh = int(rg.integers(1, 4)); d.rectangle([x, cy, x + w, cy + bh - 1], fill=col); bm_[cy - y:cy - y + bh, :] = 1.; cy += bh + int(rg.integers(1, 4))
    mark_mask(x, y, bm_)
    PRINT.add('barcode', (x, y, x + w, y + h), panel='spine', tags=('barcode',))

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
    d.rectangle([0, 0, 116, H], fill=BG); d.rectangle([116, 0, 119, H], fill=(60, 60, 60)); LAYOUT.setdefault('mark_boxes', []).append((18, 36, 100, 86)); put(ink, ss_layer(lambda dd, k: rings_logo(dd, k, 57, 50, 10, FG, 2.6))); d = ImageDraw.Draw(ink)
    f2, _ = fit_font('mont9', m.title.upper(), 520, 60, 24); lw = int(swidth(m.title.upper(), f2, 0)) + 16
    if low:
        split = 250; d.rectangle([0, split, 112, H], fill=FG); barcode_v(d, 40, 110, 110, 40, FG, seed); tcol = BG; tcy = split + 30 + lw / 2
        if tcy + lw / 2 > 880: f2, _ = fit_font('mont9', m.title.upper(), 590, 60, 24); lw = int(swidth(m.title.upper(), f2, 0)) + 16; tcy = split + 30 + lw / 2
    else:
        tcy = 96 + lw / 2; split = int(min(tcy + lw / 2 + 34, 690)); d.rectangle([0, split, 112, H], fill=FG); barcode_v(d, 40, max(split + 24, 740), 120, 40, BG, seed); tcol = TX
    T = Image.new('RGBA', (lw, f2.size + 30), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T), (8, (f2.size + 30) // 2), m.title.upper(), f2, tcol + (255,), 0); T = T.rotate(-90, expand=True)
    reg_spine_title(T, int(58 - T.width / 2), int(tcy - T.height / 2)); ink.paste(T, (int(58 - T.width / 2), int(tcy - T.height / 2)), T); return ink
