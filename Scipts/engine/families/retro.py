"""Family "retro": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, spaced, swidth, fit_font
from engine.focus import focus_prot, note_map
from engine.art_look import ink_treat
from engine.parts import tags_fit, vspine_text

def build_retro(art, m, st, pal, plan, n, seed):
    """retrowave: violet-black card, neon double frame, sun-stripe spine, perspective grid floor + skewed Michroma title"""
    BG = (16, 10, 30); MG = (255, 64, 170); CY = (60, 230, 240); ink = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(ink)
    for y in range(0, 330, 22):       # sunset bars on the spine
        t = y / 330; d.rectangle([0, 40 + y, 110, 40 + y + max(2, int(14 * (1 - t) + 2))], fill=(int(255 * (1 - t) + 90 * t), int(150 * (1 - t) + 30 * t), int(60 * (1 - t) + 160 * t)))
    d.rectangle([111, 0, 114, H], fill=(60, 30, 100)); vspine_text(ink, m.title, 'mich', 36, 14, CY, 58, 560, 470, 2)
    spaced(d, (58, 872), str(m.year), font('mich', 13), MG, 1, 'm'); LAYOUT['vhs_rect'] = (24, 9, 92, 46); spaced(d, (58, 18), 'VHS', font('mich', 14), MG, 2, 'm')
    aw = 444; a = art.convert('RGB').resize((aw, round(aw * art.height / art.width)), Image.LANCZOS); a = a.crop((0, 0, aw, min(a.height, 668))); note_map('fit', aw / a.height, focus_prot(art), s=aw / art.width, ty=0, sw=aw)
    A = ink_treat(np.asarray(a, np.float32) / 255, n); ax, ay = 138, 36
    for k, c in ((7, MG), (3, CY)): d.rectangle([ax - k - 2, ay - k - 2, ax + aw + k + 1, ay + A.shape[0] + k + 1], outline=c, width=2)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); gy = ay + A.shape[0] + 24; hz = gy
    for i in range(1, 9): y = hz + int((894 - hz) * (i / 8) ** 1.7); d.line([126, y, 594, y], fill=(150, 30, 120), width=1)
    for i in range(-10, 11): d.line([360 + i * 12, hz, 360 + i * 56, 894], fill=(150, 30, 120), width=1)
    t = m.title.upper(); f, _ = fit_font('mich', t, 410, 40, 16, 2); tw = int(swidth(t, f, 2)) + 40
    L = Image.new('RGBA', (tw, f.size + 30), (0, 0, 0, 0)); ld = ImageDraw.Draw(L); spaced(ld, (20 + 3, 15 + f.size / 2 + 2), t, f, MG + (255,), 2); spaced(ld, (20, 15 + f.size / 2), t, f, CY + (255,), 2)
    L = L.transform(L.size, Image.AFFINE, (1, .28, -L.height * .14, 0, 1, 0), Image.BICUBIC); ink.paste(L, (int(362 - L.width / 2), int(hz + 16)), L)
    fm = font('mich', 13); s = tags_fit(m, fm, 380, 3, ' / '); spaced(d, (362, 866), s, fm, CY, 3, 'm')
    LAYOUT['box'] = (ax, ay, ax + aw, ay + A.shape[0]); return ink
