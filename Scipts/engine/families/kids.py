"""Family "kids": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
import constraints as CN
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import focus_prot, note_map, reg, stamp
from engine.art_look import ink_treat
from engine.parts import tagtxt, tagline, starburst, wrap2, corner_pick, ss_layer, put, logo_title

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
    d.rectangle([0, 0, 119, H], fill=c2); d.rectangle([116, 0, 119, H], fill=WH); rg = np.random.default_rng(seed)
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
