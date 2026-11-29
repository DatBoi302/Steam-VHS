"""Family "ribbon": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, swidth
from engine.focus import _po
from engine.parts import (
    match_stripes, tags_fit, tagtxt, tagline, wrap2, ss_layer, put, text_shadow, GROUNDS, stripe_set, vhs_code, rings_logo, boxed, grid_bg, vspine_text, logo_title,
    paste_masked, window_art, code_chip, rec_mins, rec_table, ultra_chip, hq_chip, layout_flags, darken_rows, darken_rows_to)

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

def tail_row(ink, x0, x1, y, kind, fg, bg, mins, cols=None, seed=0):
    """bottom detail row used by several families. kind: table | pills | chips | badges"""
    d = ImageDraw.Draw(ink); w = x1 - x0
    if kind in ('table', 'pills'): rec_table(d, x0, y + 8, min(w, 250), mins, fg, bg, 'grid' if kind == 'table' else 'pills')
    elif kind == 'chips':
        ultra_chip(ink, int(x1 - 150 - 84), int(y + 8), 150, 30, cols or [(240, 120, 40), (240, 60, 100), (120, 60, 220)]); d = ImageDraw.Draw(ink); hq_chip(d, x1 - 74, y + 4, fg, bg)
    else:
        put(ink, ss_layer(lambda dd, k: (rings_logo(dd, k, x1 - 192, y + 22, 9, fg, 2), boxed(dd, k, (x1 - 150, y + 10, x1 - 108, y + 34), fg, 2.2), boxed(dd, k, (x1 - 100, y + 10, x1 - 58, y + 34), fg, 2.2)))); d = ImageDraw.Draw(ink)
        d.text((x1 - 129, y + 22), 'VHS', font=font('mont9', 13), fill=fg, anchor='mm'); d.text((x1 - 79, y + 22), 'HQ', font=font('mont9', 13), fill=fg, anchor='mm'); spaced(d, (x1 - 232, y + 22), 'HIGH', font('mont9', 10), fg, 1, 'm')

# ---- ribbon: concentric stripe ribbon curling round the picture panel (T-180 / E-340 sleeves). mirror = ribbon curls round the right side; full = tall panel, title printed ON the picture
def build_ribbon(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 31 + 7); gname = _po(st.ground, r.choice(['cream', 'cream', 'black', 'paper']), GROUNDS); G = GROUNDS[gname]; LAYOUT['ground'] = G['bg']
    cols = stripe_set(match_stripes(_po(st.stripes, r.choice(['rainbow', 'muted', 'art', 'sunset', 'cool'])), st, pal), pal)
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
    if full: A = darken_rows_to(A, Y1 - 300, Y1, .42)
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
    d.rectangle([116, 0, 119, H], fill=G['bg']); d.line([120, 0, 120, H], fill=G['soft'], width=1)
    top_y = 175 if tube_kind == 'tube' else 18 + K * SW + 24; vspine_text(ink, m.title.upper(), 'mont9', 56, 22, G['ink'], 58, (top_y + Y1 - 16) / 2, Y1 - 16 - top_y)
    if Y1 + K * SW + 22 <= 834: spaced(d, (58, Y1 + K * SW + 22), str(m.year), font('mont7', 16), G['ink'], 1, 'm')      # a deep stripe stack leaves no room above the VHS box: the year would print on top of it (Cult of the Lamb under the labels stress)
    LAYOUT['vhs_rect'] = (20, 842, 96, 876); put(ink, ss_layer(lambda dd, k: boxed(dd, k, (20, 842, 96, 876), G['ink'], 2.4, rad=6))); d = ImageDraw.Draw(ink); d.text((58, 859), 'VHS', font=font('mont9', 20), fill=G['ink'], anchor='mm')
    LAYOUT['box'] = (X0, 8, X1 - 8, Y1 - (250 if full else 12)); return ink
