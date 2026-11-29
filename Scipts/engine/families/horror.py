"""Family "horror": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
from engine.state import LAYOUT
from engine.focus import reg
from engine.base import ImageDraw, W, H, BLACK, AX0, AX1
from engine.draw import font, spaced
from engine.parts import tags_fit, wrap2, fit_extend, vspine_text

HORROR_FONT = 'mix'      # title face (front and spine): 'mix' draws from HORROR_FACES by seed, or one face key; dev/proto/horror_fonts.py renders the candidates
HORROR_FACES = (('black', .42), ('serif', .20), ('bebas', .14), ('pirata', .12), ('creep', .08))      # LT29 (owner: 'a more appealing horror font'): Creepster alone read cheap; Archivo Black leads (owner's pick 2026-11-28); the pool is modular: add a face to engine/base.FONTS and a weight here

def blood(d, x0, x1, y0, rng, n_drips=9, col=(150, 10, 16)):
    """blood running down from the top edge (y0 should be the real edge). Round 10 (owner: 'looks like paint that dried running down a wall'): the mask is a THICKNESS field, not flat columns. Wet blood is dark and nearly black where it is thick and a clearer red toward its thin edges (translucent: the picture shows through), with a sharp specular glint along each rounded edge, a soft shadow on the picture, uneven stream widths with teardrop ends, hair-thin runs, merged pools under the top edge and spatter. Drawn 3x"""
    k = 3; Wd = int(x1 - x0); Hh = 200; im = d._image; yb = int(y0)
    M = np.zeros((Hh * k, Wd * k), np.uint8); xs = np.arange(Wd * k); ph1, ph2, ph3 = rng.uniform(0, 6.28, 3)
    band = (11 + 5 * np.sin(xs / (k * 11.) + ph1) + 3.5 * np.sin(xs / (k * 4.1) + ph2) + 2 * np.sin(xs / (k * 1.9) + ph3)) * k                  # the pooled edge under the sleeve's top
    for x in range(Wd * k): M[:int(band[x]), x] = 255
    def run(c, w, ln, drop):
        ys = np.linspace(0, ln, max(int(ln * k), 2)); nz = np.convolve(rng.normal(0, 1, len(ys) + 40), np.ones(25) / 25, 'same')[20:-20] * 3.2
        wv = np.clip(w * (1 - .32 * (ys / ln) ** .9) * (1 + nz * .5), w * .45, w * 1.5); cx = c + rng.uniform(-.06, .06) * ys + 1.0 * np.sin(ys / 17. + c) + np.cumsum(rng.normal(0, .03, len(ys)))
        for yv, cx_, ww in zip(ys, cx, wv): cv2.circle(M, (int(cx_ * k), int((yv + 8) * k)), max(1, int(ww * k / 2)), 255, -1)
        if drop:                                                                                                                  # teardrop at the end: heavier, longer than wide
            bw = w * .72 + 1.2; cv2.ellipse(M, (int(cx[-1] * k), int((ys[-1] + 8 + bw * .55) * k)), (int(bw * k * .8), int(bw * k * 1.25)), 0, 0, 360, 255, -1)
    cols_ = sorted(rng.choice(np.arange(8, Wd - 8), size=min(n_drips, max(Wd // 14, 1)), replace=False).tolist())
    for c in cols_:
        run(c + rng.uniform(-3, 3), float(rng.uniform(4.5, 11)), float(rng.choice([rng.uniform(22, 55), rng.uniform(55, 120), rng.uniform(95, 165)], p=[.4, .4, .2])), rng.random() < .8)
    for _ in range(max(4, n_drips)):                                                                                              # hair-thin runs
        run(float(rng.uniform(4, Wd - 4)), float(rng.uniform(1.6, 3.0)), float(rng.uniform(18, 90)), rng.random() < .5)
    for _ in range(16):                                                                                                           # spatter: small ovals, some with a tail
        x, y, r = rng.uniform(4, Wd - 4), rng.uniform(24, 150), rng.uniform(.7, 2.6); a_ = rng.uniform(-30, 30)
        cv2.ellipse(M, (int(x * k), int(y * k)), (int(r * k), int(r * k * rng.uniform(.8, 1.5))), a_, 0, 360, 255, -1)
    M = cv2.GaussianBlur(M, (0, 0), .6 * k); Mf = np.asarray(Image.fromarray(M).resize((Wd, Hh), Image.LANCZOS), np.float32) / 255
    T = cv2.distanceTransform((Mf > .5).astype(np.uint8), cv2.DIST_L2, 3); T = cv2.GaussianBlur(T, (0, 0), .7)                      # thickness (px from the nearest edge)
    ht = cv2.GaussianBlur(np.minimum(T, 5.5), (0, 0), 1.1); gx = cv2.Sobel(ht, cv2.CV_32F, 1, 0) / 8; gy_ = cv2.Sobel(ht, cv2.CV_32F, 0, 1) / 8
    spec = np.clip(-(gx * .75 + gy_ * .65) * 2.4 - .22, 0, 1) ** 1.6 * (T > 1.7) * np.clip((T - 1.7) / 1.5, 0, 1)                                                    # light from the upper left: a glint on the rounded edges facing it
    core = np.clip(T / 4.5, 0, 1)[..., None]; edge_c = np.array((150, 14, 18), np.float32); core_c = np.array((78, 3, 7), np.float32) * (np.array(col, np.float32) / np.array((150, 10, 16), np.float32)) ** .35
    lay = edge_c * (1 - core) + core_c * core; lay = lay * (.94 + .12 * cv2.GaussianBlur(rng.random((Hh, Wd)).astype(np.float32), (0, 0), 2.2)[..., None])
    lay = lay + np.array((255, 205, 200), np.float32) * (spec * .6)[..., None]
    al = Mf * np.clip(.7 + .3 * np.clip(T / 2.4, 0, 1), 0, 1)                                                                      # thin edges let the picture through
    y1_ = min(Hh, im.height - yb); reg_ = np.asarray(im.crop((int(x0), yb, int(x1), yb + y1_)), np.float32)
    sh_ = np.roll(np.roll(cv2.GaussianBlur(Mf, (0, 0), 2.2), 3, 0), 2, 1)[:y1_, :, None] * .38; reg_ = reg_ * (1 - sh_)                # soft shadow cast on the picture
    mm = al[:y1_, :, None]; im.paste(Image.fromarray(np.clip(reg_ * (1 - mm) + lay[:y1_] * mm, 0, 255).astype(np.uint8)), (int(x0), yb))

def build_horror(art, m, st, pal, plan, n, seed):
    """horror: art at full height, crushed toward black/red, blood drips from the top, bottom-weighted Creepster title, typewriter tagline"""
    import random as _r; hfk = HORROR_FONT if HORROR_FONT != 'mix' else _r.Random(seed * 53 + 17).choices([k for k, _ in HORROR_FACES], [w_ for _, w_ in HORROR_FACES])[0]
    RED = (196, 26, 28); ink = Image.new('RGB', (W, H), BLACK); d = ImageDraw.Draw(ink); rg = np.random.default_rng(seed + 5)
    A = fit_extend(art, AX1 - AX0, H, n, seed); h, w = A.shape[:2]      # LT66 (owner: black bar down below): the art was 872 px tall, leaving a 28 px black strip under it on every horror cover; now full height
    g = A.mean(2, keepdims=True); A = g + (A - g) * .55; A = np.clip((A - .5) * 1.18 + .46, 0, 1) * np.array([1.0, .9, .88], np.float32)   # desaturate, harsher contrast, cold-red cast
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); vig = 1 - .62 * np.clip(np.hypot((xx_ - w / 2) / (w * .62), (yy_ - h * .45) / (h * .62)), 0, 1) ** 2.2
    bot = 1 - .88 * np.clip((yy_ - (h - 250)) / 250, 0, 1) ** 1.3; A = A * (vig * bot)[..., None]
    ink.paste(Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)), (AX0, 0)); blood(d, AX0, AX1, 0, rg)      # the art starts at the sleeve's top edge, and so does the blood (was 8 px lower, leaving a black strip)
    ls, f = wrap2(m.title.upper(), hfk, 440, 92, 34, 2); lh = int(f.size * .95); ty = min(790 - (len(ls) - 1) * lh / 2, 822 - (len(ls) - 1) * lh - f.size * .12)      # the last line never reaches the tagline at 868 (tall faces on two lines overlapped it)
    for i, l in enumerate(ls):
        for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (3, 3), (-3, 3)): d.text((360 + ox, ty + i * lh + oy), l, font=f, fill=(10, 0, 0), anchor='mm')
        d.text((360, ty + i * lh), l, font=f, fill=RED, anchor='mm')
    ft = font('type', 15); tl = tags_fit(m, ft, 450, 3, ' · ') if m.tags else 'HORROR'; spaced(d, (360, 868), tl, ft, (214, 206, 190), 3, 'm'); reg('text', (AX0, 0, AX1, 64)); reg('text', (AX0 + 10, 854, AX1 - 10, 884)); reg('text', (AX0 + 24, int(ty - f.size * .55), AX1 - 24, int(ty + (len(ls) - 1) * lh + f.size * .55)))      # LT73: the blood band at the top is no place for a studio line or a sticker; LT77: the tagline and the title are printed text, so a rating box or sticker is placed clear of them (an 18+ box sat on the tagline)
    # spine: black, blood title
    d.rectangle([115, 0, 118, H], fill=(40, 12, 12)); blood(d, 0, 110, 0, np.random.default_rng(seed + 9), 5)
    vspine_text(ink, m.title.upper(), hfk, 72, 26, RED, 58, 470, 520, 2)
    d.rectangle([14, 822, 100, 876], outline=(214, 206, 190), width=2); spaced(d, (58, 838), _r.Random(seed * 61 + 5).choices(['WARNING', 'HORROR', 'VHS', 'NIGHT SHIFT'], [.4, .3, .2, .1])[0], font('semi', 14), (214, 206, 190), 2, 'm')      # LT60: the same WARNING box on every horror gen; spaced(d, (58, 860), str(m.year), font('semi', 18), RED, 2, 'm')
    LAYOUT['box'] = (AX0, 8, AX1, 700); return ink
