"""Family "memphis": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, hsv_to_rgb
from engine.parts import (
    put_logo, credit, tagtxt, tagline, wrap2, ss_layer, put, paste_arr, hsv_hue, ell, vhs_code, vspine_text, window_art, code_chip, MOOD_FONTS, mood_of,
    paper_ground)

# ---------------------------------------------------------------- memphis / brandblock / arcs (real tape-sleeve vocabulary: 80s geometric stamps, brand colour blocks, Philips-style arcs)
def memphis_shapes(dd, k, rng, cols, avoid, n_sh=26):
    """scatter Memphis-style shapes (triangle, squiggle, dots, half-circle, zigzag, ring) in the palette, skipping the `avoid` rectangles"""
    placed = 0; tries = 0
    while placed < n_sh and tries < 400:
        tries += 1; x, y = rng.uniform(130, 590), rng.uniform(10, 890); sz = rng.uniform(16, 44)
        if any(a0 - sz < x < a1 + sz and b0 - sz < y < b1 + sz for a0, b0, a1, b1 in avoid): continue
        c = tuple(cols[int(rng.integers(0, len(cols)))]) + (255,); kind = int(rng.integers(0, 6)); X, Y, S = x * k, y * k, sz * k
        if kind == 0: dd.polygon([(X, Y - S / 2), (X + S / 2, Y + S / 2), (X - S / 2, Y + S / 2)], fill=c)
        elif kind == 1:
            pts = [(X + i * S / 6, Y + (S / 5 if i % 2 else -S / 5)) for i in range(7)]; dd.line(pts, fill=c, width=int(max(3, S / 7)), joint='curve')
        elif kind == 2:
            for i in range(3):
                for j in range(2): dd.ellipse([X + i * S / 3 - S / 12, Y + j * S / 3 - S / 12, X + i * S / 3 + S / 12, Y + j * S / 3 + S / 12], fill=c)
        elif kind == 3: dd.pieslice([X - S / 2, Y - S / 2, X + S / 2, Y + S / 2], 180, 360, fill=c)
        elif kind == 4:
            for i in range(3): dd.line([X - S / 2 + i * S / 3, Y + S / 3, X + i * S / 3, Y - S / 3, X + S / 3 + i * S / 3, Y + S / 3], fill=c, width=int(max(3, S / 9)))
        else: dd.ellipse([X - S / 2, Y - S / 2, X + S / 2, Y + S / 2], outline=c, width=int(max(3, S / 8)))
        placed += 1

def build_memphis(art, m, st, pal, plan, n, seed):
    """80s geometric sleeve: pale ground scattered with Memphis shapes in the art's palette, picture window with a hard offset shadow, heavy title block, spine continues the pattern"""
    import random
    r = random.Random(seed * 113 + 47); rng = np.random.default_rng(seed + 211); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]
    BGc = r.choice([(244, 238, 224), (250, 246, 236), (238, 244, 246), (28, 28, 34)]); dark = lum(BGc) < .2; INK = (240, 234, 220) if dark else (24, 22, 30)
    base = [hsv_to_rgb((hsv_hue(pal['raw_accent']) + o) % 360, .72, .95) for o in (0, 55, 150, 210, 290)]; cols = r.sample(base, 4) if len(base) >= 4 else base
    ink = paper_ground(n, BGc, .06) if not dark else Image.new('RGB', (W, H), BGc); FX0 = CN.GEO.face_x0; wx, wy, ww, wh = FX0 + 22, 132, 440, 584
    put(ink, ss_layer(lambda dd, k: memphis_shapes(dd, k, rng, cols, [(wx - 20, wy - 20, wx + ww + 26, wy + wh + 26), (FX0 + 10, 20, W - 10, 130), (FX0 + 10, 706, W - 10, 800), (FX0 + 10, 786, W - 10, 892)], 24)))
    d = ImageDraw.Draw(ink); sx_, sy_ = r.choice([(14, 14), (-14, 14), (14, -14)]); sc = cols[0]
    d.rectangle([wx + sx_ - (0 if sx_ > 0 else 0), wy + sy_, wx + ww + sx_, wy + wh + sy_], fill=sc); d.rectangle([wx - 5, wy - 5, wx + ww + 5, wy + wh + 5], fill=INK)
    paste_arr(ink, window_art(art, ww, wh, n, seed), wx, wy); LAYOUT['box'] = (wx, wy, wx + ww, wy + wh)
    if ASSETS.get('_lt') and logo is not None: put_logo(ink, LG.spine_ready(LG.fit(logo, W - FX0 - 40, 96), lum(BGc), INK), FX0 + (W - FX0) / 2, 76, shadow=0)
    else:
        ls, f = wrap2(m.title.upper(), 'mont9', W - FX0 - 50, 62, 26, 0)
        if len(ls) > 1 and f.size > 44: ls, f = wrap2(m.title.upper(), 'mont9', W - FX0 - 50, 44, 22, 0)      # two lines must clear the picture window (top 132)
        lh = int(f.size * .98)
        for i, l in enumerate(ls[:2]): spaced(d, (FX0 + (W - FX0) / 2, 62 + i * lh - (len(ls[:2]) - 1) * lh / 2 + 14), l, f, INK, 0, 'm')
    d.rectangle([FX0 + 40, 726, W - 40, 732], fill=cols[1]); s_, f2 = tagline(m, 400, 24, 14); spaced(d, (FX0 + (W - FX0) / 2, 764), tagtxt(m, s_, font('mont5', 18), 420, 3), font('mont5', 18), INK, 3, 'm')
    ct, fc = credit(m, 420, 13, 9, 2); spaced(d, (FX0 + (W - FX0) / 2, 862), ell(ct, fc, 420, 2), fc, tuple(int(c * (1.0 if dark else .6)) for c in INK), 2, 'm')
    code_chip(d, (FX0 + 40, 800), vhs_code(m), 'mont9', 22, BGc, INK, pad=(14, 6), rad=0)
    d.rectangle([0, 0, 119, H], fill=BGc); put(ink, ss_layer(lambda dd, k: memphis_shapes(dd, k, np.random.default_rng(seed + 5), cols, [], 0))) if False else None
    sp = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp); rr_ = np.random.default_rng(seed + 9)
    for _ in range(9):
        x = rr_.uniform(14, 100); y = rr_.uniform(20, 880)
        if 150 < y < 700 and 36 < x < 84: continue
        sd.polygon([(x, y - 9), (x + 9, y + 9), (x - 9, y + 9)], fill=tuple(cols[int(rr_.integers(0, 4))]) + (255,)) if rr_.random() < .5 else sd.ellipse([x - 7, y - 7, x + 7, y + 7], fill=tuple(cols[int(rr_.integers(0, 4))]) + (255,))
    ink.paste(sp.convert('RGB'), (0, 0), sp.split()[3]); d = ImageDraw.Draw(ink); d.rectangle([119, 0, 122, H], fill=INK)
    vspine_text(ink, m.title.upper(), 'mont9', 60, 22, INK, 60, 440, 560); LAYOUT['vhs_rect'] = (14, 806, 106, 868); d.rectangle([14, 806, 106, 868], outline=INK, width=3); d.text((60, 837), 'VHS', font=font('mont9', 30), fill=INK, anchor='mm'); return ink
