"""Family "tsrposter": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
from PIL import Image
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, spaced, fit_font
from engine.focus import _po
from engine.parts import credit, wrap2, ss_layer, put, paste_arr, ell, vspine_text, window_art, rec_mins, MOOD_FONTS, mood_of, make_emblem, paper_ground

# ---------------------------------------------------------------- tsrposter (No Man's Sky / Bokura references): rental-sleeve language around a rounded poster window
def build_tsrposter(art, m, st, pal, plan, n, seed):
    """cream or kraft sleeve, red VHS VIDEOCASSETTE header strip, a rounded poster window with a double red border, heavy title banner + caption, red RENTAL band with a round badge; spine = red/cream blocks with a vertical title"""
    import random
    r = random.Random(seed * 101 + 43); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]; scheme = _po(st.ground, r.choice(['cream', 'kraft', 'white']), ('cream', 'kraft', 'white'))
    BG = {'cream': (236, 222, 186), 'kraft': (206, 170, 118), 'white': (240, 236, 224)}[scheme]; RED = (180, 44, 38); DK = (44, 30, 24); FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = paper_ground(n, BG, .14); d = ImageDraw.Draw(ink); rr = r.choice([26, 40, 54]); spine_light = scheme == 'white' or r.random() < .35
    # header strip
    d.rectangle([FX0 + 10, 12, W - 10, 52], fill=RED); d.text((FX0 + 24, 33), 'VHS', font=font('black', 22), fill=(250, 240, 222), anchor='lm'); spaced(d, (FX0 + 92, 33), 'VIDEOCASSETTE', font('semi', 14), (250, 240, 222), 2)
    d.text((W - 24, 33), 'Rental', font=font('black', 20), fill=(250, 240, 222), anchor='rm')
    # rounded poster window with double border
    wx, wy, ww, wh = FX0 + 18, 70, FW - 36, 600; A = window_art(art, ww, wh, n, seed)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 14) * k, (wy - 14) * k, (wx + ww + 14) * k, (wy + wh + 14) * k], (rr + 14) * k, outline=RED + (255,), width=int(6 * k), fill=(240, 232, 208, 255))))
    mk = Image.new('L', (ww * 3, wh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, ww * 3 - 1, wh * 3 - 1], rr * 3, fill=255); mk = mk.resize((ww, wh), Image.LANCZOS); paste_arr(ink, A, wx, wy, mk)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 4) * k, (wy - 4) * k, (wx + ww + 4) * k, (wy + wh + 4) * k], (rr + 4) * k, outline=RED + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    # title banner + caption
    ty = wy + wh + 46; ls, f = wrap2(m.title.upper(), 'osw', FW - 40, 50, 26, 1); lh = int(f.size * 1.0)
    for i, l in enumerate(ls[:2]): spaced(d, (FX0 + FW / 2, ty + i * lh), l, f, DK, 1, 'm')
    cy = ty + (min(len(ls), 2) - 1) * lh + int(f.size * .62) + 14; cap = (m.slogan or ' / '.join(t for t in m.tags[:3])).upper(); fc, _ = fit_font('type', cap, FW - 50, 15, 9, 1); spaced(d, (FX0 + FW / 2, cy), cap, fc, DK, 1, 'm')
    ct, f3 = credit(m, FW - 50, 13, 9, 2); spaced(d, (FX0 + FW / 2, cy + 22), ell(ct, f3, FW - 50, 2), f3, tuple(int(c * 1.5) for c in DK), 2, 'm')
    # bottom band with round badge
    d.rectangle([FX0 + 10, 826, W - 10, 884], fill=RED); d.text((FX0 + 28, 855), 'Rental', font=font('black', 30), fill=(250, 240, 222), anchor='lm')
    bx = W - 70; put(ink, ss_layer(lambda dd, k: (dd.ellipse([(bx - 30) * k, 828 * k, (bx + 30) * k, 888 * k], fill=(240, 232, 208, 255), outline=DK + (255,), width=int(2.4 * k))))); d = ImageDraw.Draw(ink)
    d.text((bx, 850), str(rec_mins(m)), font=font('black', 22), fill=DK, anchor='mm'); d.text((bx, 870), 'MIN', font=font('semi', 11), fill=DK, anchor='mm')
    # spine
    sbg = (244, 240, 230) if spine_light else RED; stx = DK if spine_light else (250, 240, 222); d.rectangle([0, 0, 119, H], fill=sbg); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .7) for c in sbg))
    if spine_light:
        em = make_emblem(art, m, st.emblem_src or 'auto', 50); ink.paste(em.convert('RGB'), (35, 22), em.split()[3]); LAYOUT.setdefault('emb', []).append(((35, 22)[0], (35, 22)[1], (35, 22)[0] + em.width, (35, 22)[1] + em.height)); d = ImageDraw.Draw(ink); top_y = 100
    else:
        d.rectangle([12, 18, 108, 84], fill=DK); spaced(d, (60, 36), 'TSR', font('black', 24), (250, 240, 222), 2, 'm'); spaced(d, (60, 64), 'VHS', font('black', 26), (250, 240, 222), 2, 'm'); top_y = 100
    vspine_text(ink, m.title.upper(), 'osw', 74, 24, stx, 60, (top_y + 700) / 2, 700 - top_y, 1)
    d = ImageDraw.Draw(ink)
    if spine_light: spaced(d, (60, 736), 'Hi-Fi', font('black', 22), DK, 0, 'm'); spaced(d, (60, 760), 'STEREO', font('black', 18), DK, 1, 'm')
    else: d.rectangle([12, 724, 108, 776], fill=DK); d.text((60, 750), 'Rental', font=font('black', 26), fill=(250, 240, 222), anchor='mm')
    LAYOUT['vhs_rect'] = (14, 800, 106, 868); d.rectangle([14, 800, 106, 868], outline=stx, width=3); d.text((60, 834), 'VHS', font=font('black', 34), fill=stx, anchor='mm')
    LAYOUT['box'] = (wx + 6, wy + 6, wx + ww - 6, wy + wh - 6); return ink
