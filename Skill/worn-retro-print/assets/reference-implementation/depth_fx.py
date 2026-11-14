#!/usr/bin/env python3
"""Depth-aware print effects (OTBI #1 prototype). The engine side (`apply`) needs only numpy + cv2 and a depth map handed in as a job asset (`assets.depth` = 8-bit grey PNG, bigger = nearer, same framing as the capsule).
The dev side (`depth_for`) makes that map with Depth Anything V2 Small (Models/, onnxruntime) and caches it as Docs/Corpus/scan/<id>_depth.png.
effects (Style.depth_fx, '+'-joined): plate = misregistered spot-colour silhouette peeking out behind the subject | halo = soft backlight around it | shadow = drop shadow on the background |
dof = background softened, desaturated and dimmed (the subject gets 'sway') | pop = subject contrast/saturation up, background down | mix = shadow+halo+dof | plate+shadow ... any combination
CLI:  python depth_fx.py --cache      write the depth PNG for every corpus capsule"""
import os, sys, glob
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus'))
EFFECTS = ('plate', 'halo', 'shadow', 'dof', 'pop', 'mix')

def fg_alpha(dep):
    """soft 0..1 alpha of the nearest object(s). Ground planes (wide blobs touching the bottom) and specks are not 'the subject'; returns None when the picture has no clear subject."""
    h, w = dep.shape; thr = max(.45 * np.percentile(dep, 99.5) + .55 * np.percentile(dep, 50), .35)
    b = (cv2.GaussianBlur(dep, (0, 0), 2) > thr).astype(np.uint8); b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b); sc = {}
    for k in range(1, n):
        x, y, bw, bh, ar = st[k]
        if ar < .012 * w * h: continue
        cx, cy = (x + bw / 2) / w, (y + bh / 2) / h; c = np.exp(-(((cx - .5) / .5) ** 2 + ((cy - .5) / .5) ** 2)); ground = (y + bh >= h - 6) and bw >= .8 * w
        sc[k] = ar * float(dep[lab == k].mean()) * c * (.05 if ground else 1)
    if not sc: return None
    best = max(sc.values()); keep = [k for k, v in sc.items() if v >= .3 * best]; m = np.isin(lab, keep).astype(np.float32); frac = float(m.mean())
    if frac < .035 or frac > .7: return None                               # specks, or the whole frame is 'subject' (flat art, landscapes): leave the picture alone
    top = max(sc, key=sc.get); mb = (lab == top).astype(np.float32); bx, by, bw_, bh_ = st[top, :4]
    touch = int(bx <= 2) + int(by <= 2) + int(bx + bw_ >= w - 2) + int(by + bh_ >= h - 2)
    comp = float(mb.sum()) / max(1., bw_ * bh_) if (touch < 2 and bw_ < .8 * w) else 0.      # plate material = a compact main blob that is not a ground strip / frame-edge structure
    return np.clip(cv2.GaussianBlur(m, (0, 0), 1.6), 0, 1), np.clip(cv2.GaussianBlur(mb, (0, 0), 1.6), 0, 1), comp

def _shift(a, dx, dy): return np.roll(np.roll(a, int(dy), 0), int(dx), 1)

def apply(art, dep, kind, seed=0, keep=()):
    """art: PIL RGB; dep: PIL L / float array (any size, same framing as art). Returns a PIL RGB with the effects, or the art unchanged when no clear subject. keep = boxes (art px) of baked title text: never blurred / dimmed / shadowed."""
    if not kind: return art
    A = np.asarray(art.convert('RGB'), np.float32) / 255; h, w = A.shape[:2]; d = np.asarray(dep, np.float32); d = d / 255. if d.max() > 1.5 else d
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC); fgm = fg_alpha(d)
    if fgm is None: return art
    al, alb, comp = fgm
    kinds = set(kind.replace('mix', 'shadow+halo+dof').split('+')); s = w / 600.; rng = np.random.default_rng(seed + 31)
    tm = np.zeros((h, w), np.float32)
    for x0, y0, x1, y1 in keep: tm[max(0, int(y0) - 6):int(y1) + 6, max(0, int(x0) - 6):int(x1) + 6] = 1
    tm = cv2.GaussianBlur(tm, (0, 0), 3 * s); fa = np.maximum(al, tm); a3 = fa[..., None]                  # fa = 'stays crisp': the subject plus any baked title
    sub = A * a3 / max(float(al.mean()), 1e-3)
    sm = (A * a3).reshape(-1, 3).sum(0) / max(float(al.sum()), 1.)                                     # subject's mean colour
    if 'dof' in kinds or 'pop' in kinds:
        bg = cv2.GaussianBlur(A, (0, 0), 2.4 * s) if 'dof' in kinds else A; g = bg.mean(2, keepdims=True); bg = g + (bg - g) * (.72 if 'dof' in kinds else .9); bg = bg * (.86 if 'dof' in kinds else .9)
        A = A * a3 + bg * (1 - a3)
        if 'pop' in kinds:
            sb = (A - .5) * 1.12 + .5; g2 = sb.mean(2, keepdims=True); sb = g2 + (sb - g2) * 1.12; A = np.clip(sb, 0, 1) * a3 + A * (1 - a3)
    if 'shadow' in kinds:
        sh = cv2.GaussianBlur(_shift(al, 7 * s, 11 * s), (0, 0), 6 * s) * (1 - fa); A = A * (1 - .5 * sh[..., None])
    if 'halo' in kinds:
        ring = np.clip(cv2.GaussianBlur(cv2.dilate(al, np.ones((int(11 * s) | 1,) * 2, np.uint8)), (0, 0), 20 * s) * 1.6, 0, 1) * (1 - fa)
        glow = np.clip(sm * 1.5 + .25, 0, 1)                                                              # a lifted tone of the subject's own colour
        A = 1 - (1 - A) * (1 - ring[..., None] * glow * .8)                                              # screen
    if 'plate' in kinds:
        col = np.array(((.05, .8, .85), (.95, .2, .5), (.98, .8, .1))[int(rng.integers(0, 3))], np.float32); off = (int(5 * s) + int(rng.integers(0, 3)), int(3 * s) * (1 if rng.random() < .5 else -1))
        if comp >= .3:                                                                                       # compact main subject only
            pa = np.clip(cv2.dilate(_shift(alb, *off), np.ones((int(5 * s) | 1,) * 2, np.uint8)) - al, 0, 1) * (1 - tm) * .85; A = A * (1 - pa[..., None]) + col * pa[..., None]
    return Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8))

# ---- dev side: depth map via Depth Anything V2 Small (onnxruntime), cached as PNG
_sess = None
def depth_for(img, variant='quantized'):
    global _sess
    if _sess is None:
        import onnxruntime as ort
        _sess = ort.InferenceSession(os.path.normpath(os.path.join(HERE, '..', 'Models', f'depth_anything_v2_small_model_{variant}.onnx')), providers=['CPUExecutionProvider'])
    rgb = np.asarray(img.convert('RGB')); h, w = rgb.shape[:2]; x = cv2.resize(rgb, (518, 518), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    x = ((x - [.485, .456, .406]) / [.229, .224, .225]).transpose(2, 0, 1)[None].astype(np.float32); inp = _sess.get_inputs()[0]
    d = _sess.run(None, {inp.name: x.astype(np.float16 if 'float16' in inp.type else np.float32)})[0].astype(np.float32).reshape(518, 518); d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    return Image.fromarray(((d - d.min()) / (d.max() - d.min() + 1e-6) * 255).astype(np.uint8))

def depth_path(appid): return os.path.join(ROOT, 'scan', f'{appid}_depth.png')

if __name__ == '__main__':
    if '--cache' in sys.argv:
        os.makedirs(os.path.join(ROOT, 'scan'), exist_ok=True)
        for p in sorted(glob.glob(os.path.join(ROOT, 'capsules', '*.jpg'))):
            i = int(os.path.splitext(os.path.basename(p))[0]); depth_for(Image.open(p).convert('RGB').resize((600, 900))).save(depth_path(i)); print(i, end=' ', flush=True)
        print('done')
    else: print(__doc__)
