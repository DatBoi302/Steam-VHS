#!/usr/bin/env python3
"""Pre-emptive capsule analysis: where is the baked TITLE text, where is the SUBJECT, are there FACES. Pure functions, cached to JSON, no network.
  from artscan import scan;  r = scan(PIL_or_path)   ->  {'text':[{'box':[x0,y0,x1,y1],'txt':..,'conf':..}], 'title':[box..], 'subject':[x0,y0,x1,y1], 'salient':float32 HxW 0..1, 'faces':[box..], 'size':[w,h]}
  python artscan.py [--only ID ...] [--out sheet.jpg]    draws text (red) / title (magenta) / subject (green) / faces (cyan) on the corpus -> Build/preview/artscan.jpg
Text = RapidOCR (onnxruntime, models bundled in the pip wheel, ~0.3-1 s/capsule on CPU, cache it per appid). `title` = the large, high-confidence lines (cap height >= 3% of H or width >= 30% of W): what a re-typeset title / sticker must not duplicate or cover.
Subject = saliency (spectral residual + colour-distance-from-border + centre prior), thresholded, largest blob, padded. Faces = OpenCV Haar (frontal+profile; weak on stylised art, so treat as a hint, never a gate)."""
import os, sys, json, glob, argparse
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus'))
_ocr = None

def _get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR; _ocr = RapidOCR()
    return _ocr

def ocr_text(rgb, min_conf=.5):
    res, _ = _get_ocr()(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)); out = []
    for pts, txt, conf in (res or []):
        p = np.array(pts); conf = float(conf)
        if conf >= min_conf and txt.strip(): out.append(dict(box=[int(p[:, 0].min()), int(p[:, 1].min()), int(p[:, 0].max()), int(p[:, 1].max())], txt=txt, conf=round(conf, 2)))
    return out

def title_boxes(text, size):
    W, H = size; t = [x for x in text if (x['box'][3] - x['box'][1]) >= .03 * H or (x['box'][2] - x['box'][0]) >= .30 * W]
    return [x['box'] for x in t]

def saliency(rgb):
    """0..1 map: spectral residual (Hou & Zhang) on a 64px luma + Lab distance from the border colour + centre prior"""
    h, w = rgb.shape[:2]; g = cv2.cvtColor(cv2.resize(rgb, (64, int(64 * h / w))), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    F = np.fft.fft2(g); lg = np.log(np.abs(F) + 1e-6); ph = np.angle(F); sr = lg - cv2.blur(lg, (3, 3)); s = np.abs(np.fft.ifft2(np.exp(sr + 1j * ph))) ** 2
    s = cv2.GaussianBlur(s.astype(np.float32), (0, 0), 2); s = cv2.resize(s, (w, h)); s = (s - s.min()) / (s.max() - s.min() + 1e-6)
    lab = cv2.cvtColor(cv2.resize(rgb, (w // 4, h // 4)), cv2.COLOR_RGB2LAB).astype(np.float32); b = np.concatenate([lab[:6].reshape(-1, 3), lab[-6:].reshape(-1, 3), lab[:, :6].reshape(-1, 3), lab[:, -6:].reshape(-1, 3)])
    d = np.linalg.norm(lab - np.median(b, 0), axis=2); d = cv2.resize(cv2.GaussianBlur(d, (0, 0), 3), (w, h)); d = (d - d.min()) / (d.max() - d.min() + 1e-6)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); c = np.exp(-(((xx / w - .5) / .38) ** 2 + ((yy / h - .48) / .42) ** 2))
    m = (.35 * s + .65 * d) * (.55 + .45 * c); return (m - m.min()) / (m.max() - m.min() + 1e-6)

def subject_box(sal, text_boxes=(), thr=.55):
    """bbox of the largest salient blob after removing title-text pixels (a big logo is not the subject)"""
    m = sal.copy()
    for x0, y0, x1, y1 in text_boxes: m[max(0, y0 - 4):y1 + 4, max(0, x0 - 4):x1 + 4] = 0
    b = (m > thr * m.max()).astype(np.uint8); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    if n < 2: return [0, 0, sal.shape[1], sal.shape[0]]
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); x, y, w, h = st[k, :4]; return [int(x), int(y), int(x + w), int(y + h)]

def faces(rgb):
    g = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)); out = []
    for nm in ('haarcascade_frontalface_default.xml', 'haarcascade_profileface.xml'):
        c = cv2.CascadeClassifier(cv2.data.haarcascades + nm)
        for x, y, w, h in c.detectMultiScale(g, 1.1, 6, minSize=(max(24, rgb.shape[1] // 20),) * 2): out.append([int(x), int(y), int(x + w), int(y + h)])
    return out

SCAN_DIR = os.path.join(ROOT, 'scan')

def job_scan(r):
    """scan() result -> the engine's job field `scan`: JSON-safe, boxes normalised 0..1 of the capsule (resolution independent)"""
    w, h = r['size']; n = lambda b: [round(b[0] / w, 4), round(b[1] / h, 4), round(b[2] / w, 4), round(b[3] / h, 4)]
    return dict(title=[n(b) for b in r['title']], faces=[n(b) for b in r['faces']])

MODELS = os.path.normpath(os.path.join(HERE, '..', 'Models'))   # TODO(user): move to your local models folder later and point MODELS there (env VHS_MODELS overrides)
MODELS = os.environ.get('VHS_MODELS', MODELS)
_yunet = {}; _depth = None

def faces_yunet(rgb, thr=.7):
    """YuNet via the engine's own vhs_scan (same model file, same threshold): [{'box','score'}]"""
    import vhs_scan; vhs_scan._path = None
    return [dict(box=[int(f[0]), int(f[1]), int(f[2]), int(f[3])], score=round(f[4], 2)) for f in vhs_scan.faces(rgb, thr)]

def depth_map(rgb, variant='fp16'):
    """Depth Anything V2 Small (ONNX, relative inverse depth: bigger = nearer) -> float32 HxW 0..1. 518px input, GPU if onnxruntime-gpu else CPU."""
    global _depth
    if _depth is None:
        import onnxruntime as ort; pr = [x for x in ('CUDAExecutionProvider', 'CPUExecutionProvider') if x in ort.get_available_providers()]
        _depth = ort.InferenceSession(os.path.join(MODELS, f'depth_anything_v2_small_model_{variant}.onnx'), providers=pr)
    h, w = rgb.shape[:2]; x = cv2.resize(rgb, (518, 518), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    x = ((x - [.485, .456, .406]) / [.229, .224, .225]).transpose(2, 0, 1)[None]; inp = _depth.get_inputs()[0]
    x = x.astype(np.float16 if 'float16' in inp.type else np.float32); d = _depth.run(None, {inp.name: x})[0].astype(np.float32).reshape(518, 518)
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC); return (d - d.min()) / (d.max() - d.min() + 1e-6)

def subject_from_depth(dep, text_boxes=(), face_boxes=()):
    """foreground blobs from a high depth threshold (nearest ~40% of the range), title text removed. Each blob is scored area * mean depth * centre prior; wide blobs hugging the bottom edge are the ground plane, not the subject (x0.25). Keeps blobs >=35% of the best score, unions faces."""
    h, w = dep.shape; thr = .45 * np.percentile(dep, 99.5) + .55 * np.percentile(dep, 50); b = (cv2.GaussianBlur(dep, (0, 0), 3) > max(thr, .35)).astype(np.uint8)
    for x0, y0, x1, y1 in text_boxes: b[max(0, y0 - 4):y1 + 4, max(0, x0 - 4):x1 + 4] = 0
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    if n < 2: return [0, 0, w, h], b
    sc = {}
    for k in range(1, n):
        x, y, bw, bh, ar = st[k]; 
        if ar < .01 * w * h: continue
        cx, cy = (x + bw / 2) / w, (y + bh / 2) / h; c = np.exp(-(((cx - .5) / .45) ** 2 + ((cy - .5) / .45) ** 2)); ground = (y + bh >= h - 6) and bw >= .8 * w
        sc[k] = ar * float(dep[lab == k].mean()) * c * (.25 if ground else 1)
    if not sc: return [0, 0, w, h], b
    best = max(sc.values()); keep = [k for k, v in sc.items() if v >= .35 * best]; m = np.isin(lab, keep).astype(np.uint8)
    x0 = min(st[k, 0] for k in keep); y0 = min(st[k, 1] for k in keep); x1 = max(st[k, 0] + st[k, 2] for k in keep); y1 = max(st[k, 1] + st[k, 3] for k in keep)
    for f in face_boxes: x0, y0, x1, y1 = min(x0, f[0]), min(y0, f[1]), max(x1, f[2]), max(y1, f[3])
    return [int(x0), int(y0), int(x1), int(y1)], m

def scan(img, use_depth=True):
    im = Image.open(img).convert('RGB') if isinstance(img, str) else img.convert('RGB'); rgb = np.asarray(im); h, w = rgb.shape[:2]
    text = ocr_text(rgb); tb = title_boxes(text, (w, h)); sal = saliency(rgb); fy = faces_yunet(rgb); fb = [f['box'] for f in fy]
    r = dict(size=[w, h], text=text, title=tb, subject=subject_box(sal, tb), salient=sal, faces=fb, faces_scored=fy, faces_haar=faces(rgb))
    if use_depth: dep = depth_map(rgb); r['depth'] = dep; r['subject_depth'], r['fg_mask'] = subject_from_depth(dep, tb, fb)
    return r

def main():
    from PIL import ImageDraw
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*', type=int); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'artscan.jpg')); ap.add_argument('--cache', action='store_true', help='write Docs/Corpus/scan/<id>.json (the job field `scan`: baked-title boxes normalised 0..1 of the capsule)'); ap.add_argument('--no-depth', action='store_true'); a = ap.parse_args()
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(ROOT, 'capsules', '*.jpg')))
    if a.only: ids = [i for i in ids if i in a.only]
    tiles = []; dtiles = []; import time; t0 = time.time(); td = 0
    for i in ids:
        im = Image.open(os.path.join(ROOT, 'capsules', f'{i}.jpg')).convert('RGB').resize((600, 900)); t1 = time.time(); r = scan(im, not a.no_depth); td += time.time() - t1; d = ImageDraw.Draw(im)
        if a.cache: os.makedirs(SCAN_DIR, exist_ok=True); json.dump(job_scan(r), open(os.path.join(SCAN_DIR, f'{i}.json'), 'w'))
        for x in r['text']: d.rectangle(x['box'], outline=(255, 60, 60), width=2)
        for b in r['title']: d.rectangle(b, outline=(255, 0, 255), width=4)
        d.rectangle(r['subject'], outline=(60, 255, 90), width=3)                       # green = saliency subject (old)
        if 'subject_depth' in r: d.rectangle(r['subject_depth'], outline=(255, 220, 0), width=5)   # yellow = depth subject
        for b in r['faces']: d.rectangle(b, outline=(0, 230, 255), width=4)             # cyan = YuNet
        for b in r['faces_haar']: d.rectangle(b, outline=(255, 128, 0), width=2)        # orange = Haar (old)
        tiles.append(im.resize((300, 450)))
        if 'depth' in r:
            g = Image.fromarray((r['depth'] * 255).astype(np.uint8)).convert('RGB'); m = np.asarray(g).copy(); m[r['fg_mask'] == 0] = (m[r['fg_mask'] == 0] * .35).astype(np.uint8); dtiles.append(Image.fromarray(m).resize((300, 450)))
        print(i, f"text={len(r['text'])} title={len(r['title'])} yunet={[f['score'] for f in r['faces_scored']]} haar={len(r['faces_haar'])} subj_sal={r['subject']} subj_depth={r.get('subject_depth')}", [x['txt'].encode('ascii', 'replace').decode() for x in r['text']][:3])
    def sheet(ts, out):
        cols = 8; rows = -(-len(ts) // cols); S = Image.new('RGB', (cols * 304, rows * 454), (20, 20, 20))
        for k, t in enumerate(ts): S.paste(t, ((k % cols) * 304, (k // cols) * 454))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); S.save(out, quality=82)
    sheet(tiles, a.out)
    if dtiles: sheet(dtiles, a.out.replace('.jpg', '_depth.jpg'))
    print(f'{len(tiles)} -> {a.out}  total {time.time() - t0:.1f}s (scan incl. model load {td:.1f}s)')

if __name__ == '__main__': main()
