"""Baked-title erase: glyph-shaped hole, inpaint_baked (model fill with cache), crop_clear_title, trim_logo.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import os
import numpy as np, cv2
from PIL import Image
from engine.focus import _LOGO_GM

INPAINT_ON = os.environ.get('VHS_INPAINT', '1') != '0'
def _glyph_hole(art, boxes, shape):
    """round 12 (S4): the fill hole for a baked title as the LETTERS (the logo asset's alpha matched on the capsule, `_logo_gm`) grown ~6 px, instead of the whole text rectangles; a box the logo does not cover (a subtitle the detector found) stays a rectangle. None when no logo matched this picture"""
    m = _LOGO_GM.get('m') if _LOGO_GM.get('art') is art else None
    if m is None or m.shape != shape[:2]: return None
    g = (cv2.dilate((m > .5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0); h_, w_ = g.shape; hole = np.zeros((h_, w_), np.uint8); cov = False
    for b in boxes:
        x0, y0, x1, y1 = max(0, int(b[0]) - 8), max(0, int(b[1]) - 8), min(w_, int(b[2]) + 8), min(h_, int(b[3]) + 8)
        if x1 <= x0 or y1 <= y0: continue
        if float(g[y0:y1, x0:x1].mean()) >= .08: hole[y0:y1, x0:x1] |= g[y0:y1, x0:x1].astype(np.uint8); cov = True
        else: hole[y0:y1, x0:x1] = 1
    return hole if cov else None

def inpaint_baked(art, boxes, max_hole=.21, gate=True, soften=False):
    """the capsule art with its baked title painted out (MI-GAN through vhs_models, gated), or None when onnxruntime / the model is missing or the result would smear.
    The owner's idea (2026-11-02): when the 1x fill is rejected for a seam / ghost letters / busy ring, retry on an UPSCALED copy (2x, then 3x: finer mask edges and more pixels around the glyphs) and downsample the result; measured 3 of 12 stubborn capsules rescued (Palia, Prototype, House Flipper); a hole the gate calls too large or a smear is never retried"""
    try:
        import vhs_models as VM; rgb = np.asarray(art.convert('RGB')); bx = [tuple(int(v_) for v_ in b) for b in boxes]; info = {}; gh_ = _glyph_hole(art, bx, rgb.shape)
        res = VM.inpaint_title(rgb, bx, pad=8, max_hole=max_hole, info=info, gate=gate, mask=gh_)
        if res is None and info.get('reason') in ('seam', 'residual_text', 'busy_ring'):
            for sc in (2, 3):
                up = cv2.resize(rgb, None, fx=sc, fy=sc, interpolation=cv2.INTER_LANCZOS4); r2 = VM.inpaint_title(up, [tuple(int(v_ * sc) for v_ in b[:4]) for b in boxes], pad=8 * sc, feather=6 * sc, max_hole=max_hole, mask=cv2.resize(gh_, (up.shape[1], up.shape[0]), interpolation=cv2.INTER_NEAREST) if gh_ is not None else None)
                if r2 is not None: res = cv2.resize(r2, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_AREA); m_ = (cv2.dilate(gh_, np.ones((17, 17), np.uint8)) > 0) if gh_ is not None else VM._boxes_mask(rgb.shape, bx, 8 + 6 + 2) > 0; res = np.where(m_[..., None], res, rgb); break      # downsampling touches every pixel: only the repaired region (+ its feather) is taken, the rest stays bit-identical
        if res is not None and soften and info.get('model') != 'lama':                                  # a cut-out SOURCE: whatever MI-GAN invented under the lettering (Hades: a ghost face at the hips) is a colour wash, not detail. LaMa (v3, optional model) continues the figure instead of inventing objects, so its fill is kept sharp
            df_ = (np.abs(res.astype(np.int16) - rgb.astype(np.int16)).max(2) > 14).astype(np.uint8)
            if df_.any():
                w_ = cv2.GaussianBlur(cv2.dilate(df_, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 2.0)[..., None]; bl_ = cv2.GaussianBlur(res, (0, 0), 5.0)
                res = np.clip(res * (1 - w_) + bl_ * w_, 0, 255).astype(np.uint8)
        return Image.fromarray(res) if res is not None else None
    except Exception: return None

def crop_clear_title(art, boxes, keep_min=.5):
    """the pinned-family fallback when the baked title cannot be painted out (hole too large / smear): crop the picture to the band BETWEEN its baked lettering - titles in the top third are cropped off the head, titles in the bottom third off the foot. None when a title sits mid-picture or too little would remain"""
    H_ = art.height; top_ = 0; bot_ = H_
    for b in boxes:
        y0, y1 = b[1], b[3]
        if y1 <= .40 * H_: top_ = max(top_, y1 + 6)
        elif y0 >= .58 * H_: bot_ = min(bot_, y0 - 6)
        else: return None
    top_, bot_ = int(max(top_, 0)), int(min(bot_, H_))
    if bot_ - top_ < keep_min * H_ or (top_ == 0 and bot_ == H_): return None
    return art.crop((0, top_, art.width, bot_))

def trim_logo(lg, pad=3):
    """crop a logo to its visible pixels (alpha > 24): library_logo files carry large transparent borders that shrink every fit (spine, title)"""
    try:
        a = np.asarray(lg.split()[3]); ys, xs = np.nonzero(a > 24)
        if len(ys) and (xs.max() - xs.min() < lg.width * .96 or ys.max() - ys.min() < lg.height * .96): return lg.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(lg.width, xs.max() + pad + 1), min(lg.height, ys.max() + pad + 1)))
    except Exception: pass
    return lg
