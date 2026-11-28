"""Family "pixelart": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import spaced, swidth, fit_font
from engine.focus import _po, win_boxes, reg, obstacle_pen, stamp
from engine.spine import glyph_mark
from engine.parts import credit, wrap2, wide_art, is_wide, fit_window, paste_arr, VHS_COMBOS

def build_pixelart(art, m, st, pal, plan, n, seed):
    """v3 (owner's idea): the whole sleeve redrawn as PIXEL ART - the picture reduced to chunky cells, snapped to a small palette with ordered dithering and dark edge pixels (art_styles.pixel_art), full bleed like `dotmatrix`.
    The title is laid over it as chunky pixels at half the cell size so it stays legible: the real logo when there is one, else pixel lettering; a baked title is kept and redrawn at the finer grid. Spine: a dark pixel echo of the picture, crisp title and format mark on a plate.
    Options: pixel_size (small | medium | large), pixel_palette (art = the picture's own colours | pico8 | c64 | gameboy)"""
    import art_styles as AS
    r = random.Random(seed * 61 + 23); FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w; GD = (12, 12, 15)
    d_cell = r.choice([6, 8, 8, 10]); d_pal = r.choices(['art', 'pico8', 'c64', 'gameboy'], [.64, .16, .12, .08])[0]; d_cols = r.choice([10, 14, 18]); d_dith = r.choice([.0, .3, .3, .55]); d_grid = r.choice([0., 0., .07]); d_out = r.choice([.3, .45, .6])
    cell = {'fine': 4, 'small': 6, 'medium': 8, 'large': 10, 'huge': 14}.get(st.pixel_size, d_cell); palette = _po(st.pixel_palette, d_pal, ('art',) + tuple(AS.PIX_PALETTES)); hc = min(4, max(2, cell // 2))                    # the title's own pixels stop at 4 px: at the Huge size a half-cell title was unreadable
    A = wide_art(art, FW, H, n, seed) if (is_wide(art) and ASSETS.get('hero') is None) else fit_window(art, FW, H, n, seed); A = np.clip(np.asarray(A, np.float32), 0, 1); has_baked = bool(FOCUS.get('title')) and not LAYOUT.get('hero_used'); lg = ASSETS.get('logo'); tl_ = None; tb_ = []           # round 12 (S6, Stray): a wide trimmed capsule was cropped to a third of its width = a giant detail; it is shown whole (haze grown above and below) like every other full-bleed family
    if not has_baked:
        LAYOUT['own_title'] = True
        if lg is not None:
            k_ = min((FW - 84) / lg.width, 210. / lg.height); lw_, lh_ = max(hc, int(lg.width * k_)), max(hc, int(lg.height * k_)); th_ = lh_
        else:
            ls_, f_ = wrap2(m.title.upper(), 'black', FW - 96, 92, 40, 1); lhh_ = int(f_.size * 1.06); th_ = lhh_ * len(ls_)
        ty = H - 78 - th_; top_ = obstacle_pen((FX0 + 30, ty, W - 30, ty + th_)) > .04 and obstacle_pen((FX0 + 30, 60, W - 30, 60 + th_)) < obstacle_pen((FX0 + 30, ty, W - 30, ty + th_))            # a face sits in the foot: the title goes to the head
        if not top_:                                                                                                    # a subject standing in the foot of a flat ground (Cuphead): the title goes to the empty head, not over the shoes
            bgc_ = np.median(A.reshape(-1, 3), 0); mk_ = cv2.GaussianBlur((np.abs(A - bgc_).max(2) > .14).astype(np.float32), (0, 0), 3) > .3
            if mk_.mean() < .6:
                of_ = float(mk_[max(ty, 0):ty + th_, 30:FW - 30].mean()); oh_ = float(mk_[60:60 + th_, 30:FW - 30].mean())
                if of_ > .08 and oh_ < of_ * .5: top_ = True
        if top_: ty = 60
        g_ = np.clip((np.arange(H)[:, None] - (H - 320)) / 320., 0, 1) ** 1.2; g_ = g_[::-1] if top_ else g_; A = A * (1 - .5 * g_[..., None]); tl_ = ty
    else:
        LAYOUT['own_title'] = False; tb_ = win_boxes(FOCUS.get('title') or [], FW, H)
    face, PAL = AS.pixel_art(A, cell, palette, d_cols, d_dith, d_out, d_grid)
    if tb_:                                                                                                       # the baked title redrawn at the finer grid (half cells): pixel art too, but readable
        tm0_ = AS.title_overlay(A, tb_); b0_ = (tm0_ > .5).astype(np.uint8); per_ = max(float((b0_ - cv2.erode(b0_, np.ones((3, 3), np.uint8))).sum()), 1.); sw_ = 2. * float(b0_.sum()) / per_       # mean stroke width of the baked lettering
        hct_ = int(max(1, min(hc, sw_ / 2.6)))                                                                        # thin lettering (Gris) cannot survive 3-4 px cells: its cell follows its strokes
        fine, _ = AS.pixel_art(A, hct_, palette, d_cols, 0., 0., 0., pal=PAL) if hct_ >= hc else (A, None); tm_ = tm0_; tm_ = cv2.dilate((tm_ > .25).astype(np.uint8), np.ones((2 * cell + 1, 2 * cell + 1), np.uint8))
        tm_ = cv2.resize(cv2.resize(tm_, (FW // cell, H // cell), interpolation=cv2.INTER_AREA), (FW, H), interpolation=cv2.INTER_NEAREST) > 0; face = np.where(tm_[..., None], fine, face)
    if tl_ is not None:
        lit = PAL[int(np.argmax(PAL @ np.array([.299, .587, .114], np.float32)))]; lit = np.clip(lit * .5 + np.array([.98, .95, .86], np.float32) * .5, 0, 1); drk = tuple(float(c_) for c_ in PAL[int(np.argmin(PAL.sum(1)))] * .35)
        if lg is not None:
            L4 = np.asarray(lg.convert('RGBA').resize((lw_, lh_), Image.LANCZOS), np.float32) / 255.; lx_ = int((FW - lw_) / 2); wl_ = np.array([.299, .587, .114], np.float32)
            bg_ = face[max(tl_, 0):tl_ + lh_, max(lx_, 0):lx_ + lw_]; al_ = L4[..., 3]
            if bg_.size and al_.sum() > 1:                                                                            # the logo keeps its own colours unless they sink into the face behind it (Cult of the Lamb's dark logo on a dark pixel ground): then it takes the light / dark ink
                Lb_ = float((bg_ @ wl_).mean()); Ll_ = float(((L4[..., :3] @ wl_) * al_).sum() / al_.sum())
                Ls_ = float(np.sqrt((((L4[..., :3] @ wl_) - Ll_) ** 2 * al_).sum() / al_.sum()))                         # only a one-tone logo is recoloured; a logo with its own light fill and dark outline (Cuphead) keeps both
                if abs(Ll_ - Lb_) < .3 and Ls_ < .18: L4[..., :3] = lit if Lb_ < .5 else np.array(drk, np.float32)
            b1_ = (L4[..., 3] > .5).astype(np.uint8); sw1_ = 2. * float(b1_.sum()) / max(float((b1_ - cv2.erode(b1_, np.ones((3, 3), np.uint8))).sum()), 1.)                 # a thin hand-drawn logo (Gris) snapped to 3-4 px cells turns to noise: its cell follows its strokes
            bx = AS.pixel_stamp(face, L4, (FW - lw_) / 2, tl_, int(max(1, min(hc, sw1_ / 2.6))), drk)
        else:
            T = Image.new('L', (FW, th_ + 8), 0); td = ImageDraw.Draw(T)
            for i, l in enumerate(ls_):
                fl, _ = fit_font('black', l, FW - 96, 92, 40, 1); spaced(td, (FW / 2, 4 + lhh_ * i + lhh_ / 2), l, fl, 255, 1, 'm')
            ta = np.asarray(T, np.float32) / 255.; L4 = np.dstack([np.ones(ta.shape + (3,), np.float32) * lit, ta]); bx = AS.pixel_stamp(face, L4, 0, tl_ - 4, hc, drk)
            ys_, xs_ = np.nonzero(ta > .4); bx = (int(xs_.min()), tl_, int(xs_.max()), tl_ + th_) if len(ys_) else bx
        reg('text', (FX0 + bx[0], bx[1], FX0 + bx[2], bx[3]))
        fi_ = Image.fromarray((np.clip(face, 0, 1) * 255).astype(np.uint8)); dd = ImageDraw.Draw(fi_); cr_, fcr = credit(m, FW - 120, 14, 10, 3); cy_ = H - 38 if tl_ > 200 else tl_ + th_ + 30
        for dx_, dy_, c_ in ((1, 2, (8, 8, 10)), (0, 0, (236, 230, 212))): spaced(dd, (FW / 2 + dx_, cy_ + dy_), cr_, fcr, c_, 3, 'm')
        face = np.asarray(fi_, np.float32) / 255; cw_ = swidth(cr_, fcr, 3) / 2; reg('text', (FX0 + FW / 2 - cw_, cy_ - 12, FX0 + FW / 2 + cw_, cy_ + 12))
    strip = A[:, :SPW] if A.shape[1] >= SPW else np.zeros((H, SPW, 3), np.float32); strip = cv2.GaussianBlur(np.ascontiguousarray(strip[:, ::-1]), (0, 0), 10) * .42                       # the spine: a darker pixel echo of the picture's left edge, in the same palette
    sp_, _ = AS.pixel_art(strip, cell, palette, d_cols, d_dith, 0., d_grid, pal=PAL)
    ink = Image.new('RGB', (W, H), GD); paste_arr(ink, sp_, 0, 0); paste_arr(ink, face, FX0, 0); d = ImageDraw.Draw(ink); d.line([FX0 - 1, 0, FX0 - 1, H], fill=(6, 6, 8), width=2)
    ft_, _ = fit_font('black', m.title.upper(), 600, 60, 26, 1); Lt = min(640, int(swidth(m.title.upper(), ft_, 1)) + 70); ya_, yb2_ = int(400 - Lt / 2), int(400 + Lt / 2)
    pl_ = np.zeros((H, W), np.float32); pl_[max(ya_, 0):yb2_, 12:SPW - 12] = 1; pl_ = (pl_ > 0) * 0.; ar_ = np.asarray(ink, np.float32); ar_ = ar_ * (1 - pl_[..., None]) + np.asarray(GD, np.float32) * pl_[..., None]; ink = Image.fromarray(np.clip(ar_, 0, 255).astype(np.uint8))      # a hard-edged plate (a soft one would break the pixel look)
    sa_ = np.asarray(ink, np.float32) / 255.; lgs_ = ASSETS.get('logo')                                                       # round 12 (owner): the pixel-art title works so well on the face that the spine gets it too: the logo (or the lettering) stamped as chunky pixels with the same dark outline
    if lgs_ is not None and lgs_.width / max(lgs_.height, 1) >= 2.6:                                                            # a one-line wordmark; a stacked / subtitled logo (Cuphead) is too small and garbled at spine size: the lettering is typeset instead
        sl_, rot_ = LG.fit_spine(LG.crisp(lgs_), 600, min(76, SPW - 18)); sl_ = LG.spine_ready(sl_, .1, (250, 246, 232)); rg_ = np.asarray(sl_.convert('RGBA'), np.float32) / 255.
    else:
        ft2_, _ = fit_font('black', m.title.upper(), 600, 60, 26, 1); T2_ = Image.new('RGBA', (int(swidth(m.title.upper(), ft2_, 1)) + 10, ft2_.size + 24), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T2_), (5, (ft2_.size + 24) // 2), m.title.upper(), ft2_, (250, 246, 232, 255), 1); rg_ = np.asarray(T2_.rotate(-90, expand=True), np.float32) / 255.
    b2_ = (rg_[..., 3] > .5).astype(np.uint8); sw2_ = 2. * float(b2_.sum()) / max(float((b2_ - cv2.erode(b2_, np.ones((3, 3), np.uint8))).sum()), 1.)
    bs_ = AS.pixel_stamp(sa_, rg_, 60 - rg_.shape[1] / 2, 400 - rg_.shape[0] / 2, int(max(1, min(hc, sw2_ / 2.6))), (.05, .05, .07)); ink = Image.fromarray((np.clip(sa_, 0, 1) * 255).astype(np.uint8)); reg('text', (bs_[0], bs_[1], bs_[2], bs_[3]))
    marks_ = [(glyph_mark(nm_, (240, 236, 224), w=wg_)) for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]]; marks_ = [g_ for g_ in marks_ if g_ is not None]
    if marks_:
        ph_ = sum(g_.height + 12 for g_ in marks_) + 8; yb_ = H - 56
        for g_ in reversed(marks_): yb_ -= g_.height; stamp(ink, g_.convert('RGB'), (int(SPW / 2 - g_.width / 2) - 1, yb_), 'spine glyph', g_.split()[3], panel='spine'); yb_ -= 12
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); return ink
