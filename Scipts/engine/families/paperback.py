"""Family "paperback": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
import constraints as CN
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H, FOCUS_ON
from engine.draw import font, spaced, hsv_to_rgb
from engine.focus import _area, _ov, prot_win
from engine.parts import tagline, wrap2, ss_layer, put, fit_window, paste_arr, vhs_code, vspine_text, paste_masked, MOOD_FONTS, mood_of, paper_ground

def build_paperback(art, m, st, pal, plan, n, seed):
    """vintage paperback (Penguin-style banding, from the SGDB fan covers' typographic-card mood): a colour band top and foot taken from the picture's own accent, a cream middle with the title set big in the mood's serif, the picture in an arched window under it, a hairline credit and a tape code; spine = the band colour with the title and a small VHS box"""
    import random
    r = random.Random(seed * 191 + 17); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); C = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * .9, .42, .78)), float(np.clip(v_ * .95, .5, .74))); CT = (246, 240, 224); DK = (36, 30, 28)
    ink = paper_ground(n, (244, 238, 222), .1); d = ImageDraw.Draw(ink)
    top_h, foot_y = 96, 820; d.rectangle([FX0, 0, W, top_h], fill=C); d.rectangle([FX0, foot_y, W, H], fill=C)
    for y_ in (top_h + 8, foot_y - 8): d.line([FX0 + 18, y_, W - 18, y_], fill=C, width=2)
    spaced(d, (cx, 34), (m.publisher or m.dev or 'VHS').upper(), font('semi', 18), CT, 5, 'm'); spaced(d, (cx, 64), 'VIDEO CASSETTE   *   ' + str(m.year), font('med', 12), CT, 4, 'm')
    bleed = (st.family == 'paperback' and r.random() < .5)                                                       # 'bleed' cut: the picture runs the whole window edge to edge, the title sits on a cream cartouche laid over it (more picture, still a paperback)
    if bleed:
        py0, py1 = top_h + 14, foot_y - 14; A = fit_window(art, FW - 28, py1 - py0, n, seed); paste_arr(ink, A, FX0 + 14, py0); d = ImageDraw.Draw(ink); d.rectangle([FX0 + 13, py0 - 1, W - 14, py1], outline=C, width=3)
        ls, f = wrap2(m.title.upper() if r.random() < .6 else m.title, fbig, FW - 130, 56, 28, 1); lh = int(f.size * 1.02); s2, f2 = tagline(m, FW - 150, 24, 15); ph = lh * len(ls) + 78; pw_ = FW - 76
        pwl = prot_win(FW - 28, py1 - py0) if FOCUS_ON else []; ovr = lambda y0_, y1_: sum(w2 * _ov((0, y0_, FW - 28, y1_), r_) / max(_area(r_), 1.) for r_, w2, _ in pwl)
        top_pl = ovr(14, 14 + ph) + .05 < ovr(py1 - py0 - ph - 14, py1 - py0 - 14); y0p = (py0 + 14) if top_pl else (py1 - ph - 14); x0p = cx - pw_ // 2
        d.rounded_rectangle([x0p, y0p, x0p + pw_, y0p + ph], 6, fill=(244, 238, 222), outline=C, width=3); d.rounded_rectangle([x0p + 6, y0p + 6, x0p + pw_ - 6, y0p + ph - 6], 3, outline=C, width=1)
        for i, l in enumerate(ls): spaced(d, (cx, y0p + 22 + lh * i + lh / 2), l, f, DK, 1, 'm')
        spaced(d, (cx, y0p + ph - 24), s2, f2, tuple(int(c * .55) for c in C), 3, 'm'); ax, ya, aw, ah = FX0 + 14, py0, FW - 28, py1 - py0
        LAYOUT['box'] = (ax + 6, (py0 + ph + 20) if top_pl else py0 + 6, ax + aw - 6, py1 - 6 if top_pl else y0p - 8)
    else:
        ls, f = wrap2(m.title.upper() if r.random() < .6 else m.title, fbig, FW - 60, 64, 30, 1); lh = int(f.size * 1.02); ty = top_h + 34 + lh / 2
        for i, l in enumerate(ls): spaced(d, (cx, ty + i * lh), l, f, DK, 1, 'm')
        ya = int(ty + (len(ls) - 1) * lh + lh / 2 + 22); aw = FW - 36; ah = min(foot_y - 84 - ya, 640); ax = cx - aw // 2
        A = fit_window(art, aw, ah, n, seed); rad = aw // 2
        def arch(dd, k): dd.rectangle([0, rad * k, aw * k, ah * k], fill=255); dd.ellipse([0, 0, aw * k - 1, 2 * rad * k], fill=255)
        paste_masked(ink, A, ax, ya, arch); d = ImageDraw.Draw(ink); d.rounded_rectangle([ax - 8, ya - 8, ax + aw + 7, ya + ah + 7], 0, outline=C, width=0)
        put(ink, ss_layer(lambda dd, k: (dd.arc([(ax - 7) * k, (ya - 7) * k, (ax + aw + 7) * k, (ya + 2 * rad + 7) * k], 180, 360, fill=C + (255,), width=int(3 * k)), dd.line([(ax - 7) * k, (ya + rad) * k, (ax - 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k)), dd.line([(ax + aw + 7) * k, (ya + rad) * k, (ax + aw + 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k)), dd.line([(ax - 7) * k, (ya + ah + 7) * k, (ax + aw + 7) * k, (ya + ah + 7) * k], fill=C + (255,), width=int(3 * k))))); d = ImageDraw.Draw(ink)
        s2, f2 = tagline(m, FW - 90, 26, 16); spaced(d, (cx, min(ya + ah + 38, foot_y - 38)), s2, f2, tuple(int(c * .55) for c in C), 3, 'm')
    LAYOUT['label_zone'] = dict(rating=(FX0 + 22, foot_y + 50), score=(W - 22, foot_y + 50))                                  # the foot band has room: rating box left, score stamp right, off the picture
    spaced(d, (cx, foot_y + 34), vhs_code(m), font('bebas', 34), CT, 3, 'm'); spaced(d, (cx, foot_y + 68), 'NTSC   HI-FI STEREO   ' + (m.rating or ''), font('med', 12), CT, 4, 'm')
    d.rectangle([0, 0, 119, H], fill=C); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .55) for c in C))
    for y_ in (22, 28, H - 28, H - 22): d.line([14, y_, 106, y_], fill=CT, width=1)
    vspine_text(ink, m.title.upper(), fbig, 74, 28, CT, 60, 430, 560, 2)
    LAYOUT['vhs_rect'] = (20, 806, 100, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 806 * k, 100 * k, 852 * k], 5 * k, outline=CT + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 829), 'VHS', font=font('bebas', 32), fill=CT, anchor='mm')
    if not bleed: LAYOUT['box'] = (ax, ya, ax + aw, ya + ah); LAYOUT['no_ribbon'] = True      # an arched window has no top corners for a ribbon to wrap
    return ink
