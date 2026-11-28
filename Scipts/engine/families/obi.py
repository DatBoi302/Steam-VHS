"""Family "obi": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np
from PIL import Image
from engine.state import FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, spaced, fit_font, hsv_to_rgb
from engine.parts import vtext, initials, credit, tagline, barcode, fit_extend, vspine_text

def build_obi(art, m, st, pal, plan, n, seed):
    """obi: card, a coloured obi band carrying the title (vertical on the left or right, or a horizontal band across the top), art beside / under it, caption band underneath. Colour, side, card stock and seal are drawn per game"""
    import random as _r; r = _r.Random(seed * 53 + 9); orient = r.choices(['left', 'right', 'top'], [.42, .28, .30])[0]
    OBI = [hsv_to_rgb(8, .82, .74), hsv_to_rgb(8, .82, .74), tuple(int(c * .62) for c in pal['raw_accent']), (28, 44, 92), (24, 70, 58), (36, 34, 36), (150, 30, 52)][r.randrange(7)]
    bt = m.title
    if FOCUS.get('title'): bt = (m.dev or m.publisher or ' · '.join(m.tags[:2]) or str(m.year)).upper()                          # the picture already prints the title: the obi band carries the studio instead (no second / third 'OBLIVION')
    CARD = r.choice([(255, 255, 255), (250, 246, 236), (240, 238, 232)]); seal = r.choice(['ring', 'ring', 'hanko', 'none']); DK = (30, 28, 28); TXT = (250, 244, 232)
    ink = Image.new('RGB', (W, H), CARD); d = ImageDraw.Draw(ink); d.line([112, 0, 112, H], fill=DK, width=2)
    vspine_text(ink, m.title, 'bebas', 80, 28, DK, 56, 440, 560, 3)
    d.rectangle([30, 28, 84, 82], fill=OBI); d.text((57, 55), initials(m.title), font=font('black', 24), fill=TXT, anchor='mm'); LAYOUT['vhs_rect'] = (26, 96, 88, 134); spaced(d, (57, 112), 'VHS', font('semi', 16), DK, 3, 'm')
    spaced(d, (57, 856), str(m.year), font('bebas', 26), DK, 2, 'm'); spaced(d, (57, 880), 'HI-FI STEREO', font('med', 9), DK, 1, 'm')
    def mark(cx, cy):
        if seal == 'ring': d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], outline=TXT, width=2)
        elif seal == 'hanko': d.rectangle([cx - 13, cy - 13, cx + 13, cy + 13], fill=(196, 40, 36)); d.text((cx, cy), initials(m.title)[:1], font=font('black', 18), fill=TXT, anchor='mm')
    if orient == 'top':
        d.rectangle([122, 12, 594, 96], fill=OBI); d.line([122, 102, 594, 102], fill=OBI, width=2); f, _ = fit_font('bebas', bt, 400, 62, 26, 5); spaced(d, (370, 54), bt, f, TXT, 5, 'm'); mark(150, 54)
        A = fit_extend(art, 472, 620, n, seed); ax, ay = 122, 114; ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); ah = A.shape[0]; aw = 472; by = ay + ah + 22
    else:
        ox = 122 if orient == 'left' else 540; d.rectangle([ox, 0, ox + 54, H], fill=OBI); d.line([ox + 60 if orient == 'left' else ox - 6, 0, ox + 60 if orient == 'left' else ox - 6, H], fill=OBI, width=2)
        f, _ = fit_font('bebas', bt, 520, 52, 22, 5); vtext(ink, bt, f, TXT, ox + 27, 400, True, 5); mark(ox + 27, 53)
        aw = 404; ax = 190 if orient == 'left' else 126; ay = 12; A = fit_extend(art, aw, 730, n, seed, .55 if art.height * aw / art.width < 470 else None); ah = A.shape[0]                     # short art (wide / cropped key art): invent a bit more picture ...
        ay += max(0, (730 - ah - 118) * .42)                                                                                                       # ... and centre what is left, so the empty paper is not all at the foot
        ay = int(ay); ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); by = ay + ah + 22
    x1 = ax + aw; cx = (ax + x1) // 2
    d.line([ax, by, x1, by], fill=DK, width=2); d.line([ax, by + 5, x1, by + 5], fill=DK, width=1)
    s_, f2 = tagline(m, aw - 24, 30, 16); spaced(d, (cx, by + 38), s_, f2, DK, 3, "m"); ct, f3 = credit(m, aw - 24, 13, 9, 3); spaced(d, (cx, by + 66), ct, f3, (96, 92, 90), 3, 'm')
    barcode(d, x1 - 120, by + 80, 120, 26, DK, zlib.crc32(m.title.encode())); LAYOUT['box'] = (ax, ay, x1, ay + ah)
    if 850 - (by + 112) >= 100: LAYOUT['box'] = (ax, ay, x1, 858)                                                   # a big empty foot under the caption: the bottom stickers (rating, emblem) sit down there, not on the picture
    return ink
