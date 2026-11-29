"""Family "noirpanel": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
import constraints as CN
from engine.state import FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import note, PRINT, reg, stamp
from engine.parts import credit, tagline, wrap2, fit_window, paste_arr, vspine_text, studio_mark, paper_ground, vhs_stack, stamp_stack
from engine.subject import _logo_card, _subject_redraw, _subject_art, _subject_gate

def build_noirpanel(art, m, st, pal, plan, n, seed):
    """roadmap V2 experiment (Max Payne 3 sleeve): a black, chipped sleeve; a blank white panel carrying the SUBJECT as a hard two-tone ink print (the backdrop is left as paper); a small white header over it, the title below in the accent colour (a trailing numeral in white), the credit line above the title; the spine is black with the studio mark, a big vertical accent title and the VHS box. Needs the cut-out character (like cutposter / atari), else falls back to `layered`"""
    fgA = _subject_gate(art)
    from engine.art_look import colour_driven
    if colour_driven(art) and not (st.pin or st.allowed) and not _logo_card(art): LAYOUT.pop('hero_used', None); note('noirpanel', 'two-tone ink', 'redrawn as a subject card', 'the picture is told apart by colour, not brightness: a luminance ink would be black blobs (LT88)'); return _subject_redraw(art, m, st, pal, plan, n, seed)
    import art_styles as AS
    r = random.Random(seed * 79 + 17); FX0 = CN.GEO.face_x0; FW = W - FX0; BLK = (15, 14, 15); TX = (244, 242, 236); PAP = np.array(r.choice([(244, 242, 236), (240, 238, 228), (247, 246, 242)]), np.float32) / 255; INK = np.array([13, 12, 14], np.float32) / 255
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); RED = hsv_to_rgb(float(h_) * 2, .86, .86) if (s_ > .42 and v_ > .3 and (float(h_) * 2 < 52 or float(h_) * 2 > 349)) else (206, 38, 46)                      # accent only when it is already red / orange / gold; any other hue -> the sleeve's red
    px0, px1, py0, py1 = FX0 + 34, W - 34, 128, 668; pw, ph = px1 - px0, py1 - py0
    if fgA is None:                                                                                            # no clean character: a flat, graphic picture (a poster-like key art) can still be inked whole; a busy / painterly one falls back to `layered`
        A_ = np.clip(np.asarray(fit_window(art, pw, ph, n, seed), np.float32), 0, 1)
        if A_.shape[:2] != (ph, pw):                                                                            # fit_window may return a shorter picture (short art): cover the panel, centred (it crashed here on Doom Eternal)
            k_ = max(ph / A_.shape[0], pw / A_.shape[1]); A_ = cv2.resize(A_, (max(pw, int(round(A_.shape[1] * k_))), max(ph, int(round(A_.shape[0] * k_)))), interpolation=cv2.INTER_CUBIC); y_ = (A_.shape[0] - ph) // 2; x_ = (A_.shape[1] - pw) // 2; A_ = np.clip(A_[y_:y_ + ph, x_:x_ + pw], 0, 1)
        paper = AS.mono_ink(A_, None, seed, keep=.46, outline=0); blk_ = paper < .5; ne_ = int((cv2.Canny((paper * 255).astype(np.uint8), 50, 150) > 0).sum())                                  # the ink must read as a few clear shapes: not mostly black, not a net of fine edges (a dark painterly capsule - BioShock, Cairn - turns to noise)
        if not (.12 <= float(blk_.mean()) <= .5 and ne_ <= 19800):                                              # v3: a picked family is printed anyway (the whole picture inked), with a note; an auto draw is drawn again
            if not (st.pin or st.allowed) or _logo_card(art): LAYOUT.pop('hero_used', None); return _subject_redraw(art, m, st, pal, plan, n, seed)
            note('cut-out character', 'character', 'whole picture inked', 'no clean character could be cut out and the picture is busy: the ink print may read as noise')
        Ca = np.ones((ph, pw), np.float32); flat_ = True
    else:
        flat_ = False
        ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
        A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .28) / .4, 0, 1); al = al * al * (3 - 2 * al); sub = A[by0:by1, bx0:bx1]
        sc = min(pw * .96 / sub.shape[1], r.uniform(1.0, 1.14) * ph / sub.shape[0]); sw_, sh_ = max(8, int(sub.shape[1] * sc)), max(8, int(sub.shape[0] * sc))
        S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
        ox = int((pw - sw_) / 2 + r.uniform(-.06, .06) * pw); oy = ph - sh_ + int(r.uniform(0, .03) * ph)
        Ca = np.zeros((ph, pw), np.float32); Cr = np.zeros((ph, pw, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, pw), min(oy + sh_, ph)
        Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
        paper = AS.mono_ink(Cr, Ca, seed, keep=r.uniform(.4, .52), outline=r.choice([2, 3, 3]))
    panel = INK + (PAP - INK) * paper[..., None]; panel = panel * (.975 + .05 * cv2.resize(n.hf(63, .6), (pw, ph))[..., None])
    ink = paper_ground(n, BLK, .1); paste_arr(ink, panel, px0, py0); d = ImageDraw.Draw(ink); cx = FX0 + FW / 2
    d.rectangle([px0 - 1, py0 - 1, px1, py1], outline=(30, 28, 30), width=1)
    s2, f2 = tagline(m, FW - 90, 38, 22)
    for dx_, c_ in ((1, (120, 118, 116)), (0, TX)): spaced(d, (cx + dx_, 74), s2, f2, c_, 3, 'm')
    reg('text', (cx - swidth(s2, f2, 3) / 2, 56, cx + swidth(s2, f2, 3) / 2, 92))
    ls_, f_ = wrap2(m.title.upper(), 'bebas', FW - 66, 104, 44, 1); lh = int(f_.size * .98); ty = 724 + (150 - lh * len(ls_)) / 2 + (12 if len(ls_) == 1 else 4)
    for i, l in enumerate(ls_):
        fl, _ = fit_font('bebas', l, FW - 66, 106, 40, 1); toks = l.split(' '); tail = toks[-1] if (len(toks) > 1 and (toks[-1].isdigit() or toks[-1] in ('II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'))) else None
        wtot = swidth(l, fl, 1); x = cx - wtot / 2; yy_ = ty + lh * i + lh / 2
        for j, tk in enumerate(toks):
            col = (232, 230, 226) if (tail is not None and j == len(toks) - 1) else RED; spaced(d, (x, yy_), tk, fl, col, 1); x += swidth(tk, fl, 1) + fl.getlength(' ') + 1
    reg('text', (cx - (FW - 66) / 2, ty, cx + (FW - 66) / 2, ty + lh * len(ls_)))
    cr_, fcr = credit(m, FW - 110, 13, 9, 3); spaced(d, (cx, 688), cr_, fcr, (150, 148, 146), 3, 'm'); reg('text', (cx - swidth(cr_, fcr, 3) / 2, 678, cx + swidth(cr_, fcr, 3) / 2, 698))
    # ---- spine
    if PRINT.once('studio'): sm_ = studio_mark(m, TX, 70, 36, .1); stamp(ink, sm_.convert('RGB'), (int(59 - sm_.width / 2), 34), 'studio mark', sm_.split()[3], panel='spine')
    vspine_text(ink, m.title.upper(), 'bebas', 96, 40, RED, 60, 400, 600, 1)
    stamp_stack(ink, vhs_stack(seed, (232, 230, 226)), 59, H - 56)                                                       # the format mark: one of several real-sleeve combinations
    LAYOUT['box'] = (px0, py0, px1, py1); LAYOUT['noirpanel'] = True; LAYOUT['hero_used'] = True; key_ = tuple(int(v_) for v_ in LAYOUT['box'])
    so = np.zeros((H, W), np.float32); so[py0:py1, px0:px1] = Ca; FOCUS['_so'] = (key_, so)
    return ink
