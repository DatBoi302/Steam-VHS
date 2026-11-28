"""Family "gigposter": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np
import constraints as CN
from engine.state import ART_FX, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, contrast, spaced, swidth, hue_stats
from engine.focus import PRINT
from engine.art_look import gen_ramp
from engine.parts import catno, credit, tagtxt, tagline, wrap2, barcode, paste_arr, vspine_text, window_art, MOOD_FONTS, mood_of, paper_ground

def build_gigposter(art, m, st, pal, plan, n, seed):
    """screenprint gig poster: the picture is graded INTO the poster's two or three spot inks (ART_FX ramp, same as the print), printed on the stock those inks leave; huge condensed title in the dark ink with a misregistered spot-colour shadow, small-caps details, a ticket-stub foot. Spine = dark-ink slab"""
    import random
    r = random.Random(seed * 173 + 29); ramp = ART_FX.get('ramp') or gen_ramp(hue_stats(art)[0], r); c0, c1, c2 = [tuple(int(v_) for v_ in c) for c in ramp]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    paper = tuple(int(v_) for v_ in (np.array(c2, np.float32) * .93 + np.array([246, 240, 226], np.float32) * .07)); INK = c0; SPOT = c1 if contrast(c1, paper) >= 2.6 else tuple(int(v_ * .7) for v_ in c1)
    ink = paper_ground(n, paper, .12); d = ImageDraw.Draw(ink); fsub, fbig = MOOD_FONTS[mood_of(m)]
    ls, f = wrap2(m.title.upper(), 'bebas', FW - 36, 124, 44, 2); lh = int(f.size * .93); blk = lh * len(ls)
    # header strip
    d.line([FX0 + 14, 22, W - 14, 22], fill=INK, width=2); d.line([FX0 + 14, 27, W - 14, 27], fill=INK, width=1); spaced(d, (FX0 + 16, 46), 'VHS  PRESENTS', font('semi', 15), INK, 4)
    yr = str(m.year or ''); fy = font('bebas', 22); spaced(d, (W - 16 - swidth(yr, fy, 3), 46), yr, fy, SPOT, 3, 'l')
    wy = 60; wh = min(560, 676 - blk); ww = FW - 28; wx = FX0 + 14
    A = window_art(art, ww, wh, n, seed); d.rectangle([wx - 5, wy - 5, wx + ww + 4, wy + wh + 4], fill=INK); paste_arr(ink, A, wx, wy); d = ImageDraw.Draw(ink); LAYOUT['box'] = (wx + 6, wy + 6, wx + ww - 6, wy + wh - 6)
    ty = wy + wh + 22
    for i, l in enumerate(ls):
        yy_ = ty + lh * i + lh // 2
        spaced(d, (cx + 4, yy_ + 4), l, f, SPOT, 2, 'm'); spaced(d, (cx, yy_), l, f, INK, 2, 'm')
    y2 = ty + blk + 14; s_, _ = tagline(m, FW - 40, 26, 15); ft = font('semi', 16); d.line([FX0 + 14, y2 - 8, W - 14, y2 - 8], fill=INK, width=2)
    spaced(d, (cx, y2 + 14), tagtxt(m, s_, ft, FW - 40, 4), ft, SPOT if contrast(SPOT, paper) >= 3 else INK, 4, 'm')
    ct, f3 = credit(m, FW - 40, 14, 9, 2); spaced(d, (cx, y2 + 40), ct, f3, INK, 2, 'm')
    sy = 836                                                                                                 # ticket stub
    d.rectangle([FX0 + 14, sy, W - 14, 880], outline=INK, width=2); d.line([FX0 + 150, sy, FX0 + 150, 880], fill=INK, width=1)
    spaced(d, (FX0 + 82, sy + 16), 'ADMIT', font('bebas', 22), INK, 3, 'm'); spaced(d, (FX0 + 82, sy + 33), 'ONE', font('bebas', 16), SPOT, 5, 'm'); spaced(d, (FX0 + 164, sy + 12), 'ALL AGES  ·  ' + catno(m), font('semi', 12), INK, 3)
    barcode(d, FX0 + 164, sy + 26, W - 14 - 12 - (FX0 + 164), 14, INK, zlib.crc32(m.title.encode()))
    # spine: dark-ink slab, spot rule, light type
    d.rectangle([0, 0, 115, H], fill=INK); d.rectangle([108, 0, 115, H], fill=SPOT)
    for i in range(3): d.rectangle([14, 26 + i * 12, 94, 31 + i * 12], fill=SPOT if i != 1 else paper)
    PRINT.add('plate', (14, 24, 94, 62), panel='spine', tags=('flush', 'bleed'))                                   # round 8 (owner: the Steam mark overlapped the baked-in bars): the three rules are a registered print, so spine marks keep clear of them
    vspine_text(ink, m.title.upper(), 'bebas', 92, 36, paper, 56, 440, 560, 3); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (20, 748, 96, 790); d.rounded_rectangle([20, 748, 96, 790], 4, outline=paper, width=3); d.text((58, 769), 'VHS', font=font('bebas', 30), fill=paper, anchor='mm'); spaced(d, (58, 826), str(m.year or ''), font('bebas', 26), paper, 2, 'm'); spaced(d, (58, 868), 'SCREENPRINT', font('med', 10), SPOT, 2, 'm')
    return ink
