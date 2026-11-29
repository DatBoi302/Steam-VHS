"""The printed-art look (ART_FX): engrave / screen / lines ramps, keep masks, ink_treat, treat_art.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import math, os
import numpy as np, cv2
from PIL import Image
import vhs_scan as VS
from engine.state import FOCUS, ART_FX
from engine.base import FOCUS_ON
from engine.family_tables import FX_FAMS
import engine.decide as DC
from engine.draw import hsv_to_rgb, hue_stats, subject_edges, mask_to_window
from engine.fit import extend_art
from engine.focus import _LOGO_GM, _merge_logo_gm, focus_prot, note_map, prot_win

STENCIL_LOCAL = float(os.environ.get('VHS_STENCIL_LOCAL', .4))      # share of the stencil look's tone that is judged locally (0 = the old global thresholds)
EXACT_BLEED = float(os.environ.get('VHS_EXACT_BLEED', .35)); EXACT_TEX = float(os.environ.get('VHS_EXACT_TEX', 1.0))      # round 12 (owner): the title is masked but must not look pasted on: it takes this share of the look's COLOUR and the look's own fine texture (halftone / hatch / grain) at this strength
EXACT_KEEP = float(os.environ.get('VHS_EXACT_KEEP', 1.0)); EXACT_SOFT = float(os.environ.get('VHS_EXACT_SOFT', .6))       # an exact (logo-shaped) title mask: how much of the original the glyph pixels keep, and the edge feather in px
FX_TITLE_KEEP = {'comic': .9, 'stencil': .85, 'pop': .75, 'engrave': .75, 'riso': .7, 'posterize': .6, 'gradmap': .55}      # how much of the ORIGINAL a baked title's glyph pixels keep (the owner's idea: ease the look off on the name, feather the edge)
FX_FACE_KEEP = {'comic': .7, 'stencil': .88, 'pop': .65, 'engrave': .75, 'riso': .5, 'posterize': .65, 'gradmap': .35}      # a half-strength keep reads as a ghostly double exposure: the face either stays itself or the look owns it
FX_KINDS = ['gradmap', 'posterize', 'riso', 'pop', 'stencil', 'engrave', 'comic']; FX_KIND_W = [.04, .03, .03, .025, .03, .025, .02]
FX_RAMPS = [((18, 22, 56), (214, 60, 92), (255, 214, 150)), ((10, 40, 52), (40, 150, 150), (246, 228, 176)), ((52, 10, 28), (222, 72, 40), (255, 226, 120)), ((20, 16, 40), (120, 70, 190), (255, 170, 200)),
            ((14, 28, 24), (70, 140, 90), (235, 230, 170)), ((30, 24, 20), (176, 120, 64), (244, 230, 200)), ((8, 18, 44), (30, 110, 200), (250, 240, 200)), ((40, 12, 12), (190, 40, 36), (250, 220, 190))]
def ring_ground(F):
    """per-row ground colour (H, 3) of a face F (H, w, 3 float 0..1) from its outer edge strips, or None when the strips are not a flat design ground (a full-bleed picture reaches the edge: its strip is noisy)"""
    h = F.shape[0]; L = F[:, 6:20]; R = F[:, -20:-6]; both = np.concatenate([L, R], 1)
    g = np.median(both, 1)                                                                                      # (h, 3) median over both strips
    g = cv2.GaussianBlur(g[:, None, :], (0, 0), 14)[:, 0, :]; dev = np.abs(both - g[:, None, :]).max(2); coh = float((dev < .12).mean())
    return g.astype(np.float32) if coh > .62 else None

def dom_ground(P, tol=.13, share=.22):
    """(3,) float32 dominant colour of pixels P (n, 3) 0..1, or None when no colour covers `share` of them (within `tol` of the modal 8-level bin's mean)"""
    q = np.clip((P * 7.99).astype(np.int32), 0, 7); ix = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]; top = int(np.argmax(np.bincount(ix, minlength=512)))
    sel = np.abs(P - P[ix == top].mean(0)).max(1) < tol
    return np.median(P[sel], 0).astype(np.float32) if sel.mean() >= share else None

MARK_KEEP = .6

FLAT_SHARE_T = .45; ENGRAVE_FLAT_W = .25      # AD lean (owner 2026-11-21): a picture that is mostly ONE flat tone (share of its modal colour > FLAT_SHARE_T) gets ruled engraving lines across the whole ground; the engrave look's draw weight is multiplied by ENGRAVE_FLAT_W there (a dice roll that leans away, never a ban)
def flat_share(art):
    """share of the picture taken by its single most common colour (5 bits per channel, 96x144 thumbnail): ~.6 for Cuphead's yellow, ~.05 for a painted scene"""
    try:
        a = np.asarray(art.convert('RGB').resize((96, 144), Image.BILINEAR)).astype(np.int32) >> 3; k = (a[..., 0] << 10) | (a[..., 1] << 5) | a[..., 2]; return float(np.bincount(k.ravel()).max()) / k.size
    except Exception: return 0.
def fx_weights(art):
    """(kinds, weights) for the random art-look draw: the base weights, with engrave leaning away on a mostly flat picture"""
    w = [.80] + list(FX_KIND_W)
    if flat_share(art) > FLAT_SHARE_T: w[1 + FX_KINDS.index('engrave')] *= ENGRAVE_FLAT_W
    return ['none'] + FX_KINDS, w

COLOUR_DRIVEN_T = .70      # luma spread / chroma spread of the picture below which its structure lives in HUE, not brightness
def colour_driven(art):
    """LT88: True when the picture is told apart by colour more than by brightness (flat low-poly / vector art: ski lifts .65, Crystal Crisis .55; painted or photographic art .9 and up): a hard luminance ink (the noirpanel two-tone) turns it into black blobs"""
    try:
        lab = cv2.cvtColor(np.asarray(art.convert('RGB').resize((150, 225))), cv2.COLOR_RGB2LAB).astype(np.float32); sl = float(lab[..., 0].std()) / 255. * 100.; sc = float(np.sqrt(lab[..., 1].var() + lab[..., 2].var()))
        return sc > 1e-3 and sl / sc < COLOUR_DRIVEN_T
    except Exception: return False

HIGHKEY_MED = .62      # LT88: the median luma above which a hard art look is dropped
DARK_ART_P85 = .40      # LT61: the 85th-percentile luma below which a hard art look is swapped for the soft colour map

def set_art_fx(style, seed, art, soft_only=False):
    """choose this cover's printed-art look (deterministic, own RNG stream): the picture is graded INTO the design's inks instead of the design matching the picture"""
    import random as _r
    ART_FX.clear(); kind = style.art_fx
    if kind is None:
        if style.family in FX_FAMS: kind = DC.pick('art look', _r.Random(seed * 131 + 17), list(zip(*fx_weights(art))), why='how the picture is printed (engrave leans away on a mostly flat picture)', reads='picture flatness')        # (legacy constant stream, AD-MAP C)
        else: kind = 'none'; DC.note('art look', 'this family prints the picture as it is', result='none')
    elif style.art_fx is not None: DC.note('art look', 'set by the style', result=kind)
    if soft_only and kind not in (None, 'none', 'gradmap'): kind = 'none'; DC.note('art look', 'an inpainted capsule: only soft looks (a hard look shows the painted-out seam)', result='none')                                   # an inpainted capsule: posterising / halftoning amplifies the faint seam of the painted-out title into a ghost band
    if kind not in (None, 'none', 'gradmap') and subject_edges(cv2.cvtColor(np.asarray(art.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32)) < .11: kind = 'gradmap'; DC.note('art look', 'a hazy picture has no detail to quantise: the soft colour-map look', result='gradmap')      # a hazy, blurred render (Aim Lab) has no detail to quantise: posterise / stencil / comic turn its smooth gradients into lumpy contour blobs, so only the soft colour-map look runs
    if kind not in (None, 'none', 'gradmap') and float(np.percentile(np.asarray(art.convert('L'), np.float32) / 255., 85)) < DARK_ART_P85: kind = 'none'; DC.note('art look', 'a dark picture has no highlights to quantise: a hard look (stencil, poster, riso ...) turns the subject into a flat blob (LT61 / LT52); printed plain instead (the colour map leaves the un-mapped baked-title box as a grey band under the logo, LT67)', result='none')
    if kind not in (None, 'none', 'gradmap') and float(np.median(np.asarray(art.convert('L'), np.float32) / 255.)) > HIGHKEY_MED: kind = 'none'; DC.note('art look', 'a high-key picture (mostly snow / sky / paper white) has nothing to cut a stencil from: the three inks turn it into black blobs on paper (LT88)', result='none')
    if kind in (None, 'none'): return
    r = _r.Random(seed * 131 + 19); hh, ss, vv = hue_stats(art)[0], 0, 0
    mid_h = [cv2.cvtColor(np.uint8([[c[1]]]), cv2.COLOR_RGB2HSV)[0, 0, 0] * 2. for c in FX_RAMPS]; dist = [min(abs(m_ - hh), 360 - abs(m_ - hh)) for m_ in mid_h]
    ramp = r.choices(FX_RAMPS, [math.exp(-d_ / 140.) for d_ in dist])[0] if r.random() < .5 else gen_ramp(hh, r); ART_FX.update(kind=kind, ramp=ramp, seed=seed, rr=r.random())

def gen_ramp(hh, r):
    """procedural split-toned 3-ink ramp (shadow, mid, light) around the art's hue: hues travel one way so the picture reads as one colourway, not a stock gradient"""
    hs = hh + r.choice([-60, -30, 0, 150, 180, 210]); sg = r.choice([-1, 1]); h1 = hs + sg * r.uniform(25, 75); h2 = h1 + sg * r.uniform(15, 65)
    return (hsv_to_rgb(hs % 360, r.uniform(.6, .9), r.uniform(.16, .26)), hsv_to_rgb(h1 % 360, r.uniform(.62, .85), r.uniform(.7, .88)), hsv_to_rgb(h2 % 360, r.uniform(.18, .4), r.uniform(.93, 1.)))

def _keep_mask(h, w):
    """(h,w,1) soft mask of the baked-title boxes inside the picture (ART_FX['keep']), 1 = keep the lettering legible"""
    kp = np.zeros((h, w), np.float32)
    for x0_, y0_, x1_, y1_ in ART_FX.get('keep', []): cv2.rectangle(kp, (max(int(x0_) - 8, 0), max(int(y0_) - 8, 0)), (min(int(x1_) + 8, w), min(int(y1_) + 8, h)), 1., -1)
    return cv2.GaussianBlur(kp, (0, 0), 5)[..., None]

def _screen(h, w, deg, cs):
    """tiled dot-screen field 0..1 (1 = dot centre) at angle deg, cell size cs px"""
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); a_ = np.deg2rad(deg); u_ = (xx_ * np.cos(a_) + yy_ * np.sin(a_)) / cs; v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / cs
    return (np.cos(u_ * 2 * np.pi) * np.cos(v_ * 2 * np.pi)) * .5 + .5

def _lines(h, w, deg, sp, warp):
    """engraving line field: triangle wave 0..1 across lines at angle deg, spacing sp px, phase wobbled by the warp field"""
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); a_ = np.deg2rad(deg); v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / sp + warp
    return np.abs((v_ % 1.) * 2 - 1)

def art_look(A):
    """float art (h,w,3) 0..1 -> the cover's printed-art look (ART_FX): gradient-mapped, flat-ink posterised or two-ink halftone"""
    k = ART_FX['kind']; h, w = A.shape[:2]; A = np.clip(A, 0, 1).astype(np.float32); L = cv2.cvtColor(A, cv2.COLOR_RGB2GRAY); lo, hi = np.percentile(L, 1.5), np.percentile(L, 98.5); t = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1)
    c0, c1, c2 = (np.array(c, np.float32) / 255 for c in ART_FX['ramp'])
    ramp = lambda t_: np.where(t_[..., None] < .5, c0 + (c1 - c0) * (t_[..., None] * 2), c1 + (c2 - c1) * ((t_[..., None] - .5) * 2))
    if k == 'gradmap': ts = t * t * (3 - 2 * t); return np.clip(ramp(.55 * ts + .45 * t) * .93 + A * .07, 0, 1)
    if k == 'posterize':
        u = (np.clip(A, 0, 1) * 255).astype(np.uint8)
        for _ in range(2): u = cv2.bilateralFilter(u, 7, 40, 7)
        hsv = cv2.cvtColor(u, cv2.COLOR_RGB2HSV).astype(np.float32); hsv[..., 2] = np.round(hsv[..., 2] / 255 * 4.4) / 4.4 * 255; hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255)
        P = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) / 255; return np.clip(P * .78 + ramp(t) * .22, 0, 1)
    if k == 'pop':                                   # Ben-Day CMYK dots on cream paper, pushed saturation
        g_ = A.mean(2, keepdims=True); P = np.clip(g_ + (A - g_) * 1.35, 0, 1); P = np.clip((P - .5) * 1.12 + .5, 0, 1); P = cv2.GaussianBlur(P, (0, 0), 1.3); kk = 1 - P.max(2); den = np.maximum(1 - kk, 1e-3)
        cov = [(1 - P[..., 0] - kk) / den, (1 - P[..., 1] - kk) / den, (1 - P[..., 2] - kk) / den, kk * 1.25]; inks = [(0, .66, .9), (.92, .1, .52), (1, .9, .1), (.1, .09, .1)]; out = np.broadcast_to(np.array([.96, .93, .85], np.float32), A.shape).copy()
        for cv_, ang, ink in zip(cov, (15, 75, 0, 45), inks):
            m_ = cv2.GaussianBlur(np.clip((np.clip(cv_, 0, 1) * 1.15 - (1 - _screen(h, w, ang, 7.5))) * 9, 0, 1), (0, 0), .45); out *= 1 - m_[..., None] * (1 - np.array(ink, np.float32) * .96)
        return np.clip(out, 0, 1)
    if k == 'stencil':                               # three flat inks, cut-paper edges: hard thresholds with a wobbled boundary, speckle removed
        rng_ = np.random.RandomState(ART_FX['seed'] % 2 ** 31); nz = cv2.GaussianBlur(rng_.rand(h, w).astype(np.float32), (0, 0), 2.2); nz = (nz - nz.mean()) / max(nz.std(), 1e-3)
        tc = cv2.createCLAHE(2.2, (4, 6)).apply(cv2.bilateralFilter(cv2.bilateralFilter((t * 255).astype(np.uint8), 9, 28, 7), 9, 28, 7)).astype(np.float32) / 255; t0_ = cv2.GaussianBlur(tc, (0, 0), 1.0); tt = t0_ + nz * .03
        if STENCIL_LOCAL > 0:                                                                                  # round 12 (Doom: 'looks like the things melted'): global thresholds turn a dark figure into ONE black blob. Where the picture has real local structure (armour folds, hair, cloth) part of the tone is judged against its own neighbourhood and keeps them as the middle ink; flat areas (a cartoon's ground, a sky) keep the global thresholds
            tl_ = cv2.GaussianBlur(t0_, (0, 0), 26); dv_ = t0_ - tl_; sr_ = np.sqrt(cv2.GaussianBlur(dv_ * dv_, (0, 0), 26)); wl_ = cv2.GaussianBlur(np.clip((sr_ - .03) / .05, 0, 1), (0, 0), 6)
            loc_ = cv2.GaussianBlur(np.clip(.5 + dv_ / (4. * (sr_ + .035)) * .9, 0, 1), (0, 0), 1.8); tt = tt + (loc_ - t0_) * STENCIL_LOCAL * wl_
        q1, q2 = _off_plateau(tt, np.percentile(tt, (30, 70))); lv = (tt > q1).astype(np.uint8) + (tt > q2).astype(np.uint8); lv = cv2.medianBlur(lv * 120, 5).astype(np.int32) // 120
        cols = np.stack([c0, c1, c2]).astype(np.float32); out = np.clip(cols[np.clip(lv, 0, 2)] * .92 + A * .08, 0, 1)
        lb_ = cv2.cvtColor(cv2.GaussianBlur(A, (0, 0), 1.5), cv2.COLOR_RGB2LAB); gm_ = np.zeros((h, w), np.float32)
        for ci_, sc_ in ((0, 1 / 100.), (1, .8 / 128.), (2, .8 / 128.)): c_ = lb_[..., ci_] * sc_; gm_ += cv2.Sobel(c_, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(c_, cv2.CV_32F, 0, 1) ** 2
        gm_ = np.sqrt(gm_); ln_ = cv2.GaussianBlur(np.clip((gm_ - np.percentile(gm_, 90)) / max(np.percentile(gm_, 99) - np.percentile(gm_, 90), 1e-4), 0, 1), (0, 0), .6)[..., None]      # round 9: ink linework along every strong edge of tone OR colour: a figure the flat thresholds merge into its ground (Celeste's jacket on green) stays drawn
        out = out * (1 - .7 * ln_) + c0 * .7 * ln_
        kp = _keep_mask(h, w)                                                                             # a baked title keeps its lettering: soft gradient-map there instead of flat cut-outs
        return out * (1 - kp) + np.clip(ramp(cv2.GaussianBlur(t, (0, 0), .6)) * .93 + A * .07, 0, 1) * kp
    if k == 'engrave':                               # single-ink line engraving, lines swell with tone, cross-hatch in the deepest shadows
        rng_ = np.random.RandomState(ART_FX['seed'] % 2 ** 31); wp = cv2.GaussianBlur(rng_.rand(h, w).astype(np.float32), (0, 0), 14) * 5.5; D = 1 - cv2.GaussianBlur(cv2.createCLAHE(1.7, (4, 6)).apply((t * 255).astype(np.uint8)).astype(np.float32) / 255 * .6 + t * .4, (0, 0), 1.2); ang = (-18, 0, 12, 32)[int(ART_FX['rr'] * 4) % 4]; sp = 4.6 + 1.6 * (int(ART_FX['rr'] * 16) % 2)
        ln = _lines(h, w, ang, sp, wp); m1 = np.clip((np.clip(D * 1.2, 0, 1) - ln * .96) * 7, 0, 1); ln2 = _lines(h, w, ang + 70, sp * 1.05, wp * .6); m2 = np.clip((np.clip((D - .55) * 2.2, 0, 1) - ln2 * .9) * 7, 0, 1); m_ = np.maximum(m1, m2)
        m_ = cv2.GaussianBlur(m_, (0, 0), .5)[..., None]; paper = c2 * .55 + np.array([.93, .9, .82], np.float32) * .45; return np.clip(paper * (1 - m_) + c0 * m_, 0, 1)
    if k == 'comic':                                 # flat 5-step colour + inked outlines + a light dot shade in the shadows
        u = (np.clip(A, 0, 1) * 255).astype(np.uint8)
        for _ in range(3): u = cv2.bilateralFilter(u, 7, 55, 7)
        hsv = cv2.cvtColor(u, cv2.COLOR_RGB2HSV).astype(np.float32); hsv[..., 2] = np.round(hsv[..., 2] / 255 * 4.) / 4. * 255; hsv[..., 1] = np.clip(hsv[..., 1] * 1.25, 0, 255)
        P = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) / 255
        Lb = cv2.GaussianBlur(L, (0, 0), 1.4); ed = np.abs(cv2.GaussianBlur(L, (0, 0), 1.0) - cv2.GaussianBlur(L, (0, 0), 2.6)); ed = cv2.dilate(np.clip((ed - .042) * 16, 0, 1), np.ones((2, 2), np.uint8))
        sh = np.clip((.38 - Lb) * 4, 0, 1) * np.clip((_screen(h, w, 45, 5.5) - .35) * 3, 0, 1); ink = np.array([.07, .06, .09], np.float32)
        kp = _keep_mask(h, w); ed = ed * (1 - kp[..., 0])                       # a baked title stays as drawn: no outlines, no smear
        out = P * (1 - sh[..., None] * .55) * (1 - ed[..., None] * .9) + ink * ed[..., None] * .9; return np.clip(out * (1 - kp) + A * kp, 0, 1)
    yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); tb = cv2.GaussianBlur(t, (0, 0), 1.1); D = 1 - tb
    def screen(deg, cs):
        a_ = np.deg2rad(deg); u_ = (xx_ * np.cos(a_) + yy_ * np.sin(a_)) / cs; v_ = (-xx_ * np.sin(a_) + yy_ * np.cos(a_)) / cs; return (np.cos(u_ * 2 * np.pi) * np.cos(v_ * 2 * np.pi)) * .5 + .5
    m1 = cv2.GaussianBlur(np.clip((np.clip(D * 1.25, 0, 1) - (1 - screen(15, 6.2)) * .9) * 10, 0, 1), (0, 0), .5); m2 = cv2.GaussianBlur(np.clip((np.clip((D - .32) * 1.7, 0, 1) - (1 - screen(75, 6.2)) * .9) * 10, 0, 1), (0, 0), .5)
    out = c2 * (1 - m1[..., None]) + c1 * m1[..., None]; return np.clip(out * (1 - m2[..., None]) + c0 * m2[..., None], 0, 1)

def _off_plateau(tt, qs, bins=100, dense=.02):
    """round 12 (Cuphead: a flat yellow ground that is 70 % of the picture): a percentile threshold that lands INSIDE a big flat tone splits it by noise into a speckled marble. The threshold moves to the nearer edge of the dense run of tones round it, so the plateau is one flat ink"""
    lo_, hi_ = float(tt.min()), float(tt.max()); span = max(hi_ - lo_, 1e-6); hst, _ = np.histogram(tt, bins=bins, range=(lo_, hi_)); fr = hst / float(tt.size); out = []
    for q in qs:
        k = int(np.clip((q - lo_) / span * bins, 0, bins - 1))
        if fr[k] < dense * 2: out.append(float(q)); continue
        a_ = k
        while a_ > 0 and fr[a_ - 1] >= dense: a_ -= 1
        b_ = k
        while b_ < bins - 1 and fr[b_ + 1] >= dense: b_ += 1
        up = lo_ + (b_ + 1.6) * span / bins; dn = lo_ + (a_ - .6) * span / bins
        out.append(float(up if (up - q) <= (q - dn) else dn))
    return out[0], out[1]

def window_gmask(bw, bh):
    """glyph mask of the capsule's baked title in the coordinates of a picture window bw x bh (the logo's own alpha when it was found on the capsule, else the text net's band), through the crop / fit that built the window. Cached per render in FOCUS. Direct ink_treat callers (frostlabel, noirpanel, wrap ...) never went through treat_art, so a gradmap / engrave look ate the title there (Dave the Diver, round 10)"""
    if not (FOCUS_ON and FOCUS and FOCUS.get('title') and FOCUS.get('maps') and ART_FX): return None
    art = FOCUS.get('art'); c_ = FOCUS.get('_gm')
    if c_ is None:
        try:
            g0 = VS.glyph_mask(np.asarray(art.convert('RGB')), list(FOCUS['title']), grow=3); ex = False
            if _LOGO_GM.get('art') is art and _LOGO_GM['m'].shape == (art.height, art.width):
                lm_ = _LOGO_GM['m']; g0 = _merge_logo_gm(g0, lm_); ex = True
        except Exception: g0, ex = None, False
        c_ = FOCUS['_gm'] = (g0, ex)
    if c_[0] is None: return None
    m = mask_to_window(np.asarray(c_[0], np.float32), bw, bh)
    if m is None or float(m.max()) <= 0: return None
    ART_FX['exact'] = c_[1]; return m

def _glyph_contrast(A, gm, need=.24):
    """glyph pixels (mask gm) must stand off the ring around them by `need` luminance, else they are lifted / sunk toward that"""
    m = (gm > .5).astype(np.uint8)
    if m.sum() < 60: return A
    L = A.mean(2)
    n, lab = cv2.connectedComponents(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 9))))      # one component per line of lettering
    out = A.copy()
    for i in range(1, n):
        reg = lab == i
        gl = reg & (m > 0)
        if gl.sum() < 60: continue
        ys, xs = np.where(reg); y0, y1, x0, x1 = max(ys.min() - 14, 0), ys.max() + 15, max(xs.min() - 14, 0), xs.max() + 15
        mm = m[y0:y1, x0:x1]; Ls = L[y0:y1, x0:x1]
        ring = (cv2.dilate(mm, np.ones((19, 19), np.uint8)) - cv2.dilate(mm, np.ones((7, 7), np.uint8))) > 0
        g2 = gl[y0:y1, x0:x1]
        if ring.sum() < 60: continue
        lr, lg = float(np.median(Ls[ring])), float(np.median(Ls[g2]))
        if abs(lr - lg) >= need: continue
        tgt = float(np.clip(lr + need * 1.15 if lr < .6 else lr - need * 1.15, .04, .97))      # lighter on a mid / dark ground, darker on a pale one
        w = (cv2.GaussianBlur(g2.astype(np.float32), (0, 0), 1.0) * .9)[..., None]
        sub = A[y0:y1, x0:x1]
        out[y0:y1, x0:x1] = np.clip(out[y0:y1, x0:x1] * (1 - w) + np.clip(sub + (tgt - lg), 0, 1) * w, 0, 1)
    return out


def ink_treat(A, n, strong=False, gm=None, gm_pad=0):
    """float art (h,w,3) -> 'ink': bleed, capped desat, lifted blacks, whites -> paper, misregistration, grain"""
    h, w = A.shape[:2]
    if ART_FX and h >= 400 and w >= 300:
        A0 = A; A = art_look(A); gm_ = ART_FX.pop('gmask', None)
        if gm is not None and gm_pad: gm = np.pad(gm, ((0, 0), (gm_pad, 0)))                    # the mask of the front panel, left-padded to the picture that also carries the extended spine side
        elif gm is None: gm = gm_ if gm_ is not None else window_gmask(w, h)
        m0_, m1_ = float(A0.mean()), float(A.mean())
        if m0_ < .34 and m1_ > m0_ + .06: A = np.clip(A * ((m0_ + .06) / m1_), 0, 1)                    # a dark picture must stay dark: the look may not wash it out into a pale blob (Outer Wilds in riso: the campfire scene became a white smear)
        if gm is not None and gm.shape == A.shape[:2]:               # soft, feathered blend: glyph pixels keep (1 - strength) of the look, edges melt into the styled picture
            ex_ = ART_FX.pop('exact', False); g_ = (cv2.GaussianBlur(gm, (0, 0), EXACT_SOFT) if ex_ else cv2.GaussianBlur(cv2.dilate(gm, np.ones((3, 3), np.uint8)), (0, 0), 1.5))[..., None] * (EXACT_KEEP if ex_ else FX_TITLE_KEEP.get(ART_FX['kind'], .6))
            if ex_ and (EXACT_BLEED > 0 or EXACT_TEX > 0): LA_ = A.mean(2); T0_ = A0 * (1 - EXACT_BLEED) + A * EXACT_BLEED + (LA_ - cv2.GaussianBlur(LA_, (0, 0), 2.5))[..., None] * EXACT_TEX; A = A * (1 - g_) + T0_ * g_                 # the glyph keeps its own colours, with a slice of the look's colour and all of its texture
            else: A = A * (1 - g_) + A0 * g_
            A = _glyph_contrast(A, gm)                              # a baked name the look flattened (olive on olive) is pushed off its surround
        fm = ART_FX.pop('fmask', None)
        if fm is None and FOCUS_ON:                                  # generic: faces (YuNet) of whatever crop / fit built this window (prot_win maps them), as soft ovals
            fm = np.zeros((h, w), np.float32)
            for (x0_, y0_, x1_, y1_), _, kd_ in prot_win(w, h):
                if kd_ == 'face': cv2.ellipse(fm, (int((x0_ + x1_) / 2), int((y0_ + y1_) / 2)), (max(int((x1_ - x0_) / 2 * 1.08), 2), max(int((y1_ - y0_) / 2 * 1.25), 2)), 0, 0, 360, 1., -1, cv2.LINE_AA)
            fg_ = mask_to_window(FOCUS.get('fg'), w, h) if FOCUS.get('fg') is not None else None
            if fg_ is not None and fm.max() > 0: fm = fm * np.clip(cv2.dilate(fg_, np.ones((9, 9), np.uint8)) * 1.5, 0, 1)      # only the person, not the backdrop inside the oval (no coloured halo)
            fm = fm if fm.max() > 0 else None
        if fm is not None and fm.shape == A.shape[:2]:               # the owner's idea, for faces: the person keeps part of the original so a face is never butchered by the look; a wide feather melts the oval into the styled picture
            f_ = cv2.GaussianBlur(fm, (0, 0), 7.)[..., None] * FX_FACE_KEEP.get(ART_FX['kind'], .4); A = A * (1 - f_) + A0 * f_
    A = cv2.GaussianBlur(A, (0, 0), .45)                                         # ink bleed
    g = A.mean(2, keepdims=True); A = g + (A - g) * (1. if strong else .93)      # cap desat ~7%
    A = .045 + .925 * A
    if not strong: A = A * np.array([1.0, .995, .965], np.float32)               # faint warm cast
    A = A.copy(); A[..., 0] = np.roll(A[..., 0], 1, 1); A[..., 2] = np.roll(A[..., 2], -1, 0)  # CMYK misregistration
    gr = (cv2.resize(n.hf(41, .6), (w, h)) - .5)[..., None]                      # grain instead of wash
    return np.clip(A + gr * .10 * (1 - .5 * np.abs(A - .5) * 2), 0, 1)

def treat_art(art, n, plan, seed):
    """art -> 'ink' float array (h,w,3). extension (bleed mode) happens BEFORE treatment so grain/misregistration cover the seam."""
    sw, sh = plan['slot']; a = art.resize((sw, round(sw * art.height / art.width)), Image.LANCZOS)
    A = np.asarray(a, np.float32) / 255
    note_map('fit', sw / sh, focus_prot(art), s=sw / art.width, ty=plan['ext'][0] if plan['band'] == 'strip' else 0, sw=sw)      # lint / sticker avoidance: where the art's faces / baked title land
    if plan['band'] == 'strip':
        A = extend_art(A, *plan['ext'], seed, plan['modes'])
        if A.shape[0] != sh: A = cv2.resize(A, (sw, sh), interpolation=cv2.INTER_AREA)      # rounding guard only
    if ART_FX:
        s_ = sw / art.width; ty_ = plan['ext'][0] if plan['band'] == 'strip' else 0; ART_FX['keep'] = [(b[0] * s_, b[1] * s_ + ty_, b[2] * s_, b[3] * s_ + ty_) for b, _, k_ in focus_prot(art) if k_ == 'title']
        if ART_FX['keep']:
            try:                                                     # the title's own glyph pixels (text net), mapped onto the treated picture: the look is eased off there so the name stays readable
                g0 = VS.glyph_mask(np.asarray(art.convert('RGB')), [b for b, _, k_ in focus_prot(art) if k_ == 'title'], grow=3)
                if _LOGO_GM.get('art') is art and _LOGO_GM['m'].shape == (art.height, art.width):
                    lm_ = _LOGO_GM['m']; g0 = _merge_logo_gm(g0, lm_); ART_FX['exact'] = True                        # the logo's own shape, when it was found on the capsule
                if g0 is not None:
                    gh = max(int(round(art.height * s_)), 1); g1 = cv2.resize(g0, (A.shape[1], gh), interpolation=cv2.INTER_AREA); gm = np.zeros(A.shape[:2], np.float32); r0 = max(int(round(ty_)), 0); r1 = min(r0 + gh, A.shape[0])
                    if r1 > r0: gm[r0:r1] = g1[:r1 - r0]; ART_FX['gmask'] = gm
            except Exception: pass
    out = ink_treat(A, n)
    if ART_FX: ART_FX['keep'] = []; ART_FX.pop('gmask', None)
    return out
