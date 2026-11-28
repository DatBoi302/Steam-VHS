"""Family "typecard": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
import constraints as CN
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H, FOCUS_ON
from engine.draw import font, contrast, readable, spaced, fit_font, hsv_to_rgb
from engine.focus import _area, _ov, prot_win
from engine.parts import credit, tagline, wrap2, ss_layer, put, paste_arr, vspine_text, paste_masked, window_art, MOOD_FONTS, mood_of, paper_ground

def stack_fit(ls, key, width, maxsz, minsz, budget):
    """stacked lettering: every line is set as large as the width allows, then the stack is shrunk until its OWN line heights (not one shared height) fit `budget` px. returns ([font], [line height])"""
    cap = maxsz
    for _ in range(6):
        fs = [fit_font(key, l, width, cap, minsz, 0)[0] for l in ls]; hs = [int(f.size * .95) for f in fs]
        if sum(hs) <= budget: break
        cap = max(minsz, int(cap * budget / sum(hs) * .98))
    return fs, hs

def build_typecard(art, m, st, pal, plan, n, seed):
    """type card (the SGDB fan covers that are all lettering on a flat colour: Banana Shooter, Thronefall, People Playground): a bright or deep flat ground from the picture's accent, the title STACKED and set huge edge to edge, a small picture tile under it and a thin credit line; spine = dark slab with the title in the ground colour"""
    import random
    r = random.Random(seed * 211 + 37); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0; cx = FX0 + FW // 2
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); deep = r.random() < .35
    G = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * 1.05 + .1, .55, .9)), .34 if deep else .95); TX = (250, 246, 236) if deep else (24, 20, 20); SUB = tuple(int(c * .7 + (250 if deep else 0) * .3) for c in G)
    ink = paper_ground(n, G, .1); d = ImageDraw.Draw(ink)
    bleed = r.random() < .45                                                                                      # 'bleed' cut: the picture fills the whole face and the flat-colour lettering block sits over its quieter end (top or foot)
    words = m.title.upper().split(); key = 'bebas' if fbig in ('bebas', 'osw', 'mont9') or r.random() < .6 else fbig
    if bleed:
        ls, f = wrap2(m.title.upper(), key, FW - 44, 120, 50, 0); fs_, hs_ = stack_fit(ls, key, FW - 44, 130, 36, 300); s2, f2 = tagline(m, FW - 60, 24, 15); bh = sum(hs_) + 96
        A = window_art(art, FW, H, n, seed); paste_arr(ink, A, FX0, 0); d = ImageDraw.Draw(ink)
        pwl = prot_win(FW, H) if FOCUS_ON else []; ovr = lambda y0_, y1_: sum(w2 * _ov((0, y0_, FW, y1_), r_) / max(_area(r_), 1.) for r_, w2, _ in pwl)
        top_b = ovr(0, bh) + .04 < ovr(H - bh, H); by0 = 0 if top_b else H - bh; blk = np.asarray(paper_ground(n, G, .1), np.uint8)[by0:by0 + bh, FX0:]; ink.paste(Image.fromarray(blk), (FX0, by0)); d = ImageDraw.Draw(ink)
        d.line([FX0, by0 + bh if top_b else by0, W, by0 + bh if top_b else by0], fill=TX, width=4)
        yy_ = by0 + 22
        for l, fl, h_l in zip(ls, fs_, hs_): spaced(d, (cx, yy_ + h_l / 2), l, fl, TX, 0, 'm'); yy_ += h_l
        spaced(d, (cx, by0 + bh - 30), s2, f2, TX, 3, 'm'); ax, ay, aw, ah = FX0, (bh if top_b else 0), FW, H - bh
        LAYOUT['box'] = (ax + 8, ay + 8, W - 8, ay + ah - 8)
    else:
        ls, f = wrap2(m.title.upper(), key, FW - 44, 150, 54, 0); fs_, hs_ = stack_fit(ls, key, FW - 44, 200, 40, 340); top = 38; yy_ = top
        for l, fl, h_l in zip(ls, fs_, hs_): spaced(d, (cx, yy_ + h_l / 2), l, fl, TX, 0, 'm'); yy_ += h_l
        ty = top + sum(hs_) + 34; d.line([FX0 + 22, ty, W - 22, ty], fill=TX, width=3)
        aw = FW - 44; ay = ty + 22; ax = FX0 + 22; ah = max(150, min(810 - ay, 640))
        A = window_art(art, aw, ah, n, seed); mk = lambda dd, k: dd.rounded_rectangle([0, 0, aw * k - 1, ah * k - 1], 14 * k, fill=255); paste_masked(ink, A, ax, ay, mk); d = ImageDraw.Draw(ink); d.rounded_rectangle([ax - 1, ay - 1, ax + aw, ay + ah], 14, outline=TX, width=3)
    if not bleed: s2, f2 = tagline(m, FW - 60, 26, 16); spaced(d, (cx, ay + ah + 34), s2, f2, TX, 3, 'm')
    ct, fc = credit(m, FW - 60, 14, 10, 3); spaced(d, (cx, 868), ct, fc, TX, 3, 'm') if not bleed else None
    d.rectangle([0, 0, 119, H], fill=(22, 20, 22)); d.rectangle([119, 0, 122, H], fill=G)
    SG = G if contrast(G, (22, 20, 22)) >= 6. else readable(tuple(min(255, int(c * 1.0 + (255 - c) * .55)) for c in G), (22, 20, 22), 7.)                    # the spine slab is near-black: a deep ground colour (Zomboid's slate, The Invincible's rust) is lifted until its title reads
    vspine_text(ink, m.title.upper(), key, 80, 28, SG, 60, 430, 580, 2); LAYOUT['vhs_rect'] = (20, 806, 100, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 806 * k, 100 * k, 852 * k], 5 * k, outline=SG + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 829), 'VHS', font=font('bebas', 32), fill=SG, anchor='mm')
    spaced(d, (60, 60), str(m.year), font('bebas', 26), SG, 2, 'm')
    LAYOUT['box'] = (ax, ay, ax + aw, ay + ah); return ink
