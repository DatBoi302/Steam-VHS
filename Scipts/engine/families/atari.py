"""Family "atari": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import _po, reg
from engine.art_look import ink_treat
from engine.spine import glyph_mark
from engine.parts import put_logo, credit, wrap2, paste_arr, vspine_text, MOOD_FONTS, mood_of, paper_ground, vhs_stack, stamp_stack
from engine.title_erase import trim_logo
from engine.subject import _logo_card, _loose_subject, _subject_redraw, _subject_art, _subject_gate

ATARI_SETS = (((112, 212, 204), (248, 226, 68), (242, 150, 40), (226, 62, 52)),                 # Atari 2600 / Arc Raiders: cyan, yellow, orange, red
              ((126, 206, 112), (248, 222, 72), (240, 138, 46), (214, 54, 70)),
              ((84, 170, 232), (250, 230, 104), (244, 142, 92), (200, 60, 112)),
              ((250, 232, 96), (244, 160, 52), (226, 70, 58), (150, 40, 90)))

def atari_loop(w, h, cols, wd, gap, cx, cy, r_in, k=2):
    """a bundle of parallel stripes that drops down from the top edge, turns through a quarter circle and runs out to the right edge (the retro-space-age 'tube'): RGBA float (h, w, 4) in 0..1. Inner stripe first; supersampled"""
    L = Image.new('RGBA', (w * k, h * k), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    for i, c in enumerate(cols):
        R = r_in + i * (wd + gap); pts = [(cx - R, -30)] + [(cx + R * np.cos(t), cy + R * np.sin(t)) for t in np.linspace(np.pi, np.pi / 2, 28)] + [(w + 30, cy + R)]
        d.line([(x * k, y * k) for x, y in pts], fill=tuple(c) + (255,), width=int(wd * k), joint='curve')
    return np.asarray(L.resize((w, h), Image.LANCZOS), np.float32) / 255

def build_atari(art, m, st, pal, plan, n, seed):
    """Arc Raiders style (roadmap V2): a dark, paper-grained ground with a bundle of rainbow stripes that drops from the top, turns a rounded elbow and runs out to the edge; the character CUT OUT of the picture stands over the stripes (shadow + a thin offset keyline); the title is typeset small in the foot, the spine carries the big stacked title between two stripe stacks. Needs the subject cut-out (like cutposter), else falls back to `layered`"""
    fgA = _subject_gate(art)
    if fgA is None:                                                                                     # v3: as cutposter
        if not (st.pin or st.allowed) or _logo_card(art): return _subject_redraw(art, m, st, pal, plan, n, seed)
        fgA = _loose_subject(art, 'atari')
    r = random.Random(seed * 83 + 21); FX0 = CN.GEO.face_x0; FW = W - FX0; fsub, fbig = MOOD_FONTS[mood_of(m)]
    ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
    A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .28) / .4, 0, 1); al = al * al * (3 - 2 * al); sub = A[by0:by1, bx0:bx1]                              # a firm cut (a soft depth map made Stalker's soldier see-through)
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); hue = float(h_) * 2
    sl_ = float((np.clip(sub, 0, 1) @ np.array([.299, .587, .114], np.float32) * al).sum() / max(float(al.sum()), 1.))                    # a dark character (Stalker's gas-mask soldier) vanishes into a near-black ground: lift the ground to a mid tone
    G = hsv_to_rgb(hue, float(np.clip(s_ * .35, .06, .22)), r.uniform(.15, .24)) if sl_ > .3 else hsv_to_rgb(hue, float(np.clip(s_ * .4, .12, .3)), r.uniform(.46, .56)); TX = (250, 244, 230)                       # a dark, only faintly tinted ground
    cols = [tuple(c) for c in r.choice(ATARI_SETS)]; wd = r.choice([16, 18, 20]); gap = r.choice([12, 14, 16]); flip = r.random() < .5
    ink = paper_ground(n, G, .1); d = ImageDraw.Draw(ink); base = np.asarray(ink, np.float32)[:, FX0:] / 255
    nb = len(cols); pitch = wd + gap; r_in = r.uniform(40, 70); xl = r.uniform(.12, .2) * FW; cx_ = xl + r_in + (nb - 1) * pitch; cy_ = r.uniform(.56, .72) * H - r_in - (nb - 1) * pitch
    Lp = atari_loop(FW, H, cols, wd, gap, cx_, cy_, r_in)
    if flip: Lp = Lp[:, ::-1].copy()
    base = base * (1 - Lp[..., 3:4]) + (Lp[..., :3] * 1.0) * Lp[..., 3:4]
    scl = r.uniform(.86, .98) * H / sub.shape[0]; scl = min(scl, 1.08 * FW / sub.shape[1]); scl = max(scl, min(r.uniform(.62, .78) * H / sub.shape[0], 1.45 * FW / sub.shape[1]));           # v3 (owner): a wide figure (Doom Eternal's pair) was held small by the width cap: it now fills 62-78 % of the height and may run off the sides
    sw_, sh_ = max(8, int(sub.shape[1] * scl)), max(8, int(sub.shape[0] * scl))
    S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
    ox = int((FW - sw_ - r.uniform(0, .05) * FW) if not flip else r.uniform(0, .05) * FW); ox = int(np.clip(ox, 0, max(FW - sw_, 0))); oy = int(H - sh_ + r.uniform(0, .05) * H)
    Ca = np.zeros((H, FW), np.float32); Cr = np.zeros((H, FW, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, FW), min(oy + sh_, H)
    Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
    shd = cv2.GaussianBlur(np.roll(np.roll(Ca, 10, 0), 8 if not flip else -8, 1), (0, 0), 8) * (1 - Ca); base = base * (1 - .5 * shd[..., None])
    kl = np.clip(cv2.dilate(np.roll(Ca, 3 if not flip else -3, 1), np.ones((3, 3), np.uint8)) - Ca, 0, 1); base = base * (1 - .8 * kl[..., None]) + np.array([.04, .03, .05], np.float32) * .8 * kl[..., None]
    base = base * (1 - Ca[..., None]) + Cr * Ca[..., None]
    out = ink_treat(np.clip(base, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink)
    ls_, f_ = wrap2(m.title.upper(), 'mont9', FW * .52, 50, 24, 1); lh = int(f_.size * 1.02); ly = H - 40 - lh * len(ls_) - 26; tw_ = 0
    covl = float(Ca[int(ly):int(ly + lh * len(ls_)), :int(FW * .55)].mean()); covr = float(Ca[int(ly):int(ly + lh * len(ls_)), int(FW * .45):].mean())           # the title goes to the foot corner the character does not stand in
    if covl > covr + .03: flip_t = True
    elif covr > covl + .03: flip_t = False
    else: flip_t = flip
    lx = (FX0 + 30) if not flip_t else (W - 30)
    lg_a = ASSETS.get('logo') if _po(st.logo_title, random.Random(seed * 77 + 5).random() < .5) else None             # v3 (owner): the game's real logo is one of the Atari title variants (half the seeds when a logo exists; `logo_title` pins it either way)
    if lg_a is not None:
        lgf = LG.fit(trim_logo(lg_a), FW * .56, 150); cxl = lx + lgf.width / 2 if not flip_t else lx - lgf.width / 2; cyl = ly + lh * len(ls_) - lgf.height / 2
        put_logo(ink, LG.prepare(lgf, LG.bg_luminance(ink, (int(cxl - lgf.width / 2), int(cyl - lgf.height / 2), int(cxl + lgf.width / 2), int(cyl + lgf.height / 2))), st.logo_mode or 'auto', cols[1]), cxl, cyl, shadow=.6, blur=3, off=(3, 4)); reg('logo', (cxl - lgf.width / 2, cyl - lgf.height / 2, cxl + lgf.width / 2, cyl + lgf.height / 2)); d = ImageDraw.Draw(ink); ls_ = []
    for i, l in enumerate(ls_):
        fl, _ = fit_font('mont9', l, FW * .52, 52, 22, 1); tw_ = max(tw_, int(swidth(l, fl, 1)))
        xl_ = lx if not flip_t else lx - swidth(l, fl, 1)                                                      # (spaced() knows only 'l' / 'm': right-align by hand)
        for dx_, dy_, c_ in ((3, 4, (10, 8, 12)), (-1, 2, (10, 8, 12)), (0, 0, TX)): spaced(d, (xl_ + dx_, ly + lh * i + lh / 2 + dy_), l, fl, c_, 1)                  # a hard offset shadow: the title crosses the character's lighter parts
    reg('text', (lx - (0 if not flip_t else tw_), ly, lx + (tw_ if not flip_t else 0), ly + lh * len(ls_)))
    cr_, fcr = credit(m, FW * .5, 13, 9, 2); spaced(d, (lx if not flip_t else lx - swidth(cr_, fcr, 2), H - 38), cr_, fcr, tuple(int(c * .72) for c in TX), 2); reg('text', (lx - (0 if not flip_t else 160), H - 48, lx + (160 if not flip_t else 0), H - 28))
    # ---- spine: dark slab, a stripe stack at each end, the big stacked title between them
    gm_ = (Ca < .01) & (Lp[..., 3] < .01); gt_ = np.median(out[gm_], 0) if int(gm_.sum()) > 2000 else np.asarray(G, np.float32) / 255      # the spine slab takes the tone the FACE ground actually ends up at after ink_treat (Dave the Diver: a dark face beside an olive spine)
    d.rectangle([0, 0, 119, H], fill=tuple(int(np.clip(c * 255 * .86, 0, 255)) for c in gt_)); d.rectangle([119, 0, 122, H], fill=(10, 8, 10)); sw_ = 14; sg_ = 8
    t0, t1 = 24, r.choice([250, 270, 290]); b0 = r.choice([790, 810])
    for i, c in enumerate(cols):
        x = 18 + i * (sw_ + sg_); d.rectangle([x, -2, x + sw_ - 1, t1], fill=c); d.rectangle([x, b0, x + sw_ - 1, H + 2], fill=c)
    scx = 18 + ((nb - 1) * (sw_ + sg_) + sw_) / 2                                                                # the stripe stacks' centre line: title and VHS box sit ON it (the box used to sit 22 px right of it and run into the title)
    marks_ = vhs_stack(seed, TX, .9); hs_ = sum(g_.height + 12 for g_ in marks_) - 12; tend_ = b0 - 22 - hs_ - 14
    if tend_ - t1 - 36 < 300: marks_ = [glyph_mark('vhs_box', TX, w=44) or marks_[-1]]; hs_ = marks_[0].height; tend_ = b0 - 22 - hs_ - 14
    vspine_text(ink, m.title.upper(), 'mont9', 62, 24, TX, scx, (t1 + 36 + tend_) / 2, tend_ - t1 - 36, 1)
    stamp_stack(ink, marks_, scx, b0 - 22); d = ImageDraw.Draw(ink)
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['atari'] = True; LAYOUT['hero_used'] = True;      # only the cut-out character is shown: the capsule's baked title stays behind
    key_ = tuple(int(v_) for v_ in LAYOUT['box'])
    so = np.zeros((H, W), np.float32); so[:, FX0:] = Ca; FOCUS['_so'] = (key_, so)
    return ink
