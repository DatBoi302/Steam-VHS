"""Light pre-scan used by the engine itself: YuNet face boxes (OpenCV FaceDetectorYN, 0.23 MB ONNX, ~5 ms). No other dependency, silent no-op when the model file is missing.
Heavier analysis (OCR title boxes, depth) lives in artscan.py (dev-time) and reaches the engine as the job field `scan` (see Docs/history/REVIEW-WORKFLOW.md)."""
import os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); NAME = 'face_detection_yunet_2023mar.onnx'
_det = {}; _path = None

def model_path():
    """VHS_MODELS env > ../Models (dev) > ./Models > <exe dir>/Models (frozen, like fonts/) > <bundle>/Models; '' when absent"""
    global _path
    if _path is None:
        c = [os.environ.get('VHS_MODELS') or '', os.path.join(HERE, '..', 'Models'), os.path.join(HERE, 'Models'), os.path.join(os.path.dirname(sys.executable), 'Models'), os.path.join(getattr(sys, '_MEIPASS', HERE), 'Models')]
        _path = next((os.path.normpath(os.path.join(d, NAME)) for d in c if d and os.path.exists(os.path.join(d, NAME))), '')
    return _path

def faces(rgb, thr=.7, max_side=800):
    """[(x0,y0,x1,y1,score)] in rgb pixels. score >= .7 was clean on illustrated covers (lower gives false positives)."""
    p = model_path()
    if not p: return []
    h, w = rgb.shape[:2]; k = min(1., max_side / max(h, w)); img = cv2.resize(rgb, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else rgb; hh, ww = img.shape[:2]
    try:
        if (ww, hh) not in _det: _det[(ww, hh)] = cv2.FaceDetectorYN.create(p, '', (ww, hh), thr, .3, 5000)
        _, f = _det[(ww, hh)].detect(cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    except Exception: return []
    out = []
    for r in (f if f is not None else []):
        x, y, bw, bh = r[:4] / k; out.append((float(max(0, x)), float(max(0, y)), float(min(w, x + bw)), float(min(h, y + bh)), float(r[14])))
    return out

# ---- baked-title boxes without OCR: the PP-OCR DB text DETECTOR (4.7 MB ONNX) run through OpenCV dnn (no onnxruntime, no recognition: we only need where the big text is)
TXT = 'text_det_ppocrv4.onnx'; _txt = None; _pruned = False
_MEAN = np.array([0.485, 0.456, 0.406], np.float32); _STD = np.array([0.229, 0.224, 0.225], np.float32)

def _find(name):
    for d in (os.environ.get('VHS_MODELS') or '', os.path.join(HERE, '..', 'Models'), os.path.join(HERE, 'Models'), os.path.join(os.path.dirname(sys.executable), 'Models'), os.path.join(getattr(sys, '_MEIPASS', HERE), 'Models')):
        if d and os.path.exists(os.path.join(d, name)): return os.path.normpath(os.path.join(d, name))
    return ''

def text_boxes(rgb, size=(576, 864), thr=.3, unclip=1.6):
    """[(x0,y0,x1,y1)] of every text line (rgb px). The DB map is the shrunk text core: components are grown back by area*unclip/perimeter (the DB 'unclip' step)."""
    global _txt
    if _txt is None:
        p = _find(TXT); _txt = cv2.dnn.readNetFromONNX(p) if p else False
    if not _txt: return []
    h, w = rgb.shape[:2]; x = ((cv2.resize(rgb, size).astype(np.float32) / 255 - _MEAN) / _STD).transpose(2, 0, 1)[None]
    _txt.setInput(x.astype(np.float32)); o = _txt.forward()[0, 0]; m = cv2.dilate((o > thr).astype(np.uint8), np.ones((3, 9), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(m); kx, ky = w / size[0], h / size[1]; out = []
    for k in range(1, n):
        x0, y0, bw, bh, a = st[k]
        if a < 30: continue
        dd = a * unclip / (2 * (bw + bh)); out.append((max(0, x0 - dd) * kx, max(0, y0 - dd) * ky, min(size[0], x0 + bw + dd) * kx, min(size[1], y0 + bh + dd) * ky))
    return out

def title_boxes(rgb):
    """the text lines that are TITLE-sized (cap height >= 3% of the height or width >= 30% of the width): what a crop must keep whole and a sticker must not cover"""
    h, w = rgb.shape[:2]; return [b for b in text_boxes(rgb) if (b[3] - b[1]) >= .03 * h or (b[2] - b[0]) >= .30 * w]

_BR = {}
def baked_rating(rgb):
    """True when the capsule carries its own age-rating box (an old PEGI / ESRB box-art corner): small, near-square text in a bottom corner. Then the engine adds no rating mark of its own (LT17: a baked '3+' beside a stamped '13+ TEEN').
    Rare by design (about 1 capsule in 40 has such a corner box); memoised per picture; False without the text net."""
    import hashlib
    key = hashlib.sha1(cv2.resize(rgb, (48, 72), interpolation=cv2.INTER_AREA).tobytes()).hexdigest()[:20]
    if key in _BR: return _BR[key]
    h, w = rgb.shape[:2]; out = False
    for x0, y0, x1, y1 in text_boxes(rgb):
        bw, bh = x1 - x0, y1 - y0
        if .033 * h <= bh <= .075 * h and .8 <= bw / max(bh, 1) <= 1.4 and y0 > .70 * h and (x0 < .25 * w or x1 > .75 * w): out = True; break
    _BR[key] = out; return out

def _cache_dir():
    d = os.environ.get('VHS_SCAN_CACHE') or os.path.join(os.environ.get('TEMP') or os.environ.get('TMPDIR') or '/tmp', 'vhs_scan_cache'); os.makedirs(d, exist_ok=True); return d

def titles_norm(rgb):
    """title boxes normalised 0..1 of `rgb`, cached on disk (~1 KB per capsule; entries unused for 14 days are deleted, at most 3000 kept) so re-rolling the same game costs nothing"""
    global _pruned
    import hashlib, json, time
    key = hashlib.sha1(cv2.resize(rgb, (48, 72), interpolation=cv2.INTER_AREA).tobytes() + TXT.encode()).hexdigest()[:20]
    try:
        d = _cache_dir(); fp = os.path.join(d, key + '.json')
        if not _pruned:
            _pruned = True; fs = sorted(((os.path.getmtime(os.path.join(d, f)), f) for f in os.listdir(d) if f.endswith('.json')))
            for t, f in fs[:max(0, len(fs) - 3000)] + [x for x in fs if time.time() - x[0] > 14 * 86400]:
                try: os.remove(os.path.join(d, f))
                except OSError: pass
        if os.path.exists(fp): os.utime(fp); return json.load(open(fp))
    except OSError: fp = None
    h, w = rgb.shape[:2]; res = [[round(b[0] / w, 4), round(b[1] / h, 4), round(b[2] / w, 4), round(b[3] / h, 4)] for b in title_boxes(rgb)]
    if fp:
        try: json.dump(res, open(fp, 'w'))
        except OSError: pass
    return res

def glyph_mask(rgb, boxes, grow=7, thr=.2, refine=True):
    """float 0..1 mask (rgb size) of the text pixels inside `boxes` (x0,y0,x1,y1): the detector's probability map, thresholded and grown a few px. Used to put a baked title IN FRONT of overlays (stripes) without a rectangular patch"""
    text_boxes(rgb)                                                                                   # loads the net
    if not _txt: return None
    h, w = rgb.shape[:2]; size = (576, 864); x = ((cv2.resize(rgb, size).astype(np.float32) / 255 - _MEAN) / _STD).transpose(2, 0, 1)[None]; _txt.setInput(x.astype(np.float32)); o = cv2.resize(_txt.forward()[0, 0], (w, h))
    m = np.zeros((h, w), np.uint8)
    for x0, y0, x1, y1 in boxes: m[int(y0):int(y1) + 1, int(x0):int(x1) + 1] = (o[int(y0):int(y1) + 1, int(x0):int(x1) + 1] > thr).astype(np.uint8)
    if refine and m.any():                                                                          # the net's map is a soft text-LINE blob. On a FLAT ground (low spread of the pixels in a ring around the box) the glyphs are simply the pixels unlike that ground: keep only those (a blob over flat ground leaves a visible ghost band once a look is applied). Busy grounds keep the blob
        for x0, y0, x1, y1 in boxes:
            X0, Y0, X1, Y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1) + 1), min(h, int(y1) + 1); pad = 14; RX0, RY0, RX1, RY1 = max(0, X0 - pad), max(0, Y0 - pad), min(w, X1 + pad), min(h, Y1 + pad)
            ringm = np.ones((RY1 - RY0, RX1 - RX0), bool); ringm[Y0 - RY0:Y1 - RY0, X0 - RX0:X1 - RX0] = False
            if ringm.sum() < 200: continue
            f = rgb[RY0:RY1, RX0:RX1].astype(np.float32); rp = f[ringm]; bg = np.median(rp, 0); spread = float(np.sqrt(((rp - bg) ** 2).sum(1)).mean())
            if spread > 22:                                                                                 # busy ground: the blob stays, unless it caught next to nothing of a line of lettering (Cult of the Lamb's UNHOLY ALLIANCE: 3 letters): then the pixels unlike the BOX's own median tone are the glyphs
                sb = m[Y0:Y1, X0:X1]
                if sb.size > 200 and sb.mean() < .06 and (X1 - X0) > 2.2 * (Y1 - Y0):
                    fb = rgb[Y0:Y1, X0:X1].astype(np.float32); bgb = np.median(fb.reshape(-1, 3), 0); db = np.sqrt(((fb - bgb) ** 2).sum(2))
                    tb_, _ = cv2.threshold(np.clip(db, 0, 255).astype(np.uint8).reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU); gb = db > max(tb_ * .8, 40)
                    if .06 < gb.mean() < .45: m[Y0:Y1, X0:X1] = np.maximum(sb, gb.astype(np.uint8))
                continue
            dd = np.sqrt(((f[Y0 - RY0:Y1 - RY0, X0 - RX0:X1 - RX0] - bg) ** 2).sum(2)); sub = np.ones((Y1 - Y0, X1 - X0), bool)                                         # the detector BOX is reliable, its probability blob is not (thin letters drop out)
            if sub.sum() < 50: continue
            t, _ = cv2.threshold(np.clip(dd[sub], 0, 255).astype(np.uint8).reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU); g = (dd > max(t * .7, 24)) & sub
            if .04 * sub.sum() < g.sum() < .7 * sub.sum(): m[Y0:Y1, X0:X1] = g.astype(np.uint8)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow))); return np.clip(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2), 0, 1)
