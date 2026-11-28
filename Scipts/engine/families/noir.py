"""Family "noir": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font
from engine.focus import PRINT, stamp
from engine.parts import put_logo, ss_layer, put, paste_arr, vspine_text, MOOD_FONTS, mood_of, studio_mark, title_logo, make_emblem, front_art

# ---------------------------------------------------------------- noir (Portal 2 reference), sleeve (numeral / fan / ring from real tape sleeves), rounded rental windows
def light_leak(ink, x0, x1, col, strength=.8, seed=0):
    """warm vertical light leak along the spine seam (as on printed black sleeves): additive gradient fading out to the right, soft vertical variation"""
    a = np.asarray(ink, np.float32); gx = np.clip(1 - (np.arange(W)[None, :, None] - x0) / (x1 - x0), 0, 1) ** 1.8; vy = (.78 + .22 * np.sin(np.linspace(0, 6.3, H) + seed))[:, None, None]
    glow = np.array(col, np.float32)[None, None, :] * gx * vy * strength; msk = (np.arange(W)[None, :, None] >= x0).astype(np.float32); a = a + glow * msk
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def build_noir(art, m, st, pal, plan, n, seed):
    """minimal black sleeve: key art full bleed (or the capsule), warm light leak at the spine seam, big logo bottom-left, plain black spine with a vertical logo + a tiny circular mark"""
    import random
    r = random.Random(seed * 83 + 29); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0
    A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, H, fbig)
    A = np.asarray(A, np.float32); A = A * (.86 + .14 * np.linspace(1, .55, H)[:, None, None])           # darker toward the foot
    ink = Image.new('RGB', (W, H), (8, 8, 9)); paste_arr(ink, A, FX0, 0)
    leak = r.choice([(255, 196, 96), (255, 150, 70), (255, 226, 150), tuple(int(c) for c in np.clip(np.array(pal['raw_accent']) * 1.2 + 40, 0, 255))])
    ink = light_leak(ink, FX0, FX0 + r.choice([70, 110, 150]), leak, r.choice([.55, .8, 1.0]), seed)
    d = ImageDraw.Draw(ink)
    if lg is None and not (FOCUS.get('title') and FOCUS.get('art') is art and not use_lg): lg = title_logo(m.title, fbig, FW - 70, 150)      # a capsule that already shows its title IS the title: no typeset second one under it (Prototype)
    side = r.choice(['l', 'l', 'r'])
    if lg is not None:
        lgf = LG.fit(lg, FW - 70, 150 if lg.width / lg.height > 2.2 else 190); lgf = LG.prepare(lgf, .12, 'auto', (244, 238, 220)); cx_ = (FX0 + 36 + lgf.width / 2) if side == 'l' else (W - 36 - lgf.width / 2)
        put_logo(ink, lgf, cx_, H - 60 - lgf.height / 2, shadow=.7, blur=6, off=(2, 4))
    d.rectangle([0, 0, 119, H], fill=(9, 9, 10)); d.rectangle([119, 0, 122, H], fill=(3, 3, 4)); d = ImageDraw.Draw(ink)
    TXC = (238, 232, 218)
    if logo is not None:
        sl, rot = LG.fit_spine(logo, 540, 84); sl = LG.spine_ready(sl, .05, TXC); stamp(ink, sl.convert('RGB'), (int(58 - sl.width / 2), int(358 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')       # centred on the spine (58 like the studio mark / emblem / VHS box), not parked at 46
    else: vspine_text(ink, m.title, fbig, 70, 26, TXC, 58, 358, 540)
    if PRINT.once('studio'): sm_ = studio_mark(m, TXC, 92, 40, .06); stamp(ink, sm_.convert('RGB'), (int(58 - sm_.width / 2), 22), 'studio mark', sm_.split()[3], panel='spine')
    em = make_emblem(art, m, st.emblem_src or 'auto', 44); ink.paste(em.convert('RGB'), (36, 768), em.split()[3]); LAYOUT.setdefault('emb', []).append(((36, 768)[0], (36, 768)[1], (36, 768)[0] + em.width, (36, 768)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([34 * k, 766 * k, 82 * k, 814 * k], outline=TXC + (255,), width=int(2 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (16, 836, 100, 878); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([16 * k, 836 * k, 100 * k, 878 * k], 6 * k, outline=TXC + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink); d.text((58, 858), 'VHS', font=font('bebas', 30), fill=TXC, anchor='mm')
    LAYOUT['box'] = (FX0 + 12, 12, W - 12, H - 220); return ink
