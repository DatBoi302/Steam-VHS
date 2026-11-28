"""Family "layered": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
from PIL import Image
import extend_lab as XL
import logo_engine as LG
import vhs_scan as VS
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, BLACK
from engine.draw import font, swidth, mask_to_window
from engine.focus import title_free, _ov, prot_win
from engine.art_look import ink_treat
from engine.parts import (
    spine_classic, wide_art, is_wide, fit_extend_raw, paste_arr, text_shadow, stripe_set, vhs_code, hero_window, hero_ok, overlay_logo, stripe_bands,
    stripe_layer)
from engine.labels import slot

def quiet_place(A, lh, ratio=1.35):
    """'top' / 'foot' = the end of picture A (float RGB) whose logo-sized band has clearly less edge energy (calmer = more legible), None when they are alike"""
    g = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)); b = int(lh + 90)
    et, ef = float(e[:b].mean()), float(e[-b:].mean())
    return 'top' if et * ratio < ef else 'foot' if ef * ratio < et else None

def build_layered(art, m, st, pal, plan, n, seed):
    """full-bleed picture + a VHS stripe set printed OVER it + (when a depth map is available) the subject cut out and put back IN FRONT of the stripes: three layers of depth.
    No depth: the stripes are placed where they do not cross faces / baked titles. The baked title is never covered."""
    r = random.Random(seed * 67 + 5); FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink); d.rectangle([119, 0, W, H], fill=BLACK); spine_classic(ink, d, m, st, pal)
    hero, logo = ASSETS.get('hero'), ASSETS.get('logo'); HA = hero_window(hero, FW, H, seed) if hero is not None and logo is not None else None; use_hero = HA is not None and hero_ok(HA) and ASSETS.get('depth') is None            # with a depth map the capsule path wins: its subject can stand in front of the stripes
    if use_hero: A = np.clip(HA, 0, 1)                                                                  # title-free key art; the real logo is composited IN FRONT of the stripes afterwards
    elif is_wide(art): A = np.asarray(wide_art(art, FW, H, n, seed), np.float32); A = np.clip(A, 0, 1)
    else:
        A = fit_extend_raw(art, FW, H, seed)
        if A.shape[0] < H: A = np.concatenate([A, XL.extend_side(A, H - A.shape[0], seed + 3, 'bottom', 'soft')], 0)
        A = A[:H]
    fg0_ = (FOCUS.get('fg') if FOCUS.get('fg') is not None else FOCUS.get('fg_soft')) if FOCUS and FOCUS.get('art') is art else (FOCUS.get('fg') if FOCUS else None)
    fg = mask_to_window(fg0_, FW, H) if FOCUS and not use_hero else None; pw = prot_win(FW, H) if FOCUS else []; lplace = r.choice(['top', 'foot'])
    use_logo = bool(use_hero or (logo is not None and title_free(art)))                                    # v3: a capsule with no title of its own takes the real logo too (no hero needed)
    if use_logo:
        lgf = LG.fit(logo, FW - 70, 190); bx_ = lambda top_: (FW / 2 - lgf.width / 2 - 14, (44 if top_ else H - 44 - lgf.height) - 14, FW / 2 + lgf.width / 2 + 14, (44 + lgf.height if top_ else H - 44) + 14)
        ovs_ = {t_: sum(w_ * _ov(bx_(t_), b_) for b_, w_, kd_ in pw if kd_ == 'face') for t_ in (True, False)}
        if ovs_[True] != ovs_[False]: lplace = 'top' if ovs_[True] < ovs_[False] else 'foot'                  # the logo goes where it covers fewer faces
        else: lplace = quiet_place(A, lgf.height) or lplace                                                    # no face decides: the logo goes on the calmer band (a title over foliage / debris is unreadable)
    if use_logo: lgf = LG.fit(logo, FW - 70, 190); pw = list(pw) + [((FW / 2 - lgf.width / 2 - 14, (44 if lplace == 'top' else H - 44 - lgf.height) - 14, FW / 2 + lgf.width / 2 + 14, (44 + lgf.height if lplace == 'top' else H - 44) + 14), 3., 'title')]
    gm = mask_to_window(VS.glyph_mask(np.asarray(art.convert('RGB')), FOCUS['title']), FW, H) if FOCUS and FOCUS.get('title') and FOCUS.get('art') is art and not use_hero else None       # the baked title's own pixels
    if gm is not None: fg = gm if fg is None else np.maximum(fg, gm)
    am = cv2.cvtColor(np.uint8([[np.clip(A.reshape(-1, 3).mean(0) * 255, 0, 255)]]), cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32); sc_ = []
    for nm_ in ('rainbow', 'sunset', 'cool', 'art'):                                                    # the stripe set that stands out most from the picture's overall colour
        cs_ = cv2.cvtColor(np.uint8([stripe_set(nm_, pal)]), cv2.COLOR_RGB2LAB)[0].astype(np.float32); sc_.append((float(np.linalg.norm(cs_ - am, axis=1).min()) + r.uniform(0, 14), nm_))
    name = max(sc_)[1]; cols = stripe_set(name, pal); ncol = min(len(cols), r.choice([3, 3, 4, 4, 5])); cols = cols[:ncol] if r.random() < .5 else cols[-ncol:]
    kind = r.choices(['diag', 'horiz'], [.62, .38])[0]; th = r.choice([34, 40, 46, 52]); wid = r.uniform(15, 25) * (FW / 477.)
    th_r = np.deg2rad(th if kind == 'diag' else 0.); lo = -(ncol * wid); hi = FW * np.sin(th_r) + H * np.cos(th_r) + wid
    sal_q = None
    if fg is None:                                                                                      # no subject mask: keep the stripes off the busiest (= most important) part of the picture
        g_ = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2); sal_q = cv2.GaussianBlur(np.abs(cv2.Sobel(g_, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g_, cv2.CV_32F, 0, 1)), (0, 0), 14); sal_q = cv2.resize(sal_q, (FW // 4, H // 4)); sal_q = sal_q / (float(sal_q.sum()) + 1e-6)
    lum_ = cv2.cvtColor(np.clip(A, 0, 1).astype(np.float32), cv2.COLOR_RGB2GRAY); brm = cv2.resize(cv2.dilate(((lum_ > .72) & (cv2.GaussianBlur(np.abs(cv2.Sobel(lum_, cv2.CV_32F, 1, 0)), (0, 0), 2) > .02)).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (FW // 4, H // 4), interpolation=cv2.INTER_AREA)       # pale, contrasty pixels = lettering / emblems that a pale stripe set would swallow
    gq = brm if float(brm.sum()) > 4 else None
    def search(kind, th):
        th_r = np.deg2rad(th if kind == 'diag' else 0.); lo = -(ncol * wid); hi = FW * np.sin(th_r) + H * np.cos(th_r) + wid
        cands = np.arange(lo + ncol * wid * .5, hi - ncol * wid * .5, 9.); best = (1e9, cands[len(cands) // 2], 0.)
        for p0 in cands:                                                                                    # place the set where it hurts the fewest titles / faces and sits in the lower half
            idx, cov = stripe_bands(FW // 4, H // 4, kind, ncol, wid / 4, th, p0 / 4); band = cov > .5; cost = 0.; hit = 0.
            for (x0, y0, x1, y1), w_, kd in pw:
                if kd == 'face' and fg is not None: continue                                               # the subject will stand in front of the stripes anyway
                cx0, cy0, cx1, cy1 = [max(0, int(v_ / 4)) for v_ in (x0, y0, x1, y1)]; box = band[cy0:cy1 + 1, cx0:cx1 + 1]
                cost += (9. if kd == 'title' else 1.5) * float(box.mean()) if box.size else 0.      # titles stay clear (x3 stronger: a pale stripe under pale baked lettering ate 'PRIME TIME' on The Finals)
                if kd == 'title' and box.size: hit = max(hit, float(box.mean()))
            if gq is not None: gh = float((gq * band).sum()) / (float(gq.sum()) + 1e-3); cost += 12. * gh; hit = max(hit, gh * 1.6)                  # the baked lettering's own pixels: stripes may sit behind them but a pale set under pale glyphs eats them
            if sal_q is not None: cost += 6. * float((sal_q * band[:sal_q.shape[0], :sal_q.shape[1]]).sum())
            yc = (p0 + ncol * wid / 2 - (FW / 2) * np.sin(th_r)) / max(np.cos(th_r), .3) if kind == 'diag' else p0 + ncol * wid / 2; cost += .0016 * abs(yc - .70 * H) / max(1., H / 900)
            if cost < best[0]: best = (cost, p0, hit)
        return best
    best = search(kind, th)
    if kind == 'diag' and best[2] > .08: kind, th = 'horiz', 0; best = search(kind, th)             # no diagonal clears the lettering (a title at the top AND the foot): a flat band between them instead
    Cp, cov = stripe_layer(FW, H, kind, cols, wid, th, best[1]); cov = cov * .96
    out = A * (1 - cov[..., None]) + Cp * .96
    if fg is not None: f_ = np.clip(fg, 0, 1)[..., None] * (cov[..., None] > .02); out = out * (1 - f_) + A * f_                       # layer 3: the subject, in front of the stripes
    out = ink_treat(np.clip(out, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink); LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['layered'] = (kind, fg is not None)
    if use_logo: overlay_logo(ink, out, FX0, 0, logo, st.logo_mode or 'auto', cols[len(cols) // 2], FW, lplace); d = ImageDraw.Draw(ink)
    WH = (250, 248, 240); lines = [('VHS', 'bebas', 50), (vhs_code(m), 'bebas', 40), (r.choice(['2-4-6 HRS.', 'HI-FI STEREO', 'HIGH GRADE']), 'semi', 20)]; wmax = max(swidth(t, font(k, sz), 1) for t, k, sz in lines); hh = sum(sz + 4 for _, _, sz in lines)
    rc = slot(int(wmax) + 20, hh + 12, ['br', 'bl', 'tr', 'tl'], drop_at=.06)
    if rc:
        y = rc[1] + 8
        for t, k, sz in lines: text_shadow(ink, (rc[2] - 10 - swidth(t, font(k, sz), 1) / 2, y + sz / 2), t, font(k, sz), WH, blur_r=3, off=(1, 2), alpha=.7, sp=1); y += sz + 4
    return ink
