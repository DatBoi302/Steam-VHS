"""Exemplar (patch-based) inpainting for FLAT-COLOUR ILLUSTRATED art: Criminisi-style onion-peel with a masked template match (cv2.matchTemplate), no model needed.
Why: LaMa / MI-GAN paint SMOOTH, low-detail fills; on cel-shaded / line-art covers (Hades, Hollow Knight, Disco Elysium) a big baked-title hole comes out as a blurred smear with an invented ghost face. Copying real patches of the picture's own line art and flat colour keeps the style: crisp edges, same palette, same grain.
`patch_fill(rgb, hole)` -> uint8 rgb (only the hole changed) or None. `flat_art(rgb, hole)` decides whether the surround is flat-colour art (few dominant colours, hard edges) so the caller can choose this fill over a neural one.
Deterministic (no randomness); cost ~ seconds for a 50k-px hole, cached by vhs_models._with_cache like the other fills."""
import numpy as np, cv2

def flat_art(rgb, hole, k=10, share=.62, dist=26.):
    """True when the ring around the hole is flat-colour art: >= `share` of its pixels lie within `dist` (RGB) of one of `k` palette colours (a photo / painterly gradient does not)"""
    try:
        h, w = hole.shape; r = int(np.clip(.06 * min(h, w), 10, 48)); ring = (cv2.dilate(hole, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0) & (hole == 0)
        px = rgb[ring].astype(np.float32)
        if len(px) < 600: return False
        sub = px[np.random.default_rng(3).choice(len(px), min(4000, len(px)), replace=False)]
        _, _, cen = cv2.kmeans(sub, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2, cv2.KMEANS_PP_CENTERS)
        d = np.linalg.norm(sub[:, None, :] - cen[None], axis=2).min(1); return float((d < dist).mean()) >= share
    except Exception: return False

def patch_fill(rgb, hole, patch=11, search=125, margin=4):
    """Criminisi onion-peel inpainting inside the bounding box of `hole` (+ `search` px of picture). `patch` odd patch size, `search` px window around the patch to look for sources."""
    ys, xs = np.where(hole > 0)
    if not len(ys): return None
    H, W = hole.shape; X0, X1, Y0, Y1 = max(0, xs.min() - search), min(W, xs.max() + 1 + search), max(0, ys.min() - search), min(H, ys.max() + 1 + search)
    img = rgb[Y0:Y1, X0:X1].astype(np.float32); unk = (hole[Y0:Y1, X0:X1] > 0)
    unk = cv2.dilate(unk.astype(np.uint8), np.ones((2 * margin + 1,) * 2, np.uint8)).astype(bool) if margin else unk       # the model-free fill also repaints a thin rim around the glyphs (anti-aliasing, outline ghosts)
    h, w = unk.shape; p = patch // 2; conf = (~unk).astype(np.float32); known = ~unk; img[unk] = 0
    gray = lambda a: a @ np.array([.299, .587, .114], np.float32)
    Kf = np.ones((patch, patch), np.float32) / float(patch * patch); tries = 0
    while unk.any() and tries < 6000:
        tries += 1; um = unk.astype(np.uint8); front = (cv2.dilate(um, np.ones((3, 3), np.uint8)) - cv2.erode(um, np.ones((3, 3), np.uint8)) > 0) & unk
        fy, fx = np.where(front)
        if not len(fy): break
        # priority = confidence x data term (isophote strength normal to the front); computed only on the front pixels
        g = gray(img); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 8.; gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 8.; kn = known.astype(np.float32)
        gx *= kn; gy *= kn                                                                                                     # gradients only from known pixels
        nx = cv2.Sobel(unk.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3); ny = cv2.Sobel(unk.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3); nn = np.hypot(nx, ny) + 1e-6
        cs = cv2.filter2D(conf, -1, Kf, borderType=cv2.BORDER_REFLECT)
        data = np.abs(-gy * nx / nn + gx * ny / nn) / 255. + .001; pr = cs[fy, fx] * data[fy, fx]; i = int(np.argmax(pr)); cy, cx = int(fy[i]), int(fx[i])
        y0, y1, x0, x1 = max(0, cy - p), min(h, cy + p + 1), max(0, cx - p), min(w, cx + p + 1); tpl = img[y0:y1, x0:x1]; tm = known[y0:y1, x0:x1]
        sy0, sy1, sx0, sx1 = max(0, cy - search), min(h, cy + search + 1), max(0, cx - search), min(w, cx + search + 1)
        win = img[sy0:sy1, sx0:sx1]; wk = known[sy0:sy1, sx0:sx1]
        if win.shape[0] < tpl.shape[0] or win.shape[1] < tpl.shape[1]: break
        m3 = np.repeat(tm[..., None], 3, 2).astype(np.float32); res = cv2.matchTemplate(win, tpl, cv2.TM_SQDIFF, mask=m3) / max(float(tm.sum()), 1.)
        ok = cv2.boxFilter(wk.astype(np.float32), -1, (tpl.shape[1], tpl.shape[0]), normalize=True, anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)[:res.shape[0], :res.shape[1]] > .999     # source patches fully known only
        res = np.where(ok, res, np.inf)
        if not np.isfinite(res).any(): unk[cy, cx] = False; known[cy, cx] = True; continue
        by, bx = np.unravel_index(int(np.argmin(res)), res.shape); src = win[by:by + tpl.shape[0], bx:bx + tpl.shape[1]]; sel = ~tm
        img[y0:y1, x0:x1][sel] = src[sel]; cval = float(cs[cy, cx]); conf[y0:y1, x0:x1][sel] = cval; unk[y0:y1, x0:x1][sel] = False; known[y0:y1, x0:x1][sel] = True
    out = rgb.copy(); m = hole[Y0:Y1, X0:X1] > 0; m2 = cv2.dilate(m.astype(np.uint8), np.ones((2 * margin + 1,) * 2, np.uint8)).astype(bool) if margin else m
    sub = out[Y0:Y1, X0:X1]; sub[m2] = np.clip(np.rint(img[m2]), 0, 255).astype(np.uint8); return out
