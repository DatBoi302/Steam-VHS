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

PLATE_HOLE_MAX = .50; PLATE_TOL = 34.; PLATE_MAX = 6.0      # LT79: colour distance within which a pixel counts as the flat plate behind a title; the plate may be at most this many times the title box's area
def _plate_hole(rgb, hole, boxes):
    """a title that sits on a FLAT coloured plate (Occupy Mars: white lettering on a yellow parallelogram) left the plate behind once the glyphs were painted out, a stray yellow wedge on the picture. The plate = the region of the ring colour round the glyphs, connected to the title box; it joins the fill hole when it is a clean flat colour and not larger than PLATE_MAX x the box"""
    h_, w_ = rgb.shape[:2]; was_none = hole is None; lab = rgb.astype(np.float32)
    if was_none:
        hole = np.zeros((h_, w_), np.uint8)
        for b in boxes: hole[max(0, int(b[1]) - 8):min(h_, int(b[3]) + 8), max(0, int(b[0]) - 8):min(w_, int(b[2]) + 8)] = 1      # no glyph mask: the title rectangles are the hole (what the fill does by default)
    out = hole.copy(); grown = False
    for b in boxes:
        x0, y0, x1, y1 = max(0, int(b[0])), max(0, int(b[1])), min(w_, int(b[2])), min(h_, int(b[3]))
        if x1 - x0 < 8 or y1 - y0 < 6: continue
        X0, Y0, X1, Y1 = max(0, x0 - 150), max(0, y0 - 60), min(w_, x1 + 150), min(h_, y1 + 60)
        hw = hole[Y0:Y1, X0:X1].astype(np.uint8); ring = cv2.dilate(hw, np.ones((9, 9), np.uint8)) - hw; near_box = np.zeros_like(ring); near_box[max(0, y0 - 14 - Y0):(y1 + 14 - Y0), max(0, x0 - 14 - X0):(x1 + 14 - X0)] = 1; ring = ring * near_box
        if int(ring.sum()) < 60: continue
        px = lab[Y0:Y1, X0:X1][ring > 0]; med = np.median(px, 0)
        if (np.linalg.norm(px - med, axis=1) < PLATE_TOL).mean() < .6 or (med.max() - med.min()) < 40: continue      # not a flat, coloured plate (a photo / gradient / grey plate is left to the normal fill)
        near = (np.linalg.norm(lab[Y0:Y1, X0:X1] - med, axis=2) < PLATE_TOL).astype(np.uint8) | hw
        n_, cc = cv2.connectedComponents(near, connectivity=4)
        ids = [i for i in np.unique(cc[ring > 0]) if i > 0]
        if not ids: continue
        plate = np.isin(cc, ids).astype(np.uint8); area = (x1 - x0) * (y1 - y0)
        if plate.sum() > PLATE_MAX * area or plate.sum() < .3 * area: continue
        out[Y0:Y1, X0:X1] |= cv2.dilate(plate, np.ones((5, 5), np.uint8)).astype(out.dtype); grown = True
    return out if (grown or not was_none) else None

def inpaint_baked(art, boxes, max_hole=.21, gate=True, soften=False):
    """the capsule art with its baked title painted out (MI-GAN through vhs_models, gated), or None when onnxruntime / the model is missing or the result would smear.
    The owner's idea (2026-11-02): when the 1x fill is rejected for a seam / ghost letters / busy ring, retry on an UPSCALED copy (2x, then 3x: finer mask edges and more pixels around the glyphs) and downsample the result; measured 3 of 12 stubborn capsules rescued (Palia, Prototype, House Flipper); a hole the gate calls too large or a smear is never retried"""
    try:
        import vhs_models as VM; rgb = np.asarray(art.convert('RGB')); bx = [tuple(int(v_) for v_ in b) for b in boxes]; info = {}; gh0_ = _glyph_hole(art, bx, rgb.shape); gh_ = _plate_hole(rgb, gh0_, bx); plated_ = gh_ is not None and (gh0_ is None or int(gh_.sum()) > int(gh0_.sum()))
        res = VM.inpaint_title(rgb, bx, pad=8, max_hole=max_hole, info=info, gate=gate, mask=gh_)
        if res is None and plated_ and info.get('reason') not in ('seam', 'residual_text', 'busy_ring'): res = VM.inpaint_title(rgb, bx, pad=8, max_hole=PLATE_HOLE_MAX, info=info, gate=gate, mask=gh_)      # LT79: a flat plate behind the title makes the hole big but easy (a flat colour round it): the size gate is relaxed for it, the seam / ghost gates stay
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
