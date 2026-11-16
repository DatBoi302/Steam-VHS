"""Printed sticker / label renderers for 600x900 VHS covers.

Every function returns an RGBA PIL image with a transparent background and is
deterministic for a given seed. Drawing happens at K x supersample (logical px
coordinates), then the result is downsampled with LANCZOS for smooth edges.
Run as a script to render Build/preview/stickers_sheet.jpg.
"""
import math, os, random
from functools import lru_cache
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.environ.get('VHS_FONT_DIR') or (os.path.join(os.path.dirname(sys.executable), 'fonts') if getattr(sys, 'frozen', False) else os.path.normpath(os.path.join(HERE, '..', 'Resources', 'fonts')))      # frozen: the fonts shipped beside the exe (the sticker text silently fell back to PIL's default font in the v1 exe)
FONT_FILES = {'bebas': 'BebasNeue-Regular.ttf', 'black': 'ArchivoBlack-Regular.ttf',
              'med': 'BarlowCondensed-Medium.ttf', 'semi': 'BarlowCondensed-SemiBold.ttf'}
K = 3                                                             # supersample factor
DARK, WHITE, BLACK = (24, 22, 20, 255), (255, 255, 255, 255), (0, 0, 0, 255)
SILVER = [(250, 250, 252), (150, 156, 166), (235, 238, 242), (110, 116, 126)]
GOLD = [(255, 242, 175), (205, 155, 45), (255, 226, 125), (125, 84, 22)]
RAINBOW = [(255, 140, 210), (140, 225, 255), (190, 255, 150), (255, 245, 150), (200, 150, 255)]


def _c(col, a=255): return tuple(col[:3]) + (a,)


@lru_cache(maxsize=None)
def _font(key, px):
    try: return ImageFont.truetype(os.path.join(FONT_DIR, FONT_FILES[key]), px)
    except OSError: return ImageFont.load_default(px)


def _grad(size, stops):
    """diagonal multi-stop gradient as RGBA image of (w, h)"""
    w, h = size; S = np.asarray(stops, float); n = len(S) - 1
    t = (np.linspace(0, 1, w)[None, :] + np.linspace(0, 1, h)[:, None]) / 2 * n
    i = np.minimum(t.astype(int), n - 1); f = (t - i)[..., None]
    return Image.fromarray((S[i] * (1 - f) + S[i + 1] * f).astype(np.uint8)).convert('RGBA')


class _Ink:
    """RGBA supersampled canvas. All coords are logical px; the w x h area sits inside a small margin."""
    M = 4

    def __init__(self, w, h):
        self.im = Image.new('RGBA', (round((w + 2 * self.M) * K), round((h + 2 * self.M) * K)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def kxy(self, x, y): return ((x + self.M) * K, (y + self.M) * K)
    def kbox(self, b): return [*self.kxy(b[0], b[1]), *self.kxy(b[2], b[3])]
    def kw(self, w): return max(1, round(w * K))

    def poly(self, pts, fill): self.d.polygon([self.kxy(x, y) for x, y in pts], fill=fill)
    def line(self, pts, fill, w): self.d.line([self.kxy(x, y) for x, y in pts], fill=fill, width=self.kw(w), joint='curve')
    def outline(self, pts, fill, w): self.line(list(pts) + [pts[0]], fill, w)
    def ell(self, b, fill=None, outline=None, w=1): self.d.ellipse(self.kbox(b), fill=fill, outline=outline, width=self.kw(w))
    def pie(self, b, a0, a1, fill): self.d.pieslice(self.kbox(b), a0, a1, fill=fill)

    def rect(self, b, fill=None, outline=None, w=1, r=0):
        if r: self.d.rounded_rectangle(self.kbox(b), radius=r * K, fill=fill, outline=outline, width=self.kw(w))
        else: self.d.rectangle(self.kbox(b), fill=fill, outline=outline, width=self.kw(w))

    def text(self, xy, s, key, px, fill, maxw=None):
        if maxw:
            while px > 3 and _font(key, round(px * K)).getlength(s) > maxw * K: px *= .95
        self.d.text(self.kxy(*xy), s, font=_font(key, round(px * K)), fill=fill, anchor='mm')

    def arc_text(self, s, c, r, mid, key, px, fill, maxw_deg=200):
        """letters set along a circle (centre c, radius r), centred on angle mid (deg, 0=east, y down)"""
        R = r * K; cx, cy = self.kxy(*c)
        while True:
            f = _font(key, round(px * K)); adv = [f.getlength(ch) for ch in s]; tot = sum(adv)
            if tot <= math.radians(maxw_deg) * R or px < 3: break
            px *= .95
        pos = -tot / 2
        for ch, aw in zip(s, adv):
            a = mid + math.degrees((pos + aw / 2) / R); pos += aw
            tw, th = int(aw) + 8, round(px * K * 2)
            t = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
            ImageDraw.Draw(t).text((tw / 2, th / 2), ch, font=f, fill=fill, anchor='mm')
            t = t.rotate(-(a + 90), resample=Image.BICUBIC, expand=True)
            x = cx + R * math.cos(math.radians(a)); y = cy + R * math.sin(math.radians(a))
            self.im.alpha_composite(t, (round(x - t.width / 2), round(y - t.height / 2)))

    def mask(self, b, shape='ell', r=0):
        m = Image.new('L', self.im.size, 0); md = ImageDraw.Draw(m); bb = self.kbox(b)
        if shape == 'ell': md.ellipse(bb, fill=255)
        else: md.rounded_rectangle(bb, radius=r * K, fill=255)
        return m

    def grad(self, b, stops, shape='ell', r=0):
        self.im.paste(_grad(self.im.size, stops), (0, 0), self.mask(b, shape, r))

    def overlay(self, pts, rgba, clip=None):
        """alpha-blended polygon, optionally clipped to an ellipse box"""
        layer = Image.new('RGBA', self.im.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon([self.kxy(x, y) for x, y in pts], fill=rgba)
        if clip: layer.putalpha(ImageChops.multiply(layer.getchannel('A'), self.mask(clip)))
        self.im.alpha_composite(layer)

    def done(self, rot=0, shear=0):
        im = self.im
        if shear: im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * im.height / 2, 0, 1, 0), resample=Image.BICUBIC)
        if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        bb = im.getchannel('A').getbbox()
        if bb: im = im.crop(bb)
        return im.resize((max(1, round(im.width / K)), max(1, round(im.height / K))), Image.LANCZOS)


def _star(ink, c, r, fill, n=5):
    pts = [(c[0] + (r if i % 2 == 0 else r * .42) * math.cos(-math.pi / 2 + math.pi * i / n),
            c[1] + (r if i % 2 == 0 else r * .42) * math.sin(-math.pi / 2 + math.pi * i / n)) for i in range(2 * n)]
    ink.poly(pts, fill)


def _leaf(ink, x, y, th, L, wd, fill):
    ca, sa = math.cos(th), math.sin(th); ts = np.linspace(0, 1, 9)
    up = [(x + L * t * ca - wd * math.sin(math.pi * t) * sa, y + L * t * sa + wd * math.sin(math.pi * t) * ca) for t in ts]
    dn = [(x + L * t * ca + wd * math.sin(math.pi * t) * sa, y + L * t * sa - wd * math.sin(math.pi * t) * ca) for t in ts]
    ink.poly(up + dn[::-1], fill)


def price_sticker(text='$3.99', col=(255, 170, 0), seed=0, size=130):
    rng = random.Random(seed); c = size / 2; n = 14; ink = _Ink(size, size)
    pts = []
    for i in range(2 * n):
        k = .97 if i % 2 == 0 else .80
        pts.append((c + c * k * math.cos(math.pi * i / n), c + c * k * math.sin(math.pi * i / n)))
    ink.poly(pts, _c(col)); ink.outline(pts, DARK, size / 60)
    ink.ell((size * .12, size * .12, size * .88, size * .88), outline=DARK, w=size / 70)
    ink.text((c, c - size * .07), text, 'black', size * .27, DARK, maxw=size * .66)
    ink.text((c, c + size * .2), f'SKU 1{rng.randint(10000, 99999)}', 'med', size * .075, DARK, maxw=size * .5)
    return ink.done(rot=round(rng.uniform(-6, 6), 1))


def gold_seal(text='SPECIAL EDITION', seed=0, size=140):
    c = size / 2; R = size / 2 - 2; ink = _Ink(size, size); ring = (110, 72, 18, 255)
    ink.grad((c - R, c - R, c + R, c + R), GOLD)
    for i in range(72):
        a = 2 * math.pi * i / 72
        ink.line([(c + R * .90 * math.cos(a), c + R * .90 * math.sin(a)),
                  (c + R * .99 * math.cos(a), c + R * .99 * math.sin(a))], ring, size / 110)
    ink.ell((c - R, c - R, c + R, c + R), outline=ring, w=size / 60)
    ink.ell((c - R * .8, c - R * .8, c + R * .8, c + R * .8), outline=ring, w=size / 90)
    ink.arc_text(text, (c, c), R * .6, -90, 'black', size * .09, ring)
    _star(ink, (c, c), R * .36, ring)
    return ink.done()


def hologram_sticker(text='OFFICIAL', seed=0, size=150):
    w, h = size, size * .5; ink = _Ink(w, h)
    inner = (w * .06, h * .14, w * .94, h * .86)
    ink.grad((0, 0, w, h), SILVER)
    ink.grad(inner, RAINBOW)
    ink.overlay([(w * .2, 0), (w * .34, 0), (w * .14, h), (-w * .02, h)], (255, 255, 255, 85), clip=inner)
    ink.text((w / 2, h / 2), text, 'black', h * .34, (62, 66, 74, 255), maxw=w * .7)
    return ink.done()


def laurel_badge(line1='GAME OF THE YEAR', line2='2024', col=(40, 30, 20), seed=0, size=200):
    w = h = size; cx, cy = w / 2, h / 2; R = size * .33; ink = _Ink(w, h); C = _c(col)
    for mirror in (False, True):
        P = (lambda x, y: (w - x, y)) if mirror else (lambda x, y: (x, y))
        stem = []
        for i in range(7):
            a = math.radians(120 + i * 125 / 6); L = size * .13 * (1 - .3 * i / 6)
            x, y = P(cx + R * math.cos(a), cy + R * math.sin(a)); stem.append((x, y))
            for e in (.7, -.7):
                th = a + math.pi / 2 + e
                _leaf(ink, x, y, math.pi - th if mirror else th, L, L * .3, C)
        ink.line(stem, C, size / 45)
    ink.text((cx, cy - size * .05), line1, 'bebas', size * .17, C, maxw=size * .4)
    ink.text((cx, cy + size * .14), line2, 'black', size * .18, C, maxw=size * .34)
    return ink.done()


def barcode_sticker(code='0 27616 03251 4', seed=0, size=150):
    rng = random.Random(seed); w, h = size, size * .56; u = size / 140; ink = _Ink(w, h)
    ink.rect((0, 0, w, h), fill=WHITE, outline=(70, 70, 70, 255), w=max(.6, size / 220))
    x, y0, bh = w * .08, h * .07, h * .62
    while x < w * .92:
        bw = rng.choice((1, 1, 2, 3)) * u
        if x + bw > w * .92: break
        if rng.random() < .55: ink.rect((x, y0, x + bw, y0 + bh), fill=DARK)
        x += bw
    ink.text((w / 2, h * .85), code, 'semi', h * .17, DARK, maxw=w * .84)
    return ink.done()


def hifi_box(seed=0, size=200):
    """HI-FI STEREO plate: black card, hairline inner frame, caption, two reels (ring + hub) joined by a tape run, NTSC tucked bottom right. Polished round 9: finer proportions and a frame, so it reads as a printed mark rather than a blob when printed small"""
    w, h = size, size * .62; ink = _Ink(w, h); cy = h * .575; m_ = h * .07
    ink.rect((0, 0, w, h), fill=BLACK, r=h * .12)
    ink.rect((m_, m_, w - m_, h - m_), outline=(255, 255, 255, 120), w=max(1., size / 150), r=h * .08)
    ink.text((w / 2, h * .2), 'HI-FI STEREO', 'semi', h * .14, WHITE, maxw=w * .74)
    rr = h * .17                                                                     # two cassette reels: thin ring, dark gap, hub, joined by a tape run
    for cx in (w * .33, w * .67):
        ink.pie((cx - rr, cy - rr, cx + rr, cy + rr), 0, 360, WHITE); ink.pie((cx - rr * .72, cy - rr * .72, cx + rr * .72, cy + rr * .72), 0, 360, BLACK); ink.pie((cx - rr * .36, cy - rr * .36, cx + rr * .36, cy + rr * .36), 0, 360, WHITE)
    ink.rect((w * .33, cy + rr * .9, w * .67, cy + rr * 1.06), fill=WHITE)
    ink.text((w * .85, h * .84), 'NTSC', 'semi', h * .1, (255, 255, 255, 200), maxw=w * .18)
    return ink.done()


def rewind_strip(text='BE KIND, REWIND', seed=0, size=180):
    w, h = size, size * .17; ink = _Ink(w, h); Y = (255, 214, 0, 255)
    ink.rect((0, 0, w, h), fill=Y)
    ink.rect((0, 0, h * .6, h), fill=BLACK); ink.rect((w - h * .6, 0, w, h), fill=BLACK)
    ink.text((w / 2, h / 2), text, 'black', h * .56, BLACK, maxw=w - h * 1.6)
    return ink.done()


def promo_stamp(text='PROMO COPY - NOT FOR RESALE', col=(200, 30, 40), seed=0, size=260):
    rng = np.random.default_rng(seed); w, h = size, size * .36; ink = _Ink(w, h); C = _c(col)
    ink.rect((2, 2, w - 2, h - 2), outline=C, w=size / 85)
    ink.rect((7, 7, w - 7, h - 7), outline=C, w=size / 170)
    parts = [p.strip() for p in text.split(' - ')]
    if len(parts) == 1: ink.text((w / 2, h / 2), parts[0], 'black', h * .3, C, maxw=w * .82)
    else:
        for i, p in enumerate(parts[:2]): ink.text((w / 2, h * (.36 + .3 * i)), p, 'black', h * .2, C, maxw=w * .8)
    im = ink.im                                                       # eroded ink: blotchy + fine holes
    low = Image.fromarray((rng.random((max(2, im.height // 14), max(2, im.width // 14))) * 255).astype(np.uint8))
    low = low.resize(im.size, Image.BICUBIC).point(lambda v: 255 if v > 16 else 0)
    fine = Image.fromarray((rng.random((im.height, im.width)) * 255).astype(np.uint8)).point(lambda v: 255 if v > 9 else 0)
    im.putalpha(ImageChops.multiply(im.getchannel('A'), ImageChops.multiply(low, fine)))
    return ink.done(rot=-8)


def banner_ribbon(text="COLLECTOR'S EDITION", col=(180, 20, 40), seed=0, size=280):
    w, h = size, size * .16; n = h * .5; ink = _Ink(w, h)
    light = _c([min(255, int(v * 1.3) + 25) for v in col])

    def xl(y): return n * (1 - abs(y - h / 2) / (h / 2))               # swallowtail notch edge
    ink.poly([(0, 0), (w, 0), (w - n, h / 2), (w, h), (0, h), (n, h / 2)], _c(col))
    y1, y2 = h * .14, h * .36                                           # lighter fold band, clipped to notch shape
    ink.poly([(xl(y1), y1), (w - xl(y1), y1), (w - xl(y2), y2), (xl(y2), y2)], light)
    ink.text((w / 2, h / 2), text, 'black', h * .46, (0, 0, 0, 0), maxw=w - 2 * n - h * .6)   # knockout text
    return ink.done()


def diamond_badge(text='HQ', sub='HIGH GRADE', col=(20, 40, 120), seed=0, size=140):
    w, h = size, size * 1.05; ink = _Ink(w, h); gold = _c(GOLD_RGB)

    def dia(m): return [(w / 2, m), (w - m, h / 2), (w / 2, h - m), (m, h / 2)]
    ink.poly(dia(0), gold); ink.poly(dia(h * .07), _c(col))
    ink.outline(dia(h * .15), gold, size * .02)
    ink.text((w / 2, h * .44), text, 'black', h * .3, gold, maxw=w * .5)
    ink.text((w / 2, h * .66), sub, 'semi', h * .1, gold, maxw=w * .5)
    return ink.done()


GOLD_RGB = (235, 190, 60)


def ntsc_corner(text='NTSC', seed=0, size=120):
    w, h = size, size * .36; ink = _Ink(w, h); body = (205, 205, 210, 255); dark = (30, 30, 34, 255)
    ink.rect((0, 0, w, h), fill=(22, 22, 26, 255), r=h * .12)
    ih, iw = h * .7, h * .7 * 1.5; x0, y0 = h * .18, (h - h * .7) / 2
    ink.rect((x0, y0, x0 + iw, y0 + ih), fill=body, r=ih * .1)                       # cassette body
    ink.rect((x0 + iw * .22, y0 + ih * .5, x0 + iw * .78, y0 + ih * .92), fill=dark)  # window
    for fx in (.3, .7):
        ink.ell((x0 + iw * fx - ih * .12, y0 + ih * .32 - ih * .12, x0 + iw * fx + ih * .12, y0 + ih * .32 + ih * .12), fill=dark)
    tx0 = x0 + iw + h * .2
    ink.text(((tx0 + w - h * .15) / 2, h / 2), text, 'black', h * .5, WHITE, maxw=w - tx0 - h * .15)
    return ink.done()


def new_lower_price(text='NEW LOWER PRICE', seed=0, size=170):
    w, h = size, size * .42; ink = _Ink(w, h); R = (205, 20, 30, 255)
    ink.rect((0, 0, w, h), fill=R, r=h * .08)
    ink.rect((w * .03, h * .07, w * .97, h * .93), outline=WHITE, w=size / 90, r=h * .05)
    words = text.upper().split(); half = (len(words) + 1) // 2
    lines = [' '.join(words[:half]), ' '.join(words[half:])] if len(words) > 1 else [text.upper()]
    for i, s in enumerate(lines):
        y = h / 2 if len(lines) == 1 else h * (.36 + .32 * i)
        ink.text((w / 2, y), s, 'black', h * (.45 if len(lines) == 1 else .27), WHITE, maxw=w * .84)
    return ink.done(rot=-2, shear=.12)


def retro_tile(letter='A', seed=0, size=120):
    """collector's-series tile (70s letter-sticker sheets): cream card, a geometric glyph in red / orange / yellow on a dark shield, 'n/36' + letter caption"""
    rng = random.Random(seed * 7 + 3); w, h = size * .8, size; ink = _Ink(w, h); CR = (236, 226, 200, 255); P = [(226, 62, 42, 255), (246, 132, 42, 255), (252, 198, 52, 255), CR]
    ink.rect((0, 0, w, h), fill=CR, r=h * .05); px0, py0, px1, py1 = w * .1, h * .08, w * .9, h * .74; ink.rect((px0, py0, px1, py1), fill=(26, 24, 28, 255), r=h * .05)
    kind = rng.choice(['stripes', 'sun', 'arch', 'chevron', 'dots']); cx, cy = (px0 + px1) / 2, (py0 + py1) / 2; pw, ph = px1 - px0, py1 - py0
    if kind == 'stripes':
        for i in range(5): ink.rect((px0 + pw * .1, py0 + ph * (.14 + .16 * i), px1 - pw * .1, py0 + ph * (.14 + .16 * i + .09)), fill=P[i % 3])
    elif kind == 'sun':
        ink.pie((cx - pw * .38, cy - ph * .4, cx + pw * .38, cy + ph * .36), 180, 360, P[2])
        for i in range(4): ink.rect((px0, cy - ph * .02 + i * ph * .1, px1, cy - ph * .02 + i * ph * .1 + ph * .05 * (i + 1) * .5), fill=(26, 24, 28, 255))
        for i in range(3): ink.rect((px0 + pw * (.1 + .05 * i), cy + ph * (.3 + .12 * i), px1 - pw * (.1 + .05 * i), cy + ph * (.3 + .12 * i + .06)), fill=P[i % 2])
    elif kind == 'arch':
        for i, c in enumerate(P[:3]): r_ = pw * (.4 - .12 * i); ink.pie((cx - r_, cy + ph * .1 - r_, cx + r_, cy + ph * .1 + r_), 180, 360, c); ink.rect((cx - r_, cy + ph * .1, cx + r_, py1 - ph * .1), fill=c)
        ink.rect((cx - pw * .1, cy - ph * .1, cx + pw * .1, py1 - ph * .1), fill=(26, 24, 28, 255))
    elif kind == 'chevron':
        for i, c in enumerate(P[:3]): d_ = ph * .2 * i; ink.poly([(px0 + pw * .08, py0 + ph * .18 + d_), (cx, py0 + ph * .52 + d_), (px1 - pw * .08, py0 + ph * .18 + d_), (px1 - pw * .08, py0 + ph * .3 + d_), (cx, py0 + ph * .64 + d_), (px0 + pw * .08, py0 + ph * .3 + d_)], fill=c)
    else:
        for i in range(4):
            for j in range(4): ink.ell((px0 + pw * (.14 + .2 * j), py0 + ph * (.12 + .2 * i), px0 + pw * (.14 + .2 * j + .13), py0 + ph * (.12 + .2 * i + .11)), fill=P[(i + j) % 3])
    ink.text((w * .27, h * .86), f'{rng.randint(3, 36)}/36', 'semi', h * .09, (60, 54, 50, 255), maxw=w * .4); ink.text((w * .8, h * .87), (letter or 'A')[:1].upper(), 'black', h * .13, (30, 26, 26, 255))
    return ink.done(rot=rng.uniform(-4, 4))


def wire_globe(text='VIDEO SYSTEM', col=(222, 38, 40), seed=0, size=140):
    """wireframe globe (the Atari-style sticker sheet): latitude + longitude rings, a heavy equator band for the caption"""
    ink = _Ink(size, size); r = size * .47; cx = cy = size / 2; C = _c(col); w = size / 70
    ink.ell((cx - r, cy - r, cx + r, cy + r), outline=C, w=w * 1.6)
    for f in (.3, .62, .86): ink.ell((cx - r * f, cy - r, cx + r * f, cy + r), outline=C, w=w)
    for f in (-.62, -.3, .3, .62):                                                       # latitudes: chords flattened into ellipse arcs
        yy = cy + r * f; hw = math.sqrt(max(r * r - (r * f) ** 2, 1)); ink.line([(cx - hw, yy), (cx + hw, yy)], C, w)
    ink.line([(cx, cy - r), (cx, cy + r)], C, w); ink.rect((cx - r * .86, cy - size * .09, cx + r * .86, cy + size * .09), fill=(20, 18, 18, 255)); ink.rect((cx - r * .86, cy - size * .09, cx + r * .86, cy + size * .09), outline=(250, 200, 50, 255), w=w * .8)
    ink.text((cx, cy), text, 'semi', size * .115, (250, 200, 50, 255), maxw=r * 1.6)
    return ink.done(rot=random.Random(seed).uniform(-5, 5))


def grid_badge(text='HI-FI', sub='VIDEO SYSTEM', col=(222, 38, 40), seed=0, size=170):
    """perspective-grid badge: framed dark panel, yellow floor grid receding to the horizon, a big condensed word in front, spaced caption beneath"""
    w, h = size, size * .72; ink = _Ink(w, h); Y = (250, 200, 50, 255); G = (60, 205, 110, 255)
    ink.rect((0, 0, w, h), fill=(22, 20, 22, 255), r=h * .12); ink.rect((w * .02, h * .03, w * .98, h * .97), outline=G, w=size / 110, r=h * .1)
    hz = h * .5
    for i in range(-5, 6): ink.line([(w / 2 + i * w * .02, hz), (min(max(w / 2 + i * w * .11, w * .07), w * .93), h * .84)], Y, size / 150)
    for t in (0, .22, .46, .72, 1): yy = hz + (h * .84 - hz) * t * t; ink.line([(w * (.5 - .09 - .34 * t), yy), (w * (.5 + .09 + .34 * t), yy)], Y, size / 150)
    ink.text((w / 2, h * .35), text, 'bebas', h * .46, _c(col), maxw=w * .7); ink.rect((w * .08, h * .83, w * .92, h * .93), fill=(22, 20, 22, 255)); ink.text((w / 2, h * .88), sub, 'med', h * .1, G, maxw=w * .8)
    return ink.done(rot=random.Random(seed).uniform(-3, 3))


ALL = {f.__name__: f for f in (price_sticker, gold_seal, hologram_sticker, laurel_badge, barcode_sticker,
                               hifi_box, rewind_strip, promo_stamp, banner_ribbon, diamond_badge,
                               ntsc_corner, new_lower_price, retro_tile, wire_globe, grid_badge)}


def demo_sheet(path, cell=230, seeds=(0, 1, 2), bgs=((128, 128, 128), (240, 232, 208))):
    """grid: one row per sticker; columns = each background x each seed"""
    names = list(ALL); lab_w = 170
    sheet = Image.new('RGB', (lab_w + len(bgs) * len(seeds) * cell, len(names) * cell), (40, 40, 40))
    dr = ImageDraw.Draw(sheet)
    for r, name in enumerate(names):
        dr.text((8, r * cell + cell / 2), name, font=_font('med', 15), fill=(230, 230, 230), anchor='lm')
        k = 0
        for bg in bgs:
            for s in seeds:
                st = ALL[name](seed=s)
                fit = min(1.0, (cell - 20) / st.width, (cell - 20) / st.height)
                if fit < 1: st = st.resize((max(1, round(st.width * fit)), max(1, round(st.height * fit))), Image.LANCZOS)
                tile = Image.new('RGBA', (cell, cell), bg + (255,))
                tile.alpha_composite(st, ((cell - st.width) // 2, (cell - st.height) // 2))
                sheet.paste(tile.convert('RGB'), (lab_w + k * cell, r * cell)); k += 1
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path, quality=92)
    return path


if __name__ == '__main__':
    print(demo_sheet(os.path.join(HERE, '..', 'Build', 'preview', 'stickers_sheet.jpg')))
