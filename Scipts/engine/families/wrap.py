"""Family "wrap": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import re, zlib
import numpy as np, cv2
from PIL import Image
import extend_lab as XL
import constraints as CN
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import swidth, fit_font
from engine.focus import stamp
from engine.art_look import window_gmask, ink_treat
from engine.parts import initials, wide_art, is_wide, fit_extend_raw, text_shadow, frosted_spine
from engine.labels import emblem, EMBLEMS

def build_wrap(art, m, st, pal, plan, n, seed):
    """unified wrap (Dark Souls III After): the picture runs across the spine. overlay = art at full 600x900 scale, spine is a frosted blur of its own left edge
    (loses ~120px of art). extend = art scaled to the front panel and the picture is INVENTED leftwards under the spine (nothing lost, art ~20% smaller)."""
    if is_wide(art): art = Image.fromarray((np.clip(wide_art(art, W, H, n, seed), 0, 1) * 255).astype(np.uint8))      # a wide source (un-letterboxed header) becomes a full 2:3 picture first
    SPW = CN.GEO.spine_w; sal = np.asarray(art.convert('L').resize((60, 90)), np.float32); gx = cv2.GaussianBlur(np.abs(cv2.Sobel(sal, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(sal, cv2.CV_32F, 0, 1)), (0, 0), 2)
    left_share = float(gx[:, :12].sum() / (gx.sum() + 1e-6)); mode = st.wrap_mode or 'extend'          # overlay hides the left 120px of the picture: only on request (no reliable way to know a title / subject is not under it)
    if mode == 'overlay':
        full = ink_treat(fit_extend_raw(art, W, H, seed), n)
        spine = frosted_spine(full[:, :SPW + 40], 16, target=st.spine_tone)[:, :SPW]
    else:
        front = fit_extend_raw(art, W - SPW, H, seed); left = XL.extend_side(front, SPW, seed + 5, 'left', 'auto'); full = ink_treat(np.concatenate([left, front], 1), n, gm=window_gmask(W - SPW, H), gm_pad=SPW)
        spine = frosted_spine(full[:, :SPW], 4, target=st.spine_tone)
    full = full.copy(); full[:, :SPW] = spine
    ink = Image.fromarray((np.clip(full, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    d.line([SPW - 1, 0, SPW - 1, H], fill=(14, 12, 10), width=2); d.line([SPW + 1, 0, SPW + 1, H], fill=(236, 230, 214), width=1)             # spine edge: dark seam + lit lip
    WH = (246, 242, 232); serif = st.serif if st.serif is not None else (zlib.crc32(m.title.encode()) % 2 == 0)
    pub = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', m.publisher or m.dev).upper().split(); half = (len(pub) + 1) // 2; lines = [' '.join(pub[:half]), ' '.join(pub[half:])] if len(pub) > 1 else [pub[0] if pub else '']
    fp, _ = fit_font('bebas', max(lines, key=len), CN.GEO.spine_label_w, 22, 11, 1)
    for i, ln in enumerate(l for l in lines if l): text_shadow(ink, (13 + swidth(ln, fp, 1) / 2, 26 + i * (fp.size + 2)), ln, fp, WH, blur_r=2, sp=1)
    key = 'serif' if serif else 'bebas'; ft, _ = fit_font(key, m.title, 600, 62 if serif else 84, 22); cx = 44 if m.subtitle else 58
    text_shadow(ink, (cx, 430), m.title, ft, WH, vertical=True, blur_r=4, off=(2, 1), alpha=.6)
    if m.subtitle: fs, _ = fit_font('med', m.subtitle, 380, 17, 10, 3); text_shadow(ink, (88, 430), m.subtitle, fs, WH, vertical=True, blur_r=2, sp=3)
    e = emblem(m.emblem or EMBLEMS[zlib.crc32((m.dev or m.title).encode()) % len(EMBLEMS)], initials(m.dev or m.title), WH, 64); stamp(ink, e, (58 - 32, 832), 'emblem', e, panel='spine')
    LAYOUT['box'] = (126, 8, 594, 892); return ink
