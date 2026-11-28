"""Family "euro": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, spaced, swidth, fit_font
from engine.focus import focus_prot, note_map, reg
from engine.art_look import ink_treat
from engine.parts import vspine_text

def build_euro(art, m, st, pal, plan, n, seed):
    """euro minimal: bare paper, one hairline, one accent square, generous margin, spaced small caps"""
    DK = (34, 32, 34); ac = tuple(int(c * .85) for c in pal['raw_accent']); ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink)
    d.line([108, 0, 108, H], fill=DK, width=1)
    vspine_text(ink, m.title, 'med', 40, 20, DK, 56, 450, 600, 8)
    d.rectangle([44, 40, 68, 64], fill=ac); LAYOUT['vhs_rect'] = (26, 80, 86, 118); spaced(d, (56, 96), 'VHS', font('semi', 16), DK, 3, 'm'); spaced(d, (56, 868), str(m.year), font('med', 15), DK, 2, 'm')
    aw = 428; a = art.convert('RGB').resize((aw, round(aw * art.height / art.width)), Image.LANCZOS); a = a.crop((0, 0, aw, min(a.height, 650))); note_map('fit', aw / a.height, focus_prot(art), s=aw / art.width, ty=0, sw=aw)               # round 12 (owner): the picture was 392 wide with a lot of paper left: bigger, still with a margin all round; the room that is left goes to the title
    A = ink_treat(np.asarray(a, np.float32) / 255, n); ax, ay = 148, 80; ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (ax, ay)); by = ay + A.shape[0] + 26
    yw_ = swidth(str(m.year), font('med', 15), 3); ft_, _ = fit_font('semi', m.title.upper(), aw - yw_ - 28, 30, 18, 4); room_ = 836 - (by + 22 + ft_.size)                                    # the title takes the room the picture left: as big as it can be on one line
    d.line([ax, by, ax + aw, by], fill=DK, width=1); spaced(d, (ax, by + 22 + ft_.size * .5), m.title.upper(), ft_, DK, 4, 'lm'); spaced(d, (ax + aw - yw_, by + 22 + ft_.size * .5), str(m.year), font('med', 15), DK, 3, 'lm')
    spaced(d, (ax, by + 30 + ft_.size * 1.5), ' / '.join(t.upper() for t in m.tags[:3]), font('med', 14), (100, 98, 100), 3); spaced(d, (ax + aw / 2, 40), 'VIDEO CASSETTE   NTSC   HI-FI STEREO', font('med', 12), (100, 98, 100), 3, 'm')
    d.rectangle([ax, 856, ax + 18, 874], fill=ac); spaced(d, (ax + 30, 865), m.dev.upper(), font('med', 13), DK, 3); reg('text', (ax, 856, ax + 30 + swidth(m.dev.upper(), font('med', 13), 3), 874))
    LAYOUT['box'] = (ax, ay, ax + aw, ay + A.shape[0]); return ink
