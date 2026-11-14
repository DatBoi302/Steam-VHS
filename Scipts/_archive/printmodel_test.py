#!/usr/bin/env python3
"""VHS print-sheet proof of concept (capsule only).
usage:  python printmodel_test.py capsule.png [more.jpg ...] [-o OUTDIR] [--seed N]
        [--wear W] [--title T] [--dev D] [--year Y] [--tag TAGLINE]
deps:   pip install pillow numpy      (fonts auto-download to ./fonts on first run)"""
import argparse, os, re, urllib.request
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont
W, H = 600, 900
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = {'bebas': ('BebasNeue-Regular.ttf', 'bebasneue'), 'semi': ('BarlowCondensed-SemiBold.ttf', 'barlowcondensed'),
         'med': ('BarlowCondensed-Medium.ttf', 'barlowcondensed')}
SEED = 1
WEAR = 1.0
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

def font(key, size):
    fn, folder = FONTS[key]; p = os.path.join(HERE, 'fonts', fn)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        try: urllib.request.urlretrieve(f'https://raw.githubusercontent.com/google/fonts/main/ofl/{folder}/{fn}', p)
        except Exception as e: print('font download failed:', e); return ImageFont.load_default(size=size)
    return ImageFont.truetype(p, size)

def lf(s, k):
    r = np.random.default_rng(SEED * 1000 + k); a = r.random((H // s + 2, W // s + 2))
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
    return (a - a.min()) / (a.max() - a.min())
def hf(k, b=.8):
    r = np.random.default_rng(SEED * 1000 + k)
    a = np.asarray(Image.fromarray((r.random((H, W)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(b)), np.float32)
    return (a - a.min()) / (a.max() - a.min())
def blur(m, r): return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

def spaced(d, xy, text, f, fill, sp=0, anchor='l'):
    w = sum(d.textlength(c, font=f) + sp for c in text) - sp
    x, y = xy
    if anchor == 'm': x -= w / 2
    for c in text:
        d.text((x, y), c, font=f, fill=fill, anchor='lm'); x += d.textlength(c, font=f) + sp

def build_ink(art, title, dev, year, tag):
    """flat printed sheet. white = unprinted paper (transmittance 1)."""
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink)
    CR = (236, 228, 206)
    d.rectangle([0, 0, 115, H], fill=(18, 18, 20)); d.rectangle([111, 0, 114, H], fill=(44, 44, 46))
    d.rounded_rectangle([20, 24, 96, 70], 6, outline=CR, width=2); spaced(d, (58, 48), 'VHS', font('bebas', 40), CR, 2, 'm')
    spaced(d, (58, 94), 'HI-FI', font('semi', 20), CR, 2, 'm'); spaced(d, (58, 114), 'STEREO', font('semi', 20), (235, 120, 150), 2, 'm')
    for i, c in enumerate([(70, 160, 80), (232, 190, 60), (214, 60, 60)]): d.rectangle([20, 134 + i * 8, 96, 139 + i * 8], fill=c)
    size = 70
    while font('bebas', size).getlength(title) > 500 and size > 20: size -= 2
    f = font('bebas', size); tw = int(f.getlength(title)) + 8
    t = Image.new('RGBA', (tw, size + 20), (0, 0, 0, 0)); ImageDraw.Draw(t).text((4, (size + 20) // 2), title, font=f, fill=CR + (255,), anchor='lm')
    t = t.rotate(90, expand=True); ink.paste(t, (58 - t.width // 2, 440 - t.height // 2 + 20), t)
    ini = ''.join(w[0] for w in title.split()[:2]).upper()
    d.ellipse([40, 716, 76, 752], outline=CR, width=2); d.text((58, 735), ini, font=font('semi', 18), fill=CR, anchor='mm')
    d.text((58, 782), 'DEVELOPER', font=font('med', 11), fill=(150, 146, 136), anchor='mm')
    d.text((58, 798), dev.upper(), font=font('semi', 14), fill=CR, anchor='mm')
    d.text((58, 836), str(year), font=font('bebas', 30), fill=CR, anchor='mm')
    d.rectangle([16, 856, 100, 884], outline=CR, width=2); d.text((58, 870), ini + '-001', font=font('med', 15), fill=CR, anchor='mm')
    # front: art inset, no crop, no warp
    aw = 460; ah = int(aw * art.height / art.width); ah = min(ah, 700)
    a = art.resize((int(ah * art.width / art.height), ah), Image.LANCZOS)
    ax = 130 + (aw - a.width) // 2; ay = 46
    A = np.asarray(a, np.float32) / 255
    g = A.mean(2, keepdims=True); A = g + (A - g) * .90                       # faded saturation
    A = .06 + .90 * A; A = A * np.array([1.0, .99, .95])                       # lifted blacks, soft warm cast
    A[..., 0] = np.roll(A[..., 0], 1, 1); A[..., 2] = np.roll(A[..., 2], -1, 0)  # misregistration
    ink.paste(Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)), (ax, ay))
    d.rectangle([ax - 1, ay - 1, ax + a.width, ay + ah], outline=(60, 54, 46))
    spaced(d, (360, 27), 'NTSC   HI-FI STEREO   120 MIN', font('med', 14), (70, 64, 56), 2, 'm')
    by = ay + ah + 12
    if by < 860:
        d.rectangle([130, by, 590, 890], fill=(18, 18, 20))
        for i, c in enumerate([(120, 90, 200), (60, 130, 220), (230, 70, 150)]): d.polygon([(142 + i * 14, by + 18), (156 + i * 14, by + 18), (146 + i * 14, by + 40), (132 + i * 14, by + 40)], fill=c)
        spaced(d, (360, by + 28), tag.upper(), font('bebas', 34), CR, 3, 'm')
        spaced(d, (360, by + 58), f'A {dev.upper()} PRODUCTION', font('med', 14), (150, 146, 136), 2, 'm')
    return ink

def crease(p0, p1, amp, k, taper=True, w=1.3):
    (x0, y0), (x1, y1) = p0, p1; L = np.hypot(x1 - x0, y1 - y0); nx, ny = (y1 - y0) / L, -(x1 - x0) / L
    t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / L ** 2
    dist = (xx - x0) * nx + (yy - y0) * ny + 9 * (lf(60, k) - .5) + 3 * (lf(15, k + 1) - .5)
    prof = -np.exp(-(dist / w) ** 2) + .55 * np.exp(-((dist - 2.6) / (2.2 * w)) ** 2)
    inside = ((t > 0) & (t < 1)).astype(np.float32)
    env = (np.sin(np.clip(t, 0, 1) * np.pi) ** .5 if taper else 1.) * (.3 + .7 * lf(50, k + 2)) * inside
    return amp * prof * env, np.exp(-(dist / (w * 1.2)) ** 2) * env

def render(art, title, dev, year, tag, seed, wear=1.0):
    global SEED; SEED = seed; wr = wear
    T = np.asarray(build_ink(art, title, dev, year, tag), np.float32) / 255
    T = T * (.95 + .05 * hf(5, .6)[..., None])
    paper = np.array([246, 242, 230], np.float32)[None, None, :] * (.95 + .08 * hf(2, .7)[..., None] + .03 * lf(8, 3)[..., None])
    de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy])
    rng = np.random.default_rng(seed)
    cr = [crease((119, 0), (119, H), 2.4, 10, False, 1.6),
          crease((600, int(rng.integers(150, 300))), (125, int(rng.integers(560, 760))), 1.5, 20),
          crease((125, int(rng.integers(560, 700))), (600, int(rng.integers(500, 640))), 1.1, 30)]
    for i in range(6):
        a = rng.uniform(0, np.pi); c = (rng.uniform(150, 560), rng.uniform(80, 820)); l = rng.uniform(25, 70)
        cr.append(crease((c[0] - l * np.cos(a), c[1] - l * np.sin(a)), (c[0] + l * np.cos(a), c[1] + l * np.sin(a)), .45, 40 + i * 3, True, 1.0))
    Hm = sum(c[0] for c in cr) + 7 * lf(90, 7) + 1.5 * lf(20, 8)
    gy, gx = np.gradient(Hm); shade = np.clip(1 + .34 * wr ** .5 * (gx * .75 + gy * .65), .5, 1.5)
    e = np.exp(-de / 6.); sc = e * (.4 + 1.1 * lf(25, 11)) + .5 * (hf(12, 1.1) - .5) + .1
    edge = blur((sc > .62 - .10 * (wr - 1)).astype(np.float32), .6)
    crack = np.zeros((H, W), np.float32)
    for i, c in enumerate(cr): crack = np.maximum(crack, (c[1] * (hf(60 + i, .7) > (.30 if i == 0 else .62)) > .45))
    crack = blur(crack, .5) * min(.95, .55 * wr)
    aniso = np.asarray(Image.fromarray((lf(3, 15) * 255).astype(np.uint8)).resize((W, H // 6), Image.BICUBIC).resize((W, H), Image.BICUBIC), np.float32) / 255
    scuff = blur(((aniso > .80) & (lf(40, 16) > .62)).astype(np.float32), .6) * (.15 + .85 * np.exp(-de / 70.)) * .6 * wr
    Lm = np.clip(np.maximum.reduce([edge, crack, scuff]), 0, 1)[..., None]
    grime = 1 - .16 * wr * np.exp(-de / 30.)[..., None] * (.5 + lf(30, 17)[..., None])
    out = paper * grime * (Lm + (1 - Lm) * T) * shade[..., None]               # subtractive print model
    out += 255 * (np.clip(1 - np.abs(xx + yy * .55 - 430) / 230, 0, 1) ** 2 * .06 * (xx > 120))[..., None]   # gloss
    out += 255 * .05 * (np.exp(-(W - 1 - xx) / 1.5) + np.exp(-yy / 1.5))[..., None]                       # edge roll
    out *= (1 - .35 * (hf(33, .5) > .988)[..., None]); out += 40 * (hf(34, .5) > .99)[..., None]           # dust
    out += (hf(21, .5)[..., None] - .5) * 14
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

def nice_title(stem):
    toks = []
    for t in re.split(r'[_-]', stem):
        if t.lower() in ('before', 'after') or t.isdigit(): break
        toks.append(t)
    s = ' '.join(toks)
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', s).replace('_', ' ').strip()

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('inputs', nargs='+'); ap.add_argument('-o', '--out', default='vhs_out')
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--title'); ap.add_argument('--dev', default='Studio Name')
    ap.add_argument('--wear', type=float, default=1.3, help='0.5 light .. 2.5 wrecked')
    ap.add_argument('--year', default='2026'); ap.add_argument('--tag', default='Action // Adventure')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); outs = []
    for p in a.inputs:
        stem = os.path.splitext(os.path.basename(p))[0]
        r = render(Image.open(p).convert('RGB'), (a.title or nice_title(stem)).upper(), a.dev, a.year, a.tag, a.seed, a.wear)
        fp = os.path.join(a.out, stem + '_vhs.png'); r.save(fp); outs.append(r); print('wrote', fp)
    if len(outs) > 1:
        s = Image.new('RGB', (610 * len(outs), 900), (30, 30, 30))
        for i, r in enumerate(outs): s.paste(r, (i * 610, 0))
        s.save(os.path.join(a.out, 'contact_sheet.png'))
