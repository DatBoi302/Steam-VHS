"""Spine: logo fix on the spine, spine contrast / match to the face, stock spine styles, platform + glyph marks, spine marks.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random, os
import numpy as np, cv2
from PIL import Image
import constraints as CN
import logo_engine as LG
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H, ASSET_DIR
from engine.family_tables import MATCH_ALWAYS, SPINE_STOCK, SPINE_BASE
from engine.focus import _ov, PRINT, obstacle_pen, stamp, shift_tone, self_grounded
import engine.decide as DC
from engine.art_look import ring_ground, dom_ground, MARK_KEEP

LOGO_CHROMA_MIN = .30; LOGO_LIFT_CR = 3.0; LOGO_LIFT_MAX = .62      # spine-logo legibility: a logo this colourful (mean chroma of its pixels) is lifted by exposure instead of a flat tone shift; target contrast vs the ground; hard ceiling on the target mean luminance

def spine_logo_fix(out):
    """final-picture legibility of the spine logo: measured on the graded picture (profile black-lift / fades flatten a logo that had contrast when it was stamped: Hitman Contracts' gold on a lifted olive spine); a logo under 2.1:1 against the ground around it is pulled toward the extreme that contrasts the ground, part-way so colours stay"""
    sl = LAYOUT.get('spine_logo')
    if not sl: return out
    x, y, a = sl; h, w = a.shape; x1, y1 = min(x + w, out.shape[1]), min(y + h, out.shape[0])
    if x < 0 or y < 0 or x1 <= x or y1 <= y: return out
    a = a[:y1 - y, :x1 - x]; reg = out[y:y1, x:x1]
    if a.sum() < 40: return out
    L = (reg @ np.array([.299, .587, .114], np.float32)) / 255; ring = (cv2.dilate((a > .3).astype(np.uint8), np.ones((11, 11), np.uint8)) - (a > .3).astype(np.uint8)) > 0
    if ring.sum() < 20: return out
    bg = float(L[ring].mean()); fg = float((L * a).sum() / a.sum()); cr = (max(bg, fg) + .05) / (min(bg, fg) + .05); ttl = LAYOUT.get('spine_logo_kind') == 'title'
    core_ = a > .5
    if not ttl and core_.sum() > 300:                                                                      # round 12 (Undertale): a logo with BOTH a light fill and a dark outline averages out to the ground's tone and was flooded toward one extreme (a cream slab). Judged by its two extremes: when either one contrasts the ground it is already legible
        lt_, dk_ = (L > .62) & core_, (L < .3) & core_
        if lt_.sum() > .25 * core_.sum() and dk_.sum() > .08 * core_.sum():
            lf_, df_ = float(L[lt_].mean()), float(L[dk_].mean())
            if max((max(bg, lf_) + .05) / (min(bg, lf_) + .05), (max(bg, df_) + .05) / (min(bg, df_) + .05)) >= 2.4: return out
    if LAYOUT.get('spine_logo_slab') is not None and not ttl:                                                 # round 9 (Disco Elysium): a logo that carries its own tile is judged by the TILE against the ground; shifting the whole tonal range washed slab and letters to grey
        sb_ = LAYOUT['spine_logo_slab']; cs_ = (max(bg, sb_) + .05) / (min(bg, sb_) + .05)
        if cs_ >= 1.8: return out
    if not ttl and self_grounded(L, a): return out                                                         # live test 2026-12-15 (Space Wars spine): a logo carrying its own plate (teal tile + purple/white letters) reads on the plate; judged by its mean against the spine it was flooded pale at print time and again here, until plate and letters merged into one glowing band. The print-time halo (focus.legible_halo) already left such a logo alone; the same exemption on the finished picture keeps the later passes from undoing it
    if not ttl and LAYOUT.get('spine_logo_treatment') == 'muted':
        if abs(bg - fg) >= .24: return out
        rgba_ = np.dstack((np.clip(reg, 0, 255).astype(np.uint8), np.clip(a * 255, 0, 255).astype(np.uint8)))
        toned_ = np.asarray(LG.hue_lift(Image.fromarray(rgba_, 'RGBA'), bg, .24).convert('RGB'), np.float32)
        out[y:y1, x:x1] = reg * (1 - a[..., None]) + toned_ * a[..., None]; return out
    if ttl: bl_, fl_ = bg ** 2.2, fg ** 2.2; cr = (max(bl_, fl_) + .05) / (min(bl_, fl_) + .05)                 # a typeset title is judged in LINEAR light (WCAG): the gamma-space ratio called a near-black title on a mid-dark blue slab fine (3.2) when it read as dark on dark (2.2)
    if cr >= ((3.6 if w < 48 else 2.4) if ttl else 2.1): return out                                           # round 12 (NoirPanel: red face title, WHITE spine title): a BIG spine title (letters 48 px and more across the spine) keeps its signature ink at the large-text bar (red on black is 2.8:1); small type still needs 3.6:1
    if ttl: cl_, cd_ = (.95 ** 2.2 + .05) / (bl_ + .05), (bl_ + .05) / (.03 ** 2.2 + .05); light_ = (cl_ >= 3.6 and fg >= bg - .02) or (cl_ > cd_ and not (cd_ >= 3.6 and fg < bg)); tgt = np.array((250, 246, 236) if light_ else (22, 18, 16), np.float32); k = .94; m_ = (cv2.GaussianBlur(a, (0, 0), .6) * k)[..., None]              # a typeset title: whichever extreme contrasts the ground most (its own side when that reaches 3.2:1), nearly full strength
    else: light_ = ((1.02 / (bg + .05)) >= ((bg + .05) / .11)) if cr < 1.4 else (fg >= bg - .02); tgt = np.array((250, 246, 236) if light_ else (22, 18, 16), np.float32); k = float(np.clip((2.1 - cr) * 1.1, .45, .92)); m_ = (cv2.GaussianBlur(a, (0, 0), .6) * k)[..., None]      # near-identical tones flip to whichever extreme contrasts the ground; otherwise the logo keeps its side
    sd_ = float(np.sqrt(max(float((((L - fg) ** 2) * a).sum() / a.sum()), 0.)))
    lr_ = LAYOUT.get('spine_logo_rgb')
    if not ttl and core_.sum() > 300 and lr_ is not None and lr_.shape[:2] == (h, w) and sd_ < .09 and float((lr_ @ np.array([.299, .587, .114], np.float32))[core_].std()) / 255. >= .08 and float(core_.sum()) / max(float((a > .3).sum()), 1.) > .5 and (lambda g_: float((g_ > .62 * 255).mean()) > .2 and float((g_ < .3 * 255).mean()) > .1)((lr_ @ np.array([.299, .587, .114], np.float32))[core_]):          # round 12 (owner: 'a white square round Hades / Baldur's Gate on the spine'): ONLY a truly two-sided logo (light fill AND dark outline: Undertale) is put back on a plate; a dark one-body logo (Hades, Baldur's Gate) takes the ordinary pull below. Round 12 (Undertale): the logo has real inner tone structure (black letters in a grey outline) but the re-ink / flip left it too close to the ground, and the pull below would flood it into one flat slab. It goes back as it was printed, on a plate of the opposite extreme
        ys_, xs_ = np.nonzero(a > .3); px0, px1, py0, py1 = max(int(xs_.min()) - 9, 0), min(int(xs_.max()) + 10, w), max(int(ys_.min()) - 9, 0), min(int(ys_.max()) + 10, h); lm_ = float((lr_ @ np.array([.299, .587, .114], np.float32))[core_].mean()) / 255.
        pm = np.zeros((h * 4, w * 4), np.uint8); cv2.rectangle(pm, (px0 * 4, py0 * 4), (px1 * 4 - 1, py1 * 4 - 1), 255, -1); pm = cv2.resize(cv2.GaussianBlur(pm, (0, 0), 3), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.; pm = np.clip((pm - .5) * 6 + .5, 0, 1)
        pc_ = np.array((236, 230, 214) if lm_ < .5 else (24, 22, 20), np.float32); pl_ = float(pc_ @ np.array([.299, .587, .114], np.float32)) / 255.
        if abs(pl_ - bg) < .3: pm = pm * 0.                                                                              # the ground already IS that extreme (a cream label under dark lettering): no plate, just the logo back as printed
        base = reg * (1 - pm[..., None]) + pc_ * pm[..., None]; out[y:y1, x:x1] = base * (1 - a[..., None]) + lr_ * a[..., None]; return out
    chroma_ = (float(((reg.max(-1) - reg.min(-1)) / (reg.max(-1) + 8.))[core_].mean()) if core_.sum() > 30 else 0.)
    lr_chroma_ = 0.
    if not ttl and lr_ is not None and lr_.shape[:2] == (h, w) and core_.sum() > 30:
        lr_chroma_ = float(((lr_.max(-1) - lr_.min(-1)) / (lr_.max(-1) + 8.))[core_].mean())
    if not ttl and max(chroma_, lr_chroma_) >= LOGO_CHROMA_MIN:
        if abs(bg - fg) >= .24: return out           # a colored logo that already clears the engine's color-ink contrast bar must keep its family-matched value; the old 2.1 ratio threshold pushed Soundscape's muted ink to near-black on Noir
        rgba_ = np.dstack((np.clip(reg, 0, 255).astype(np.uint8), np.clip(a * 255, 0, 255).astype(np.uint8)))
        adjusted_ = np.asarray(LG.hue_lift(Image.fromarray(rgba_, 'RGBA'), bg, .24).convert('RGB'), np.float32)
        out[y:y1, x:x1] = reg * (1 - a[..., None]) + adjusted_ * a[..., None]; return out   # color logos need a hue/value move, not the gray-offset shift_tone pass
    if chroma_ >= LOGO_CHROMA_MIN and ((sd_ >= .09 and light_) or (not ttl and cr < 1.4 and bg < .5)):      # (round 13: BG3's bronze logo sat at the SAME tone as the mid-lavender spine (1.02:1); the dark/light coin-toss went dark and flooded it to near-black. A coloured logo on a ground under mid-tone is lifted, keeping its hue)   # round 13 (owner 2026-11-21, Factorio): a COLOURED, shaded logo (orange 3D letters) on a dark spine was moved to a flat cream base (the same grey added on every channel = a washed pastel); it is now EXPOSED up (multiplied, so hue and the shaded sides stay) just to a contrast target
        tg_ = float(np.clip(LOGO_LIFT_CR * (bg + .05) - .05, .25, LOGO_LIFT_MAX)); mu_ = max(float((L * a).sum() / a.sum()), .03); rr_ = float(np.clip(tg_ / mu_, 1., 3.2)); lifted_ = reg * rr_; lifted_ = lifted_ * np.minimum(1., 255. / np.maximum(lifted_.max(-1, keepdims=True), 1.))
        out[y:y1, x:x1] = reg * (1 - m_ / max(k, 1e-3)) + lifted_ * (m_ / max(k, 1e-3)); return out
    if sd_ >= .09:                                                                           # inner tonal structure: shift the whole tonal range (keeps the lettering's shading) instead of flooding it
        bs_ = (.8 if light_ else .24) if ttl else (float(np.clip(2.1 * (bg + .05) - .05, .02, .95)) if light_ else float(np.clip((bg + .05) / 2.1 - .05, .02, .95)))   # live-test 2026-12-15 (Space Wars spine): the same derived target as legible_halo at this pass's 2.1:1 bar, measured on the finished picture; a typeset title (ttl) is judged in linear light above, so it keeps the fixed bases
        sh_ = shift_tone(reg, a, bs_, .5); out[y:y1, x:x1] = reg * (1 - m_ / max(k, 1e-3)) + sh_ * (m_ / max(k, 1e-3)); return out
    out[y:y1, x:x1] = reg * (1 - m_) + tgt * m_; return out

def apply_spine_logo_treatment(out):
    """Apply the Art Director's optional MUTED logo variation after contrast/family re-inking, so later passes cannot turn its softened colors into a blob."""
    if LAYOUT.get('spine_logo_treatment') != 'muted': return out
    sl_ = LAYOUT.get('spine_logo')
    if not sl_: return out
    x_, y_, a_ = sl_; h_, w_ = a_.shape; x1_, y1_ = min(x_ + w_, out.shape[1]), min(y_ + h_, out.shape[0])
    if x_ < 0 or y_ < 0 or x1_ <= x_ or y1_ <= y_: return out
    a_ = np.clip(a_[:y1_ - y_, :x1_ - x_], 0, 1); reg_ = out[y_:y1_, x_:x1_]
    rgba_ = np.dstack((np.clip(reg_, 0, 255).astype(np.uint8), np.clip(a_ * 255, 0, 255).astype(np.uint8)))
    muted_im_ = LG.muted_spine_logo(Image.fromarray(rgba_, 'RGBA'))
    ring_ = (cv2.dilate((a_ > .3).astype(np.uint8), np.ones((9, 9), np.uint8)) - (a_ > .3).astype(np.uint8)) > 0
    if ring_.sum() > 20:
        bg_ = float((reg_[ring_] @ np.array([.2126, .7152, .0722], np.float32)).mean() / 255.)
        if not LG.legible(muted_im_, bg_, .24): muted_im_ = LG.hue_lift(muted_im_, bg_, .24)
    muted_ = np.asarray(muted_im_.convert('RGB'), np.float32)
    out = out.copy(); out[y_:y1_, x_:x1_] = reg_ * (1 - a_[..., None]) + muted_ * a_[..., None]
    return out

LOGO_LUM_GAP = .22; LOGO_LOW_SHARE = .20      # keyline when this share of the logo is within this luminance gap of the ground under it
def _logo_keyline(ink, lg, cx, cy, kw):
    """round 9 (Dave the Diver): a COLOURED logo printed on a ground of its own colour (yellow letters on a gold sleeve) loses those letters; when >22% of its pixels sit within a small colour distance of the ground under it, a hard keyline in the contrasting extreme is added (colours kept)"""
    if kw.get('outline'): return kw
    try:
        x0, y0 = int(cx - lg.width / 2), int(cy - lg.height / 2); box = ink.crop((x0, y0, x0 + lg.width, y0 + lg.height))
        if box.size != lg.size: return kw
        g_ = np.asarray(box.convert('RGB'), np.float32); l_ = np.asarray(lg.convert('RGBA'), np.float32); w = l_[..., 3] > 200
        if w.sum() < 300: return kw
        bg = np.median(g_.reshape(-1, 3), 0); dist = np.sqrt(((l_[..., :3] - bg) ** 2).sum(2))
        wv_ = np.array([.299, .587, .114], np.float32); lgl = (l_[..., :3] @ wv_) / 255.; bgl = cv2.GaussianBlur((g_ @ wv_) / 255., (0, 0), 3)      # the ground under each letter, not one median (a logo over a half-dark picture)
        low_ = float(((np.abs(lgl - bgl) < LOGO_LUM_GAP) & w).sum() / w.sum())      # LT85 (Broken Arrow): a two-tone logo whose darker half has about the ground's own brightness (blue-grey letters on a dark tank) is a different colour but reads as nothing
        if float(((dist < 70) & w).sum() / w.sum()) < .22 and low_ < LOGO_LOW_SHARE: return kw
        gl = float(bg @ np.array([.299, .587, .114]) / 255.); kw = dict(kw); kw['outline'] = 2; kw['outline_col'] = (22, 18, 16) if gl > .38 else (246, 242, 230); return kw
    except Exception: return kw
def spine_contrast(sp, M, flipped):
    """round 8 (owner: 'we already have the symbols cut out - mask them, about half, so some recolour bleeds through but the mark never melts into the ground'): every printed mark (own cut-out mask, `mark_mask`; small text lines by box) is judged by the ground it sits on. (a) the ground around it kept its colour (a design panel the re-ink left alone): the mark is put back as printed; (b) the ground was re-inked and the print's light-dark order kept: the printed mark is blended back through its mask at MARK_KEEP; (c) the re-ink FLIPPED the ground: the mark goes to whichever extreme the new ground leaves room for (full strength on the mask, so it neither melts nor looks stamped: it is the ground's own hue, dark or light)"""
    wv = np.array([.299, .587, .114], np.float32); mm = LAYOUT.get('mark_mask'); mm = np.zeros((H, W), np.float32) if mm is None else mm.copy(); h_, w_ = M.shape[:2]
    boxes = [tuple(it_.box) for it_ in PRINT.items if it_.kind == 'text' and (it_.panel == 'spine' or it_.box[2] < 125) and it_.box[3] - it_.box[1] < 100] + list(LAYOUT.get('mark_boxes', ()))      # small printed lines on the spine (year, imprint, catalogue number, a builder's emblem): masked from their own box where the print differs from its ground; the title (tall) is not one
    lp_ = sp @ wv
    for bx_ in boxes:
        x0_, y0_, x1_, y1_ = max(int(bx_[0]) - 2, 0), max(int(bx_[1]) - 2, 0), min(int(bx_[2]) + 2, w_), min(int(bx_[3]) + 2, H); pt_ = lp_[y0_:y1_, x0_:x1_]
        if pt_.size > 20:
            ya_, yb_, xa_, xb_ = max(y0_ - 7, 0), min(y1_ + 7, H), max(x0_ - 7, 0), min(x1_ + 7, w_); big_ = lp_[ya_:yb_, xa_:xb_]; rg_ = np.ones(big_.shape, bool); rg_[y0_ - ya_:y1_ - ya_, x0_ - xa_:x1_ - xa_] = False
            ref_ = float(np.median(big_[rg_])) if rg_.sum() > 20 else float(np.median(pt_))                          # round 12 (Dave the Diver): the GROUND is read from the ring round the line, not the median of the box: a bold line fills over half its box, its median is the INK, and the whole ground became the 'mark' (a dark rectangle with faint letters in it)
            mm[y0_:y1_, x0_:x1_] = np.maximum(mm[y0_:y1_, x0_:x1_], (np.abs(pt_ - ref_) > .1).astype(np.float32))
    m0 = mm[:, :w_]
    if not m0.any(): return M
    out = M.copy(); lm = M @ wv; k3 = np.ones((3, 3), np.uint8); grp = cv2.dilate((m0 > .3).astype(np.uint8), np.ones((9, 9), np.uint8))
    n_, lab = cv2.connectedComponents(grp, connectivity=8)
    for c in range(1, n_):
        reg = lab == c; core = reg & (m0 > .05); ys_, xs_ = np.nonzero(reg)
        if len(ys_) == 0 or not core.any(): continue
        y0_, y1_, x0_, x1_ = max(ys_.min() - 12, 0), min(ys_.max() + 13, H), max(xs_.min() - 12, 0), min(xs_.max() + 13, w_)
        sub = np.zeros((y1_ - y0_, x1_ - x0_), np.uint8); sub[(reg[y0_:y1_, x0_:x1_])] = 1; ring = (cv2.dilate(sub, np.ones((15, 15), np.uint8)) > 0) & (cv2.dilate(sub, np.ones((5, 5), np.uint8)) == 0)
        if ring.sum() < 30: continue
        gM = float(np.median(lm[y0_:y1_, x0_:x1_][ring])); gS = float(np.median(lp_[y0_:y1_, x0_:x1_][ring])); kk = cv2.GaussianBlur(m0[y0_:y1_, x0_:x1_], (0, 0), .5)[..., None]
        sl = (slice(y0_, y1_), slice(x0_, x1_)); cS = float(np.median(lp_[sl][core[sl]])) - gS; cM = float(np.median(lm[sl][core[sl]])) - gM
        if abs(gM - gS) < .06: out[sl] = M[sl] + (sp[sl] - M[sl]) * kk                                                                         # (a) the ground around it kept its colour: the mark is as printed
        elif abs(cS) < .08 or (cS * cM > 0 and abs(cM) >= min(.22, .5 * abs(cS))): out[sl] = M[sl] + (sp[sl] - M[sl]) * (kk * MARK_KEEP)                                          # (b) re-inked ground, light-dark order kept
        else:                                                                                                                                  # (c) the ground flipped, or the re-ink left the mark under half its printed contrast (a light year on a light ground): it goes to the extreme the new ground leaves room for
            g3 = np.median(M[sl][ring], 0); tg = np.clip(g3 * .3 + .7, 0, 1) if gM < .5 else g3 * .22; out[sl] = M[sl] + (tg - M[sl]) * (np.clip(kk * 1.4, 0, 1) * .88)
    return np.clip(out, 0, 1)

SEAM_MIN = .015; SEAM_MAX = .22; SEAM_TOL = .14      # spine_match: re-inked ground vs the band that kept its print colour: nudge when they differ by SEAM_MIN..SEAM_MAX (0..1 per channel), only for pixels within SEAM_TOL of the ground (letters untouched)
SPINE_SAME_PALETTE = {'bars'}      # families whose spine is drawn in the very inks of the face (checked per cover against the colours, below): no re-ink
def spine_match(T, style, seed, art):
    """(drawn 50/50 match vs contrast when the style leaves it open: owner call 2026-11-01) T: float ink sheet (H,W,3) 0..1. Re-ink the spine strip in the FACE's colourway (a gradient map of its luminance through the picture's dark / mid / light), keeping the spine's own light-dark order so every label stays as legible as before"""
    mode = style.spine_match
    if mode is None:
        if style.family in SPINE_STOCK: mode = 'contrast'; DC.note('spine colour', 'this family prints a stock spine', result='contrast')
        elif style.family in MATCH_ALWAYS: mode = 'match'; DC.note('spine colour', 'this family always matches its spine to the face', result='match')
        else: mode = 'match' if DC.roll('spine colour', random.Random(seed * 71 + 5), .8, 'match the face colours (else contrast)') else 'contrast'        # (legacy constant stream, AD-MAP C)
    if mode != 'match': return T
    x0 = CN.GEO.face_x0; F = T[:, x0 + 8:W - 8]; fm = np.ones(F.shape[:2], bool); bx = LAYOUT.get('box')                      # the colourway is the DESIGN's (frame, ground, stripes, lettering plate), not the picture's: the picture window is left out when the design around it is big enough to read (Retro's purple frame round a red picture: the spine was taking the picture's red)
    if bx is not None:
        wx0, wy0, wx1, wy1 = (int(v_) for v_ in bx); fm[max(wy0, 0):max(wy1, 0), max(wx0 - x0 - 8, 0):max(wx1 - x0 - 8, 0)] = False
    des = F[fm] if fm.mean() > .14 else F.reshape(-1, 3); face = F.reshape(-1, 3); y = face @ np.array([.299, .587, .114], np.float32); yd = des @ np.array([.299, .587, .114], np.float32); o = np.argsort(yd)
    dk = des[o[:max(len(o) // 8, 1)]].mean(0); lt = des[o[-max(len(o) // 16, 1):]].mean(0); sat = des.max(1) - des.min(1); w_ = np.clip(sat - .15, 0, None) * np.clip(yd, .12, .9)
    if w_.sum() <= max(1., .002 * len(des)): sat = face.max(1) - face.min(1); w_ = np.clip(sat - .15, 0, None) * np.clip(y, .12, .9); des = face                  # a neutral design ground (cream paper, black): fall back to the picture's own colour
    md = (des * w_[:, None]).sum(0) / w_.sum() if w_.sum() > 1 else des.mean(0)
    def at(c, lo=None, hi=None):
        l_ = float(c @ np.array([.299, .587, .114], np.float32))
        if lo is not None and l_ < lo: c = c * (lo / max(l_, 1e-3)) if l_ > .02 else np.full(3, lo, np.float32)
        if hi is not None and l_ > hi: c = c * (hi / l_)
        return np.clip(c, 0, 1)
    sp = T[:, :x0]; ys = np.clip(sp @ np.array([.299, .587, .114], np.float32), 0, 1)[..., None]; ys0_ = ys[..., 0].copy()
    sq_ = np.clip((sp[40:H - 40].reshape(-1, 3) * 7.99).astype(np.int32), 0, 7); ix_ = sq_[:, 0] * 64 + sq_[:, 1] * 8 + sq_[:, 2]; cnt_ = np.bincount(ix_, minlength=512); P_ = sp[40:H - 40].reshape(-1, 3)
    cols_ = [P_[ix_ == b_].mean(0) for b_ in np.nonzero(cnt_ >= .10 * len(ix_))[0]]
    dm_ = dom_ground(des) if bx is not None and fm.mean() > .14 else None                                                              # the face design's own main colour must be one of the spine's (a black spine under an orange face is NOT a match)
    if style.family in SPINE_SAME_PALETTE and cols_ and dm_ is not None and any(np.abs(c_ - dm_).max() < .12 for c_ in cols_) and all((np.abs(des - c_).max(1) < .12).mean() >= .08 for c_ in cols_): return T                          # round 8 (owner: 'the top is black on the face, the spine's top went grey-white - find the real fix'): a spine whose big colours ARE already colours of the face DESIGN (the part round the picture window, never a full-bleed picture; Bars: black and tan on both) speaks the face's colourway; re-inking it through a gradient map only turned its black band grey
    gl_ = LAYOUT.get('ground'); gy = np.tile(np.asarray(gl_, np.float32) / 255., (H, 1)) if gl_ is not None else None                  # 1. the family's registered ground
    dom_ = None
    if gy is None and bx is not None and fm.mean() > .14 and len(des) > 4000:                                           # 2. the DOMINANT colour of the design round the picture window (Arcs' charcoal, Bars' / Memphis' black, Gigposter's pink): the edge strips below reach into a picture that starts at the margin and read a mix of its pixels (Bars: a grey-lavender spine beside a black face)
        dom_ = dom_ground(des)
        if dom_ is not None: gy = np.tile(dom_, (H, 1))
    if gy is None: gy = ring_ground(F)                                                                                  # 3. read off the face's OUTER edge strips: flat paper, a flat colour, black, or a vertical gradient (Retro's navy -> purple)
    if gy is not None:
        Gm = gy.mean(0); Lg = float(Gm @ np.array([.299, .587, .114], np.float32)); yg = float(np.median(ys[40:H - 40]))
        if abs(Lg - yg) > .3: ys = 1. - ys; yg = 1. - yg                                                            # light face over a dark spine ground (or the reverse): the spine's tones flip so every label stays legible
        yg = float(np.clip(yg, .1, .9)); G3 = gy[:, None, :]; c0 = np.clip(G3 * .22, 0, 1)
        c2 = np.clip(G3 * .45 + .55, 0, 1) if Lg > .3 else np.clip(G3 * .30 + .70, 0, 1)             # light ink on a dark ground carries the ground's hue (the design's own neon accents are not borrowed)
        lo_ = c0 + (G3 - c0) * np.clip(ys / yg, 0, 1); hi_ = G3 + (c2 - G3) * np.clip((ys - yg) / (1. - yg), 0, 1); gr = np.where(ys < yg, lo_, hi_).astype(np.float32); ch_ = (sp.max(2) - sp.min(2)); wc_ = np.clip((ch_ - .12) / .18, 0, 1)[..., None]
        sg_ = dom_ground(sp[40:H - 40].reshape(-1, 3))                                                                  # the spine's OWN ground colour (Arcs' brown): chromatic, so it used to pass as a stripe accent and survive; it is re-inked unless the face wears that colour too (Brandblock's yellow frame) - then it is the colourway
        if sg_ is not None and (np.abs(des - sg_).max(1) < .15).mean() < .04: wc_ = wc_ * (1 - np.clip(1.4 - np.abs(sp - sg_).max(2) / .11, 0, 1))[..., None]
        flipped = bool(abs(Lg - float(np.median(ys0_[40:H - 40]))) > .3)
        M = np.clip((gr * .94 + sp * .06) * (1 - wc_) + sp * wc_, 0, 1)
        xa_, xb_ = 8, min(x0 - 8, 110); wcb_ = (wc_[:, xa_:xb_, 0] > .5).astype(np.float32); vld_ = np.ones_like(wcb_); sl_ = LAYOUT.get('spine_logo')
        if sl_ is not None:                                                                                                      # round 10 (Dave the Diver): the spine's own title / logo is not 'design ground': a saturated logo spanning the label width made every letter row count as a kept coloured band and its black ground stayed as black bars
            lx_, ly_, la_ = sl_; lm_ = np.zeros((H, x0), np.uint8); ys_, xs_ = max(ly_, 0), max(lx_, 0); sub_ = la_[:H - ys_, :x0 - xs_] if la_.shape[0] and la_.shape[1] else la_; lm_[ys_:ys_ + sub_.shape[0], xs_:xs_ + sub_.shape[1]] = (sub_ > .05)
            vld_ = 1. - cv2.dilate(lm_, np.ones((7, 7), np.uint8))[:, xa_:xb_].astype(np.float32)
        if sl_ is not None:                                                                                                      # round 12: a logo on its own plate, or one with BOTH dark and light parts (Undertale's black letters in a grey outline), keeps its printed tones: the re-ink / flip mapped its dark letters through the ground ramp and the whole logo came out one cream slab
            lx_, ly_, la_ = sl_; pm_ = np.zeros((H, x0), bool); ys_, xs_ = max(ly_, 0), max(lx_, 0); sub_ = la_[:H - ys_, :x0 - xs_]; pm_[ys_:ys_ + sub_.shape[0], xs_:xs_ + sub_.shape[1]] = sub_ > .5
            if pm_.sum() > 300:
                lg_ = ys0_[pm_]; bim_ = float((lg_ < .3).mean()) > .12 and float((lg_ > .42).mean()) > .25
                if LAYOUT.get('spine_logo_plate') or bim_: M = np.where(pm_[..., None], sp, M)
        pv_ = np.zeros((H, x0), np.uint8)                                                                                        # round 12 (Dave the Diver): every printed thing on the spine (emblem, glyphs, title) is excluded from the 'kept coloured band' row test with a wide margin; a coloured emblem or logo halo made whole rows read as design bands and the blue-grey ground was kept across the logo and the emblem
        for it_ in PRINT.items:
            if it_.panel == 'spine' or it_.box[2] < 125: pv_[max(int(it_.box[1]) - 8, 0):max(int(it_.box[3]) + 9, 0), max(int(it_.box[0]) - 8, 0):max(int(it_.box[2]) + 9, 0)] = 1
        for eb_ in LAYOUT.get('emb', ()): pv_[max(int(eb_[1]) - 8, 0):max(int(eb_[3]) + 9, 0), max(int(eb_[0]) - 8, 0):max(int(eb_[2]) + 9, 0)] = 1                              # the round emblem is pasted straight on the picture (not registered)
        vld_ = vld_ * (1. - pv_[:, xa_:xb_].astype(np.float32))
        rows_ = ((wcb_ * vld_).sum(1) / np.maximum(vld_.sum(1), 1.) > .5) & (vld_.sum(1) >= 12)
        rk = cv2.medianBlur(rows_.astype(np.uint8)[:, None] * 255, 41)[:, 0] > 127                  # rows whose design ground kept its colour (the tan lower panel of Bars): the WHOLE band stays as printed, title and marks with it (the title is a minority of the row, so the row's median is still the ground). Per-pixel keeping left the panel blotched round the lettering
        if rk.any() and (~rk).sum() > 60:                                                                                       # round 13 (owner 2026-11-21, Hotline Miami: 'a rectangle highlight round the title, you can see its corner'): the re-inked ground and the band that kept its printed colour are the SAME colour family but not the same colour (a grey tan over a warm tan), so the band edge showed as a hard rectangle. The re-inked ground is nudged onto the kept band's colour (letters / marks untouched: weighted by closeness to the ground)
            gk_ = np.median(sp[rk][:, 8:110].reshape(-1, 3), 0); gm_ = np.median(M[~rk][:, 8:110].reshape(-1, 3), 0); dg_ = float(np.abs(gk_ - gm_).max())
            if SEAM_MIN < dg_ < SEAM_MAX: M = M + (gk_ - gm_) * np.clip(1. - np.abs(M - gm_).max(-1) / SEAM_TOL, 0, 1)[..., None] * (~rk)[:, None, None]
        M = np.where(rk[:, None, None], sp, M)
        T = T.copy(); T[:, :x0] = spine_contrast(sp, M, flipped); return T                  # the design's own colour accents (the stripe stacks) keep their colour: only the neutral ground is re-inked
    c1 = at(md, .25, .62); c0, c2 = at(.35 * dk + .65 * c1 * .3, hi=.15), at(lt, lo=.80)
    rm = np.where(ys < .45, c0 + (c1 - c0) * (ys / .45), c1 + (c2 - c1) * ((ys - .45) / .55)); T = T.copy(); T[:, :x0] = spine_contrast(sp, np.clip(rm * .9 + sp * .1, 0, 1), False); return T

_STEAM = {}
def platform_mark(col, size=54):
    """the official Steam mark (SVG from thesvg.org, baked to Assets/steam_mark.png by svg_mark.py; the SGDB fan covers print it above the VHS box) as a one-colour RGBA mark; falls back to a plain ring if the asset is missing"""
    if 'm' not in _STEAM:
        try: _STEAM['m'] = Image.open(os.path.join(ASSET_DIR, 'steam_mark.png')).convert('L')
        except Exception: _STEAM['m'] = None
    m = _STEAM['m']; a = (m.resize((size, size), Image.LANCZOS) if m is not None else Image.new('L', (size, size), 0))
    if m is None: ImageDraw.Draw(a).ellipse([2, 2, size - 3, size - 3], outline=255, width=3)
    return Image.merge('RGBA', (*[Image.new('L', (size, size), c) for c in col], a))

_GLY = {}
def glyph_mask(name):
    """a pooled single-ink logo (Assets/glyphs/<name>.png, white on alpha, built by Scipts/build_glyphs.py) as an 'L' mask, None when the asset is missing"""
    if name not in _GLY:
        try: _GLY[name] = Image.open(os.path.join(ASSET_DIR, 'glyphs', name + '.png')).split()[3]
        except Exception: _GLY[name] = None
    return _GLY[name]

def glyph_mark(name, col, w=None, h=None):
    """the pooled logo `name` tinted one colour as RGBA, fitted to width w (or height h)"""
    a = glyph_mask(name)
    if a is None: return None
    LAYOUT.setdefault('glyphs', []).append(name); sc = (w / a.width) if w else (h / a.height); a = a.resize((max(2, round(a.width * sc)), max(2, round(a.height * sc))), Image.LANCZOS)
    return Image.merge('RGBA', (*[Image.new('L', a.size, c) for c in col], a))

SPINE_STEAM = (('circle', .34), ('glyph', .26), ('stack', .26), ('tile', .14))                                  # which Steam mark a spine gets: the round badge, the bare claw (no circle), claw over the wordmark, the app tile
SPINE_FMT = (('dolby_box', 70, .24), ('dolby_modern', 64, .16), ('dolby_dd', 34, .16), ('hifi_block', 44, .14), ('hifi_vhs_stereo', 56, .1), ('hifi_vhs_dolby', 58, .07), ('vhs_box', 62, .06),
            ('hifi_stack', 72, .3), ('hifi_stack_vhs', 62, .2), ('fmt_vhsc', 66, .05), ('fmt_hi8', 62, .04), ('fmt_betacam', 70, .03), ('fmt_beta', 36, .02), ('fmt_8', 34, .02),
            ('gl_crosshair', 36, .03), ('gl_striped_circle', 38, .03), ('gl_globe', 38, .02), ('gl_orbit', 62, .02), ('gl_dotgrid', 34, .02), ('gl_sparkle', 34, .02), ('gl_arrows4', 34, .02), ('gl_wave', 66, .03), ('gl_pill_dots', 66, .02), ('gl_halftone_ring', 40, .02))      # (glyph, width px on the 91 px spine label, weight)

def spine_patch(ink, w, h, ys, std=.045, gap=8):
    """first quiet spot (x centred on the spine, y from `ys`) of size w x h: flat enough, clear of every protected / registered print on either panel; (x, y, mean tone) or None"""
    a = np.asarray(ink.convert('L'), np.float32) / 255; x = int(CN.GEO.spine_x1 / 2 - w / 2) if hasattr(CN.GEO, 'spine_x1') else 34; x = max(8, min(x, 119 - w - 8))
    fixed_ = [tuple(b_) for b_ in LAYOUT.get('emb', ())] + ([tuple(LAYOUT['vhs_rect'])] if LAYOUT.get('vhs_rect') else [])                  # round 12 (owner: the little circle and the glyph beside it were jammed together): the pasted emblems / thumbnail and the VHS box are not in the registry, so a mark used to land touching them; keep the same breathing room as to any other print
    for y in ys:
        if any(_ov((x - gap - 6, y - gap - 6, x + w + gap + 6, y + h + gap + 6), b_) > 0 for b_ in fixed_): continue
        p = a[y:y + h, x:x + w]; pp = a[max(y - 10, 0):y + h + 10, max(x - 10, 0):x + w + 10]                                  # round 8: the padded rect must be quiet too (an unregistered print - a barcode, a rule - right beside the mark)
        if p.size == 0 or y + h > H - 12 or float(p.std()) > std or float(pp.std()) > std * 1.5 or obstacle_pen((x - 14, y - 14, x + w + 14, y + h + 14)) > .0 or any(it_.panel == 'spine' and _ov((x - gap - (18 if it_.kind in ('spine glyph', 'platform mark') else 0), y - gap - (18 if it_.kind in ('spine glyph', 'platform mark') else 0), x + w + gap + (18 if it_.kind in ('spine glyph', 'platform mark') else 0), y + h + gap + (18 if it_.kind in ('spine glyph', 'platform mark') else 0)), it_.box) > 0 for it_ in PRINT.items): continue
        return x, y, float(p.mean())
    return None
def mark_groups(name):
    """what a pooled mark SAYS (for the owner's no-repeat rule: nothing twice within the spine, nothing twice within the face): Dolby / Hi-Fi / VHS / Steam, else the glyph itself"""
    g = {k for k in ('dolby', 'hifi', 'vhs', 'steam') if k in name}
    return g or {name}
def spine_marks(ink, m, seed, st):
    """round 6 (owner): every family's spine pools from the same marks - the Steam platform marks (badge, claw, claw + wordmark, tile) and the format / sound / ornament glyphs of SPINE_FMT. How many = SPINE_BASE[family] x busy / .45 (0 at busy 0, up to 3); each lands in a quiet patch of the spine clear of every other print (low cluster above the VHS box, or up top), and nothing that is already on the spine is said twice. Replaces spine_platform (~22 %) + spine_format (~34 %), which ignored `busy`"""
    b = .45 if st.busy is None else float(st.busy); r_ = random.Random(seed * 59 + 3); n = min(3, int(SPINE_BASE.get(st.family, 1.2) * b / .45 + r_.random())); LAYOUT['spine_n'] = 0
    if n <= 0: return
    taken = set()
    for g_ in LAYOUT.get('glyphs', []): taken |= mark_groups(g_)
    pool = [('steam:' + k, w * 1.5) for k, w in SPINE_STEAM] + [(nm, wt) for nm, _, wt in SPINE_FMT]; wd = {nm: w for nm, w, _ in SPINE_FMT}; sizes = {'circle': (50, 50), 'glyph': (62, 25), 'stack': (54, 40), 'tile': (46, 46)}
    lo = tuple(range(770, 400, -20)); hi = tuple(range(14, 330, 20)); zone0 = r_.random() < .65
    while pool and LAYOUT['spine_n'] < n:
        name = r_.choices([p[0] for p in pool], [p[1] for p in pool])[0]; pool = [p for p in pool if p[0] != name]; steam = name.startswith('steam:'); gs = {'steam'} if steam else mark_groups(name)
        if gs & taken: continue
        if steam: kind = name[6:]; w, h = sizes[kind]
        else:
            a = glyph_mask(name)
            if a is None: continue
            w = wd[name]; h = max(12, round(a.height * w / a.width))
        pt = None; zi_ = LAYOUT['spine_n'] + (0 if zone0 else 1)                                                                              # round 7 (owner: 'that symbol placement SUCKS'): marks bracket the title - one low, the next high - instead of piling up in the low cluster against the info box; 26 px clear of every other spine print
        for ys in ((lo, hi) if zi_ % 2 == 0 else (hi, lo)):
            pt = spine_patch(ink, w, h, ys, std=.05, gap=26)
            if pt: break
        if pt is None: continue
        x, y, mean = pt; col = (246, 240, 224) if mean < .5 else (24, 20, 20)
        im = platform_mark(col, 50) if (steam and kind == 'circle') else glyph_mark({'glyph': 'steam_glyph', 'stack': 'steam_stack', 'tile': 'steam_tile'}[kind] if steam else name, col, w=w)
        if im is None: continue
        if steam: stamp(ink, im.convert('RGB'), (x + (w - im.width) // 2, y + (h - im.height) // 2), 'platform mark', im.split()[3], tags=('platform',), panel='spine')
        else: stamp(ink, im.convert('RGB'), (x, y), 'spine glyph', im.split()[3], panel='spine')
        taken |= gs; LAYOUT['spine_n'] += 1
