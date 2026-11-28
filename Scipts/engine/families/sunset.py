"""Family "sunset": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random, zlib
import numpy as np, cv2
from PIL import Image
import vhs_scan as VS
import constraints as CN
from engine.state import FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, FOCUS_ON
from engine.draw import font, spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import _po, PRINT, reg
from engine.parts import (
    vtext, credit, wrap2, ss_layer, put, paste_arr, GROUNDS, STRIPES, hsv_hue, ell, vhs_code, boxed, vspine_text, logo_title, window_art, rec_mins,
    ultra_chip, hq_chip, layout_flags, darken_rows)

PAPER_CREAM = (250, 236, 214)

def sunset_art_ramp(pal):
    """four sunset-stair stripes in the artwork's own hue: pale tint, light, mid, deep (the setting-sun order, same as STRIPES['sunset'] but taken from the art's accent)"""
    h = hsv_hue(pal['raw_accent']); return [hsv_to_rgb(h, .30, .98), hsv_to_rgb((h + 14) % 360, .70, .96), hsv_to_rgb((h - 6) % 360, .86, .72), hsv_to_rgb((h - 14) % 360, .92, .42)]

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
