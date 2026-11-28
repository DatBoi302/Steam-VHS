"""vhs_models: optional ONNX models for the engine (MI-GAN title removal, U-2-Netp subject cut-out).

USAGE (every function returns None - never raises - when onnxruntime, the model file, or the gate says no; the engine stays pure-numpy):
    import vhs_models as vm
    out = vm.inpaint_title(rgb, boxes_px, pad=4)          # rgb uint8 HxWx3 -> same-size rgb with the title boxes repainted, or None
    out = vm.inpaint_strip(rgb, 'top', 60)                # repaint a 60 px border strip (title at the top edge) -> rgb or None
    big = vm.inpaint_strip(rgb, 'top', 60, extend=True)   # outpaint: canvas grows by 60 px on that side -> (H+60)xW rgb or None
    r   = vm.subject_alpha(rgb, title_boxes)              # -> (alpha float32 HxW 0..1, quality dict) or None
    if r and r[1]['ok']: alpha = r[0]  else: alpha = depth_fx.fg_alpha(...)   # fallback to the depth cut-out (see subject_alpha)
    vm.inpaint_title(rgb, boxes, info=d)                  # d gets the gate numbers (ok, reason, hole_frac, ...) for logging
Models (looked up like vhs_scan.model_path: env VHS_MODELS > ../Models > ./Models > <exe dir>/Models > <bundle>/Models):
    migan_pipeline_v2.onnx (28 MB), u2netp.onnx (4.6 MB). One ORT session is alive at a time (a big-session combo hit an allocation
    failure); asking for the other model drops the first. vm.unload() frees it. Calls are serialised by a lock (thread-safe).
Determinism: CPU provider, fixed intra-op thread count (VHS_MODELS_THREADS, default min(4, cpus)), sequential execution; same input
    -> identical output on the same machine. Results (and gate rejections) are cached in %TEMP%/vhs_models_cache (VHS_MODELS_CACHE
    overrides the dir, VHS_MODELS_CACHE=0 or cache=False disables; entries unused for 14 days are pruned, max 600 kept).
Licences: MI-GAN weights MIT (Places2/FFHQ training data research-licensed, see Models/README.md), U-2-Netp Apache-2.0, onnxruntime MIT
    (about +15 MB in the frozen sidecar). Requirement: `pip install onnxruntime` (tested 1.20.1, CPU build), numpy, opencv-python.
Gate thresholds are module constants (G_*) so they can be tuned in one place; GATE_VER is part of the cache key."""
import os, sys, threading, time, json, hashlib
import numpy as np, cv2
import model_registry as MR      # which models exist, their roles, ranks, switches and fallbacks live there (codebase pass step 2b)

HERE = os.path.dirname(os.path.abspath(__file__))
MIGAN = MR.file('migan'); U2NETP = MR.file('u2netp'); DEPTH = MR.file('depth_anything')      # DEPTH (v3, optional, 26 MB): Depth Anything V2 Small int8. When the file is absent everything depth-based is skipped and the U-2-Netp cut-out is used alone
LAMA = MR.file('lama')          # v3 (optional download, 198 MB, Carve/LaMa-ONNX, Apache-2.0): big-hole title fill. Absent -> MI-GAN is used as before. VHS_FILLMODEL = auto (default: LaMa when installed) | lama | migan
FILL_OVERRIDE = None             # set per job by the sidecar (job.fill_model); beats the env switch
GATE_VER = 'g4'

# ---- inpaint gate (tuned on the 24 corpus capsules, see Docs/research/MODEL-RESULTS.md section 4)
G_MAX_HOLE = .12          # hole (boxes + pad) larger than this share of the image: the model invents too much -> None
G_RING_DETAIL = 40.       # mean gradient (0..255 luma, 3x3 Sobel/8 of a sigma-1 blur x 4) in the ring around the hole above this = a defined shape is being cut -> None
G_GRAD_LO, G_GRAD_HI = .20, 1.60   # fill gradient energy / ring gradient energy: below = flat smear, above = ghost letters / invented texture
G_FLAT_RING = 6.          # when the ring itself is this flat (mean gradient) a flat fill is fine, the ratio test is skipped
G_SEAM = 32.              # mean |fill - local ring colour| (0..255) along the hole border above this = visible patch
G_RESID_TEXT = .03        # share of the hole still flagged as text by the PP-OCR detector on the RESULT (ghost letters); skipped when vhs_scan/its model is absent
G_STD_HI = 1.8            # luma std of the fill / luma std of the ring (also catches blobs on flat grounds)

_lock = threading.RLock(); _sess = None; _sess_name = ''; _failed = set(); _ort = None; _paths = {}

# ------------------------------------------------------------------ plumbing
def _find(name):
    """model file path (VHS_MODELS env > ../Models > ./Models > exe dir/Models > bundle/Models), '' when absent"""
    for d in (os.environ.get('VHS_MODELS') or '', os.path.join(HERE, '..', 'Models'), os.path.join(HERE, 'Models'), os.path.join(os.path.dirname(sys.executable), 'Models'), os.path.join(getattr(sys, '_MEIPASS', HERE), 'Models')):
        if d and os.path.exists(os.path.join(d, name)): return os.path.normpath(os.path.join(d, name))
    return ''

def _threads():
    try: return max(1, int(os.environ.get('VHS_MODELS_THREADS') or min(4, os.cpu_count() or 1)))
    except Exception: return 4

def _session(name):
    """the ONE live InferenceSession (dropping the previous model's). None when ORT / the file is missing or the load failed. Call with _lock held."""
    global _sess, _sess_name, _ort
    if _sess is not None and _sess_name == name: return _sess
    if name in _failed: return None
    p = _find(name)
    if not p: return None
    try:
        if _ort is None:
            import onnxruntime as o; _ort = o
        _sess = None; _sess_name = ''                                                  # release the old one before allocating the new. (arena + mem pattern set EXPLICITLY True: measured 0.55 s vs 1.3-1.9 s for MI-GAN with them off/default; fine with one small session alive)
        so = _ort.SessionOptions(); so.enable_cpu_mem_arena = True; so.enable_mem_pattern = True; so.intra_op_num_threads = _threads(); so.inter_op_num_threads = 1
        so.execution_mode = _ort.ExecutionMode.ORT_SEQUENTIAL; so.log_severity_level = 3
        _sess = _ort.InferenceSession(p, so, providers=['CPUExecutionProvider']); _sess_name = name; return _sess
    except Exception:
        _sess = None; _sess_name = ''; _failed.add(name); return None

def available(name=None):
    """True when onnxruntime imports and the model file(s) exist (does not load a session)"""
    try:
        import importlib.util as u
        if u.find_spec('onnxruntime') is None: return False
    except Exception: return False
    return all(_find(n) for n in ([name] if name else [MIGAN, U2NETP]))

def installed(name):
    """registry-aware presence: onnxruntime models need the runtime too (available()), the OpenCV-dnn ones (YuNet, PP-OCR detector) only the file"""
    sp = MR.spec(name); return bool(_find(name)) if sp is not None and sp.runtime != 'onnxruntime' else available(name)

def unload():
    """drop the live session (frees the model's memory)"""
    global _sess, _sess_name
    with _lock: _sess = None; _sess_name = ''

def _is_rgb(a): return isinstance(a, np.ndarray) and a.dtype == np.uint8 and a.ndim == 3 and a.shape[2] == 3 and a.shape[0] >= 16 and a.shape[1] >= 16

# ---- disk cache (TEMP, like vhs_scan)
def _cache_dir():
    c = os.environ.get('VHS_MODELS_CACHE')
    if c == '0': return ''
    d = c or os.path.join(os.environ.get('TEMP') or os.environ.get('TMPDIR') or '/tmp', 'vhs_models_cache')
    try: os.makedirs(d, exist_ok=True); return d
    except Exception: return ''

def _key(rgb, *parts):
    h = hashlib.sha1(np.ascontiguousarray(rgb).tobytes()); h.update(repr(rgb.shape).encode())
    for p in parts: h.update(repr(p).encode())
    for n in (MIGAN, U2NETP):
        f = _find(n)
        if f: h.update(f'{n}{os.path.getsize(f)}'.encode())
    h.update(GATE_VER.encode()); return h.hexdigest()[:24]

_pruned = False
def _prune(d):
    global _pruned
    if _pruned: return
    _pruned = True
    try:
        fs = sorted(((os.path.getmtime(os.path.join(d, f)), os.path.join(d, f)) for f in os.listdir(d) if f.endswith('.npz')), reverse=True); now = time.time()
        for i, (m, f) in enumerate(fs):
            if i >= 600 or now - m > 14 * 86400: os.remove(f)
    except Exception: pass

def _cget(key):
    d = _cache_dir()
    if not d: return None
    f = os.path.join(d, key + '.npz')
    try:
        if os.path.exists(f):
            with np.load(f, allow_pickle=False) as z: r = {k: z[k] for k in z.files}
            os.utime(f, None); return r
    except Exception: pass
    return None

def _cput(key, **arrs):
    d = _cache_dir()
    if not d: return
    try:
        _prune(d); tmp = os.path.join(d, f'{key}.{os.getpid()}.{threading.get_ident()}.tmp.npz'); np.savez(tmp, **arrs); os.replace(tmp, os.path.join(d, key + '.npz'))
    except Exception: pass

# ------------------------------------------------------------------ MI-GAN
def _migan(rgb, hole):
    """rgb HxWx3 uint8, hole HxW uint8 (1 = fill). Contract (verified, Docs/research/MODEL-RESULTS.md): image NCHW uint8 0..255, mask N1HW uint8 with 255 = KEEP / 0 = hole -> NCHW uint8.
    Returns HxWx3 uint8 or None. NOTE the in-graph crop/resize round trip changes pixels far from the hole by up to ~26 levels: callers composite (see _composite)."""
    with _lock:
        s = _session(MIGAN)
        if s is None: return None
        img = np.ascontiguousarray(rgb.transpose(2, 0, 1)[None]); mk = np.ascontiguousarray(((1 - hole) * 255).astype(np.uint8)[None, None])
        o = s.run(None, {'image': img, 'mask': mk})[0][0]
    return np.ascontiguousarray(o.transpose(1, 2, 0))

def fill_model():
    """which model fills title holes: 'lama' or 'migan'. VHS_FILLMODEL=auto (default) picks LaMa when its file is installed, else MI-GAN"""
    want = str(FILL_OVERRIDE or os.environ.get('VHS_FILLMODEL') or 'auto').lower()
    if want == 'migan': return 'migan'
    return 'lama' if available(LAMA) and want in ('auto', 'lama') else 'migan'

def fill_resolution():
    """(model key, note) for the fill role: note is '' or a sentence for used.fallbacks (asked X, not installed / unknown name)"""
    m, note = MR.resolve('fill', available, want=FILL_OVERRIDE or os.environ.get('VHS_FILLMODEL')); return (m.key if m else 'migan'), note

CALM_LAMA = os.environ.get('VHS_CALM_LAMA', '0') == '1'      # dev switch: run the ghost wash on LaMa fills too

def _lama(rgb, hole, ctx=60):
    """LaMa (big-lama, fixed 512x512, image f32 /255 RGB, mask f32 1 = fill, output 0..255 f32). Crop the hole's bbox plus `ctx` px of picture (grown toward square where the
    picture allows, so the resize stretches little), run at 512, resize back, return a full-size rgb in which only the crop changed. None when the model is missing/fails."""
    ys, xs = np.where(hole > 0)
    if not len(ys): return None
    H, W = hole.shape; x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    X0, Y0, X1, Y1 = max(0, x0 - ctx), max(0, y0 - ctx), min(W, x1 + ctx), min(H, y1 + ctx)
    cw, ch = X1 - X0, Y1 - Y0
    if cw > 1.6 * ch:                                                         # wide strip: take more picture above / below up to 1.6:1
        g = int((cw / 1.6 - ch) / 2) + 1; Y0, Y1 = max(0, Y0 - g), min(H, Y1 + g)
    elif ch > 1.6 * cw:
        g = int((ch / 1.6 - cw) / 2) + 1; X0, X1 = max(0, X0 - g), min(W, X1 + g)
    c = rgb[Y0:Y1, X0:X1]; h = (hole[Y0:Y1, X0:X1] > 0).astype(np.uint8)
    ci = cv2.resize(c, (512, 512), interpolation=cv2.INTER_AREA); hi = (cv2.resize(h, (512, 512), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
    x = np.ascontiguousarray((ci.astype(np.float32) / 255.).transpose(2, 0, 1)[None]); m = np.ascontiguousarray(hi[None, None])
    with _lock:
        s = _session(LAMA)
        if s is None: return None
        i = s.get_inputs(); o = s.run(None, {i[0].name: x, i[1].name: m})[0][0]
    o = o * 255. if float(o.max()) <= 1.5 else o
    r = cv2.resize(np.clip(o.transpose(1, 2, 0), 0, 255).astype(np.uint8), (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_CUBIC)
    out = rgb.copy(); out[Y0:Y1, X0:X1] = r; return out

def _fillnet(rgb, hole):
    """the title-hole filler: LaMa when selected / installed, MI-GAN otherwise (also when LaMa fails). -> (rgb or None, model name)"""
    if fill_model() == 'lama':
        try:
            r = _lama(rgb, hole)
            if r is not None: return r, 'lama'
        except Exception: pass
    return _migan(rgb, hole), 'migan'

def _boxes_mask(shape, boxes, pad):
    h, w = shape[:2]; m = np.zeros((h, w), np.uint8)
    for b in boxes or ():
        x0, y0, x1, y1 = [float(v) for v in b[:4]]
        if not (x1 > x0 and y1 > y0): continue
        X0, Y0, X1, Y1 = max(0, int(np.floor(x0)) - pad), max(0, int(np.floor(y0)) - pad), min(w, int(np.ceil(x1)) + pad), min(h, int(np.ceil(y1)) + pad)
        if X1 > X0 and Y1 > Y0: m[Y0:Y1, X0:X1] = 1
    return m

def _composite(src, res, hole, feather):
    """paste `res` back ONLY where alpha > 0: alpha = 1 inside `hole`, linear fall-off to 0 over `feather` px outside it. Everything beyond is bit-identical to `src`.
    The model is fed hole dilated by `feather` (see _fed) so the ring it blends into is real fill, not drift."""
    if feather <= 0: a = hole.astype(np.float32)
    else:
        d = cv2.distanceTransform((1 - hole).astype(np.uint8), cv2.DIST_L2, 3); a = np.clip(1. - d / float(feather), 0., 1.).astype(np.float32)
    a3 = a[..., None]; out = src.astype(np.float32) * (1. - a3) + res.astype(np.float32) * a3
    out = np.clip(np.rint(out), 0, 255).astype(np.uint8); out[a <= 0] = src[a <= 0]; return out, a

def _fed(hole, feather):
    return cv2.dilate(hole, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * feather + 1, 2 * feather + 1))) if feather > 0 else hole

def _grad(gray):
    g = cv2.GaussianBlur(gray, (0, 0), 1.0); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3); return np.sqrt(gx * gx + gy * gy) / 2.   # 0..~255 scale

def _residual_text(out, hole):
    """share of the hole still covered by text-detector boxes on the RESULT (ghost letters); 0 when vhs_scan / its model is unavailable"""
    try:
        import vhs_scan
        bs = vhs_scan.text_boxes(out)
        if not bs: return 0.
        m = _boxes_mask(out.shape, bs, 0); return float((m & hole).sum() / max(1, hole.sum()))
    except Exception: return 0.

def _gate(src, out, hole, ring_w=None, dithered=False):
    """quality numbers + verdict of a fill. src/out HxWx3, hole HxW uint8 (the repainted area, NOT the fed/feathered one). Returns (ok, info)"""
    h, w = hole.shape; r = int(ring_w or np.clip(.04 * min(h, w), 8, 40)); k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    ring = (cv2.dilate(hole, k) > 0) & (hole == 0)
    info = dict(ok=False, reason='', ring_px=int(ring.sum()))
    if ring.sum() < 50: info['reason'] = 'no_ring'; return False, info
    gs = cv2.cvtColor(src, cv2.COLOR_RGB2GRAY).astype(np.float32); go = cv2.cvtColor(out, cv2.COLOR_RGB2GRAY).astype(np.float32)
    Gs = _grad(gs); Go = _grad(go); hb = hole > 0
    gr = float(Gs[ring].mean()); gh = float(Go[hb].mean()); ratio = gh / max(gr, G_FLAT_RING)
    sr = float(gs[ring].std()); sh = float(go[hb].std()); sratio = sh / max(sr, 8.)
    # seam: fill's inner border band vs the colour field propagated from the outside ring
    inner = hb & (cv2.erode(hole, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) == 0); band = (cv2.dilate(hole, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0) & (hole == 0)
    seam = 0.
    if inner.any() and band.any():
        bm = band.astype(np.float32); sg = max(4., r / 2.); den = cv2.GaussianBlur(bm, (0, 0), sg) + 1e-6
        ref = np.stack([cv2.GaussianBlur(src[..., c].astype(np.float32) * bm, (0, 0), sg) for c in range(3)], -1) / den[..., None]
        seam = float(np.abs(out.astype(np.float32)[inner] - ref[inner]).mean())
    rt = _residual_text(out, hole)
    info.update(ring_grad=round(gr, 2), fill_grad=round(gh, 2), grad_ratio=round(ratio, 3), std_ratio=round(sratio, 3), seam=round(seam, 2), residual_text=round(rt, 3))
    if dithered:                                                                                                   # a stippled fill in a stippled ring is judged by its texture energy matching the ring's, not by 'busy ring = a defined shape is cut'
        if not (.12 <= ratio <= 1.7): info['reason'] = 'dither_texture'                                         # (the seam test is skipped: a stipple differs from the blurred ring colour by its own amplitude)
        elif rt > G_RESID_TEXT: info['reason'] = 'residual_text'
        else: info['ok'] = True; info['reason'] = 'ok_dither'
        return info['ok'], info
    if gr > G_RING_DETAIL: info['reason'] = 'busy_ring'
    elif gr > G_FLAT_RING and ratio < G_GRAD_LO: info['reason'] = 'flat_smear'
    elif ratio > G_GRAD_HI: info['reason'] = 'ghost_or_texture'
    elif sratio > G_STD_HI: info['reason'] = 'blob'
    elif seam > G_SEAM: info['reason'] = 'seam'
    elif rt > G_RESID_TEXT: info['reason'] = 'residual_text'
    else: info['ok'] = True; info['reason'] = 'ok'
    return info['ok'], info

def _calm_ghosts(src, out, hole):
    """round 12 (S7, Gris on Pixel Art): the model sometimes paints a small textured object (a patch of grass, a leaf, a smudge) into a plain area; a plain render hides it, a pixel / posterise / stencil look snaps it to a pale bar. Fill pixels that are BOTH far from the colour field propagated from the ring AND textured (high-frequency) are put back on that field (+ a little grain). Smooth fills and fills that match the surround are left alone."""
    try:
        h, w = hole.shape; r = int(np.clip(.04 * min(h, w), 8, 40)); k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)); ring = (cv2.dilate(hole, k) > 0) & (hole == 0)
        if ring.sum() < 200: return out
        bm = ring.astype(np.float32); sg = max(8., r / 1.2); den = cv2.GaussianBlur(bm, (0, 0), sg) + 1e-6
        ref = np.stack([cv2.GaussianBlur(src[..., c].astype(np.float32) * bm, (0, 0), sg) for c in range(3)], -1) / den[..., None]
        of = out.astype(np.float32); dif = cv2.GaussianBlur(np.abs(of - ref).max(2), (0, 0), 3.); hf = cv2.GaussianBlur(np.abs(of - cv2.GaussianBlur(of, (0, 0), 3.)).max(2), (0, 0), 4.)
        ghost = ((hole > 0) & (dif > 30.) & (hf > 5.)).astype(np.uint8)
        if int(ghost.sum()) < 60: return out
        m = cv2.GaussianBlur(cv2.dilate(ghost, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))).astype(np.float32), (0, 0), 5.)[..., None]; m = m * (hole > 0)[..., None]
        # the replacement is the field PLUS the smooth part of what the model painted there (keeps a collar's sheen), minus its texture
        base = cv2.GaussianBlur(of, (0, 0), 9.); fill = ref * .65 + base * .35 + np.random.default_rng(5).normal(0, 2.0, ref.shape).astype(np.float32)
        return np.clip(np.rint(of * (1. - m) + fill * m), 0, 255).astype(np.uint8)
    except Exception: return out

def _bayer(n=8):
    b = np.array([[0, 2], [3, 1]], np.float32)
    while b.shape[0] < n: b = np.block([[4 * b, 4 * b + 2], [4 * b + 3, 4 * b + 1]])
    return (b + .5) / (n * n)

def _dither_fill(src, out, hole):
    """round 12 (S2, Return of the Obra Dinn): 1-bit / dithered art (two inks, stippled tones). The model paints a smooth grey smudge there, which the gate rightly refuses, so a title on such a capsule could not be painted out. When the ring around the hole is TWO inks (>= 88 % of its pixels within 60 levels of one of two colours, clearly apart), the hole is filled with the tone the model painted (blurred, snapped onto the two inks' axis) re-dithered through an ordered 8x8 Bayer matrix on the picture's own pixel grid: stippled like the surround. None when the art is not two-tone."""
    try:
        h, w = hole.shape; r = int(np.clip(.04 * min(h, w), 8, 40)); k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)); ring = (cv2.dilate(hole, k) > 0) & (hole == 0)
        if ring.sum() < 400: return None
        px = src[ring].astype(np.float32); lum = px @ np.array([.299, .587, .114], np.float32)
        lo_, hi_ = np.percentile(lum, 8), np.percentile(lum, 92)
        if hi_ - lo_ < 70: return None
        c0 = px[lum <= lo_ + .25 * (hi_ - lo_)].mean(0); c1 = px[lum >= hi_ - .25 * (hi_ - lo_)].mean(0)
        d0 = np.linalg.norm(px - c0, axis=1); d1 = np.linalg.norm(px - c1, axis=1)
        if float((np.minimum(d0, d1) < 60).mean()) < .88: return None
        gl_ = cv2.cvtColor(src, cv2.COLOR_RGB2GRAY).astype(np.float32); bn_ = gl_ > .5 * (lo_ + hi_); tr_x = (bn_[:, 1:] != bn_[:, :-1]) & ring[:, 1:] & ring[:, :-1]
        if float(tr_x.sum()) / max(float((ring[:, 1:] & ring[:, :-1]).sum()), 1.) < .10: return None                               # two FLAT inks (a black-and-white logo card) is not stipple: only a ring with many ink flips counts as dithered
        ax = c1 - c0; t_ = np.clip(((out.astype(np.float32) - c0) @ ax) / float(ax @ ax), 0, 1)
        t_ = cv2.GaussianBlur(t_.astype(np.float32), (0, 0), 3.5)                                                                   # the tone the model painted, minus its blotches
        tr_ = np.clip(((src.astype(np.float32) - c0) @ ax) / float(ax @ ax), 0, 1); bm_ = ring.astype(np.float32); sg_ = max(6., r / 1.5)
        tr_ = cv2.GaussianBlur(tr_ * bm_, (0, 0), sg_) / (cv2.GaussianBlur(bm_, (0, 0), sg_) + 1e-6)                                 # the surround's own stipple density, carried into the hole (the model alone paints it too dark)
        t_ = np.clip(.4 * t_ + .6 * tr_, 0, 1)
        t_ = np.clip((t_ - .5) * 1.5 + .5, 0, 1)                                                                                    # two-ink art has few mid tones: clouds / dark sky with a narrow stippled edge (a mid grey stipple everywhere turns to haze once the picture is scaled)
        ys_, xs_ = np.nonzero(hole); y0_, y1_, x0_, x1_ = ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1
        bit = np.zeros((h, w), np.float32); T_ = t_[y0_:y1_, x0_:x1_].astype(np.float64).copy(); hh_, ww_ = T_.shape; B_ = np.zeros((hh_, ww_), np.float32)
        for yy_ in range(hh_):                                                                                                       # Floyd-Steinberg (serpentine): the irregular, blue-noise stipple of the surround; an ordered matrix reads as a regular patch
            xr_ = range(ww_) if yy_ % 2 == 0 else range(ww_ - 1, -1, -1); sg_ = 1 if yy_ % 2 == 0 else -1
            for xx_ in xr_:
                o_ = T_[yy_, xx_]; q_ = 1. if o_ > .5 else 0.; B_[yy_, xx_] = q_; e_ = o_ - q_
                if 0 <= xx_ + sg_ < ww_: T_[yy_, xx_ + sg_] += e_ * 7 / 16
                if yy_ + 1 < hh_:
                    T_[yy_ + 1, xx_] += e_ * 5 / 16
                    if 0 <= xx_ - sg_ < ww_: T_[yy_ + 1, xx_ - sg_] += e_ * 3 / 16
                    if 0 <= xx_ + sg_ < ww_: T_[yy_ + 1, xx_ + sg_] += e_ * 1 / 16
        bit[y0_:y1_, x0_:x1_] = B_; bit = bit[..., None]; dz = c0 * (1 - bit) + c1 * bit
        a = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1.0)[..., None]; a = np.maximum(a, hole[..., None].astype(np.float32))
        return np.clip(np.rint(src.astype(np.float32) * (1 - a) + dz * a), 0, 255).astype(np.uint8)
    except Exception: return None

FILL_GRAIN = os.environ.get('VHS_FILL_GRAIN', '1') != '0'      # switch: match the picture's own film grain inside a painted-out title (a neural fill is smoother than the print around it). '0' = off (A/B)
FILL_GRAIN_MAX = 5.; FILL_GRAIN_K = .5      # ceiling (levels, std) on the grain added to a fill

def _grain_match(src, out, hole):
    """the fill model paints SMOOTH; the picture around it has grain / halftone noise, so the patch reads as a clean sticker. Measure the high-pass noise level of the ring round the hole in `src`, and add the shortfall (std of sqrt(ring^2 - fill^2), fine correlation .6 px, mostly luminance) inside the hole, feathered. Deterministic (seeded from the hole). -> rgb or the input unchanged"""
    try:
        h, w = hole.shape; r = int(np.clip(.06 * min(h, w), 10, 40)); hm = hole.astype(np.uint8); ring = (cv2.dilate(hm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0) & (hm == 0) & (cv2.dilate(hm, np.ones((9, 9), np.uint8)) == 0)
        if ring.sum() < 400 or hm.sum() < 60: return out
        f = out.astype(np.float32); sf = src.astype(np.float32); wv = np.array([.299, .587, .114], np.float32)
        hp = lambda a: (a - cv2.GaussianBlur(a, (0, 0), 2.0)) @ wv
        mad = lambda v_: 1.4826 * float(np.median(np.abs(v_ - np.median(v_))))      # robust noise level: art edges / stars in the ring are not grain
        sr = mad(hp(sf)[ring]); sh = mad(hp(f)[hm > 0])
        if sr <= sh * 1.15 or sr < .8: return out
        add = min(float(np.sqrt(max(sr * sr - sh * sh, 0.))) * FILL_GRAIN_K, FILL_GRAIN_MAX); rng = np.random.default_rng(int(np.frombuffer(hm.tobytes()[::97], np.uint8).sum()) % (1 << 31))
        n1 = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), .6); n1 /= max(float(n1.std()), 1e-6); n3 = cv2.GaussianBlur(rng.standard_normal((h, w, 3)).astype(np.float32), (0, 0), .6); n3 /= max(float(n3.std()), 1e-6)
        a = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 2.5)[..., None]; a = np.clip(np.maximum(a, hole[..., None].astype(np.float32) * .9), 0, 1)
        return np.clip(np.rint(f + (n1[..., None] * .8 + n3 * .35) * add * a), 0, 255).astype(np.uint8)
    except Exception: return out

def _fill(rgb, hole, feather, gate, max_hole, info):
    """shared core: fill `hole`, composite, gate. -> rgb or None; info gets the numbers"""
    h, w = hole.shape; frac = float(hole.mean()); info.update(hole_frac=round(frac, 4))
    if frac <= 0: info.update(ok=False, reason='empty_mask'); return None
    if gate and frac > max_hole: info.update(ok=False, reason='hole_too_large'); return None
    fed = _fed(hole, feather); res, mdl = _fillnet(rgb, fed); info['model'] = mdl
    if res is None: info.update(ok=False, reason='no_model'); return None
    out, a = _composite(rgb, res, hole, feather); dz_ = _dither_fill(rgb, out, hole)
    if dz_ is not None: out = dz_; info['dither'] = True
    elif mdl != 'lama' or CALM_LAMA: out = _calm_ghosts(rgb, out, hole)      # the ghost wash was written for MI-GAN's invented objects; on LaMa fills it replaces real structure with an olive-grey smear (Hades 2026-11-21): off for LaMa unless VHS_CALM_LAMA=1
    if FILL_GRAIN and dz_ is None: out = _grain_match(rgb, out, hole); info['grain'] = True
    if gate:
        ok, gi = _gate(rgb, out, hole, dithered=dz_ is not None); info.update(gi)
        if not ok: return None
    else: info.update(ok=True, reason='ungated')
    return out

def _with_cache(rgb, parts, compute, info):
    """cache wrapper: stores only the changed bbox crop (+ info json) so re-rolls cost ~nothing; rejections are cached too"""
    key = _key(rgb, *parts); z = _cget(key) if key else None
    if z is not None and 'info' in z:
        try:
            info.update(json.loads(str(z['info']))); info['cached'] = True
            if 'crop' not in z: return None
            y0, y1, x0, x1 = [int(v) for v in z['box']]; out = rgb.copy(); out[y0:y1, x0:x1] = z['crop']; return out
        except Exception: pass
    out = compute(info)
    if info.get('reason') == 'no_model': return out
    if out is None: _cput(key, info=np.array(json.dumps({k: v for k, v in info.items() if k != 'cached'})))
    else:
        d = np.any(out != rgb, axis=2); ys, xs = np.where(d)
        if len(ys): y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1; _cput(key, info=np.array(json.dumps(info)), box=np.array([y0, y1, x0, x1]), crop=out[y0:y1, x0:x1])
        else: _cput(key, info=np.array(json.dumps(info)), box=np.array([0, 1, 0, 1]), crop=out[0:1, 0:1])
    return out

def inpaint_title(rgb, boxes_px, pad=4, feather=6, max_hole=G_MAX_HOLE, gate=True, cache=True, info=None, mask=None):
    """Remove baked title text. rgb uint8 HxWx3, boxes_px [(x0,y0,x1,y1)] in pixels (vhs_scan.title_boxes / Docs/Corpus/scan x size).
    MI-GAN fills the WHOLE title boxes grown by `pad` px (a glyph mask leaves ghosts); only the hole + a `feather` px fall-off is pasted back, the rest of the picture is
    bit-identical (the model alone drifts up to 26 levels everywhere). Returns the new rgb, or None when: onnxruntime/model missing, bad input, no boxes, hole > `max_hole`
    of the image, or the quality gate rejects the fill (busy ring around the hole = cuts a defined shape, flat smear, ghost texture, blob, visible seam, residual text).
    gate=False skips the checks (testing). `info` (dict, optional) receives ok/reason/hole_frac/ring_grad/fill_grad/grad_ratio/std_ratio/seam/residual_text/cached."""
    info = {} if info is None else info; info.clear()
    try:
        if not _is_rgb(rgb) or not boxes_px: info.update(ok=False, reason='bad_input'); return None
        if not available(MIGAN): info.update(ok=False, reason='no_model'); return None
        pad = max(0, int(pad)); feather = max(0, int(feather)); hole = _boxes_mask(rgb.shape, boxes_px, pad)
        if mask is not None and mask.shape == hole.shape: hole = (mask > 0).astype(np.uint8)                          # round 12 (S4, Hades): a pixel-accurate glyph hole (the logo asset matched on the capsule), not the boxes: a rectangle across a painted figure fills as a mauve smear, letter-shaped holes keep the picture between the letters
        run = lambda inf: _fill(rgb, hole, feather, gate, max_hole, inf)
        return _with_cache(rgb, ('title', 'calm9', FILL_GRAIN, FILL_GRAIN_K, FILL_GRAIN_MAX, fill_model(), pad, feather, max_hole, gate, hole.tobytes()), run, info) if cache else run(info)
    except Exception as e: info.update(ok=False, reason='error:' + type(e).__name__); return None

def inpaint_strip(rgb, side='top', px=60, extend=False, feather=6, max_hole=.25, gate=True, cache=True, info=None):
    """Repaint a border strip of `px` px on `side` ('top'|'bottom'|'left'|'right') - e.g. a title that sits on the top edge - or, with extend=True, OUTPAINT: the canvas grows by `px`
    on that side (edge-replicated, then filled; done in steps of <= 96 px because MI-GAN prefers small masks). extend=False returns the same size; extend=True returns
    (H+px)xW (top/bottom) or Hx(W+px) (left/right), with the original pixels bit-identical at their shifted position. Same gate as inpaint_title (strip may cover up to `max_hole`
    of the new canvas). None on any failure. Caller adds the offset (top: +px rows, left: +px cols)."""
    info = {} if info is None else info; info.clear()
    try:
        if not _is_rgb(rgb) or side not in ('top', 'bottom', 'left', 'right'): info.update(ok=False, reason='bad_input'); return None
        if not available(MIGAN): info.update(ok=False, reason='no_model'); return None
        px = int(px); feather = max(0, int(feather))
        if px < 1: info.update(ok=False, reason='bad_input'); return None
        def run(inf):
            h, w = rgb.shape[:2]
            if not extend:
                n = min(px, (h if side in ('top', 'bottom') else w) // 2); hole = np.zeros((h, w), np.uint8)
                if side == 'top': hole[:n] = 1
                elif side == 'bottom': hole[h - n:] = 1
                elif side == 'left': hole[:, :n] = 1
                else: hole[:, w - n:] = 1
                return _fill(rgb, hole, feather, gate, max_hole, inf)
            cur = rgb; tot = 0; steps = []
            while tot < px: s = min(96, px - tot); steps.append(s); tot += s
            for s in steps:
                pad = {'top': (s, 0, 0, 0), 'bottom': (0, s, 0, 0), 'left': (0, 0, s, 0), 'right': (0, 0, 0, s)}[side]; big = cv2.copyMakeBorder(cur, pad[0], pad[1], pad[2], pad[3], cv2.BORDER_REPLICATE)
                hole = np.zeros(big.shape[:2], np.uint8)
                if side == 'top': hole[:s] = 1
                elif side == 'bottom': hole[-s:] = 1
                elif side == 'left': hole[:, :s] = 1
                else: hole[:, -s:] = 1
                # the replicated strip is only a seed; the hole is fully repainted. the gate judges the whole outpaint at the end, per step it only needs the numbers
                fed = _fed(hole, feather); res = _migan(big, fed)
                if res is None: inf.update(ok=False, reason='no_model'); return None
                out, _ = _composite(big, res, hole, feather)
                if gate:
                    ok, gi = _gate(big, out, hole); inf.update(gi)
                    if not ok: return None
                else: inf.update(ok=True, reason='ungated')
                cur = out
            inf['hole_frac'] = round(px / cur.shape[0 if side in ('top', 'bottom') else 1], 4); return cur
        return _with_cache(rgb, ('strip', side, px, bool(extend), feather, max_hole, gate), run, info) if cache and not extend else run(info)
    except Exception as e: info.update(ok=False, reason='error:' + type(e).__name__); return None

# ------------------------------------------------------------------ U-2-Netp
G_SUBJ_AREA = (.04, .60)     # foreground share of the image: below = nothing found, above = whole frame
G_SUBJ_BLOB = .85            # largest blob / total foreground (before cleaning): below = fragmented
G_SUBJ_SOLID = .45           # solidity (area / convex hull) of the largest blob: below = scattered / ring-shaped
G_SUBJ_EDGE = .45            # share of the 4 borders' pixels that are foreground: above = the "subject" is the frame

def _u2(rgb, size=320):
    """U-2-Net(p) preprocessing: INTER_AREA stretch (no letterbox) to 320x320, float32, divide by the image max, ImageNet mean/std, NCHW; first output (side0 fused map), min-max normalised,
    bicubic back to HxW"""
    x = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32); x = x / max(float(x.max()), 1e-6)
    x = np.ascontiguousarray(((x - np.array([.485, .456, .406], np.float32)) / np.array([.229, .224, .225], np.float32)).transpose(2, 0, 1)[None], np.float32)
    with _lock:
        s = _session(U2NETP)
        if s is None: return None
        o = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
    o = (o - o.min()) / (o.max() - o.min() + 1e-6); return np.clip(cv2.resize(o, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC), 0, 1).astype(np.float32)

def _shape_alpha(a):
    """soft but decisive edge: smoothstep .30..70, sigma-1.2 blur, enclosed holes filled (holes not touching the border and < 6% of the image become opaque)"""
    t = np.clip((a - .30) / .40, 0, 1); t = t * t * (3 - 2 * t); b = (t > .5).astype(np.uint8)
    inv = 1 - b; n, lab, st, _ = cv2.connectedComponentsWithStats(inv, connectivity=4); h, w = b.shape; fill = np.zeros_like(b)
    for i in range(1, n):
        x, y, bw, bh, ar = st[i]
        if x > 0 and y > 0 and x + bw < w and y + bh < h and ar < .06 * h * w: fill[lab == i] = 1
    t = np.maximum(t, cv2.GaussianBlur(fill.astype(np.float32), (0, 0), 1.0) * (fill > 0)); t = np.where(fill > 0, 1., t)
    return np.clip(cv2.GaussianBlur(t.astype(np.float32), (0, 0), 1.2), 0, 1).astype(np.float32)

def _subject_stats(alpha):
    h, w = alpha.shape; b = (alpha > .5).astype(np.uint8); fg = float(b.mean()); q = dict(area=round(fg, 4), blob_share=0., solidity=0., edge_frac=0., touches_edges=False, ok=False, reason='')
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    if n < 2: q['reason'] = 'empty'; return q
    ar = st[1:, 4]; k = int(ar.argmax()) + 1; q['blob_share'] = round(float(ar.max() / ar.sum()), 4)
    cs, _ = cv2.findContours((lab == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); c = max(cs, key=cv2.contourArea); hull = cv2.contourArea(cv2.convexHull(c)); q['solidity'] = round(float(cv2.contourArea(c) / max(hull, 1.)), 4)
    edge = np.concatenate([b[0], b[-1], b[:, 0], b[:, -1]]); q['edge_frac'] = round(float(edge.mean()), 4); q['touches_edges'] = bool(edge.any())
    if not (G_SUBJ_AREA[0] <= fg <= G_SUBJ_AREA[1]): q['reason'] = 'area'
    elif q['blob_share'] < G_SUBJ_BLOB: q['reason'] = 'fragmented'
    elif q['solidity'] < G_SUBJ_SOLID: q['reason'] = 'not_compact'
    elif q['edge_frac'] > G_SUBJ_EDGE: q['reason'] = 'frame_filling'
    else: q['ok'] = True; q['reason'] = 'ok'
    return q

def subject_alpha(rgb, title_boxes=None, pad=3, cache=True):
    """Subject cut-out with U-2-Netp. -> (alpha float32 HxW 0..1, quality) or None (onnxruntime / model missing, bad input).
    quality = {area (fg share), blob_share (largest blob / all fg), solidity (convex-hull fill of the largest blob), edge_frac, touches_edges, ok, reason}.
    Steps: model saliency -> baked-title boxes (+pad) multiplied out (the net happily includes the logo) -> stats on the mask -> smoothstep + sigma-1.2 soft edge + enclosed holes filled.
    Stats are taken BEFORE cleaning so `blob_share` is honest. ok = area in [.04,.60] and blob_share >= .85 and solidity >= .45 and edge_frac <= .45.
    The caller should FALL BACK to the depth cut-out (depth_fx.fg_alpha) when this returns None or quality['ok'] is False (empty/whole-frame/fragmented/scattered saliency: seen on
    Hades, Portal 2, Stardew; IS-Net-style all-or-nothing failures); the alpha is still returned when not ok so a caller may inspect it."""
    try:
        if not _is_rgb(rgb) or not available(U2NETP): return None
        key = _key(rgb, 'subj', pad, np.round(np.asarray(title_boxes, np.float32), 1).tolist() if title_boxes else None) if cache else None
        z = _cget(key) if key else None
        if z is not None and 'alpha' in z: return z['alpha'].astype(np.float32) / 255., json.loads(str(z['q']))
        a = _u2(rgb)
        if a is None: return None
        if title_boxes:
            tm = _boxes_mask(rgb.shape, title_boxes, int(pad)).astype(np.float32); tm = cv2.GaussianBlur(tm, (0, 0), 2.0) if tm.any() else tm; a = a * (1. - np.clip(tm * 1.5, 0, 1))
        a8 = np.rint(_shape_alpha(a) * 255).astype(np.uint8); al = a8.astype(np.float32) / 255.; q = _subject_stats(al)      # 8-bit quantised so cached == fresh
        if key: _cput(key, alpha=a8, q=np.array(json.dumps(q)))
        return al, q
    except Exception: return None

# ------------------------------------------------------------------ depth (v3)
def depth_map(rgb, cache=True):
    """Depth Anything V2 Small (int8): relative depth of the picture, float32 HxW 0..1, NEAR = 1. None when onnxruntime / the model is missing. ~0.3 s for a capsule on 4 threads, cached.
    Input 350x518 (multiples of the 14 px patch, capsule aspect), ImageNet mean/std."""
    try:
        if not _is_rgb(rgb) or not available(DEPTH): return None
        key = _key(rgb, 'depth1', os.path.getsize(_find(DEPTH))) if cache else None; z = _cget(key) if key else None
        if z is not None and 'd' in z: return z['d'].astype(np.float32) / 255.
        h, w = rgb.shape[:2]; tw, th = (350, 518) if h >= w else (518, 350)
        x = cv2.resize(rgb, (tw, th), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.
        x = np.ascontiguousarray(((x - np.array([.485, .456, .406], np.float32)) / np.array([.229, .224, .225], np.float32)).transpose(2, 0, 1)[None], np.float32)
        with _lock:
            s = _session(DEPTH)
            if s is None: return None
            o = s.run(None, {s.get_inputs()[0].name: x})[0].astype(np.float32)
        o = o.reshape(o.shape[-2], o.shape[-1]); o = (o - o.min()) / (o.max() - o.min() + 1e-6)
        d8 = np.rint(np.clip(cv2.resize(o, (w, h), interpolation=cv2.INTER_LINEAR), 0, 1) * 255).astype(np.uint8)                      # 8-bit so cached == fresh
        if key: _cput(key, d=d8)
        return d8.astype(np.float32) / 255.
    except Exception: return None

def _guided(I, p, r=5, eps=1.5e-3):
    """grey-guide guided filter: the soft mask takes the picture's own edges (the depth map is only 350 px wide)"""
    k = (2 * r + 1, 2 * r + 1); mI = cv2.blur(I, k); mp = cv2.blur(p, k); a = (cv2.blur(I * p, k) - mI * mp) / (cv2.blur(I * I, k) - mI * mI + eps); b = mp - a * mI
    return np.clip(cv2.blur(a, k) * I + cv2.blur(b, k), 0, 1)

def subject_depth(rgb, d, sal=None):
    """What stands in FRONT in the picture, from the depth map (+ the U-2-Netp saliency `sal` as a hint when given). -> (alpha, main-blob alpha, quality) or None.
    Each row's background depth = a low percentile of the row, allowed to rise only as fast as a floor does (a figure appears abruptly, a floor ramps); `rel` = depth above that background.
    Blobs of rel over the threshold are scored (area x how far in front x centred x salient; a low wide strip along the bottom = floor) and the best ones kept; the edge is snapped to the picture with a guided filter.
    quality: area, step (depth jump across the outline = the confidence), h / w (main blob extent, share of the picture), comp, sal, ok (a clean character: step >= .20, h >= .40), layer_ok (good enough to say what is in front of a stripe: step >= .16).
    Measured on 51 reference capsules (Docs/research/MODEL-RESULTS.md, v3 section): the whole figure on Selaco, Hades, Doom Eternal, Kingdom Come, Mad Max, MGS2 ... where U-2-Netp found a part or nothing."""
    try:
        h, w = d.shape; d = cv2.GaussianBlur(d.astype(np.float32), (0, 0), 1.5)
        bg = np.percentile(d, 12, axis=1).astype(np.float32); bg = cv2.GaussianBlur(bg[:, None], (0, 0), sigmaX=.1, sigmaY=8)[:, 0]; smax = 1.6 / h
        for y in range(1, h): bg[y] = min(bg[y], bg[y - 1] + smax)
        rel = d - bg[:, None]; t = max(.10, .30 * float(np.percentile(rel, 99)))
        b = (rel > t).astype(np.uint8); b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(b); sc = {}
        for k in range(1, n):
            x, y, bw, bh, ar = st[k]
            if ar < .012 * w * h: continue
            m = lab == k; cx, cy = (x + bw / 2) / w, (y + bh / 2) / h; c = np.exp(-(((cx - .5) / .55) ** 2 + ((cy - .55) / .6) ** 2))
            flat = (y + bh >= h - 4) and bw >= .85 * w and bh < .28 * h
            sc[k] = ar * float(rel[m].mean()) * c * (.4 + (float(sal[m].mean()) if sal is not None else .5)) * (.05 if flat else 1)
        if not sc: return None
        best = max(sc.values()); keep = [k for k, v in sc.items() if v >= .3 * best]; m = np.isin(lab, keep); fr = float(m.mean())
        if fr < .035 or fr > .72: return None
        top = max(sc, key=sc.get); mt = lab == top; yb = h                                                    # the ground the figure stands on comes with it (BioShock, Skate): rows at the bottom where the mask runs edge to edge are floor, not figure. Trimmed when that is a strip (<= 30 % of the height), kept when the picture is simply full of subject
        while yb > 0 and m[yb - 1, :3].any() and m[yb - 1, -3:].any(): yb -= 1
        if 0 < h - yb <= .30 * h and m[:yb].mean() * yb / h >= .05:
            m = m.copy(); m[yb:] = False; mt = mt & m; n2, lab2, st2, _ = cv2.connectedComponentsWithStats(mt.astype(np.uint8))
            if n2 > 1: k2 = 1 + int(np.argmax(st2[1:, 4])); mt = lab2 == k2; m = m & (cv2.dilate(mt.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) | (m & ~(lab == top))
            fr = float(m.mean())
        ys_, xs_ = np.nonzero(mt); x, y, bw, bh, ar = int(xs_.min()), int(ys_.min()), int(xs_.max() - xs_.min() + 1), int(ys_.max() - ys_.min() + 1), int(mt.sum()); m8 = m.astype(np.uint8); kr = np.ones((13, 13), np.uint8); inner = (m8 - cv2.erode(m8, kr)) > 0; outer = (cv2.dilate(m8, kr) - m8) > 0
        step = float(np.median(d[inner]) - np.median(d[outer])) if inner.any() and outer.any() else 0.
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.
        al = _guided(g, cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2)); al = np.clip((al - .35) / .3, 0, 1) * cv2.dilate(m8, np.ones((9, 9), np.uint8))
        main = np.clip(al * cv2.dilate(mt.astype(np.uint8), np.ones((9, 9), np.uint8)), 0, 1)
        q = dict(area=round(fr, 3), step=round(step, 3), h=round(bh / h, 3), w=round(bw / w, 3), comp=round(float(ar) / max(1, bw * bh), 3), sal=round(float(sal[mt].mean()), 3) if sal is not None else None)
        q['ok'] = bool(step >= .20 and q['h'] >= .40 and fr >= .08); q['layer_ok'] = bool(step >= .16)
        return al.astype(np.float32), main.astype(np.float32), q
    except Exception: return None

HQ = MR.file('birefnet')
def cutout_hq(rgb, cache=True):
    """optional best-quality cut-out (BiRefNet lite, 109 MB, about 10 s a capsule on CPU): float32 HxW alpha 0..1, or None when the model is not installed. Cached."""
    try:
        if not _is_rgb(rgb) or not available(HQ): return None
        key = _key(rgb, 'hq1', os.path.getsize(_find(HQ))) if cache else None; z = _cget(key) if key else None
        if z is not None and 'a' in z: return z['a'].astype(np.float32) / 255.
        h, w = rgb.shape[:2]; x = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.
        x = ((x - np.array([.485, .456, .406], np.float32)) / np.array([.229, .224, .225], np.float32)).transpose(2, 0, 1)[None]
        with _lock:
            s = _session(HQ)
            if s is None: return None
            i = s.get_inputs()[0]; o = s.run(None, {i.name: np.ascontiguousarray(x, np.float16 if 'float16' in i.type else np.float32)})[-1].astype(np.float32)
        o = 1. / (1. + np.exp(-o.reshape(o.shape[-2], o.shape[-1])))
        a8 = np.rint(np.clip(cv2.resize(o, (w, h), interpolation=cv2.INTER_LINEAR), 0, 1) * 255).astype(np.uint8)
        if key: _cput(key, a=a8)
        return a8.astype(np.float32) / 255.
    except Exception: return None
