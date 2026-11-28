"""Family "brandblock": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced
from engine.parts import (
    put_logo, catno, credit, tagline, wrap2, ss_layer, put, paste_arr, ell, vhs_code, vspine_text, window_art, code_chip, rec_mins, rec_table, hq_chip,
    MOOD_FONTS, mood_of)

def build_brandblock(art, m, st, pal, plan, n, seed):
    """tape-brand colour block (Kodak yellow/black, Agfa red/white, BASF blue/white, TDK black/rainbow): one loud colour ground, diagonal second-colour wedge, heavy title, picture window, HQ + recording table"""
    import random
    r = random.Random(seed * 127 + 53); fsub, fbig = MOOD_FONTS[mood_of(m)]; logo = ASSETS.get('logo')
    A_, B_ = ((tuple(st.accent), (16, 16, 18)) if isinstance(st.accent[0], (int, float)) else st.accent) if st.accent else r.choice([((250, 202, 20), (16, 16, 18)), ((200, 30, 38), (246, 244, 238)), ((20, 70, 168), (246, 244, 238)), ((16, 16, 18), (250, 202, 20)), ((244, 244, 238), (200, 30, 38)), ((12, 120, 84), (246, 244, 238))]) if not st.accent else (st.accent, (16, 16, 18))
    ink = Image.new('RGB', (W, H), A_); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    put(ink, ss_layer(lambda dd, k: dd.polygon([(FX0 * k, 640 * k), (W * k, 470 * k), (W * k, H * k), (FX0 * k, H * k)], fill=B_ + (255,))))
    for i, off in enumerate((26, 52)): put(ink, ss_layer(lambda dd, k, off=off: dd.polygon([(FX0 * k, (640 - off) * k), (W * k, (470 - off) * k), (W * k, (462 - off) * k), (FX0 * k, (632 - off) * k)], fill=B_ + (255,))))
    d = ImageDraw.Draw(ink); tt = B_ if lum(A_) > .3 else (250, 248, 240); tt = (16, 16, 18) if lum(A_) > .3 else (250, 248, 240)
    if ASSETS.get('_lt') and logo is not None: put_logo(ink, LG.spine_ready(LG.fit(logo, FW - 50, 110), lum(A_), tt), FX0 + FW / 2, 76, shadow=0)
    else:
        ls, f = wrap2(m.title.upper(), 'osw', FW - 50, 72, 30, 1); lh = int(f.size * 1.0)
        for i, l in enumerate(ls[:2]): spaced(d, (FX0 + 26, 44 + i * lh + f.size // 2), l, f, tt, 1)
    wx, wy, ww, wh = FX0 + 18, 150, 286, 560; d.rectangle([wx - 6, wy - 6, wx + ww + 6, wy + wh + 6], fill=B_); paste_arr(ink, window_art(art, ww, wh, n, seed), wx, wy); LAYOUT['box'] = (wx, wy, wx + ww, wy + wh)
    hq = (B_ if lum(A_) > .3 else A_); hq_chip(d, W - 106, 160, tt, A_, 86, 44); s_, _ = tagline(m, 240, 22, 13); xs = W - 20
    for i, t in enumerate([x for x in (s_.replace('//', '\u00b7').split(' \u00b7 ') if '\u00b7' in s_.replace('//', '\u00b7') else s_.split(' // '))[:4]]): d.text((xs, 232 + i * 24), ell(t.upper(), font('mont7', 14), 150, 0), font=font('mont7', 14), fill=tt, anchor='rm')
    rec_table(d, W - 20 - 150, 372, 150, rec_mins(m), tt, A_, 'grid', title=True, fk='mont7')
    wtxt = (250, 248, 240) if lum(B_) < .3 else (16, 16, 18); ct, fc = credit(m, 330, 14, 9, 2); spaced(d, (FX0 + 26, 778), ell(ct, fc, 330, 2), fc, wtxt, 2); spaced(d, (FX0 + 26, 826), 'HIGH GRADE  VIDEO CASSETTE', font('mont9', 15), wtxt, 2)
    code_chip(d, (W - 122, 812), vhs_code(m), 'mont9', 22, B_, wtxt, pad=(10, 5), rad=0)
    d.rectangle([0, 0, 119, H], fill=B_); d.rectangle([119, 0, 122, H], fill=A_); vspine_text(ink, m.title.upper(), 'osw', 74, 24, A_, 60, 440, 640, 1)
    LAYOUT['vhs_rect'] = (14, 18, 106, 70); d.rectangle([14, 18, 106, 70], outline=A_, width=3); d.text((60, 44), 'VHS', font=font('black', 28), fill=A_, anchor='mm'); spaced(d, (60, 800), str(m.year), font('mont9', 22), A_, 1, 'm'); spaced(d, (60, 836), catno(m), font('mont5', 12), A_, 1, 'm'); return ink
