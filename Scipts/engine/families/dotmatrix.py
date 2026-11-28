"""Family "dotmatrix": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
from PIL import Image
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import spaced, swidth, fit_font
from engine.focus import win_boxes, reg, obstacle_pen, stamp
from engine.spine import glyph_mark
from engine.parts import credit, wrap2, wide_art, is_wide, fit_window, paste_arr, vspine_text, VHS_COMBOS

DOT_SPINE_PLATE = 0.      # dotmatrix: opacity of the dark plate behind the spine title (was .78; owner B1 2026-11-21: not needed)
def build_dotmatrix(art, m, st, pal, plan, n, seed):
    """roadmap V2 experiment (the 'Dot Art' refs): the whole sleeve is a grid of round LED dots on a near-black ground - the picture's cells light dots whose size follows brightness, the title (and the spine's title + VHS box) are cream dots on the same grid. Keeps a baked title when there is no title-free hero; otherwise the title is typeset as dots at the foot"""
    import art_styles as AS
    r = random.Random(seed * 53 + 19); FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w; pitch = r.choice([6, 7, 7, 8]); GD = (12, 12, 15); CREAM = (.97, .95, .88)
    A = wide_art(art, FW, H, n, seed) if (is_wide(art) and ASSETS.get('hero') is None) else fit_window(art, FW, H, n, seed); A = np.clip(np.asarray(A, np.float32), 0, 1); has_baked = bool(FOCUS.get('title')) and not LAYOUT.get('hero_used')
    tl_ = None; tb_ = []
    if not has_baked:
        LAYOUT['own_title'] = True; ls_, f_ = wrap2(m.title.upper(), 'bebas', FW - 90, 120, 56, 2); lh = int(f_.size * .98); ty = H - 74 - lh * len(ls_); top_ = obstacle_pen((FX0 + 30, ty, W - 30, ty + lh * len(ls_))) > .04 and obstacle_pen((FX0 + 30, 64, W - 30, 64 + lh * len(ls_))) < obstacle_pen((FX0 + 30, ty, W - 30, ty + lh * len(ls_)))      # a face sits in the foot: the title goes to the head instead
        if top_: ty = 64
        g_ = np.clip((np.arange(H)[:, None] - (H - 330)) / 330., 0, 1) ** 1.2; g_ = g_[::-1] if top_ else g_; A = A * (1 - .62 * g_[..., None]); tl_ = (ls_, ty, lh); reg('text', (FX0 + 30, ty, W - 30, ty + lh * len(ls_)))
    else:
        LAYOUT['own_title'] = False; tb_ = win_boxes(FOCUS.get('title') or [], FW, H)
    face = AS.dot_matrix(A, pitch=pitch, ground=GD, dot=r.choice([.42, .44, .46]), glow=r.choice([0., 0., .12]))
    if tb_:                                                                                                       # legibility: the baked title's own glyph pixels are laid CRISP over the dots (a dark halo under them), not dotted
        bn_ = np.zeros((H, FW), np.float32)
        for x0_, y0_, x1_, y1_ in tb_: bn_[max(int(y0_) - 8, 0):min(int(y1_) + 8, H), max(int(x0_) - 10, 0):min(int(x1_) + 10, FW)] = 1       # a dark banner behind the lettering (the owner's idea): a feathered plate that mutes the dots under the title
        bn_ = cv2.GaussianBlur(bn_, (0, 0), 7) * .72; face = face * (1 - bn_[..., None]) + np.asarray(GD, np.float32) / 255 * bn_[..., None]
        tmk_ = AS.title_overlay(A, tb_); face = face * (1 - tmk_[..., None]) + np.clip(A * 1.12, 0, 1) * tmk_[..., None]
    if tl_ is not None:                                                                                           # legibility: the typeset title + credit are crisp cream type with a hard shadow over the dots
        fi_ = Image.fromarray((np.clip(face, 0, 1) * 255).astype(np.uint8)); dd = ImageDraw.Draw(fi_); ls_, ty, lh = tl_
        for i, l in enumerate(ls_):
            fl, _ = fit_font('bebas', l, FW - 90, 122, 52, 2)
            for dx_, dy_, c_ in ((4, 5, (6, 6, 8)), (0, 0, (250, 246, 232))): spaced(dd, (FW / 2 + dx_, ty + lh * i + lh / 2 + dy_), l, fl, c_, 2, 'm')
        cr_, fcr = credit(m, FW - 120, 14, 10, 3); spaced(dd, (FW / 2, H - 38), cr_, fcr, (214, 208, 192), 3, 'm'); face = np.asarray(fi_, np.float32) / 255; cw_ = swidth(cr_, fcr, 3) / 2; reg('text', (FX0 + FW / 2 - cw_, H - 50, FX0 + FW / 2 + cw_, H - 26))
    strip = A[:, :SPW] if A.shape[1] >= SPW else np.zeros((H, SPW, 3), np.float32); strip = cv2.GaussianBlur(np.ascontiguousarray(strip[:, ::-1]), (0, 0), 14) * .62                       # the spine: a soft, darker echo of the picture's left edge
    sp_ = AS.dot_matrix(strip, pitch=pitch, ground=GD, dot=.44)
    ink = Image.new('RGB', (W, H), GD); paste_arr(ink, sp_, 0, 0); paste_arr(ink, face, FX0, 0); d = ImageDraw.Draw(ink); d.line([FX0 - 1, 0, FX0 - 1, H], fill=(6, 6, 8), width=2)
    ft_, _ = fit_font('bebas', m.title.upper(), 600, 96, 40, 1); Lt = min(640, int(swidth(m.title.upper(), ft_, 1)) + 70); ya_, yb2_ = int(400 - Lt / 2), int(400 + Lt / 2)               # the spine title is crisp cream type on a dark plate (dots made it hard to read)
    if DOT_SPINE_PLATE > 0:                                                                                   # round 13 (owner B1, Cuphead): the crisp cream letters read fine over the dots, the plate is not needed (0 = none)
        pl_ = np.zeros((H, W), np.float32); pl_[max(ya_, 0):yb2_, 12:SPW - 12] = 1; pl_ = cv2.GaussianBlur(pl_, (0, 0), 6) * DOT_SPINE_PLATE; ar_ = np.asarray(ink, np.float32); ar_ = ar_ * (1 - pl_[..., None]) + np.asarray(GD, np.float32) * pl_[..., None]; ink = Image.fromarray(np.clip(ar_, 0, 255).astype(np.uint8))
    vspine_text(ink, m.title.upper(), 'bebas', 96, 40, (250, 246, 232), 60, 400, 600, 1)
    yb_ = H - 56                                                                                              # the format mark stays CRISP (dots turned it to mush): the same seeded combos as noirpanel, on a dark plate that hides the dots behind
    marks_ = [(glyph_mark(nm_, (240, 236, 224), w=wg_)) for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]]; marks_ = [g_ for g_ in marks_ if g_ is not None]
    if marks_:
        ph_ = sum(g_.height + 12 for g_ in marks_) + 8; pl_ = Image.new('RGB', (SPW - 16, ph_), GD); ink.paste(pl_, (8, H - 48 - ph_)); yb_ = H - 56
        for g_ in reversed(marks_): yb_ -= g_.height; stamp(ink, g_.convert('RGB'), (int(SPW / 2 - g_.width / 2) - 1, yb_), 'spine glyph', g_.split()[3], panel='spine'); yb_ -= 12
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['dotmatrix'] = True
    return ink
