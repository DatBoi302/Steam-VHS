"""Family "poster": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H, CREAM, BLACK, GREY, AX0, AX1
from engine.draw import font, lum, spaced, fit_font, fit_name
from engine.art_look import treat_art
from engine.parts import vtext, initials, catno, credit, spine_classic, tagline, eff_frame, vspine_text

def spine_mono(ink, d, m, st, pal):
    ac = pal['accent']
    d.rectangle([0, 0, 115, H], fill=BLACK); d.rectangle([111, 0, 114, H], fill=(44, 44, 46))
    ini = initials(m.title); d.ellipse([34, 26, 82, 74], outline=ac, width=3); d.text((58, 50), ini, font=font('bebas', 26), fill=ac, anchor='mm')
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 92, 15, 9); d.text((58, 92), T_, font=f, fill=CREAM, anchor='mm')
    vspine_text(ink, m.title, 'bebas', 104, 30, ac, 58, 450, 660, 0)
    d.line([20, 808, 96, 808], fill=ac, width=2); d.text((58, 832), str(m.year), font=font('bebas', 30), fill=ac, anchor='mm')
    t_ = 'DESIGNED BY ' + m.dev.upper(); f, ok = fit_font('med', t_, 90, 12, 9)
    if not ok: f, t_ = fit_name('med', m.dev.upper(), 90, 12, 9)                                         # the 'DESIGNED BY' prefix goes before the name gets cut
    d.text((58, 862), t_, font=f, fill=GREY, anchor='mm')

def spine_tint(ink, d, m, st, pal, art_arr):
    r, g, b = pal['raw_accent']; top = np.array(pal['dominant'], float); bot = np.array(pal['raw_accent'], float)
    t = np.linspace(0, 1, H)[:, None]; col = (top * (1 - t) + bot * t) * .75 + 30
    sp = np.repeat(col[:, None, :], 116, 1); sp += (np.random.default_rng(3).random((H, 116, 1)) - .5) * 8
    ink.paste(Image.fromarray(np.clip(sp, 0, 255).astype(np.uint8)), (0, 0)); d.rectangle([112, 0, 115, H], fill=(70, 60, 40))
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 100, 17, 9); d.text((10, 24), T_, font=f, fill=(250, 246, 236), anchor='lm')
    f, _ = fit_font('bebas', m.title, 520, 66, 28); vtext(ink, m.title, f, (252, 248, 238), 58, 400, st.read_down)
    ini = initials(m.title); d.ellipse([22, 790, 94, 862], outline=(252, 248, 238), width=3); d.text((58, 826), ini, font=font('bebas', 34), fill=(252, 248, 238), anchor='mm')

def spine_bone(ink, d, m, st, pal):
    bg = (228, 218, 192); dk = (30, 28, 26); ac = pal['raw_accent']; ac = tuple(int(c * .75) for c in ac)
    d.rectangle([0, 0, 115, H], fill=bg); d.rectangle([111, 0, 114, H], fill=(150, 140, 118))
    d.rectangle([0, 0, 110, 14], fill=ac); d.rectangle([0, 886, 110, H], fill=ac)
    LAYOUT['vhs_rect'] = (20, 34, 96, 78); d.rounded_rectangle([20, 34, 96, 78], 6, outline=dk, width=2); spaced(d, (58, 57), 'VHS', font('bebas', 38), dk, 2, 'm')
    spaced(d, (58, 100), 'HI-FI STEREO', font('semi', 14), dk, 1, 'm')
    vspine_text(ink, m.title, 'bebas', 84, 28, dk, 58, 430, 560, 0)
    f, T_ = fit_name('semi', (m.publisher or m.dev).upper(), 92, 15, 9); d.text((58, 770), T_, font=f, fill=dk, anchor='mm')
    d.line([20, 790, 96, 790], fill=dk, width=1); d.text((58, 822), str(m.year), font=font('bebas', 30), fill=dk, anchor='mm')
    d.text((58, 862), catno(m), font=font('med', 14), fill=dk, anchor='mm')

def spine_stripe(ink, d, m, st, pal):
    """80s studio look: cream spine, rainbow band top + bottom, black condensed title"""
    bg = (232, 224, 200); dk = (28, 26, 24)
    d.rectangle([0, 0, 115, H], fill=bg); d.rectangle([111, 0, 114, H], fill=(150, 140, 118))
    cols = [(214, 60, 60), (236, 140, 50), (236, 196, 60), (80, 160, 90), (60, 120, 200)]
    for i, c in enumerate(cols): d.rectangle([0, 26 + i * 9, 110, 33 + i * 9], fill=c); d.rectangle([0, 828 + i * 9, 110, 835 + i * 9], fill=c)
    spaced(d, (58, 100), 'VHS', font('bebas', 40), dk, 3, 'm'); d.line([22, 124, 94, 124], fill=dk, width=2)
    vspine_text(ink, m.title, 'bebas', 80, 28, dk, 58, 450, 520, 0)
    f, T_ = fit_name('med', m.dev.upper(), 92, 13, 8); d.text((58, 790), T_, font=f, fill=dk, anchor='mm')

def build_poster(art, m, st, pal, plan, n, seed):
    black = eff_frame(st) == 'black'
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink)
    if black: d.rectangle([119, 0, W, H], fill=BLACK)
    mode = st.spine
    if mode == 'auto': mode = ('mono' if lum(pal['raw_accent']) > .12 and lum(pal['dominant']) < .08 else 'tint' if pal['raw_accent'][0] > pal['raw_accent'][2] and lum(pal['dominant']) > .1 else 'classic')
    A = treat_art(art, n, plan, seed); ah, aw = A.shape[:2]; ay = plan['y0']
    {'classic': spine_classic, 'mono': spine_mono, 'bone': spine_bone, 'stripe': spine_stripe}.get(mode, None) and \
        {'classic': spine_classic, 'mono': spine_mono, 'bone': spine_bone, 'stripe': spine_stripe}[mode](ink, d, m, st, pal)
    if mode == 'tint': spine_tint(ink, d, m, st, pal, A)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (AX0, ay))
    if not black and plan['band'] == 'tape': d.rectangle([AX0 - 1, ay - 1, AX0 + aw, ay + ah], outline=(60, 54, 46))
    if plan['band'] == 'tape': spaced(d, (360, 17), f'NTSC   HI-FI STEREO   {m.runtime}', font('med', 13), GREY if black else (70, 64, 56), 2, 'm')
    stripes = [(120, 90, 200), (60, 130, 220), (230, 70, 150)]
    if plan['band'] == 'tape':
        by = ay + ah + 8
        d.rectangle([AX0, by, AX1, 894], fill=(26, 26, 28) if black else BLACK)
        if black: d.rectangle([AX0, by, AX1, 894], outline=CREAM, width=2)
        for i, c in enumerate(stripes): d.polygon([(142 + i * 14, by + 22), (156 + i * 14, by + 22), (146 + i * 14, by + 46), (132 + i * 14, by + 46)], fill=c)
        s, f = tagline(m, 360); spaced(d, (392, by + 34), s, f, CREAM, 3, 'm')
        ct, f2 = credit(m, 360, 15, 10, 2); spaced(d, (392, by + 66), ct, f2, GREY, 2, 'm')
        if 894 - (by + 86) > 40:   # spare room: barcode-ish block
            rg = np.random.default_rng(zlib.crc32(m.title.encode())); x = 400
            for _ in range(46): w_ = int(rg.integers(1, 4)); d.rectangle([x, 894 - 44, x + w_, 894 - 14], fill=CREAM); x += w_ + int(rg.integers(1, 4))
    else:   # bleed: art runs the full height, strip band printed over the extended ground
        by = 842; d.rectangle([AX0 + 4, by, AX1 - 4, 884], fill=BLACK); d.rectangle([AX0 + 4, by, AX1 - 4, 884], outline=(60, 56, 50), width=1)
        for i, c in enumerate(stripes): d.polygon([(AX0 + 18 + i * 13, by + 8), (AX0 + 31 + i * 13, by + 8), (AX0 + 24 + i * 13, by + 34), (AX0 + 11 + i * 13, by + 34)], fill=c)
        s, f = tagline(m, AX1 - AX0 - 130, 30, 16); spaced(d, (AX0 + 76, by + 21), s, f, CREAM, 3)
    LAYOUT['box'] = (AX0, ay, AX1, (842 if plan['band'] == 'strip' else ay + ah) - 4)
    return ink
