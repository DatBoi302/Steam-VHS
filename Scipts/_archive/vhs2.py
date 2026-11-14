"""VHS box overlay generator v2 for Steam Grunge Editor (600x900 capsules).
Everything is drawn at 2x (1200x1800) and downsampled for crisp fine detail.
Coordinates in the drawing code are 1x (capsule) units; P() converts to 2x pixels.
"""
import json, os, io, copy, zipfile, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

S = 2
W1, H1 = 600, 900
W, H = W1 * S, H1 * S
SPINE_SOLID, ART_X = 116, 120
UP = "/mnt/user-data/uploads/"
FONT = UP + "Steelfish_Bd.otf"
PF = "C:\\Program Files\\Steam Grunge Editor\\_internal\\app\\assets\\textures\\"
CREAM = (238, 226, 200)
INK = (14, 14, 16)
OFFW = (232, 226, 208)
RAINBOW9 = [(74, 80, 104), (81, 96, 138), (102, 121, 174), (141, 145, 137), (185, 171, 90),
            (224, 176, 48), (245, 138, 58), (250, 85, 69), (255, 61, 94)]


def P(v):
    return int(round(v * S))


# ---------------- noise ----------------
def lf(scale, seed):
    r = np.random.default_rng(seed)
    sh = (H // P(scale) + 2, W // P(scale) + 2)
    im = Image.fromarray((r.random(sh) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255
    return (a - a.min()) / (a.max() - a.min() + 1e-6)


def fbm(seed):
    return .5 * lf(90, seed) + .3 * lf(30, seed + 1) + .2 * lf(10, seed + 2)


def hf(seed, blur=1.0):
    r = np.random.default_rng(seed)
    im = Image.fromarray((r.random((H, W)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im, np.float32)
    return (a - a.min()) / (a.max() - a.min() + 1e-6)


def rgba(rgb, alpha):
    a = np.clip(alpha, 0, 1)
    full = np.empty((H, W, 3), np.float32)
    full[:] = rgb if np.ndim(rgb) == 1 else rgb
    return Image.fromarray(np.dstack([full, a * 255]).astype(np.uint8), "RGBA")


def blank():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def grid():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return xx, yy


def edist():
    xx, yy = grid()
    return np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]) / S, xx / S, yy / S   # in 1x units


# ---------------- drawing helpers ----------------
_meas = ImageDraw.Draw(Image.new("L", (1, 1)))


def tile(text, size, fill, spacing=0.0, stroke=0.0, sfill=(0, 0, 0, 255)):
    f = ImageFont.truetype(FONT, P(size))
    w = int(sum(_meas.textlength(c, font=f) + P(spacing) for c in text)) + P(10)
    t = Image.new("RGBA", (w, P(size) * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    x = P(5)
    for c in text:
        d.text((x, P(size) * .35), c, font=f, fill=fill + (255,) if len(fill) == 3 else fill,
               stroke_width=int(round(P(stroke))), stroke_fill=sfill)
        x += d.textlength(c, font=f) + P(spacing)
    bb = t.getbbox()
    return t.crop(bb) if bb else t


def comp(im, t, x, y):
    """alpha-composite t at (x,y) 2x px, clipped to canvas."""
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(t.width, im.width - x), min(t.height, im.height - y)
    if x1 <= x0 or y1 <= y0:
        return
    im.alpha_composite(t.crop((x0, y0, x1, y1)), (x + x0, y + y0))


def put(im, t, cx, cy, rot=0):
    if rot:
        t = t.rotate(rot, expand=True, resample=Image.BICUBIC)
    comp(im, t, P(cx) - t.width // 2, P(cy) - t.height // 2)


def put_l(im, t, x, cy, rot=0):
    comp(im, t, P(x), P(cy) - t.height // 2)


def put_r(im, t, x, cy):
    comp(im, t, P(x) - t.width, P(cy) - t.height // 2)


def logo(color, w1x):
    lg = Image.open(UP + "vhs_logo.png").convert("RGBA")
    m = ImageChops.multiply(ImageChops.invert(lg.convert("L")), lg.split()[3])
    m = m.crop(m.getbbox())
    w = P(w1x)
    m = m.resize((w, int(m.height * w / m.width)), Image.LANCZOS)
    t = Image.new("RGBA", m.size, tuple(color) + (0,))
    t.putalpha(m)
    return t


def boxed(text, size, fg, bw, bh, lw=1.6, rad=4, bg=None, spacing=1):
    t = Image.new("RGBA", (P(bw), P(bh)), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    d.rounded_rectangle([0, 0, P(bw) - 1, P(bh) - 1], radius=P(rad), fill=bg, outline=tuple(fg) + (255,), width=P(lw))
    tx = tile(text, size, fg, spacing)
    comp(t, tx, (t.width - tx.width) // 2, (t.height - tx.height) // 2)
    return t


def paper(rgb, seed, grain=.05, x1=SPINE_SOLID):
    n = hf(seed, .8)
    m = .5 * lf(6, seed + 5) + .5 * lf(2, seed + 6)
    base = np.array(rgb, np.float32)[None, None, :] * (1 + grain * (n[..., None] - .5) * 2 + .05 * (m[..., None] - .5))
    al = np.zeros((H, W), np.float32)
    al[:, :P(x1)] = 1
    return rgba(np.clip(base, 0, 255), al)


def finish_spine(im, edge=(70, 70, 72)):
    d = ImageDraw.Draw(im)
    d.rectangle([P(SPINE_SOLID - 4), 0, P(SPINE_SOLID - 4) + S, H], fill=edge + (255,))
    return im


def stripes_v(d, x0, y0, y1, cols, w):
    for i, c in enumerate(cols):
        d.rectangle([P(x0 + i * w), P(y0), P(x0 + (i + 1) * w) - 1, P(y1) - 1], fill=c + (255,))


# ---------------- spines ----------------
def sp_black():
    im = paper((13, 13, 14), 11, .08)
    d = ImageDraw.Draw(im)
    for y in (34, 866):
        d.rectangle([P(12), P(y), P(SPINE_SOLID - 12), P(y) + S], fill=OFFW + (150,))
    put(im, boxed("HQ", 22, OFFW, 54, 34, bg=None), 58, 76, 90)
    put(im, logo(OFFW, 84), 58, 800, 90)
    return finish_spine(im)


def sp_retro():
    im = paper(CREAM, 21, .05)
    d = ImageDraw.Draw(im)
    for i, c in enumerate(RAINBOW9):
        d.rectangle([0, P(576 + i * 36), P(SPINE_SOLID) - 1, P(576 + (i + 1) * 36) - 1], fill=c + (255,))
    d.rectangle([0, 0, P(SPINE_SOLID) - 1, P(22)], fill=INK + (255,))
    put(im, logo(INK, 84), 58, 82, 90)
    put(im, tile("QUALITY SOUND AND PICTURE", 13, INK, 1), 58, 490, 90)
    return finish_spine(im, (180, 168, 140))


def sp_rainbow():
    im = paper((6, 8, 12), 31, .08)
    d = ImageDraw.Draw(im)
    cols = [(255, 200, 0), (255, 108, 0), (255, 0, 48), (178, 0, 200), (80, 0, 180)]
    stripes_v(d, 0, 0, 130, cols, 23.2)
    stripes_v(d, 0, 770, 900, cols, 23.2)
    d.rectangle([0, P(130), P(SPINE_SOLID) - 1, P(270)], fill=(232, 220, 186, 255))
    d.rectangle([0, P(270), P(SPINE_SOLID) - 1, P(276)], fill=(255, 0, 48, 255))
    d.rectangle([0, P(640), P(SPINE_SOLID) - 1, P(646)], fill=(255, 0, 48, 255))
    d.rectangle([0, P(646), P(SPINE_SOLID) - 1, P(770)], fill=(232, 220, 186, 255))
    put(im, boxed("HQ", 24, (8, 8, 10), 60, 40, lw=1.8), 58, 200, 90)
    put(im, boxed("VHS", 24, (8, 8, 10), 76, 40, lw=1.8), 58, 708, 90)
    return finish_spine(im, (120, 100, 70))


def sp_yellow():
    im = paper((255, 200, 0), 41, .04)
    d = ImageDraw.Draw(im)
    for g in range(0, SPINE_SOLID, 12):
        d.line([(P(g), 0), (P(g), H)], fill=(230, 120, 0, 70), width=1)
    for g in range(0, 900, 12):
        d.line([(0, P(g)), (P(SPINE_SOLID), P(g))], fill=(230, 120, 0, 70), width=1)
    d.polygon([(0, 0), (P(SPINE_SOLID), 0), (P(SPINE_SOLID), P(130)), (P(58), P(210)), (0, P(130))], fill=(6, 8, 12, 255))
    put(im, boxed("VHS", 26, (255, 255, 255), 84, 44, lw=2), 58, 96, 90)
    for y, h in [(760, 18), (796, 10), (822, 6)]:
        d.rectangle([0, P(y), P(SPINE_SOLID) - 1, P(y + h)], fill=(6, 8, 12, 255))
    put(im, tile("120M", 16, (6, 8, 12), 1), 58, 700, 90)
    return finish_spine(im, (200, 140, 0))


def sp_burgundy():
    im = paper((46, 46, 48), 51, .06)
    d = ImageDraw.Draw(im)
    for y in range(0, 900, 5):
        d.line([(0, P(y)), (P(SPINE_SOLID), P(y))], fill=(0, 0, 0, 34))
    put(im, boxed("HQ", 24, (240, 230, 208), 58, 36, lw=1.6, rad=8), 58, 66, 90)
    cols = [(250, 240, 222), (246, 206, 128), (236, 125, 60), (172, 52, 50), (128, 18, 64)]
    for i, c in enumerate(cols):
        d.polygon([(0, P(748 + i * 30 + 14)), (P(SPINE_SOLID), P(748 + i * 30)), (P(SPINE_SOLID), P(778 + i * 30)),
                   (0, P(778 + i * 30 + 14))], fill=c + (255,))
    put(im, boxed("260 MIN", 17, (236, 125, 60), 44, 92, lw=1.6, rad=8), 58, 690, 0)
    return finish_spine(im, (90, 60, 50))


def sp_bone():
    im = paper((232, 230, 222), 61, .05)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, P(SPINE_SOLID) - 1, P(40)], fill=(196, 38, 40, 255))
    d.rectangle([0, P(860), P(SPINE_SOLID) - 1, P(899)], fill=(196, 38, 40, 255))
    for y in (52, 848):
        d.rectangle([P(10), P(y), P(SPINE_SOLID - 10), P(y) + S], fill=INK + (255,))
    put(im, boxed("VHS", 22, INK, 70, 36, lw=1.8), 58, 100, 90)
    r = random.Random(7)
    x = 20
    for _ in range(26):
        w = r.choice([1, 1, 2, 3])
        d.rectangle([P(x), P(780), P(x + w) - 1, P(826)], fill=INK + (255,))
        x += w + r.choice([1, 2, 2])
    return finish_spine(im, (150, 148, 140))


def sp_red():
    im = paper((200, 30, 45), 71, .06)
    d = ImageDraw.Draw(im)
    for y in (34, 866):
        d.rectangle([P(12), P(y), P(SPINE_SOLID - 12), P(y) + S], fill=(246, 232, 212, 190))
    d.rectangle([P(8), P(60), P(SPINE_SOLID - 8) - 1, P(60) + S], fill=(246, 232, 212, 110))
    put(im, logo((246, 232, 212), 84), 58, 800, 90)
    return finish_spine(im, (120, 14, 26))


SPINES = [
    ("black", sp_black, (232, 226, 208), 410, 520),
    ("retro", sp_retro, INK, 330, 400),
    ("rainbow", sp_rainbow, (232, 220, 186), 455, 330),
    ("yellow", sp_yellow, INK, 440, 420),
    ("burgundy", sp_burgundy, (240, 230, 208), 380, 520),
    ("bone", sp_bone, INK, 450, 470),
    ("red", sp_red, (246, 232, 212), 410, 520),
]


# ---------------- bands (90px strips in the art area) ----------------
def _band_rect(d, y0, y1, fill):
    d.rectangle([P(ART_X), P(y0), W, P(y1) - 1], fill=fill)


def band_top(k):
    im = blank()
    d = ImageDraw.Draw(im)
    if k == 1:
        _band_rect(d, 0, 90, (14, 14, 15, 255))
        for y in (10, 14):
            d.rectangle([P(ART_X + 8), P(y), P(592), P(y) + S - 1], fill=OFFW + (120,))
        put(im, tile("SUPER HIGH QUALITY VHS", 26, OFFW, 1), 360, 52)
        r = random.Random(3)
        for x0 in (136, 548):
            x = x0
            for _ in range(5):
                w = r.choice([2, 3, 5]); d.rectangle([P(x), P(34), P(x + w), P(70)], fill=OFFW + (255,)); x += w + 3
    elif k == 2:
        _band_rect(d, 0, 90, CREAM + (255,))
        put(im, logo(INK, 76), 176, 44)
        put_r(im, tile("VIDEO CASSETTE", 28, INK, 1), 568, 34)
        put_r(im, tile("QUALITY SOUND AND PICTURE", 14, INK, 1), 568, 62)
        d.rectangle([P(ART_X), P(88), W, P(90) - 1], fill=INK + (255,))
    else:
        _band_rect(d, 0, 90, (255, 200, 0, 255))
        for g in range(ART_X, 600, 12):
            d.line([(P(g), 0), (P(g), P(90))], fill=(230, 120, 0, 70))
        for g in range(0, 90, 12):
            d.line([(P(ART_X), P(g)), (W, P(g))], fill=(230, 120, 0, 70))
        d.rectangle([P(ART_X), P(22), P(300), P(68)], fill=(6, 8, 12, 255))
        put_l(im, tile("120-HQ", 36, (255, 255, 255), 1), 134, 45)
        put_r(im, tile("VIDEO CASSETTE", 28, INK, 1), 568, 46)
    return im


def band_bottom(k):
    im = blank()
    d = ImageDraw.Draw(im)
    if k == 1:
        _band_rect(d, 810, 900, (14, 14, 15, 255))
        for i in range(4):
            y = 844 + i * 6
            for xa, xb in ((134, 262), (458, 574)):
                d.rectangle([P(xa), P(y), P(xb), P(y) + S - 1], fill=OFFW + (200,))
        put(im, tile("STUDIO", 38, OFFW, 2), 360, 848)
        put(im, tile("PERFORMANCE", 17, OFFW, 2), 360, 878)
    elif k == 2:
        for i, c in enumerate(RAINBOW9):
            d.rectangle([P(ART_X), P(810 + i * 10), W, P(820 + i * 10) - 1], fill=c + (255,))
        put(im, boxed("HQ", 34, (240, 232, 214), 70, 56, lw=2, rad=10, bg=INK + (255,)), 530, 858, 0)
    else:
        _band_rect(d, 810, 900, (6, 8, 12, 255))
        for i in range(4):
            off = i * 14
            d.polygon([(P(ART_X), P(870 - off)), (P(ART_X), P(858 - off)), (P(300 - off * .6), P(810)),
                       (P(312 - off * .6), P(810))], fill=(255, 200, 0, 255))
        put_r(im, tile("VIDEO", 38, (255, 255, 255), 2), 568, 846)
        put_r(im, tile("ULTRA HIGH QUALITY", 16, (255, 200, 0), 2), 568, 874)
    return im


# ---------------- labels (optional stickers/marks in the art area) ----------------
def lab_vhs():
    im = blank(); d = ImageDraw.Draw(im)
    d.rounded_rectangle([P(132), P(836), P(196), P(886)], radius=P(4), fill=(236, 230, 214, 255))
    lg = logo((15, 15, 15), 50)
    comp(im, lg, P(139), P(861) - lg.height // 2)
    return im


def lab_hq():
    im = blank(); d = ImageDraw.Draw(im)
    d.rounded_rectangle([P(506), P(16), P(570), P(60)], radius=P(6), fill=INK + (255,))
    for (x, y, dx, dy) in [(512, 22, 1, 1), (564, 22, -1, 1), (512, 54, 1, -1), (564, 54, -1, -1)]:
        d.line([(P(x), P(y)), (P(x + 9 * dx), P(y))], fill=OFFW + (255,), width=P(1.6))
        d.line([(P(x), P(y)), (P(x), P(y + 9 * dy))], fill=OFFW + (255,), width=P(1.6))
    put(im, tile("HQ", 30, OFFW, 1), 538, 38)
    return im


def lab_ultra():
    im = blank(); d = ImageDraw.Draw(im)
    for i, c in enumerate(RAINBOW9):
        d.rectangle([P(474), P(842 + i * 4), P(570), P(846 + i * 4) - 1], fill=c + (255,))
    put(im, tile("ULTRA COLOR", 17, (255, 255, 255), 1, stroke=.9, sfill=(20, 20, 30, 255)), 522, 860)
    return im


def lab_spec():
    im = blank(); d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 132, 784, 300, 826
    d.rectangle([P(x0), P(y0), P(x1), P(y1)], fill=(14, 14, 15, 235), outline=OFFW + (255,), width=P(1.2))
    d.line([(P(x0), P(805)), (P(x1), P(805))], fill=OFFW + (255,), width=P(1))
    cw = (x1 - x0) / 3
    for i, (a, b) in enumerate([("SP", "83 MIN"), ("LP", "172 MIN"), ("EP", "258 MIN")]):
        cx = x0 + cw * (i + .5)
        put(im, tile(a, 13, OFFW, 1), cx, 795)
        put(im, tile(b, 12, OFFW, .5), cx, 816)
        if i:
            d.line([(P(x0 + cw * i), P(y0)), (P(x0 + cw * i), P(y1))], fill=OFFW + (255,), width=P(1))
    return im


def lab_barcode():
    im = blank(); d = ImageDraw.Draw(im)
    d.rectangle([P(490), P(830), P(570), P(878)], fill=(238, 235, 226, 255))
    r = random.Random(11); x = 496
    while x < 564:
        w = r.choice([1, 1, 2, 3]); d.rectangle([P(x), P(835), P(x + w) - 1, P(861)], fill=INK + (255,)); x += w + r.choice([1, 2])
    put(im, tile("15849-45", 11, INK, .6), 530, 869)
    return im


def lab_sticker():
    im = blank(); d = ImageDraw.Draw(im)
    c = (168, 68); R = 30
    d.ellipse([P(c[0] - R), P(c[1] - R), P(c[0] + R), P(c[1] + R)], fill=(18, 18, 20, 255), outline=OFFW + (255,), width=P(2))
    d.ellipse([P(c[0] - R + 4), P(c[1] - R + 4), P(c[0] + R - 4), P(c[1] + R - 4)], outline=OFFW + (160,), width=P(1))
    put(im, tile("HI-FI", 20, OFFW, 1), c[0], c[1] - 7)
    put(im, tile("STEREO", 12, OFFW, 1), c[0], c[1] + 11)
    return im


def lab_burst():
    im = blank(); d = ImageDraw.Draw(im)
    c = (526, 84); n = 18; pts = []
    for i in range(n * 2):
        a = np.pi * i / n; r = 40 if i % 2 == 0 else 31
        pts.append((P(c[0] + r * np.cos(a)), P(c[1] + r * np.sin(a))))
    d.polygon(pts, fill=(255, 205, 0, 255), outline=(200, 30, 40, 255), width=P(2))
    put(im, tile("NEW", 26, (200, 30, 40), 1), c[0], c[1], 12)
    return im


def lab_paper():
    im = blank()
    t = Image.new("RGBA", (P(200), P(60)), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.rectangle([P(6), P(6), P(194), P(54)], fill=(240, 236, 224, 255))
    for y in (22, 34, 46):
        d.line([(P(10), P(y)), (P(190), P(y))], fill=(90, 110, 160, 130), width=P(1))
    for x in (0, 168):
        tp = Image.new("RGBA", (P(32), P(14)), (232, 222, 170, 150)); t.alpha_composite(tp.rotate(-35 if x else 35, expand=True), (P(x), P(0)))
    put(im, t, 360, 66, -3)
    return im


def lab_osd():
    im = blank(); d = ImageDraw.Draw(im)
    put_l(im, tile("PLAY", 32, (255, 255, 255), 2, stroke=1.2), 160, 32)
    d.polygon([(P(142), P(20)), (P(142), P(44)), (P(158), P(32))], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
    put_l(im, tile("SP  0:42:17", 20, (255, 255, 255), 1, stroke=1.0), 136, 62)
    return im


LABELS = [("VHS tag (bottom-left)", lab_vhs), ("HQ stamp (top-right)", lab_hq), ("Ultra Color (bottom-right)", lab_ultra),
          ("SP-LP-EP table (bottom-left)", lab_spec), ("Barcode (bottom-right)", lab_barcode),
          ("Hi-Fi sticker (top-left)", lab_sticker), ("NEW burst (top-right)", lab_burst),
          ("Taped paper label (top)", lab_paper), ("OSD PLAY (top-left)", lab_osd)]


# ---------------- wear / damage ----------------
def crease():
    xx, yy = grid(); x = xx / S
    sh = (np.clip((150 - x) / 36., 0, 1) * (x >= SPINE_SOLID)) ** 1.6 * .55
    se = np.clip((x - 92) / 24., 0, 1) * (x < SPINE_SOLID) * .35
    im = rgba(np.array([0, 0, 0]), np.maximum(sh, se))
    d = ImageDraw.Draw(im)
    d.line([(P(ART_X - 1), 0), (P(ART_X - 1), H)], fill=(235, 228, 212, 90), width=S)
    d.line([(P(ART_X + 1), 0), (P(ART_X + 1), H)], fill=(0, 0, 0, 120), width=S)
    return im


def grime(strength, seed):
    d, xx, yy = edist()
    e = np.exp(-d / 38.); m = fbm(seed)
    a = strength * (.30 * e * (.4 + m) + .14 * m ** 2)
    c = np.exp(-np.hypot(np.minimum(xx, 600 - xx), np.minimum(yy, 900 - yy)) / 110.) * .28 * strength
    return rgba(np.array([10, 8, 6]), np.clip(a + c, 0, .66))


def edge_wear(seed, thr):
    d, xx, yy = edist()
    dd = np.minimum(d, np.abs(xx - (ART_X - 1)) * 1.4)
    e = np.exp(-dd / 7.)
    sc = e * (.35 + 1.1 * lf(28, seed)) + .55 * (hf(seed + 5, 1.1) - .5) + .12
    m = (sc > thr).astype(np.float32)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.7)), np.float32) / 255
    # fine paper fibres just inside the worn edge
    fib = (hf(seed + 9, .6) > .93) * np.exp(-d / 14.) * .5
    base = np.array([238, 232, 218], np.float32)[None, None, :] * (.94 + .06 * lf(4, seed + 3))[..., None]
    return rgba(base, np.maximum(m * .88, fib))


def scratches(seed, n, amax):
    im = blank(); d = ImageDraw.Draw(im); r = np.random.default_rng(seed)
    for _ in range(n):
        x, y = r.uniform(0, 600), r.uniform(0, 900); L = r.uniform(25, 280)
        ang = np.deg2rad(90 + r.normal(0, 9)) if r.random() < .7 else r.uniform(0, np.pi)
        pts = [(P(x), P(y))]
        for _ in range(int(L // 14) + 1):
            x += np.cos(ang) * 14 + r.normal(0, 1.0); y += np.sin(ang) * 14 + r.normal(0, 1.0); pts.append((P(x), P(y)))
        d.line(pts, fill=(240, 235, 222, int(r.uniform(30, amax))), width=1 if r.random() < .8 else 2)
    for x0, y0, x1, y1 in [(210, 0, 232, 900), (430, 0, 412, 900), (120, 288, 600, 301), (120, 612, 600, 600)]:
        if seed % 2:
            continue
        d.line([(P(x0), P(y0)), (P(x1), P(y1))], fill=(235, 228, 212, 46), width=S)
        d.line([(P(x0) + S, P(y0)), (P(x1) + S, P(y1))], fill=(0, 0, 0, 40), width=S)
    return im.filter(ImageFilter.GaussianBlur(.3))


def chips():
    im = blank(); d = ImageDraw.Draw(im); c = (236, 230, 214, 220)
    for pts in [[(600, 0), (560, 0), (600, 44)], [(0, 900), (40, 900), (0, 872)], [(600, 900), (570, 900), (600, 866)],
                [(0, 0), (26, 0), (0, 22)]]:
        d.polygon([(P(a), P(b)) for a, b in pts], fill=c)
    r = random.Random(5)
    for _ in range(34):
        side = r.choice("TBLR"); t = r.uniform(30, 570)
        a, b = {"T": (t, 0), "B": (t, 900), "L": (0, t * 1.5), "R": (600, t * 1.5)}[side]
        sz = r.uniform(3, 9)
        d.polygon([(P(a), P(b)), (P(a + (sz if side in "TB" else 0)), P(b + (sz if side in "LR" else 0))),
                   (P(a + (0 if side in "TB" else (sz if side == "L" else -sz))), P(b + (0 if side in "LR" else (sz if side == "T" else -sz))))], fill=c)
    return im.filter(ImageFilter.GaussianBlur(.35))


def heavy_corners():
    im = blank(); d = ImageDraw.Draw(im); c = (236, 230, 214, 235)
    for pts in [[(600, 0), (520, 0), (560, 30), (600, 90)], [(0, 900), (90, 900), (50, 860), (0, 800)],
                [(600, 900), (500, 900), (560, 850), (600, 820)], [(120, 0), (160, 0), (130, 24)]]:
        d.polygon([(P(a), P(b)) for a, b in pts], fill=c)
    return im.filter(ImageFilter.GaussianBlur(.5))


def sheen(flip):
    d, xx, yy = edist()
    X = 600 - xx if flip else xx
    diag = np.clip(1 - np.abs((X + yy * .55) - 420) / 260., 0, 1) ** 2 * .10
    vert = np.clip(1 - np.abs(xx - 150) / 22., 0, 1) * .07
    return rgba(np.array([255, 255, 255]), diag + vert * (0 if flip else 1))


def water():
    d, xx, yy = edist(); out = np.zeros((H, W), np.float32); n = fbm(88)
    for cx, cy, R in [(430, 700, 120), (230, 220, 70)]:
        r = np.hypot(xx - cx, yy - cy) * (1 + .22 * (n - .5))
        out += np.exp(-((r - R) / 4.) ** 2) * .38 + (r < R) * .07
    return rgba(np.array([104, 78, 44]), np.clip(out, 0, .55))


def dust():
    im = blank(); d = ImageDraw.Draw(im); r = np.random.default_rng(9)
    for _ in range(1100):
        x, y = r.uniform(0, W), r.uniform(0, H); rad = r.uniform(.5, 1.7)
        col = (250, 245, 232, int(r.uniform(40, 150))) if r.random() < .75 else (10, 8, 6, int(r.uniform(50, 130)))
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
    return im


def fold():
    xx, yy = grid(); x, y = xx / S, yy / S
    (x0, y0), (x1, y1) = (600, 190), (120, 700)
    nx, ny = (y1 - y0), -(x1 - x0); L = np.hypot(nx, ny); dist = ((x - x0) * nx + (y - y0) * ny) / L
    line = np.exp(-(dist / .9) ** 2) * .5
    shade = np.clip(1 - np.abs(dist + 4) / 5., 0, 1) * .22
    glow = np.clip(1 - np.abs(dist - 22) / 22., 0, 1) * .045
    im = rgba(np.array([0, 0, 0]), shade)
    w = rgba(np.array([240, 235, 222]), np.maximum(line, glow)); im.alpha_composite(w)
    return im


def residue():
    xx, yy = grid(); x, y = xx / S, yy / S; n = hf(66, 1.5)
    box = ((x > 140) & (x < 268) & (y > 120) & (y < 168)).astype(np.float32)
    box = np.asarray(Image.fromarray((box * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255
    return rgba(np.array([168, 150, 118]), box * (.14 + .22 * (n > .52)) )


def grain():
    n = hf(123, .55)
    a = np.abs(n - .5) * .18
    col = np.where((n > .5)[..., None], np.array([255, 255, 255], np.float32), np.array([0, 0, 0], np.float32))
    return rgba(col, a)


def scanlines():
    im = blank(); d = ImageDraw.Draw(im)
    for y in range(0, H, 6):
        d.line([(0, y), (W, y)], fill=(0, 0, 0, 34))
    return im


def builtin(name):
    return Image.open(UP + name).convert("RGBA").resize((W, H), Image.LANCZOS)


def placeholder(w1, h1, caption):
    yy, xx = np.mgrid[0:P(h1), 0:P(w1)].astype(np.float32)
    g = 40 + 50 * (yy / P(h1))
    im = Image.fromarray(np.clip(np.dstack([g * .9, g * .95, g * 1.2]), 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.line([(0, 0), im.size], fill=(255, 255, 255, 40), width=S); d.line([(im.width, 0), (0, im.height)], fill=(255, 255, 255, 40), width=S)
    t = tile("ARTWORK", 54, (255, 255, 255, 120)); comp(im, t, (im.width - t.width) // 2, im.height // 2 - t.height)
    t = tile(caption, 20, (255, 255, 255, 120), 1); comp(im, t, (im.width - t.width) // 2, im.height // 2 + P(10))
    return im


def build_assets():
    A = {}
    for n, fn, *_ in SPINES:
        A["spine_" + n] = fn()
    for k in (1, 2, 3):
        A[f"bandT{k}"] = band_top(k); A[f"bandB{k}"] = band_bottom(k)
    for i, (n, fn) in enumerate(LABELS):
        A[f"lab{i}"] = fn()
    A.update(fold_b=builtin("vhs_box_shadow__between_spine___artwork_.png"), crease=crease(),
             grime_n=grime(1.0, 31), grime_h=grime(1.7, 131), wear_b=builtin("vhs_box__SCREEN_.png"),
             edge_l=edge_wear(401, .70), edge_m=edge_wear(41, .62), edge_h=edge_wear(411, .53),
             scr_a=scratches(77, 95, 120), scr_b=scratches(78, 140, 150),
             chips=chips(), corners=heavy_corners(), sheenA=sheen(False), sheenB=sheen(True),
             water=water(), dust=dust(), fold=fold(), residue=residue(), grain=grain(), scan=scanlines())
    return A


# ---------------- layer stack ----------------
FITS = {  # key: (label, x, y, w, h, top band, bottom band, crop note)
    "1-Full": ("Full bleed beside spine", 120, 0, 480, 900, False, False, "crops ~20% of a 2:3 image's width"),
    "2-ThreeQuarter-Bottom": ("Bottom band", 120, 0, 480, 810, False, True, "crops ~11% of width"),
    "3-ThreeQuarter-Top": ("Top band", 120, 90, 480, 810, True, False, "crops ~11% of width"),
    "4-Letterbox-NoCrop": ("Top + bottom bands", 120, 90, 480, 720, True, True, "no crop for 2:3 art"),
}
SPINE_FONT = "Steelfish Bd"


def layer_specs(fit, spine_idx=0, band_set=1, labels=(), extras=(), edge="m", scr="a", grime_k="n", sheen_k="A"):
    lab, ax, ay, aw, ah, top, bot, _ = FITS[fit]
    L = []
    add = lambda **k: L.append(k)
    add(name=f"ART placeholder (replace) X{ax} Y{ay} W{aw} H{ah}", kind="image", key="art", x=ax, y=ay, w=aw, h=ah, vis=True)
    for i, (n, fn, col, cy, ln) in enumerate(SPINES):
        add(name=f"[SPINE {i+1}] {n}", kind="image", key="spine_" + n, vis=i == spine_idx)
        add(name=f"[SPINE {i+1}] {n} title (edit)", kind="text", vis=i == spine_idx, color=col, cy=cy, length=ln)
    for k in (1, 2, 3):
        add(name=f"[BAND {k}] top", kind="image", key=f"bandT{k}", vis=top and band_set == k)
        add(name=f"[BAND {k}] bottom", kind="image", key=f"bandB{k}", vis=bot and band_set == k)
    for i, (n, fn) in enumerate(LABELS):
        add(name=f"[LABEL] {n}", kind="image", key=f"lab{i}", vis=i in labels)
        if "paper" in n:
            add(name="[LABEL] taped paper text (edit)", kind="text2", vis=i in labels)
    add(name="Fold shadow (built-in, OVERLAY 60)", kind="image", key="fold_b", blend="overlay", op=.6, vis=True, src=PF + "vhs box shadow (between spine & artwork).png")
    add(name="Seam / crease", kind="image", key="crease", vis=True)
    add(name="Grime + vignette", kind="image", key="grime_n", vis=grime_k == "n")
    add(name="Grime + vignette HEAVY", kind="image", key="grime_h", vis=grime_k == "h")
    add(name="Wear built-in vhs box (SCREEN)", kind="image", key="wear_b", blend="screen", vis=True, src=PF + "vhs box (SCREEN).png")
    for k, nm in (("l", "light"), ("m", "medium"), ("h", "heavy")):
        add(name=f"Wear edge scuffs - {nm}", kind="image", key="edge_" + k, vis=edge == k)
    add(name="Scratches + creases A", kind="image", key="scr_a", vis=scr == "a")
    add(name="Scratches + creases B (more)", kind="image", key="scr_b", vis=scr == "b")
    add(name="Chips + nicks", kind="image", key="chips", vis=True)
    for key, nm in (("corners", "Heavy corner damage"), ("water", "Water stain"), ("dust", "Dust specks"),
                    ("fold", "Diagonal fold crease"), ("residue", "Sticker residue"), ("scan", "Scanlines")):
        add(name="[EXTRA] " + nm, kind="image", key=key, vis=key in extras)
    add(name="Sheen A (left)", kind="image", key="sheenA", vis=sheen_k == "A")
    add(name="Sheen B (right)", kind="image", key="sheenB", vis=sheen_k == "B")
    add(name="Fine grain", kind="image", key="grain", op=.55, vis=True)
    return L


def ovl(b, s, a):
    return np.where(b < .5, 2 * b * s, 1 - 2 * (1 - b) * (1 - s))


def render(A, specs, fit, art=None, titles=None, tape_text=None):
    """Approximate composite (RGB, 2x) of a spec list, for previews / flat exports."""
    lab, ax, ay, aw, ah, *_ = FITS[fit]
    base = np.zeros((H, W, 3), np.float32)
    if art is not None:
        a = art.convert("RGB"); r = max(P(aw) / a.width, P(ah) / a.height)
        a = a.resize((int(a.width * r + .5), int(a.height * r + .5)), Image.LANCZOS)
        cx, cy = (a.width - P(aw)) // 2, (a.height - P(ah)) // 2
        base[P(ay):P(ay) + P(ah), P(ax):P(ax) + P(aw)] = np.asarray(a.crop((cx, cy, cx + P(aw), cy + P(ah))), np.float32)
    for s in specs:
        if not s["vis"] or (s["kind"] == "image" and s["key"] == "art"):
            continue
        if s["kind"] == "image":
            im = np.asarray(A[s["key"]], np.float32); al = im[..., 3:] / 255 * s.get("op", 1.0); c = im[..., :3]
            bm = s.get("blend", "normal")
            if bm == "screen": c = 255 - (255 - base) * (255 - c) / 255
            elif bm == "overlay": c = ovl(base / 255, c / 255, 0) * 255
            base = base * (1 - al) + c * al
        else:
            if s["kind"] == "text" and titles:
                t = tile(titles, 54, s["color"], 3); lay = blank(); put(lay, t, 58, s["cy"], 90)
            elif s["kind"] == "text2" and tape_text:
                t = tile(tape_text, 20, (30, 30, 60), 1); lay = blank(); put(lay, t, 360, 66, -3)
            else:
                continue
            im = np.asarray(lay, np.float32); al = im[..., 3:] / 255; base = base * (1 - al) + im[..., :3] * al
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))


def down(im):
    return im.resize((W1, H1), Image.LANCZOS)


def write_project(A, fit, out, **kw):
    ref = json.load(zipfile.ZipFile(UP + "ZERO_Sievert_autosave.sgeproj").open("project.json"))
    tpl = copy.deepcopy(ref["layers"][0]); tpl.pop("asset_key", None); tpl["source_path"] = ""
    specs = layer_specs(fit, **kw); lab, ax, ay, aw, ah, *_ = FITS[fit]
    layers, assets = [], {}
    for i, s in enumerate(specs):
        d = copy.deepcopy(tpl); d["name"] = s["name"]; d["visible"] = s["vis"]
        if s["kind"] == "image":
            d.update(kind="image", blend_mode=s.get("blend", "normal"), opacity=s.get("op", 1.0), source_path=s.get("src", ""),
                     x=s.get("x", 0), y=s.get("y", 0), w=s.get("w", 600), h=s.get("h", 900), asset_key=f"assets/layer_{i:04d}.png")
            im = placeholder(aw, ah, "no crop" if fit.startswith("4") else "crop to fit") if s["key"] == "art" else A[s["key"]]
            assets[d["asset_key"]] = im if s["key"] == "art" else down(im)
            if s["key"] == "art":
                assets[d["asset_key"]] = im.resize((aw, ah), Image.LANCZOS)
        elif s["kind"] == "text":
            ln = s["length"]
            d.update(kind="text", text="GAME TITLE", font_name=SPINE_FONT, font_size=54, font_color=list(s["color"]),
                     font_uppercase=True, text_align="center", letter_spacing=3, rotation=270.0,
                     x=58 - ln // 2, y=s["cy"] - 40, w=ln, h=80)
        else:
            d.update(kind="text", text="TITLE  1987", font_name="Unispace Rg", font_size=20, font_color=[30, 30, 60],
                     text_align="center", rotation=357.0, x=270, y=50, w=180, h=32)
        layers.append(d)
    proj = dict(ref); proj.update(game_name="VHS Overlay Template", confirmed_app_id=0, confirmed_app_name="",
                                  layers=layers, selected_layer_idx=0)
    proj = {k: proj[k] for k in ref}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(proj, indent=1))
        for k, im in assets.items():
            b = io.BytesIO(); im.save(b, "PNG", optimize=True); z.writestr(k, b.getvalue())
    return len(layers)
