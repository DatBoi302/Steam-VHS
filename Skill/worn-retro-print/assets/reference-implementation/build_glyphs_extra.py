#!/usr/bin/env python3
"""Roadmap V2 glyph pool, part 2 (dev-time only): glyphs DRAWN here rather than traced from the owner's SVGs.
 * hifi_stack / hifi_stack_vhs : the 'No Man's Sky' sleeve stack (speech-bubble mark, boxed DOLBY SURROUND, outlined italic Hi-Fi, STEREO fading out in horizontal slits, [VHS box])
 * fmt_*                       : video-format marks (Beta, Betacam, VHS-C, Video8, Hi8)
 * gl_*                        : generic 'video-inspired' decorative shapes (the glyph sheet / dot-art reference)
Output: Assets/glyphs/<name>.png (white ink on alpha, trimmed) + manifest.json entries.  python build_glyphs_extra.py"""
import os, json, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_glyphs as BG
FD = os.path.normpath(os.path.join(HERE, '..', 'Resources', 'fonts')); WF = 'C:/Windows/Fonts/'
def F(path, size):
    for p in (path, os.path.join(FD, path), WF + path):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    raise FileNotFoundError(path)
SS = 2                                                                    # canvases are drawn at 2x then reduced by save()

def canvas(w, h): im = Image.new('L', (w, h), 0); return im, ImageDraw.Draw(im)
def arr(im): return np.asarray(im, np.float32) / 255
def shear(im, k, pad=60):
    w, h = im.size; out = im.transform((w + int(abs(k) * h) + pad, h), Image.AFFINE, (1, k, -k * h if k > 0 else 0, 0, 1, 0), Image.BICUBIC); return out
def text_mask(txt, font, sp=0, size_w=None):
    w = int(sum(font.getlength(c) + sp for c in txt)) + 40; h = int(font.size * 1.5); im, d = canvas(w, h); x = 20
    for c in txt: d.text((x, h * .5), c, font=font, fill=255, anchor='lm'); x += font.getlength(c) + sp
    return im
def ring(m, wpx):
    a = (np.asarray(m) > 127).astype(np.uint8); k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * wpx + 1, 2 * wpx + 1)); er = cv2.erode(a, k); return Image.fromarray(((a - er) * 255).astype(np.uint8))
def paste_center(base, part, cx, y, mode='max'):
    x = int(cx - part.width / 2); b = np.asarray(base).copy(); p = np.asarray(part)
    ys, xs = np.nonzero(p > 8)
    if not len(ys): return base
    p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; x = int(cx - p.shape[1] / 2); h, w = p.shape
    b[y:y + h, x:x + w] = np.maximum(b[y:y + h, x:x + w], p); return Image.fromarray(b)

def dd_symbol(h, d, x0, y0, wsym):
    """the Dolby double-D: two D shapes back to back (left one mirrored)"""
    hw = wsym / 2 - 3
    for side in (0, 1):
        xa = x0 + side * (hw + 6); hole_w = hw * .46
        d.rectangle([xa, y0, xa + hw * .5, y0 + h], fill=255); d.pieslice([xa - 0, y0, xa + hw, y0 + h], -90, 90, fill=255) if side == 1 else None
        if side == 0: d.pieslice([xa, y0, xa + hw, y0 + h], 90, 270, fill=255); d.rectangle([xa + hw * .5, y0, xa + hw, y0 + h], fill=255)
        t = h * .17
        if side == 1: d.rectangle([xa + t, y0 + t, xa + hw * .5, y0 + h - t], fill=0); d.pieslice([xa + t, y0 + t, xa + hw - t, y0 + h - t], -90, 90, fill=0)
        else: d.rectangle([xa + hw * .5, y0 + t, xa + hw - t, y0 + h - t], fill=0); d.pieslice([xa + t, y0 + t, xa + hw - t, y0 + h - t], 90, 270, fill=0)

def hifi_stack(with_vhs):
    Wc = 1000 * SS // 2; cx = Wc // 2; y = 20; im, d = canvas(Wc, 2400)
    # 1. the speech-bubble mark: a rounded square with a tail at its lower right and a dark 'screen' hole
    bw = 300; bx0 = cx - bw // 2; by0 = y; d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bw], 26, fill=255); d.polygon([(bx0 + bw * .55, by0 + bw - 2), (bx0 + bw * .62, by0 + bw + 78), (bx0 + bw * .86, by0 + bw - 2)], fill=255)
    d.rounded_rectangle([bx0 + 70, by0 + 62, bx0 + bw - 70, by0 + bw - 62], 34, fill=0); d.ellipse([bx0 + bw * .56, by0 + bw + 62, bx0 + bw * .56 + 26, by0 + bw + 88], outline=255, width=4)
    y = by0 + bw + 130
    # 2. boxed DOLBY SURROUND
    fw = 760; bh = 112; bx0 = cx - fw // 2; dd_symbol(bh, d, bx0, y, 124); d.rectangle([bx0 + 150, y + 4, bx0 + fw, y + bh - 4], outline=255, width=7)
    t = text_mask('DOLBY SURROUND', F('ariblk.ttf', 54), 2); tm = np.asarray(t); ys_, xs_ = np.nonzero(tm > 20); tm = tm[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]
    tw, th = fw - 190 - 56, int(bh * .46); tm = cv2.resize(tm, (tw, th), interpolation=cv2.INTER_AREA); b = np.asarray(im).copy(); yy0 = y + bh // 2 - th // 2; xx0 = bx0 + 150 + 28; b[yy0:yy0 + th, xx0:xx0 + tw] = np.maximum(b[yy0:yy0 + th, xx0:xx0 + tw], tm); im = Image.fromarray(b); d = ImageDraw.Draw(im)
    y += bh + 70
    # 3. outlined, slanted 'Hi-Fi'
    hf = text_mask('Hi-Fi', F('ariblk.ttf', 330), 6); hf = shear(hf, .22); ho = ring(hf, 7); im = paste_center(im, ho, cx, y); y += int(np.asarray(ho).any(1).sum()) + 60
    # 4. STEREO fading out in slits (solid on top, thinner and thinner rows below)
    st = text_mask('STEREO', F('ariblk.ttf', 190), 8); sa = np.asarray(st).copy(); ys_, xs_ = np.nonzero(sa > 20); y0_, y1_ = ys_.min(), ys_.max(); per = 11
    for yy_ in range(y0_, y1_ + 1):
        f = (yy_ - y0_) / max(y1_ - y0_, 1); keep = (yy_ - y0_) % per < per * (1 - .85 * max(f - .35, 0) / .65) if f > .35 else True
        if not keep: sa[yy_] = 0
    im = paste_center(im, Image.fromarray(sa), cx, y); y += int(y1_ - y0_) + 70
    if with_vhs: vb = Image.open(os.path.join(BG.OUT, 'vhs_box.png')).split()[3]; sc = 360 / vb.width; vb = vb.resize((360, int(vb.height * sc)), Image.LANCZOS); im = paste_center(im, vb, cx, y)
    return arr(im)

def box_glyph(draw_fn, w=520, h=520):
    im, d = canvas(w, h); draw_fn(d, im); return arr(im)
def knock(im, txt, font, cx, cy):
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).text((cx, cy), txt, font=font, fill=255, anchor='mm'); return np.clip(arr(im) - arr(m), 0, 1)

def fmt_beta():
    im, d = canvas(520, 760); d.text((260, 90), 'Beta', font=F('arial.ttf', 150), fill=255, anchor='mm'); d.rectangle([20, 200, 500, 740], fill=255); return knock(im, 'ß', F('ariblk.ttf', 520), 260, 480) if False else knock_beta(im)
def knock_beta(im):
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).text((260, 485), 'β', font=F('arialbd.ttf', 520), fill=255, anchor='mm'); return np.clip(arr(im) - arr(m), 0, 1)
def fmt_betacam():
    t = text_mask('BETACAM', F('ariblk.ttf', 300), 4); t = shear(t, .2); return arr(t)
def fmt_8(with_hi=False):
    if not with_hi:
        im, d = canvas(600, 600); d.rectangle([0, 0, 600, 600], fill=255); return knock(im, '8', F('ariblk.ttf', 620), 300, 318)
    im, d = canvas(1300, 420); d.text((250, 220), 'Hi', font=F('ariblk.ttf', 380), fill=255, anchor='mm'); d.rectangle([700, 0, 1120, 420], fill=255); m = Image.new('L', im.size, 0); ImageDraw.Draw(m).text((910, 224), '8', font=F('ariblk.ttf', 420), fill=255, anchor='mm'); return np.clip(arr(im) - arr(m), 0, 1)
def fmt_vhsc():
    im, d = canvas(1500, 560); d.rectangle([0, 0, 1500, 560], outline=255, width=16); d.text((520, 292), 'VHS', font=F('BebasNeue-Regular.ttf', 560), fill=255, anchor='mm'); d.rectangle([1040, 40, 1460, 520], fill=255)
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).text((1250, 296), 'C', font=F('BebasNeue-Regular.ttf', 500), fill=255, anchor='mm'); return np.clip(arr(im) - arr(m), 0, 1)

# ---- decorative generic shapes
def g_crosshair():
    im, d = canvas(600, 600); d.ellipse([110, 110, 490, 490], outline=255, width=26); d.rectangle([286, 20, 314, 150], fill=255); d.rectangle([286, 450, 314, 580], fill=255); d.rectangle([20, 286, 150, 314], fill=255); d.rectangle([450, 286, 580, 314], fill=255); d.ellipse([268, 268, 332, 332], fill=255); return arr(im)
def g_striped_circle():
    im, d = canvas(600, 600); d.ellipse([10, 10, 590, 590], fill=255); a = arr(im)
    for i, y in enumerate(range(300, 600, 36)): a[y:y + 8 + i * 2, :] = 0
    return a
def g_globe():
    im, d = canvas(600, 600); d.ellipse([20, 20, 580, 580], outline=255, width=22)
    for k in (.62, .3): d.ellipse([300 - 280 * k, 20, 300 + 280 * k, 580], outline=255, width=16)
    d.rectangle([20, 290, 580, 310], fill=255); d.rectangle([290, 20, 310, 580], fill=255); return arr(im)
def g_orbit():
    im, d = canvas(800, 600); d.ellipse([20, 150, 780, 450], outline=255, width=24); d.ellipse([250, 150, 550, 450], outline=255, width=24); d.ellipse([340, 240, 460, 360], fill=255); return arr(im)
def g_dotgrid():
    im, d = canvas(600, 600)
    for i in range(4):
        for j in range(4): d.ellipse([i * 150 + 20, j * 150 + 20, i * 150 + 130, j * 150 + 130], fill=255)
    return arr(im)
def g_sparkle():
    im, d = canvas(600, 600); c = 300; pts = []
    for i in range(8): ang = i * np.pi / 4; r = 290 if i % 2 == 0 else 80; pts.append((c + r * np.cos(ang), c + r * np.sin(ang)))
    d.polygon(pts, fill=255); return arr(im)
def g_arrows4():
    im, d = canvas(600, 600)
    for sx in (0, 1):
        for sy in (0, 1):
            ox, oy = 20 + sx * 560, 20 + sy * 560; dx = 1 if not sx else -1; dy = 1 if not sy else -1
            d.polygon([(ox, oy), (ox + dx * 230, oy), (ox + dx * 160, oy + dy * 70), (ox + dx * 260, oy + dy * 170), (ox + dx * 170, oy + dy * 260), (ox + dx * 70, oy + dy * 160), (ox, oy + dy * 230)], fill=255)
    return arr(im)
def g_wave():
    im, d = canvas(900, 300); rng = np.random.RandomState(4)
    for i in range(27): h = int(30 + 230 * abs(np.sin(i * .45)) * (.5 + .5 * rng.rand())); d.rectangle([i * 33 + 6, 150 - h // 2, i * 33 + 24, 150 + h // 2], fill=255)
    return arr(im)
def g_pill_dots():
    im, d = canvas(900, 260); d.rounded_rectangle([10, 10, 890, 250], 120, outline=255, width=18)
    for i in range(5): d.ellipse([90 + i * 150, 85, 90 + i * 150 + 90, 175], fill=255)
    return arr(im)
def g_halftone_ring():
    im, d = canvas(600, 600); c = 300
    for k, rr in enumerate((250, 190, 130)):
        n = 12 + 8 * k
        for i in range(n): a = 2 * np.pi * i / n; x, y = c + rr * np.cos(a), c + rr * np.sin(a); s = 22 - k * 3; d.ellipse([x - s, y - s, x + s, y + s], fill=255)
    d.ellipse([c - 36, c - 36, c + 36, c + 36], fill=255); return arr(im)

BUILD = {'hifi_stack': lambda: hifi_stack(False), 'hifi_stack_vhs': lambda: hifi_stack(True), 'fmt_beta': fmt_beta, 'fmt_betacam': fmt_betacam, 'fmt_8': fmt_8, 'fmt_hi8': lambda: fmt_8(True), 'fmt_vhsc': fmt_vhsc,
         'gl_crosshair': g_crosshair, 'gl_striped_circle': g_striped_circle, 'gl_globe': g_globe, 'gl_orbit': g_orbit, 'gl_dotgrid': g_dotgrid, 'gl_sparkle': g_sparkle, 'gl_arrows4': g_arrows4, 'gl_wave': g_wave, 'gl_pill_dots': g_pill_dots, 'gl_halftone_ring': g_halftone_ring}

def main():
    mp = os.path.join(BG.OUT, 'manifest.json'); man = json.load(open(mp)) if os.path.exists(mp) else {}
    for name, fn in BUILD.items(): BG.save(name, fn(), man); print(name, man[name])
    json.dump(man, open(mp, 'w'), indent=1)

if __name__ == '__main__': main()
