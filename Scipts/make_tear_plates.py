"""Dev tool: build the real torn-edge library the wear decals use (Resources/wear/tears.npz + card_tex.png) from the owner's torn paper / cardstock photos in Docs/Examples/Wear-References/Torn-Paper.
Every torn edge in those photos (paper on a black ground, or with alpha) is straightened: PROFILE = where the edge runs along its length (px, mean 0) and STRIP = the brightness across the edge (28 px of paper side, 12 px of void side: fibre fuzz sticking out), relative to the paper interior (x100, uint8).
The decals (`wear_decals.py`, peel / lift) drive their torn boundaries and fibrous lips from these instead of from synthetic noise.   python Scipts/make_tear_plates.py"""
import os, numpy as np, cv2
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Docs', 'Examples', 'Wear-References', 'Torn-Paper'); DST = os.path.join(ROOT, 'Resources', 'wear'); os.makedirs(DST, exist_ok=True)
USE = {'torn_48.png': 1.0, 'torn_49.png': 1.0, 'torn_53.png': 1.0, 'torn_50.webp': .5, 'torn_54.webp': .5}      # file -> scale so fibres land at ~1 px on a 600 px cover
PAPER_SIDE, VOID_SIDE = 28, 12

def edges_of(g, M):
    """bottom edge of mask M: (profile, strip) straightened along x"""
    h, w = M.shape; cols = np.where(M.sum(0) > 40)[0]
    if len(cols) < 200: return None
    x0, x1 = cols[0] + int(.06 * len(cols)), cols[-1] - int(.06 * len(cols))
    yb = np.array([np.where(M[:, x])[0].max() if M[:, x].any() else -1 for x in range(x0, x1)], np.float32)
    ok = yb > PAPER_SIDE + 4
    if ok.mean() < .95: return None
    yb = cv2.medianBlur(yb[None].astype(np.float32), 3)[0].astype(np.int32); xs = np.arange(x0, x1)
    inner = np.median(np.concatenate([g[max(0, y - 70):max(1, y - 35), x] for x, y in zip(xs[::8], yb[::8])])) + 1e-3
    strip = np.zeros((PAPER_SIDE + VOID_SIDE, len(xs)), np.float32)
    for j, (x, y) in enumerate(zip(xs, yb)):
        a, b = y - PAPER_SIDE, y + VOID_SIDE; col = g[max(a, 0):min(b, h), x]; seg = np.zeros(PAPER_SIDE + VOID_SIDE, np.float32); seg[max(0, -a):max(0, -a) + len(col)] = col; strip[:, j] = seg
    return (yb - yb.mean()).astype(np.float32), np.clip(strip / inner * 100, 0, 255).astype(np.uint8)

out = {}; k = 0; tex = []
for f, sc in USE.items():
    im = Image.open(os.path.join(SRC, f)).convert('RGBA'); a = np.asarray(im, np.float32)
    g = cv2.cvtColor(a[..., :3].astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32); alpha = a[..., 3]
    if sc != 1.0: g = cv2.resize(g, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA); alpha = cv2.resize(alpha, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    M = (alpha > 128) if alpha.min() < 128 else (cv2.GaussianBlur(g, (0, 0), 2) > 60)
    M = cv2.morphologyEx(M.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
    for flip in (lambda x: x, lambda x: x[::-1], lambda x: x.T, lambda x: x.T[::-1]):                # bottom, top, right, left edges
        if alpha.min() < 128: break                                                              # alpha-cut sources have a soft feathered edge: textures only, no edges
        r = edges_of(flip(g), flip(M))
        if r: out['p%d' % k] = r[0].astype(np.float16); out['s%d' % k] = r[1]; k += 1; print(f, k - 1, r[1].shape)
    if f in ('torn_48.png', 'torn_53.png', 'torn_50.webp'):                                         # interior fibre texture (detail around 1.0)
        er = cv2.erode(M.astype(np.uint8), np.ones((60, 60), np.uint8)); ys, xs = np.where(er)
        if len(ys) > 5000:
            y0, x0 = int(np.median(ys)), int(np.median(xs)); c = g[max(0, y0 - 96):y0 + 96, max(0, x0 - 96):x0 + 96]
            if c.shape == (192, 192): tex.append(np.clip(c / (cv2.GaussianBlur(c, (0, 0), 16) + 1e-3) * 128, 0, 255).astype(np.uint8))
np.savez_compressed(os.path.join(DST, 'tears.npz'), n=np.array(k), **out); print('edges', k)
if tex: Image.fromarray(np.concatenate(tex, 1), 'L').save(os.path.join(DST, 'card_tex.png'), optimize=True); print('card_tex', len(tex))
