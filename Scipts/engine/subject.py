"""Cut-out subject: find, gate, loose subject, redraw to another family, logo cards.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random, os
from dataclasses import replace
import numpy as np, cv2
from PIL import Image
import engine.decide as DC
from engine.state import FOCUS, LAYOUT
from engine.base import ImageDraw, SUBJECT_ON
from engine.family_tables import SUBJECT_FAMS, OWN_TITLE_FAMS, TITLE_SAFE_FAMS, FAMILY_WEIGHTS
from engine.ad_factors import tone_mult
from engine.focus import note, title_free
from engine.title_erase import inpaint_baked

def _flat_ground(art, region, share=.85):
    """True when the pixels of `region` (bool mask in art pixels) are one flat colour (>= `share` within 22 levels of their median): a ground, not a figure"""
    try:
        px = np.asarray(art.convert('RGB'))[region].astype(np.float32)
        if len(px) < 200: return False
        med = np.median(px, 0); return float((np.abs(px - med).max(1) < 22).mean()) >= share
    except Exception: return False

def _logo_card(art):
    """round 12 (S4, Stray): is the capsule a LOGO CARD (a flat ground whose only content is the baked title: white cat + lettering on black)? Then there is no figure to cut out and painting the title out would leave an empty field: the cut-out families cannot be honoured, even when pinned"""
    try:
        if not (FOCUS and FOCUS.get('art') is art and FOCUS.get('title')): return False
        if 'logo_card' in FOCUS: return FOCUS['logo_card']
        src_ = np.asarray(art.convert('RGB').resize((200, 300))).astype(np.float32); ct_ = np.abs(src_ - np.median(src_.reshape(-1, 3), 0)).max(2) > 45; sx, sy = 200 / art.width, 300 / art.height
        tm_ = np.zeros(ct_.shape, bool)
        for b in FOCUS['title']: tm_[max(0, int(b[1] * sy) - 3):int(b[3] * sy) + 4, max(0, int(b[0] * sx) - 3):int(b[2] * sx) + 4] = True
        FOCUS['logo_card'] = bool(.004 < float(ct_.mean()) < .30 and float((ct_ & tm_).sum()) >= .6 * float(ct_.sum()))
        return FOCUS['logo_card']
    except Exception: return False
def _loose_subject(art, fam):
    """v3, for a cut-out family the USER picked on a capsule with no clean character: the best cut-out there is (the one the strict gate refused, then the raw model mask), else a die-cut window of the picture (rounded, bleeding off the foot) so the family keeps its own design. Always returns a mask"""
    h, w = art.height, art.width
    if FOCUS and FOCUS.get('art') is art and FOCUS.get('title') and 'art_clean' not in FOCUS:             # round 12 (S2): these families print their OWN title; a rough cut-out / die-cut window of a picture that still carries its baked title shows it twice (Obra Dinn): paint it out of what they cut from
        FOCUS['art_clean'] = inpaint_baked(art, FOCUS['title'], max_hole=.4, gate=False, soften=True) or False
    for key in ('fg_main', 'fg_raw'):
        a = FOCUS.get(key) if FOCUS and FOCUS.get('art') is art else None
        if a is not None and a.shape[:2] == (h, w):
            b8 = (a > .5).astype(np.uint8); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); fr_ = stt[big, 4] / float(h * w)
                if .04 <= fr_ <= .8 and stt[big, 3] >= .3 * h and not _flat_ground(art, lab == big):                       # round 12 (S4, Stray): a 'character' that is one flat colour is the GROUND (the black field of a logo card), not a figure
                    note('cut-out character', 'clean character', 'rough cut-out', "the game's title is printed across the character in this picture, so it is cut out with it" if FOCUS.get('fg_title_on') else 'the picture has no single clear character: edges may be rough'); return (a * cv2.dilate((lab == big).astype(np.uint8), np.ones((7, 7), np.uint8))).astype(np.float32)
    mk = Image.new('L', (w, h), 0); ImageDraw.Draw(mk).rounded_rectangle([int(w * .12), int(h * .10), int(w * .88), h + 80], int(w * .22), fill=255)
    note('cut-out character', 'character', 'die-cut picture window', 'no character could be cut out of this picture'); return cv2.GaussianBlur(np.asarray(mk, np.float32) / 255, (0, 0), 1.2)

def _subject_redraw(art, m, st, pal, plan, n, seed):
    """v3, for an AUTO draw that landed on a cut-out family on a capsule with no clean character: the art director draws again (seeded, by the usual weights and tone rules) among the families that suit the capsule. v2 always printed `layered` here, which made layered much more common than its weight"""
    from engine.families import BUILDERS      # call-time import: the registry sits above every family module
    tone = tone_mult(art, m); pool_ = [f for f in (FAMILY_WEIGHTS if title_free(art) else TITLE_SAFE_FAMS) if f not in SUBJECT_FAMS and f in BUILDERS]; ws_ = [FAMILY_WEIGHTS.get(f, .05) * tone.get(f, 1.) for f in pool_]
    alt = DC.pick('cover type (redraw)', random.Random(seed * 157 + 11), list(zip(pool_, ws_)), why='no clean character to cut out: drawn again among the families that suit the capsule (weights x tone)', reads='subject, logo_card, grim') if sum(ws_) > 0 else 'layered'
    note('cover type', st.family, alt, 'this capsule is only a logo: there is no character to cut out' if _logo_card(art) else 'no clean character could be cut out of this picture'); LAYOUT['family'] = LAYOUT['fam'] = alt; LAYOUT['own_title'] = alt in OWN_TITLE_FAMS
    return BUILDERS[alt](art, m, replace(st, family=alt), pal, plan, n, seed)

def _subject_art(art):
    """the picture the cut-out character is taken from: the art with a title that lay across the character painted out, when _subject_gate made one"""
    c_ = FOCUS.get('art_clean') if FOCUS and FOCUS.get('art') is art else None
    return c_ if c_ else art

def _subject_gate(art):
    """the cut-out character of `art` if it is a real, whole character (same gate as cutposter / atari), else None"""
    fgA = FOCUS.get('fg_main') if FOCUS and FOCUS.get('art') is art else None
    if fgA is None: return None
    fr_ = float((fgA > .5).mean()); ys0, xs0 = np.nonzero(fgA > .5)
    if not len(ys0): return None
    dep_ = FOCUS.get('fg_by') in ('depth', 'hq')                                                                # v3: a depth cut-out is the WHOLE figure, which on most key art runs off the bottom of the picture (and these families let it bleed off the bottom anyway): the bottom edge does not count as 'cut off', and a full figure may fill a little more of the frame
    touch = int(xs0.min() <= 2) + int(ys0.min() <= 2) + int(xs0.max() >= fgA.shape[1] - 3) + (0 if dep_ else int(ys0.max() >= fgA.shape[0] - 3)); ext_ = float(ys0.max() - ys0.min()) / fgA.shape[0]
    tm_ = np.zeros(fgA.shape, bool)                                                                     # v3: a baked title lying ACROSS the character (Kingdom Come, Hades) would be cut out with it and printed a second time: not a clean character
    for b_ in FOCUS.get('title') or []: tm_[max(0, int(b_[1])):int(b_[3]), max(0, int(b_[0])):int(b_[2])] = True
    ton_ = float(((fgA > .5) & tm_).sum()) / max(1., float((fgA > .5).sum()))
    if ton_ > .025:                                                                                     # ... so the title is painted OUT of the character first (MI-GAN, ungated: on a cut-out figure a soft patch of cloth is far better than a second title). FOCUS['art_clean'] is what the cut-out families cut from (see _subject_art)
        if 'art_clean' not in FOCUS: FOCUS['art_clean'] = inpaint_baked(art, FOCUS.get('title') or [], max_hole=.4, gate=False, soften=True) or False
        if FOCUS['art_clean']: ton_ = 0.
    FOCUS['fg_title_on'] = ton_ > .025
    if 'flat_fg' not in FOCUS: FOCUS['flat_fg'] = _flat_ground(art, fgA > .5, .72)                                    # round 12 (S4, Stray): a 'character' that is mostly one flat colour is the black ground of a logo card, not a figure
    return fgA if (.05 <= fr_ <= (.66 if dep_ else .6) and touch < 2 and FOCUS.get('fg_comp', 0) >= .3 and ext_ >= .45 and ton_ <= .025 and not FOCUS['flat_fg']) else None

def mask_edge_ratio(rgb, a):
    """mean gradient along the mask's boundary / mean gradient of the picture: a real object outline is crisper than the picture's average, a glow is not"""
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (0, 0), 1.0).astype(np.float32); gm = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    b = (a > .5).astype(np.uint8); ring = cv2.dilate(b, np.ones((7, 7), np.uint8)) - cv2.erode(b, np.ones((7, 7), np.uint8)); ring[:6] = 0; ring[-6:] = 0; ring[:, :6] = 0; ring[:, -6:] = 0
    return float(gm[ring > 0].mean() / (gm.mean() + 1e-3)) if ring.sum() else 0.

CUTOUT_MODEL = os.environ.get('VHS_CUTOUT', 'standard')      # v3: 'best' = the optional BiRefNet cut-out (Models/birefnet_lite_fp16.onnx, ~10 s a cover on CPU); the sidecar sets it per job
DEPTH_ON = os.environ.get('VHS_DEPTHMODEL', '1') != '0'      # v3: use Models/depth_anything_v2_small_q.onnx when present (VHS_DEPTHMODEL=0 = off, for A/B)
def _find_subject(art):
    """the shipped U-2-Netp cut-out supplies the subject (no depth map ships), gated by its own quality check; the ungated mask is kept as FOCUS['fg_raw'] (see _loose_subject)"""
    if not (SUBJECT_ON and FOCUS and FOCUS.get('fg') is None and FOCUS.get('art') is art): return                  # no depth map (the dev-only depth model never ships): the shipped U-2-Netp cut-out supplies the subject, gated by its own quality check
    try:
        import vhs_models as VM; sa = VM.subject_alpha(np.asarray(art.convert('RGB')), [tuple(int(v_) for v_ in b) for b in FOCUS.get('title') or []])
        if sa is not None: FOCUS['fg_raw'] = np.asarray(sa[0], np.float32)
        rgb_ = np.asarray(art.convert('RGB')); dm_ = VM.depth_map(rgb_) if DEPTH_ON else None                    # v3: the depth model (optional file). It sees the whole figure where the saliency model sees the bright part (Selaco: head + chest only), so when it is confident it decides; otherwise the saliency cut-out below is used as before
        if CUTOUT_MODEL == 'best':
            hq_ = VM.cutout_hq(rgb_)
            if hq_ is None:
                if not FOCUS.get('hq_noted'): FOCUS['hq_noted'] = True; note('cut-out model', 'best quality', 'standard', 'the best-quality cut-out model is not installed')
            elif .04 <= float((hq_ > .5).mean()) <= .72:
                if dm_ is not None: FOCUS['depth'] = dm_
                sd_ = VM.subject_depth(rgb_, dm_, None) if dm_ is not None else None; hq_ = hq_.copy()                      # this model also cuts out a title printed on the picture: inside the title boxes keep only what the depth model calls the figure
                for b_ in FOCUS.get('title') or []:
                    x0_, y0_, x1_, y1_ = [int(v_) for v_ in b_[:4]]; y0_, x0_ = max(y0_ - 6, 0), max(x0_ - 6, 0); hq_[y0_:y1_ + 6, x0_:x1_ + 6] *= (sd_[0][y0_:y1_ + 6, x0_:x1_ + 6] if sd_ is not None else 0.)
                FOCUS['fg'] = hq_; FOCUS['fg_main'] = hq_; FOCUS['fg_comp'] = .6; FOCUS['fg_by'] = 'hq'; return
        if dm_ is not None:
            FOCUS['depth'] = dm_; sd = VM.subject_depth(rgb_, dm_, np.asarray(sa[0], np.float32) if sa is not None else None)
            if sd is not None and sd[2]['ok']: FOCUS['fg'] = sd[0]; FOCUS['fg_main'] = sd[1]; FOCUS['fg_comp'] = max(.3, float(sd[2]['comp'])); FOCUS['fg_by'] = 'depth'; return
            if sd is not None and sd[2]['layer_ok']: FOCUS['fg_soft'] = sd[0]; FOCUS['fg_by'] = 'depth'
        if sa is not None and sa[1].get('ok') and mask_edge_ratio(np.asarray(art.convert('RGB')), sa[0]) >= 1.75:                    # a glow / haze taken as 'subject' has a soft boundary (Tunic's fox + its yellow glow: 1.69): the outline must be as sharp as the picture's detail
            al = np.clip((sa[0] - .5) / .3, 0, 1); b8 = (al > .5).astype(np.uint8); b8 = cv2.morphologyEx(b8, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)      # glow / smoke and stray glyph bits out: keep the main blob and anything over a quarter of it
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); keep = [k_ for k_ in range(1, nl) if stt[k_, 4] >= .25 * stt[big, 4]]; al = cv2.GaussianBlur(al * cv2.dilate(np.isin(lab, keep).astype(np.uint8), np.ones((9, 9), np.uint8)), (0, 0), 1.4)
                FOCUS['fg'] = al; FOCUS['fg_main'] = al; FOCUS['fg_comp'] = max(.3, float(sa[1].get('solidity', .5)))
        elif sa is not None:                                                                                # v3: the strict gate said no (fragmented / soft outline / big). `layered` only needs to know what stands IN FRONT of its stripes, and a firm cut of the same mask does that on most of these (BioShock, Tunic, Palia, Project Zomboid: measured on the 26 rejected capsules of the reference set)
            al = np.clip((np.asarray(sa[0], np.float32) - .6) / .25, 0, 1); b8 = cv2.morphologyEx((al > .5).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); nl, lab, stt, _ = cv2.connectedComponentsWithStats(b8)
            if nl > 1:
                big = 1 + int(np.argmax(stt[1:, 4])); keep = [k_ for k_ in range(1, nl) if stt[k_, 4] >= .25 * stt[big, 4]]; km = np.isin(lab, keep); fr_ = float(km.mean())
                if .06 <= fr_ <= .75 and FOCUS.get('fg_soft') is None: FOCUS['fg_soft'] = cv2.GaussianBlur(al * cv2.dilate(km.astype(np.uint8), np.ones((5, 5), np.uint8)), (0, 0), 1.2)
    except Exception: pass
