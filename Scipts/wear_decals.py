"""Shared damage decals (one pool for EVERY family: owner rule). `apply(out, seed, pf, wr, card, force=None)` draws 0-5 damage kinds onto the finished paper layer (float HxWx3, 0..255).
Kinds: fray (REAL scanned worn-sleeve plate: edge fray + scratches + scuffs, Resources/wear/plate_*.png), scratches (procedural long fine scratches), peel (paper delaminating in strips along an edge, cream card showing),
dogear (a thick stiff folded box corner), residue (ghost of a removed sticker, shaped from the real sticker cut-outs Resources/wear/ghosts), ring (cup ring), tide (water tide mark + foxing),
strip (magnetic anti-theft strip, Resources/wear/antitheft.png), sharpie (rare doodle).
Rules: sleeved / near-perfect profiles (pf['dmg'] == 0) draw nothing; pf['dmg'] < .5 draws only faint scratches; own RNG, so no other draw of the render moves.
Placement veto (class fix): every opaque decal is placed in the CALMEST candidate spot of the finished cover (lowest local detail), which keeps it off faces, titles and logos.
`force` = list of kinds to draw (dev / audit); KINDS and WEIGHTS are the pool the art director / a future control can steer. 'chips' is a legacy alias of 'fray'."""
import family_specs as FS
import os, sys, numpy as np, cv2

W, H, SPINE = 600, 900, 121
KINDS = ['fray', 'edgewear', 'creases', 'scratches', 'peel', 'lift', 'nibble', 'residue', 'ring', 'tide', 'strip', 'sharpie']
# peel / lift / nibble are BLOCKED from the pool (weight 0, owner 2026-11-20): they expose a clean second layer of card under the print, but a VHS sleeve is one thick board (particle-board like): tearing the top off shows more of the same worn board, never a clean sheet. They stay in the code and still run when forced (FORCE_DAMAGE / force=[...]).
WEIGHTS = {'fray': 1.6, 'edgewear': 2.2, 'creases': 1.3, 'scratches': 1.0, 'peel': 0., 'lift': 0., 'nibble': 0., 'residue': .55, 'ring': 0., 'tide': .5, 'strip': .22, 'sharpie': .05}
PAPER = np.array([244, 240, 228], np.float32)
_RES = os.path.join(os.environ.get('VHS_RES_DIR') or (os.path.join(os.path.dirname(sys.executable), 'resources') if getattr(sys, 'frozen', False) else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Resources')), 'wear')      # frozen sidecar: <exe dir>/resources/wear (build_sidecar.ps1 copies it)
_CACHE = {}; _C = {}
LAST = {}                                                  # what the last apply() did (kinds, severity): for wear_lab, tuning and used-info; see Docs/guides/WEAR-MAP.md

def _note(kind, **kw): LAST.setdefault('where', {})[kind] = {k: (round(float(v), 1) if not isinstance(v, (str, int)) else v) for k, v in kw.items()}      # placement log (tuning / audit)
def _blur(m, s): return cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)
def _mix(out, rgb, a): a = a[..., None]; return out * (1 - a) + np.asarray(rgb, np.float32) * a

def _noise(rng, sc):                                   # smooth noise 0..1 at feature size sc
    g = rng.standard_normal((H // 4 + 2, W // 4 + 2)).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), max(.5, sc / 4)); g = cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC)
    return (g - g.min()) / (g.max() - g.min() + 1e-6)

def _asset(name, flags=cv2.IMREAD_UNCHANGED):
    if name not in _CACHE:
        p = os.path.join(_RES, name); _CACHE[name] = cv2.imread(p, flags) if os.path.exists(p) else None
    return _CACHE[name]

def _ghosts():
    if 'ghosts' not in _CACHE:
        d = os.path.join(_RES, 'ghosts'); _CACHE['ghosts'] = sorted(os.path.join(d, f) for f in os.listdir(d)) if os.path.isdir(d) else []
    return _CACHE['ghosts']

def _setup(out):
    """detail map of the finished cover (integral image) for the placement veto"""
    g = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    mag = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)); _C['int'] = cv2.integral(_blur(mag, 2.0)); _C['lum'] = g

def _cost(rng, w, h, cx, cy):
    """placement cost of a w x h box centred at cx, cy: local detail of the finished cover + the art director's avoidance (protected title / logo / face boxes and printed elements first, the character second: owner 2026-11-18). Lower = better"""
    I = _C['int']; xa = int(np.clip(cx - w / 2, 0, W - 1)); xb = int(np.clip(cx + w / 2, 1, W)); ya = int(np.clip(cy - h / 2, 0, H - 1)); yb = int(np.clip(cy + h / 2, 1, H))
    sc = (I[yb, xb] - I[ya, xb] - I[yb, xa] + I[ya, xa]) / max(1, (xb - xa) * (yb - ya)); av = _C.get('avoid')
    if av is not None:
        try: ob, sj = av((xa, ya, xb, yb)); sc += 2. * 60 * float(ob) + 1. * 60 * float(sj)
        except Exception: pass
    return sc + rng.uniform(0, 4)

def _calm(rng, w, h, x0, x1, y0, y1, n=22):
    """centre of the cheapest w x h box among n random candidates inside the region (random tie-break keeps variety)"""
    best = None
    for _ in range(n):
        cx = rng.uniform(x0, x1); cy = rng.uniform(y0, y1); sc = _cost(rng, w, h, cx, cy)
        if best is None or sc < best[0]: best = (sc, cx, cy)
    return best[1], best[2]

def _stamp(img, cx, cy, W_=W, H_=H):
    """paste helper: returns (y0,y1,x0,x1, sy0,sy1,sx0,sx1) clipped windows for an h x w image centred at cx, cy"""
    h, w = img.shape[:2]; x0 = int(round(cx - w / 2)); y0 = int(round(cy - h / 2)); X0 = max(0, x0); Y0 = max(0, y0); X1 = min(W_, x0 + w); Y1 = min(H_, y0 + h)
    return Y0, Y1, X0, X1, Y0 - y0, Y1 - y0, X0 - x0, X1 - x0

# ---------------------------------------------------------------------------------------------------------------- real-plate wear
FRAY_MIN_AREA = 90; FRAY_CLOSE = 1; FRAY_SOFT = .55; FRAY_HALO = .14; FRAY_HALO_S = 3.2        # speckle control for the scan plates: islands under FRAY_MIN_AREA px are dropped, gaps <= FRAY_CLOSE px are bridged, the rest is softened (FRAY_SOFT px) and given a thin ink-thinning halo (FRAY_HALO x its blur FRAY_HALO_S)      # live test 2026-11-26 (owner: edge fray "looks low res"): close 3 -> 1, soft 1.3 -> .55, halo .30 -> .14 = crisp torn edges
def _despeckle(m):
    """plate mask 0..1 -> same mask without the confetti (small isolated flecks), with closed pin-holes and a faint halo around what is left"""
    b = (m > .22).astype(np.uint8)
    if FRAY_CLOSE: b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * FRAY_CLOSE + 1,) * 2))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8); keep = np.zeros(n, np.uint8); keep[1:] = (st[1:, cv2.CC_STAT_AREA] >= FRAY_MIN_AREA)
    k = keep[lab].astype(np.float32); core = _blur(np.maximum(m * k, k * .0), FRAY_SOFT); halo = np.clip(_blur(k, FRAY_HALO_S) * 1.6 - .25, 0, 1) * FRAY_HALO * (1 - np.clip(core * 2, 0, 1))
    return np.clip(np.maximum(core, halo), 0, 1)

FRAY_BAND = 40.; FRAY_INNER = .30      # fray decal: width of the edge band (px) and strength of the interior marks
def fray(out, rng, s, card):
    """edge fray / scratches / scuffs cut from the real scanned worn sleeve (white card showing through the black ink). Severity s lowers the threshold: faint = only the strongest marks."""
    k = int(rng.integers(0, 2)); P = _asset('plate_%s.png' % 'ab'[k], cv2.IMREAD_GRAYSCALE); _note('fray', plate='ab'[k])
    if P is None: return edgewear(out, rng, s, card)
    m = P.astype(np.float32) / 255
    if rng.random() < .5: m = m[:, ::-1]
    if rng.random() < .5: m = m[::-1]
    m = np.ascontiguousarray(m); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); dist = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); eb = np.clip(1 - (dist - 10) / FRAY_BAND, 0, 1)       # edge band (LT56: was 14 + 70 px, a wide mottled white rim): the real edge fray stays where it is...
    ox, oy = int(rng.integers(0, W)), int(rng.integers(0, H)); inner = np.roll(m, (oy, ox), (0, 1))                                                           # ...but the interior marks (the one deep scratch every cover showed, owner 2026-11-19) are rolled by a random offset, so no two covers share a scratch
    if rng.random() < .5: inner = inner[:, ::-1]
    m = np.maximum(m * eb, inner * (1 - eb) * FRAY_INNER); m = np.ascontiguousarray(m)      # LT56: interior flecks were .9 (white confetti all over the picture, 'not real wear')
    m = m * (1 - .9 * np.exp(-((xx - SPINE + 1) / 9.) ** 2))                                                                                                 # the spine hinge keeps the engine's own seam whitening: pasted plate marks there read as a fake overlay (owner 2026-11-19)
    t = float(np.clip(.66 - .24 * s, .12, .62)); m = np.clip((m - t) / (1 - t), 0, 1) ** .9
    m = _despeckle(m)                                                                                                       # no confetti: the scan's loose flecks are dropped, what stays is the larger ragged loss + a fade (owner 2026-11-21: 'I do not like that speckling style')
    lum = _blur(_C['lum'], 3) / 255; vis = .55 + .45 * (1 - lum)                                                           # black inks show wear far more than light ones
    pap = _C['paper'] if _C.get('paper') is not None else np.asarray(card, np.float32)
    col = pap * (.96 + .08 * _noise(rng, 2.5))[..., None] * np.array([1.02, 1.0, .96], np.float32)                                                         # exposed card is the engine's own paper (yellowing, grime), not a flat cream, so it matches the seam / edge whitening of the base wear
    col = col + _fibre(rng)[..., None]
    return _mix(out, col, np.clip(m * vis * .95, 0, .95))

# ---------------------------------------------------------------------------------------------------------------- procedural
def scratches(out, rng, s, card):
    m = np.zeros((H, W), np.float32); dark = np.zeros((H, W), np.float32); ang0 = rng.uniform(.25, .6) * rng.choice([-1, 1])      # one scuff direction per cover (light from one side)
    for _ in range(min(3, int(1 + 1.8 * s * rng.uniform(.6, 1.4)))):                       # a few long fine scratches (owner 2026-11-28: never more than three, five white lines across the subject read as extreme)
        x, y = rng.uniform(130, 590), rng.uniform(20, 880); L = rng.uniform(90, 420); a = ang0 + rng.normal(0, .08); n_ = int(L / 9); pts = [(x, y)]
        for i in range(n_): a += rng.normal(0, .05); x += 9 * np.sin(a); y += 9 * np.cos(a); pts.append((x, y))
        al = rng.uniform(.5, .95)
        for i in range(len(pts) - 1):
            t = np.sin(np.pi * i / max(1, len(pts) - 1)) ** .6; cv2.line(m, (int(pts[i][0]), int(pts[i][1])), (int(pts[i + 1][0]), int(pts[i + 1][1])), float(al * t), 1 + int(al > .7), cv2.LINE_AA)
            if rng.random() < .35: cv2.line(dark, (int(pts[i][0]) + 1, int(pts[i][1])), (int(pts[i + 1][0]) + 1, int(pts[i + 1][1])), float(.25 * t), 1, cv2.LINE_AA)
    for _ in range(int(rng.random() < .55 * min(1, s))):                                   # an abrasion patch: dense short parallel hairlines
        cx, cy = rng.uniform(170, 540), rng.uniform(80, 820)
        for _ in range(int(rng.integers(10, 24))):
            ox, oy = rng.normal(0, 14, 2); l = rng.uniform(14, 46); a = ang0 + rng.normal(0, .05)
            cv2.line(m, (int(cx + ox - l * np.sin(a)), int(cy + oy - l * np.cos(a))), (int(cx + ox + l * np.sin(a)), int(cy + oy + l * np.cos(a))), float(rng.uniform(.15, .45)), 1, cv2.LINE_AA)
    m = m * np.clip((_noise(rng, 5) - .30) / .16, 0, 1)        # broken, not a clean hairline: the ink-crack look of the base wear (dashes and gaps)
    wc = (_C['paper'].reshape(-1, 3).mean(0) if _C.get('paper') is not None else np.asarray(card, np.float32)) * .90            # scratch white = the engine's own (warm, grimy) paper, not a pure-white line: pure 250 white read as a distinct clean overlay (owner 2026-11-20)
    out = _mix(out, wc, np.clip(m * 1.25, 0, .95)); return _mix(out, (30, 26, 22), np.clip(dark, 0, .4))

def _tears():
    if 'tears' not in _CACHE:
        p = os.path.join(_RES, 'tears.npz'); L = []
        if os.path.exists(p):
            z = np.load(p); L = [(z['p%d' % k].astype(np.float32), z['s%d' % k].astype(np.float32) / 100.) for k in range(int(z['n']))]
        _CACHE['tears'] = L
    return _CACHE['tears']

def _edge_src(rng, n):
    """a random window of n samples of a REAL torn edge (owner's torn paper / cardstock photos): (profile px, strip 40 x n relative brightness; edge at row 28, paper above it, void / fibre fuzz below)"""
    L = _tears(); prof, strip = L[int(rng.integers(0, len(L)))]
    if strip.shape[1] < n: prof = np.concatenate([prof, prof[::-1]] * (n // len(prof) + 1)); strip = np.concatenate([strip, strip[:, ::-1]] * (n // strip.shape[1] + 1), 1)
    s0 = int(rng.integers(0, strip.shape[1] - n + 1)); prof = prof[s0:s0 + n].copy(); strip = strip[:, s0:s0 + n]
    if rng.random() < .5: prof = prof[::-1].copy(); strip = strip[:, ::-1]
    prof = cv2.GaussianBlur(prof[None].astype(np.float32), (0, 0), 1.1)[0]; return prof - prof.mean(), np.ascontiguousarray(strip)

def _tear(tc, u, prof, strip):
    """signed distance tc (> 0 = surviving print side) + along-coordinate u (index into the real edge) -> (print presence P, bevel brightness sk, tcc). P is the real photo's own alpha, fibre fuzz included; sampled bilinearly so edges are not stair-stepped"""
    n = len(prof); ix = np.clip(u.astype(np.int32), 0, n - 1); tcc = tc - prof[ix]; kf = np.clip(28 - tcc, 0, 38.999); k0 = kf.astype(np.int32); fr = kf - k0
    sk = strip[k0, ix] * (1 - fr) + strip[k0 + 1, ix] * fr; hi_ = (28 - tcc) < 0; lo_ = (28 - tcc) > 39
    P = np.where(kf <= 28., 1., np.clip((sk - .24) / .16, 0, 1) * np.clip((39. - kf) / 5., 0, 1)); P = np.where(hi_, 1., np.where(lo_, 0., P)); sk = np.where(hi_, 1., np.where(lo_, 0., sk)); return P.astype(np.float32), sk.astype(np.float32), tcc.astype(np.float32)

def _cardtex(rng):
    """fibre texture of real cardstock (detail around 1.0), tiled and flipped"""
    if 'ct' not in _CACHE:
        a = _asset('card_tex.png', cv2.IMREAD_GRAYSCALE); _CACHE['ct'] = [a[:, i * 192:(i + 1) * 192].astype(np.float32) / 128. for i in range(a.shape[1] // 192)] if a is not None else []
    T = _CACHE['ct']
    if not T: return np.ones((H, W), np.float32)
    c = T[int(rng.integers(0, len(T)))]; c = np.rot90(c, int(rng.integers(0, 4))); c = c[:, ::-1] if rng.random() < .5 else c
    big = np.tile(c, (H // 192 + 2, W // 192 + 2))[:H, :W]; return np.ascontiguousarray(1 + np.clip(big - 1, -.12, .12) * 1.5)

def _soft(v, k=188., s=.4): return np.where(v > k, k + (v - k) * s, v)          # compress highlights above the knee so decal whites sit with the old edge wear (p95 ~ 207)

def _layers(out, rng, card, P1, sk1, tc1, P2=None, sk2=None, tc2=None, sl=(slice(None), slice(None))):
    """composite the exposed layers under a torn print layer (all arrays are the ROI `sl` of the cover): P1 = print layer presence (real torn alpha). Exposed card (engine paper colour, grime, fibres) with a contact shadow from the print edge; optional deeper board-core pocket (P2 = card presence); each torn edge gets a narrow bright fibre bevel"""
    h_, w_ = P1.shape; base = _C['paper'][sl] if _C.get('paper') is not None else np.broadcast_to(np.asarray(card, np.float32), (h_, w_, 3)); shade = _C['shade'][sl][..., None] if _C.get('shade') is not None else 1.
    tx = _tex(rng)[sl][..., None]; cardc = base * 1.0 * np.array([1, .99, .965], np.float32) * (.96 + .04 * tx) * tx ** .6
    core = base * np.array([.91, .90, .87], np.float32) * tx ** .8                                                                                          # paperboard core: pale grey-cream, NOT brown corrugated cardboard
    E1 = 1 - P1; bed = cardc
    if P2 is not None: bed = cardc * P2[..., None] + core * (1 - P2[..., None]); E2 = (1 - P2) * E1
    sh1 = np.clip(np.exp(-np.clip(-tc1, 0, None) / 2.0) * (1 - P1), 0, 1); ao = np.exp(-np.clip(-tc1, 0, None) / 6.5) * (1 - P1); bed = bed * (1 - .30 * sh1[..., None]) * (1 - .12 * ao[..., None])                                 # tight contact shadow + wide soft occlusion: the layer step reads smooth, not cut                                              # print layer's contact shadow on the card
    if P2 is not None: sh2 = np.exp(-np.clip(-tc2, 0, None) / 2.6) * E2; bed = bed * (1 - .32 * sh2[..., None]); lip2 = np.exp(-np.clip(tc2, 0, None) / 2.0) * P2 * E1 * np.clip(sk2, 0, 1.3); bed = bed + 22 * lip2[..., None]
    bed = bed * shade
    rim = np.clip(1 - np.clip(tc1, 0, None) / 2.4, 0, 1) ** 1.6 * P1 * np.clip(.55 + .6 * (sk1 - .7) + .35 * (tx[..., 0] - 1) * 6, .2, 1.1)                    # bevel: the paper core of the print layer at its torn edge
    g_ = np.random.default_rng(h_ * 7919 + w_ * 31 + 5); gr = (cv2.GaussianBlur(g_.standard_normal((h_, w_)).astype(np.float32), (0, 0), .55) * 6.5)[..., None]          # fine grain like the print and the old edge wear: exposed paper must not be smoother than the cover around it (private generator: no shared draw moves)
    mot = 1 + .9 * cv2.GaussianBlur(g_.standard_normal((h_, w_)).astype(np.float32), (0, 0), 5.)[..., None]; sp = cv2.GaussianBlur((g_.random((h_, w_)) > .996).astype(np.float32), (0, 0), .7)[..., None] * 2.2     # grime mottle + dirt specks like the old edge whites (they are never clean)
    bed = bed * mot * (1 - .30 * np.clip(sp, 0, 1)); bed = _soft(bed + gr); rimc = _soft(cardc * shade * .95 + gr)                                                                                                            # old edge whites peak near 207: the torn-edge highlights (234+) read as a distinct clean white (owner 2026-11-20)
    res = out * (1 - E1[..., None]) + bed * E1[..., None]; rm = np.clip(rim, 0, 1)[..., None]
    return res * (1 - rm * .80) + rimc * rm * .80

def _tex(rng):
    if _C.get('tx') is None: _C['tx'] = _cardtex(rng)
    return _C['tx']

def _roi(e, u0, L, band=46):
    """the cover rectangle that can change for a tear segment along edge e (0 top, 1 bottom, 2 right, 3 spine side) from u0 over L px"""
    a = int(max(0, u0 - 8)); b = int(u0 + L + 8)
    if e == 0: return slice(0, band), slice(max(a, SPINE), min(b, W))
    if e == 1: return slice(H - band, H), slice(max(a, SPINE), min(b, W))
    if e == 2: return slice(a, min(b, H)), slice(W - band, W)
    return slice(a, min(b, H)), slice(SPINE, SPINE + band)

def _segment(out, rng, card, e, u0, Ln, D, shape=.45, two=False, corner=0):
    """one real-torn-edge delamination segment along edge e: depth D px (sin envelope ** shape, or a corner decay), length Ln; draws only inside its ROI"""
    sl = _roi(e, u0, Ln); ys, xs = sl; yy, xx = np.mgrid[ys, xs].astype(np.float32); d = [yy, H - 1 - yy, W - 1 - xx, xx - SPINE][e]; u = [xx, xx, yy, yy][e]
    prof, strip = _edge_src(rng, Ln); ar = np.arange(Ln, dtype=np.float32)
    env = np.clip(np.sin(np.clip(ar / Ln, 0, 1) * np.pi), 0, 1) ** shape if not corner else np.clip(1 - (ar / Ln if corner > 0 else 1 - ar / Ln), 0, 1) ** .7
    ix = np.clip((u - u0).astype(np.int32), 0, Ln - 1); inside = (u > u0) & (u < u0 + Ln); depth = (D * env + 1.2)[ix] * inside
    P1, sk1, tcc1 = _tear(d - depth, u - u0, prof, strip); P1 = np.where(depth > 0, P1, 1.); P2 = sk2 = tc2 = None
    if two:
        L2 = max(8, int(Ln * rng.uniform(.35, .6))); u2 = u0 + (rng.uniform(.0, .25) if corner > 0 else rng.uniform(.15, .45)) * Ln; pr2, st2 = _edge_src(rng, L2); a2 = np.arange(L2, dtype=np.float32); e2 = np.clip(np.sin(np.clip(a2 / L2, 0, 1) * np.pi), 0, 1) ** .5
        dp2 = (D * .7 * e2 + .5)[np.clip((u - u2).astype(np.int32), 0, L2 - 1)] * ((u > u2) & (u < u2 + L2)); P2, sk2, tc2 = _tear(d - dp2, u - u2, pr2, st2); P2 = np.where(dp2 > 0, P2, 1.)
    out[sl] = _layers(out[sl], rng, card, P1, sk1, tcc1, P2, sk2, tc2, sl); return out

_EDGE_P = [.3, .25, .3, .15]; _EDGE_N = ['top', 'bottom', 'right', 'spine-side']
def _edge_range(e): return (SPINE + 8, W - 8) if e < 2 else (20, H - 20)

def peel(out, rng, s, card, corner=False):
    """print + laminate delaminating along ONE edge, built from REAL torn paper and cardstock edges (boundary, fibre fuzz, bevel sampled from the owner's photos); exposed = the engine's own paper + real card fibres + contact shadow; sometimes a second, deeper tear exposes the grey board core. corner=True ('lift'): the strip starts AT a corner and dies away along the edge: layers separated at the corner (never a clean fold)"""
    out = out.copy(); e = int(rng.choice([0, 1, 2, 3], p=_EDGE_P)); lo, hi = _edge_range(e); sev = .7 + .3 * min(s, 1.6)
    if corner:
        Ln = int(rng.uniform(45, 110) * sev); at_hi = rng.random() < .5; u0 = (hi - Ln + 8) if at_hi else (lo - 8); D = rng.uniform(15, 30) * sev; _note('lift', edge=_EDGE_N[e], u0=u0, length=Ln, depth=D)
        return _segment(out, rng, card, e, u0, Ln, D, corner=-1 if at_hi else 1, two=s > 1.3 and rng.random() < .2)
    Ln = int(rng.uniform(100, 300) * sev); u0 = rng.uniform(lo, max(lo + 1, hi - Ln)); D = rng.uniform(8, 19) * sev; _note('peel', edge=_EDGE_N[e], u0=u0, length=Ln, depth=D)
    return _segment(out, rng, card, e, u0, Ln, D, two=s > 1.3 and rng.random() < .2)                          # ONE exposed layer almost always: stacked steps read as a phone book being torn apart (owner 2026-11-19)

def lift(out, rng, s, card): return peel(out, rng, s, card, corner=True)

def nibble(out, rng, s, card):
    """edge nibbles: many small real-torn bites (2-6 px deep, 10-45 px long) along the sleeve edges, clustered on the high-contact places: what real shelf wear looks like (the House scan); replaces the retired blob 'chips'"""
    out = out.copy(); n = int(rng.integers(5, 11) * (.55 + .4 * min(s, 1.6))); es = rng.choice([0, 1, 2, 3], size=n, p=_EDGE_P); _note('nibble', count=n)
    for e in es:
        lo, hi = _edge_range(int(e)); Ln = int(rng.uniform(14, 62)); u0 = rng.uniform(lo, max(lo + 1, hi - Ln))
        if rng.random() < .35: u0 = lo - 4 if rng.random() < .5 else hi - Ln + 4                                    # corners take most of the knocks
        out = _segment(out, rng, card, int(e), u0, Ln, rng.uniform(2.5, 7.0) * (.8 + .2 * min(s, 1.6)), shape=.6)
    return out

RESIDUE_EDGE_S = 1.7; RESIDUE_EDGE_K = 2.0; RESIDUE_SCRAP_DARK = .35      # residue: softness / steepness of the ghost's outline (was 1.2 / 3.0: a hard disc), share of the cream scrap strength kept on dark inks
ROUND_GHOST_P = .10      # LT53 (owner): the round genre-dot ghosts (22 of the 29 scans) read as a lens bubble on the picture; they are drawn a quarter as often, the label-shaped ones the rest
def _ghost_pick(gs, rng):
    if 'round' not in _CACHE:
        r_ = []
        for g_ in gs:
            m_ = cv2.imread(g_, cv2.IMREAD_GRAYSCALE); b_ = m_ > 127; ys_, xs_ = np.where(b_)
            r_.append(bool(len(ys_)) and .68 < b_.sum() / ((ys_.max() - ys_.min() + 1) * (xs_.max() - xs_.min() + 1)) < .85 and .85 < (xs_.max() - xs_.min() + 1) / (ys_.max() - ys_.min() + 1) < 1.18)
        _CACHE['round'] = r_
    rd = _CACHE['round']; w_ = np.array([ROUND_GHOST_P if r_ else 1. for r_ in rd], float)
    return gs[int(rng.choice(len(gs), p=w_ / w_.sum()))]

def residue(out, rng, s, card):
    """ghost of a removed price tag / genre dot: the real sticker silhouette; yellowed adhesive, dust caught on the rim, left-over paper scraps, a faintly lighter (unfaded) patch"""
    gs = _ghosts(); yy = None
    if gs:
        gp_ = _ghost_pick(gs, rng); g = cv2.imread(gp_, cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255; sc = rng.uniform(.62, 1.0) * (.9 if max(g.shape) > 90 else 1.1); g = cv2.resize(g, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        ang = rng.uniform(-8, 8); M = cv2.getRotationMatrix2D((g.shape[1] / 2, g.shape[0] / 2), ang, 1); g = cv2.warpAffine(g, M, (g.shape[1], g.shape[0]), flags=cv2.INTER_LINEAR)
        cx, cy = _calm(rng, g.shape[1], g.shape[0], 180, 540, 60, 850); m = np.zeros((H, W), np.float32); Y0, Y1, X0, X1, a0, a1, b0, b1 = _stamp(g, cx, cy); m[Y0:Y1, X0:X1] = g[a0:a1, b0:b1]
    else:
        cx, cy = _calm(rng, 100, 44, 190, 520, 80, 840); m = np.zeros((H, W), np.float32); cv2.rectangle(m, (int(cx - 50), int(cy - 22)), (int(cx + 50), int(cy + 22)), 1.0, -1)
    _note('residue', x=cx, y=cy)
    rag = _noise(rng, 3.2) * .6 + _noise(rng, 9) * .4; m = np.clip((_blur(m, RESIDUE_EDGE_S) - .35 - .38 * (rag - .5)) * RESIDUE_EDGE_K, 0, 1) * (1 - .85 * np.clip((_noise(rng, 22) - .70) * 8, 0, 1))      # never a perfect outline: a ragged edge and a bite or two where it was scraped / worn off
    ring = np.clip(m - cv2.erode(m, np.ones((3, 3), np.uint8)), 0, 1); mb = (m > .5).astype(np.uint8); dist = cv2.distanceTransform(mb, cv2.DIST_L2, 3); nearrim = np.clip(1 - dist / 7., 0, 1) * mb
    n1 = _noise(rng, 4); lift = np.clip((n1 - .52) * 5, 0, 1) * (.25 + .75 * nearrim) * m                                           # ink lifted with the label: cream card shows, mostly near the rim
    lum = _blur(_C['lum'], 4) / 255; mc = _blur(m, 1.0); outer = np.clip(_blur(mb.astype(np.float32), 2.2) - mb, 0, 1); inner = np.clip(mb.astype(np.float32) - cv2.erode(mb, np.ones((5, 5), np.uint8)).astype(np.float32), 0, 1)
    out = out * (1 + .05 * mc[..., None])                                                                                          # the covered paper never took the grime: a touch cleaner
    gl = np.clip((_noise(rng, 7) - .46) * 4.5, 0, 1) * mc * (.5 + .5 * _noise(rng, 2.2)); out = out + (np.array([214, 170, 90], np.float32) - out) * (gl * (.16 + .12 * lum) * min(s, 1.5))[..., None]            # patchy yellowed adhesive, not a flat tint
    out = out * (1 - .42 * _blur(outer, .9)[..., None] * (.55 + .45 * _noise(rng, 3))[..., None]); out = out + 16 * _blur(inner, .8)[..., None]      # grime line caught at the sticker's edge, a thin cleaner lip inside it
    dirn = rng.uniform(0, 6.28); ramp = np.clip(.5 + ((xx_ := np.arange(W, dtype=np.float32)[None, :] - cx) * np.cos(dirn) + (np.arange(H, dtype=np.float32)[:, None] - cy) * np.sin(dirn)) / 60., 0, 1)                      # scraps cluster where the label was peeled from
    sc = np.clip((_noise(rng, 8) - .50) * 9, 0, 1) * mb * ramp * (.65 + .35 * nearrim); fibre = (.86 + .14 * _noise(rng, 1.1))[..., None]
    out = _mix(out, np.asarray(card, np.float32) * fibre, _blur(sc, .5) * .62 * (RESIDUE_SCRAP_DARK + (1 - RESIDUE_SCRAP_DARK) * np.clip(lum * 1.6, 0, 1)))      # cream scraps stand out on a dark picture like a pasted moon: far fainter there; out = out * (1 - np.clip(_blur(sc, 1.5) - _blur(sc, .5), 0, 1)[..., None] * .30)
    return _debris(out, rng, m, s)

def _debris(out, rng, m, s):
    """glue is never clean: it traps hair, lint, dust and grit. A few long fine wandering hairs (dark, rarely pale, translucent, soft), lint fibres as short wavy strands, a sparse dust of single-pixel specks (soft, varied) biased into the adhesive, irregular grit flecks from noise (no geometric blobs), and dirty patches"""
    ys, xs = np.where(m > .5)
    if len(ys) < 20: return out
    dark = np.zeros((H, W), np.float32); pale = np.zeros((H, W), np.float32); ext = max(xs.max() - xs.min(), ys.max() - ys.min())
    for _ in range(int(rng.integers(1, 4))):                                                                               # hairs: long, fine, gently curving
        i = int(rng.integers(0, len(ys))); x, y = float(xs[i]), float(ys[i]); a = rng.uniform(0, 6.28); Ln = rng.uniform(.5, 1.3) * ext + 14; col = dark if rng.random() < .85 else pale; al = rng.uniform(.30, .55); k = rng.normal(0, .03)
        for _ in range(int(Ln / 2.0)):
            nx, ny = x + 2.0 * np.cos(a), y + 2.0 * np.sin(a); cv2.line(col, (int(round(x)), int(round(y))), (int(round(nx)), int(round(ny))), float(al), 1, cv2.LINE_AA); x, y = nx, ny; k = k * .94 + rng.normal(0, .025); a += k
    for _ in range(int(rng.integers(1, 4))):                                                                               # lint: short wavy fibres
        i = int(rng.integers(0, len(ys))); x, y = float(xs[i]), float(ys[i]); a = rng.uniform(0, 6.28); ph = rng.uniform(0, 6.28)
        for q in range(int(rng.integers(8, 18))): nx, ny = x + 1.6 * np.cos(a + .9 * np.sin(q * .7 + ph)), y + 1.6 * np.sin(a + .9 * np.sin(q * .7 + ph)); cv2.line(pale, (int(round(x)), int(round(y))), (int(round(nx)), int(round(ny))), .38, 1, cv2.LINE_AA); x, y = nx, ny
    near = _blur(cv2.dilate((m > .5).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32), 2.0); sp = np.zeros((H, W), np.float32); sp2 = np.zeros((H, W), np.float32)
    for _ in range(int(25 + 45 * min(s, 1.5))):                                                                          # dust: single pixels, soft
        i = int(rng.integers(0, len(ys))); x = int(xs[i] + rng.normal(0, 3)); y = int(ys[i] + rng.normal(0, 3))
        if 0 <= x < W and 0 <= y < H: (sp if rng.random() < .7 else sp2)[y, x] = rng.uniform(.25, .8)
    grit = np.clip((_noise(rng, 1.3) - .80) * 9, 0, 1) * near * (_blur(m, 3) > .3)                                         # irregular grit flecks inside the glue
    dirty = np.clip((_noise(rng, 6) - .55) * 5, 0, 1) * _blur(m, 1.5) * .35; out = out * (1 - dirty[..., None] * .5)
    out = _mix(out, (58, 46, 38), np.clip(_blur(dark, .55) * 1.2 + _blur(sp, .6) * 1.6 + _blur(grit, .5) * .8, 0, .8)); return _mix(out, (178, 172, 160), np.clip(_blur(pale, .5) * 1.0 + _blur(sp2, .6) * 1.2, 0, .45))      # lint / pale specks in the grimy paper tone, not bright white (owner 2026-11-20: decal whites must sit with the base wear)

def ring(out, rng, s, card):
    """dried cup / glass ring: a wobbly, slightly elliptical ring whose rim is thick and dark on one side and breaks up on the other (coffee pools at the low edge while drying), a faint secondary ring, a mottled thin stain inside, a few splash specks; multiply tint on light inks, warm pale bloom on dark inks"""
    r = rng.uniform(38, 66); cx, cy = _calm(rng, 2 * r + 10, 2 * r + 10, 200, 500, 250, 750); ax = rng.uniform(.84, 1.0); rot = rng.uniform(0, 3.14); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); _note('ring', x=cx, y=cy, r=r)
    dx, dy = xx - cx, yy - cy; c_, s_ = np.cos(rot), np.sin(rot); u_ = dx * c_ + dy * s_; v_ = (-dx * s_ + dy * c_) / ax; th = np.arctan2(v_, u_); n1 = _noise(rng, 14); wob = 1 + .05 * (n1 - .5) * 2 + .03 * np.sin(th * 3 + rng.uniform(0, 6))
    d = np.hypot(u_, v_) / wob; side = .5 + .5 * np.cos(th - rng.uniform(0, 6.28))                                         # one side collects the pigment
    wd = 1.6 + 3.2 * side; rimc = np.exp(-((d - r) / wd) ** 2) * (.35 + .65 * side ** 1.4); gap = 1 - np.clip((_noise(rng, 5) - .50 - .25 * side) * 5, 0, 1); rimc = rimc * gap * (.75 + .5 * _noise(rng, 1.6))
    r2 = np.exp(-((d - r * 1.06 - 5) / 1.4) ** 2) * (1 - side) * .35 * (_noise(rng, 4) > .45)                                 # faint outer echo
    inner = (d < r) * (.10 + .10 * _noise(rng, 8)) * (1 - .5 * side); k = min(s, 1.6); a_ = np.clip((rimc * 1.7 + r2 * 1.4 + inner * 1.6) * k, 0, .92)
    lum = (1 - _blur(_C['lum'], 3) / 255).clip(0, 1)[..., None]; tint = np.array([.62, .46, .26], np.float32)
    out = out * (1 - a_[..., None] * (1 - tint) * (1 - .55 * lum)) + lum * (a_[..., None] * np.array([78, 58, 30], np.float32))                    # dark inks: pale warm bloom instead
    sp = np.zeros((H, W), np.float32)
    for _ in range(int(rng.integers(3, 9))):
        a = rng.uniform(0, 6.28); rr = r * rng.uniform(1.05, 1.5); x, y = int(cx + rr * np.cos(a)), int(cy + rr * np.sin(a))
        if 0 <= x < W and 0 <= y < H: sp[y, x] = rng.uniform(.3, .8)
    return _mix(out, (120, 84, 44), np.clip(_blur(sp, .7) * 1.8, 0, .55) * k)

TIDE_SPINE = [1., .6]      # (stain strength, bloom strength) on the spine, 0..1. Stain matches the face (a stain that stops at the spine looks pasted: owner 2026-11-19); only the pale bloom that lifts dark inks (and washed the spine title, R1) is eased

def tide(out, rng, s, card):
    """water tide mark creeping in from an edge: an irregular stained region (fractal coastline), warm multiply tint mottled by fibre, a darker broken tide line at its limit, a little lighter 'cleaned' band just inside it, and foxing specks around it"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); e = int(rng.integers(0, 4)); d = [yy, H - 1 - yy, W - 1 - xx, xx - SPINE][e]; _note('tide', edge=['top', 'bottom', 'right', 'spine-side'][e])
    depth = rng.uniform(26, 68) * (.8 + .2 * min(s, 1.6)); n = (_noise(rng, 46) - .5) * 1.6 + (_noise(rng, 20) - .5) * 1.3 + (_noise(rng, 7) - .5) * .5 + (_noise(rng, 3) - .5) * .25                              # lobes and bays at several scales: a tide edge wanders, it is never a straight line; owner 2026-11-28: depth was 45-120 px, the wash reached too far inward (now 26-68)
    fld = d - depth * (.62 + .9 * n); body = np.clip(-fld / 14, 0, 1) * (.55 + .45 * np.exp(np.clip(fld, -90, 0) / 26.)); rim = np.exp(-(fld / 6.5) ** 2) * np.clip((_noise(rng, 9) - .22) * 2.2, 0, 1) * (.55 + .45 * _noise(rng, 2.2)); lite = np.exp(-((fld + 9) / 5.) ** 2) * .35
    gr = np.clip((xx - SPINE) / (30. if e < 2 else 5.), 0, 1); gs = TIDE_SPINE[0] + (1 - TIDE_SPINE[0]) * gr; gb = TIDE_SPINE[1] + (1 - TIDE_SPINE[1]) * gr      # the stain tints the spine paper too (water wicks up a spine), but more lightly, and the pale bloom that would wash a title out stays on the face
    bloom_b, bloom_r, lite = body * gb, rim * gb, lite * gb; body *= gs; rim *= gs
    mott = .65 + .55 * _noise(rng, 6); k = min(s, 1.5); tint = np.array([.90, .82, .66], np.float32)                                                                   # multiply colour
    a = np.clip(body * 1.0 * mott * k, 0, .9); out = out * (1 - a[..., None] * (1 - tint)); r_ = np.clip(rim * .6 * k, 0, .6); out = out * (1 - r_[..., None] * (1 - np.array([.60, .46, .28], np.float32))); dk = (1 - _blur(_C['lum'], 3) / 255).clip(0, 1)[..., None]                                    # dark inks: the dried stain shows as a pale, matte, brownish bloom instead
    out = out + dk * ((bloom_b * .28 * mott + bloom_r * .6)[..., None] * k * np.array([34, 26, 14], np.float32)) + 9 * lite[..., None] * k
    sp = np.zeros((H, W), np.float32); near = np.clip(1 - np.abs(fld) / 80, 0, 1)
    for _ in range(int(40 + 50 * s)):
        x, y = int(rng.uniform(SPINE, W - 1)), int(rng.uniform(0, H - 1))
        if rng.random() < near[y, x]: cv2.circle(sp, (x, y), int(rng.integers(1, 3)), float(rng.uniform(.25, .7)), -1, cv2.LINE_AA)
    return _mix(out, (118, 74, 36), np.clip(_blur(sp, .5), 0, .6))

STRIP_ZONES = [(SPINE + 16, SPINE + 52, 40, 250), (SPINE + 16, SPINE + 52, 280, 560), (SPINE + 16, SPINE + 52, 630, 880)]      # owner's anti-theft positions (2026-11-18): vertical, on the face next to the spine hinge, top / middle / bottom; more to come (NEEDS OWNER)

def strip(out, rng, s, card):
    """magnetic anti-theft strip stuck on (the glossy black bar from the real sticker sheet) with a soft contact shadow. Placed at one of the owner's positions (vertical along the hinge side of the face: top / middle / bottom), whichever best avoids the title / logo / faces first and the character second (art director weighting); a rare, separately adjustable decal"""
    A = _asset('antitheft.png')
    if A is None: return out
    sc = rng.uniform(.62, .85); a = cv2.resize(A, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA); a = cv2.rotate(a, cv2.ROTATE_90_CLOCKWISE if rng.random() < .5 else cv2.ROTATE_90_COUNTERCLOCKWISE)
    best = None
    for zi, (x0, x1, y0, y1) in enumerate(STRIP_ZONES):
        for _ in range(8):
            cx, cy = rng.uniform(x0, x1), rng.uniform(y0, y1); c_ = _cost(rng, a.shape[1], a.shape[0], cx, cy)
            if best is None or c_ < best[0]: best = (c_, cx, cy, zi)
    cx, cy = best[1], best[2]; _note('strip', x=cx, y=cy, zone=['top', 'middle', 'bottom'][best[3]])
    al = np.zeros((H, W), np.float32); rgb = np.zeros((H, W, 3), np.float32); Y0, Y1, X0, X1, a0, a1, b0, b1 = _stamp(a, cx, cy)
    al[Y0:Y1, X0:X1] = a[a0:a1, b0:b1, 3] / 255.; rgb[Y0:Y1, X0:X1] = a[a0:a1, b0:b1, 2::-1]
    sh = np.roll(np.roll(_blur(al, 2.5), 2, 0), 1, 1); out = out * (1 - sh[..., None] * .42); return _mix(out, rgb, al)

def sharpie(out, rng, s, card):
    col = [(18, 18, 22), (18, 18, 22), (24, 40, 120), (150, 24, 24)][int(rng.integers(0, 4))]; m = np.zeros((H, W), np.float32); k = rng.choice(['face', 'scribble', 'tally']); cx, cy = _calm(rng, 90, 60, 200, 500, 560, 830)
    if k == 'face':
        r = rng.uniform(20, 36); cv2.circle(m, (int(cx), int(cy)), int(r), 1., 3, cv2.LINE_AA); cv2.circle(m, (int(cx - r * .38), int(cy - r * .25)), 2, 1., -1); cv2.circle(m, (int(cx + r * .38), int(cy - r * .25)), 2, 1., -1)
        cv2.ellipse(m, (int(cx), int(cy + r * .1)), (int(r * .5), int(r * .4)), 0, 10, 170, 1., 3, cv2.LINE_AA)
    elif k == 'scribble':
        pts = [(cx + i * 7 + rng.normal(0, 2), cy + (18 if i % 2 else -18) * rng.uniform(.6, 1.2)) for i in range(int(rng.integers(8, 15)))]
        for a_, b_ in zip(pts[:-1], pts[1:]): cv2.line(m, (int(a_[0]), int(a_[1])), (int(b_[0]), int(b_[1])), 1., 3, cv2.LINE_AA)
    else:
        for i in range(int(rng.integers(3, 5))): x = cx + i * 12; cv2.line(m, (int(x), int(cy - 16)), (int(x + rng.normal(0, 2)), int(cy + 16)), 1., 3, cv2.LINE_AA)
        cv2.line(m, (int(cx - 8), int(cy + 2)), (int(cx + 12 * 4), int(cy - 6)), 1., 3, cv2.LINE_AA)
    m = np.clip(_blur(m, .8) * 1.5, 0, 1) * (.8 + .2 * _noise(rng, 2)); return _mix(out, col, m * .88)

# Worn-edge fade + fibre fuzz (owner 2026-11-20): the believable edges do not go ink -> clean white in one pixel. The ink THINS over a few px (a halo where some colour is still there), the board that shows is not quite white (a little of the ink stays: INK_KEEP), and short fibres / fingers of lifted ink run INTO the sheet from the edge. Shared by the base `edge` layer in render() and by `edgewear`; the one place to tune it.
FLUFF = .17; EDGE_WISP = .30      # fine fibre noise on the crisp loss boundary (score units), and how much ink the wisps beyond it lift
EDGE_LIP_BASE = .16      # darkness of the thin line where the ink ends on the base worn edge (0 = none)
EDGE_SS = 2      # supersampling of the crisp edge boundary (1 = the sheet's own pixels)
EDGE_CRISP = 1      # 1 = crisp hard-threshold edge loss (no thinned-ink halo): 0 brings the graded halo back
EDGE_SOFT = .07      # antialiasing width of the ink / paper boundary in the erosion score (0 = the old hard threshold, which stair-stepped into black pixel teeth at full res; owner B1 2026-11-21)
EDGE_HALO = .32; EDGE_INK_KEEP = .10; EDGE_STREAK = .42; EDGE_HALO_R = 10.; EDGE_HALO_T = .50; EDGE_HALO_W = .30      # halo: reach (px, x k), where it starts (score) and how fast it deepens; max ink lifted in the halo = EDGE_HALO

def edge_fields(seed):
    """two fibre-streak fields in -.5 .. .5 for the edge fuzz: [0] streaks running up/down (for the top / bottom edges), [1] streaks running left/right (left / right edges). Own generator, so no render draw moves"""
    r = np.random.default_rng(int(seed) * 977 + 13); out = []
    for sx, sy in ((1.7, 5.0), (5.0, 1.7)):                                                               # LT34/LT28 (owner): 1 px x 7.5 px hairlines read as a barcode / glitch on flat art; a wider, shorter fibre reads as torn paper
        g = cv2.GaussianBlur(r.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy); out.append(np.clip(g / (3 * g.std()), -1, 1) * .5)
    return out

def edge_grade(sc, thr, stip, sch, soft=None):
    """erosion score -> graded alpha: the core (score `sc` over the threshold) keeps a trace of ink; around it a wide HALO (score `sch`, same noise but a longer reach) where the ink has only thinned, broken up by ink flecks (stip 0..1)"""
    if EDGE_CRISP:        # owner 2026-11-29: the graded halo / skirt look read blurry and low-res. Now a crisp fluffy boundary, resolved at EDGE_SS x the sheet's pixels and area-averaged back: fibre lobes finer than a pixel with true antialiasing (a 1x threshold stair-steps), wisps of thinned ink break up into the same noise instead of a smooth haze
        h_, w_ = sc.shape; k_ = EDGE_SS; up = lambda a: cv2.resize(a.astype(np.float32), (w_ * k_, h_ * k_), interpolation=cv2.INTER_CUBIC); dn = lambda a: cv2.resize(a, (w_, h_), interpolation=cv2.INTER_AREA)
        r_ = np.random.default_rng(int(abs(float(sc[::7, ::7].sum())) * 1000) % (1 << 31)); fz = 0.
        for sg, wt in ((.65 * k_, .6), (1.5 * k_, .4)): g_ = cv2.GaussianBlur(r_.standard_normal((h_ * k_, w_ * k_)).astype(np.float32), (0, 0), sg); fz = fz + g_ / (g_.std() + 1e-6) * wt
        core = dn((up(sc) + FLUFF * fz > thr).astype(np.float32)); wisp = dn(np.clip((up(sch) + FLUFF * fz - EDGE_HALO_T) / EDGE_HALO_W, 0, 1) ** 1.4 * EDGE_WISP * np.clip(.6 + .8 * fz, 0, 1))
        return np.maximum(core * (1 - EDGE_INK_KEEP * (.4 + 1.2 * stip)), wisp * (1 - core))
    soft = EDGE_SOFT if soft is None else soft; core = ((sc > thr).astype(np.float32) if soft <= 0 else np.clip((sc - thr) / soft + .5, 0, 1)); halo = np.clip((sch - EDGE_HALO_T) / EDGE_HALO_W, 0, 1) ** 1.4 * EDGE_HALO * stip
    return np.maximum(core * (1 - EDGE_INK_KEEP * (.4 + 1.2 * stip)), halo * (1 - core))

PAPER_FIBRE = 8.; PAPER_FIBRE_LF = 3.2; EDGE_LIP = .12; EDGE_LIP_S = .8      # exposed board: fibre grain (grey levels), slow cloud, and the thin darker lip where the ink film ends (ink has thickness)
def _fibre(rng):
    """felted-board structure for an exposed paper area (grey levels, +-): short hair fibres running every way (two stretched noise fields, crossed), a faint slow cloud, no dots. Reads as paper, not as a flat cream fill"""
    a = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=2.6, sigmaY=.55); b = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=.55, sigmaY=2.6)
    c = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=1.7, sigmaY=1.7); k = lambda f: f / (f.std() + 1e-6)
    return (.5 * k(a) + .5 * k(b) + .35 * k(c)) * PAPER_FIBRE * .55 + (_noise(rng, 38) - .5) * PAPER_FIBRE_LF

# ONE exposed paper for every layer (owner B2 2026-11-21: the realistic fibrous torn-paper look of `edgewear` should be the texture of ALL exposed paper: base edge fade, crease lines, torn holes, corner tips, so they blend). `exposed_paper(seed)` -> (fib, tone, rm): fibre grey levels (H,W,1), a dirt / yellowing multiplier (H,W,3) (the 'many shades of white'), and leftover-ink streak weight (H,W) running out from the sheet edge along the same fibres as the edge fuzz. Own generator: no draw elsewhere moves.
EXPOSED_FIBRE = 2.0; EXPOSED_DIRT = .07; EXPOSED_REMNANT = .5; EXPOSED_REMNANT_R = 9.
def exposed_paper(seed):
    r = np.random.default_rng(int(seed) * 733 + 41); fib = (_fibre(r) * EXPOSED_FIBRE)[..., None]
    dirt = np.clip((_noise(r, 13) - .35) * 1.6, 0, 1) * (.55 + .45 * _noise(r, 5)); tone = 1 - EXPOSED_DIRT * dirt[..., None] * np.array([.35, .8, 2.2], np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); EF = edge_fields(seed); tb = np.minimum(yy, H - 1 - yy) < np.minimum(xx, W - 1 - xx); stk = np.where(tb, EF[0], EF[1])
    rm = np.clip(np.clip((stk * 2. - REMNANT_T) / REMNANT_W, 0, 1) * np.exp(-de / EXPOSED_REMNANT_R) * (.7 + .6 * _noise(r, 14)), 0, 1)
    return fib, tone.astype(np.float32), _blur(rm, .8)

# INK SHIFT (owner 2026-11-21, tier 3 of his edge benchmark): between the intact print and the bare paper there is a layer that is still clearly inked but blotchy, like water damage: the ink has thinned unevenly, shifted and bled into uneven shapes, pooled darker at the rims of the blotches. Patchy along the edge, soft shapes only (never dots).
INKSHIFT = 1.; INKSHIFT_R = 16.; INKSHIFT_LOSS = .26; INKSHIFT_WARP = 3.0; INKSHIFT_POOL = .20; INKSHIFT_BLEED = .25; INKSHIFT_T = .56; INKSHIFT_EDGE = .05
def ink_shift(T, seed, de, k):
    """print T (H,W,3 in 0..1) -> the same print with ink-shift blotches near the sheet edge; k = worn-edge strength (wear x profile edge). Blotches have DEFINED uneven edges (a threshold of two noise scales + the fibre streaks, antialiased), a mottled thin-ink fill, and a darker pooled rim"""
    if INKSHIFT <= 0 or k <= 0: return T
    r = np.random.default_rng(int(seed) * 911 + 53); k = min(float(k), 1.4) * INKSHIFT; EF = edge_fields(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); tb = np.minimum(yy, H - 1 - yy) < np.minimum(xx, W - 1 - xx); stk = np.where(tb, EF[0], EF[1])
    reach = INKSHIFT_R * (.6 + .8 * _noise(r, 60)); G = np.clip((_noise(r, 70) - .38) * 3., 0, 1); Z = np.exp(-de / reach) * G * k
    if float(Z.max()) < .02: return T
    sh = .6 * _noise(r, 16) + .4 * _noise(r, 7) + .3 * stk; B = _blur(np.clip((sh - INKSHIFT_T) / INKSHIFT_EDGE + .5, 0, 1), .8)
    mot = .6 + .8 * _noise(r, 3); dx = (_noise(r, 22) - .5) * 2 * INKSHIFT_WARP * Z; dy = (_noise(r, 22) - .5) * 2 * INKSHIFT_WARP * Z
    Tw = cv2.remap(T.astype(np.float32), xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)                 # ink slid sideways: edges of the printing move a little, unevenly
    Zc = np.clip(Z, 0, 1)[..., None]; Tb = _blur(Tw, 1.6); Tw = Tw * (1 - INKSHIFT_BLEED * Zc) + Tb * INKSHIFT_BLEED * Zc            # and bled into its neighbours
    Tw = Tw + (1 - Tw) * (INKSHIFT_LOSS * np.clip(Z, 0, 1.2) * B * mot)[..., None]                                                   # thinned in uneven mottled patches (a black stays clearly black: the loss is capped)
    rim = np.clip(np.abs(B - _blur(B, 2.5)) * 4., 0, 1); return np.clip(Tw * (1 - INKSHIFT_POOL * Zc * rim[..., None]), 0, 1)       # ink pools a little darker at the rim of each patch

def _fill(rng):
    """the exposed worn board = exactly what the base edge wear shows: the engine's own paper x grime x height shading, fine grain and a little mottle. One thick board: no clean second layer, no contact shadow, no bevel rim."""
    P = _C['paper'] if _C.get('paper') is not None else np.broadcast_to(PAPER, (H, W, 3)); sh = _C['shade'][..., None] if _C.get('shade') is not None else 1.
    gr = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), .55)[..., None] * 5.; mot = 1 + .5 * (_noise(rng, 9)[..., None] - .5) * .18
    return np.asarray(P, np.float32) * sh * mot + gr + _fibre(rng)[..., None]

EDGEWEAR_SOFT = .07; BITE_FIBRE = 16.; BITE_SOFT = 3.5      # antialiased loss boundary (the hard threshold stair-stepped at full res: owner B1 2026-11-21); bite rim fibre amplitude (px) and softness (px)
EDGE_LONG_P = .22; CORNER_LOSS_P = .35; CORNER_R = (20., 46.)      # edgewear variety: chance of a long gentle run along a whole edge; chance of a corner loss and its radius range (px)
REMNANT_T = .42; REMNANT_W = .30; REMNANT_R = 6.; REMNANT_A = .62      # leftover-ink streaks inside an edge loss: threshold / softness of the streak field (x2), reach (px x k), how much of the ink they keep
EDGEWEAR_SKIRT = .24; EDGEWEAR_SKIRT_S = 2.2; EDGEWEAR_HF = .24; EDGEWEAR_STIP = 1.0; EDGEWEAR_MIN_ISLAND = 70; EDGEWEAR_ISLAND_EDGE = 10      # edgewear speckle control (owner 2026-11-21: 'I really do not like that speckling style'): pixel-scale noise in the erosion score (was .5) / in the ink-fleck map (was x2.4) made confetti islands; the boundary is now lumpy + fibre-streaked, and detached islands under EDGEWEAR_MIN_ISLAND px are dropped
def _islands(m, lim=None):      # a detached piece must reach the sheet edge (EDGEWEAR_ISLAND_EDGE px) or be big: a paper-white island floating inside the ink reads as a speck
    """drop detached specks from an edge-loss mask (keeps the loss connected to the sheet edge, no confetti)"""
    lim = EDGEWEAR_MIN_ISLAND if lim is None else lim; b = (m > .25).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    keep = np.zeros(n, np.float32); dmin = np.minimum.reduce([st[1:, cv2.CC_STAT_LEFT], st[1:, cv2.CC_STAT_TOP], W - (st[1:, cv2.CC_STAT_LEFT] + st[1:, cv2.CC_STAT_WIDTH]), H - (st[1:, cv2.CC_STAT_TOP] + st[1:, cv2.CC_STAT_HEIGHT])]); ar = st[1:, cv2.CC_STAT_AREA]; keep[1:] = (ar >= lim) & ((dmin <= EDGEWEAR_ISLAND_EDGE) | (ar >= 5 * lim)); k = keep[lab]; grown = cv2.dilate(k, np.ones((5, 5), np.uint8))          # the thin halo skirt around a kept component stays; halo around a dropped speck goes
    return m * grown

def edgewear(out, rng, s, card):
    """MORE of the base edge wear (owner 2026-11-20: 'our existing designs were perfect, I just wanted more'): the ragged white-core erosion along an edge, same formula as render()'s `edge` layer (exp(-d/6) x lumpy noise, thresholded) but its reach swells along a chosen stretch of edge, plus the odd bigger ragged bite. The lost print shows the same worn board colour (`_fill`), never a clean layer."""
    out = out.copy(); fill = _fill(rng); lf = _noise(rng, 25); hf = .5 + .18 * cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 1.1) / .256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); sev = .7 + .3 * min(s, 1.6); M = np.zeros((H, W), np.float32); names = []; EF = edge_fields(int(rng.integers(0, 1 << 30))); stip = np.clip(.62 + (hf - .5) * EDGEWEAR_STIP + (lf - .5) * .5, .1, 1.)
    RM = np.zeros((H, W), np.float32)
    for _ in range(1 + int(rng.random() < .6) + int(s > 1.2 and rng.random() < .45)):
        e = int(rng.choice([0, 1, 2, 3], p=[.25, .25, .25, .25])); d = [yy, H - 1 - yy, W - 1 - xx, xx][e]; u = [xx, xx, yy, yy][e]; lo, hi = (12, W - 12) if e < 2 else (30, H - 30)
        Ln = rng.uniform(90, 340) * sev; u0 = rng.uniform(lo - 20, max(lo - 19, hi - Ln + 20)); kmax = rng.uniform(2.2, 3.8) * sev
        if rng.random() < EDGE_LONG_P: Ln = rng.uniform(.55, .95) * (hi - lo + 40); u0 = lo - 20; kmax = rng.uniform(1.7, 2.4) * sev                  # a LONG gentle run (the whole spine-side / top edge rubbed pale), not only short patches
        if rng.random() < .3: u0 = lo - 25 if rng.random() < .5 else hi - Ln + 25                                       # corners take the knocks
        t = np.clip((u - u0) / Ln, 0, 1); env = np.clip(np.sin(t * np.pi), 0, 1) ** .5 * ((u > u0) & (u < u0 + Ln)); k = 1 + (kmax - 1) * env
        stk = EF[0 if e < 2 else 1]                                                                                          # fibre streaks running INTO the sheet from the edge (real scans: ink pulls away in short fingers, not a smooth band)
        sc = np.exp(-d / (6. * k)) * (.4 + 1.1 * lf) + EDGEWEAR_HF * (hf - .5) + .1 + EDGE_STREAK * stk * np.exp(-d / (14. * k)); sch = np.exp(-d / (EDGE_HALO_R * (1 + .4 * (k - 1)))) * (.4 + 1.1 * lf) + EDGEWEAR_HF * (hf - .5) + .1 + EDGE_STREAK * stk * np.exp(-d / (30. * (1 + .4 * (k - 1)))); m = _islands(edge_grade(sc, .60, stip, sch, EDGEWEAR_SOFT)) * (env > .03)
        cr = (m > .5).astype(np.float32); m = np.maximum(m, _blur(cr, EDGEWEAR_SKIRT_S) * EDGEWEAR_SKIRT * np.clip(.85 + 1.5 * stk, .15, 1.35) * (1 - cr) * (env > .03))          # soft skirt of thinned ink around the loss, drawn out into fibre fingers by the streak field
        for _ in range(int(rng.random() < .8 * min(1, s)) * int(rng.integers(1, 3))):                                    # a bigger ragged bite on the edge
            c = u0 + Ln * rng.uniform(.2, .8); r = rng.uniform(9, 20) * sev; dist = np.hypot(u - c, d * 1.15) + 7 * (hf - .5) + 5 * (lf - .5) * 2 + BITE_FIBRE * stk * np.clip(d / max(r, 1.), .2, 1.6)           # the bite's rim is drawn out into fibre fingers (a clean dome reads as a cut), soft-edged, with the same fade skirt as every loss
            bc = np.clip((r - dist) / BITE_SOFT + .5, 0, 1); m = np.maximum(m, np.maximum(bc * (1 - EDGE_INK_KEEP * (.4 + 1.2 * stip)), _blur(bc, EDGEWEAR_SKIRT_S) * EDGEWEAR_SKIRT * (1 - bc) * np.clip(.85 + 1.5 * stk, .15, 1.3)))
        rm_ = np.clip((stk * 2. - REMNANT_T) / REMNANT_W, 0, 1) * np.exp(-d / (REMNANT_R * k)) * (env > .03)                  # leftover ink: streaks pulled out along the fibres (perpendicular to the edge), a wider lump on top; never dots
        RM = np.maximum(RM, _blur(rm_, .8) * (m > .5)); M = np.maximum(M, m); names.append(['top', 'bottom', 'right', 'spine-outer'][e])
    if rng.random() < CORNER_LOSS_P * min(1.4, .6 + s):                                                                            # a corner knocked off: both edges lose paper round the corner, ragged and fibre-fringed
        cxk, cyk = (0 if rng.random() < .5 else W - 1), (0 if rng.random() < .5 else H - 1); rc = rng.uniform(CORNER_R[0], CORNER_R[1]) * sev; dc = np.hypot(xx - cxk, yy - cyk) + 9 * (hf - .5) + 6 * (lf - .5) * 2 + 7 * (EF[0] + EF[1])
        core = (dc < rc).astype(np.float32); mk = np.maximum(_blur(core, 1.0) * (1 - EDGE_INK_KEEP * (.4 + 1.2 * stip)), _blur(core, EDGEWEAR_SKIRT_S) * EDGEWEAR_SKIRT * (1 - core)); RM = np.maximum(RM, _blur(core, .8) * np.clip((EF[0] + EF[1]) * 2 - .1, 0, 1)); M = np.maximum(M, mk); names.append('corner')
    M = np.clip(_blur(M, .6), 0, 1); _note('edgewear', edges=','.join(names)); Mf = M * (1 - REMNANT_A * np.clip(RM * (.7 + .6 * _noise(rng, 14)), 0, 1))
    lip = np.clip(_blur(M, EDGE_LIP_S) * (1 - _blur(M, EDGE_LIP_S)) * 4., 0, 1)                                                # where the ink film ends: a thin darker line (thickness of the print)
    return (out * (1 - Mf[..., None]) + fill * Mf[..., None]) * (1 - EDGE_LIP * lip[..., None])

def creases(out, rng, s, card):
    """extra ink-cracked creases, built by the engine's OWN crease machinery (`hooks['crease']` / `hooks['fold_plan']` from render()): the dotted, broken ink-crack lines with a shaded valley and shoulder: the perforation-like divots the owner likes, drawn with the same code as the base folds so they match exactly. Different pattern per cover (fold_plan picks clean / diagonal / two / across / corner / upright / crumple / x)"""
    hk = _C.get('hooks')
    if not hk: return scratches(out, rng, s, card)
    out = out.copy(); wr = float(hk['wr']); pf = hk['pf']; plan = hk['fold_plan'](rng); rng.shuffle(plan); plan = plan[:int(2 + 3 * min(s, 1.6))]; sev = .7 + .3 * min(s, 1.6)
    Hm = np.zeros((H, W), np.float32); ck = np.zeros((H, W), np.float32); rb = np.zeros((H, W), np.float32)
    for (p0, p1, amp, tp, w_) in plan:
        sl, hgt, crk, rub = hk['crease'](p0, p1, amp * sev, int(20 + 10 * rng.integers(0, 8)), tp, w_); Hm[sl] += hgt; ck[sl] = np.maximum(ck[sl], crk); rb[sl] = np.maximum(rb[sl], rub)
    gy, gx = np.gradient(Hm); g = gx * .75 + gy * .65; shade = np.clip(1 + .42 * wr ** .5 * g, .45, 1.55); spec = np.clip(g - .30, 0, None) * 16 * wr ** .5
    a = np.clip(np.maximum(_blur(ck, .45) * min(.95, .6 * wr * pf['crack']), rb * .30 * min(1.3, wr) * pf['rub']), 0, 1); _note('creases', count=len(plan))
    return (out * (1 - a[..., None]) + _fill(rng) * a[..., None]) * shade[..., None] + spec[..., None]

FUNCS = dict(edgewear=edgewear, creases=creases, fray=fray, chips=fray, scratches=scratches, peel=peel, lift=lift, nibble=nibble, dogear=lift, residue=residue, ring=ring, tide=tide, strip=strip, sharpie=sharpie)

# Art-director say in the wear (owner 2026-11-21: 'I want the AD to have more of a say, but W&T has me stumped'). The AD does not place marks; it decides which KINDS of damage suit THIS cover, as a data table of multipliers on WEIGHTS (printable as the AD map): by FAMILY (what the printed object is: a xerox grindhouse sheet creases and scratches, a horror sleeve stains, a cheerful kids box stays clean, a rental box carries sticker ghosts) and by the COVER'S OWN TONE (a paper-white edge loss is invisible on a light cover, so light covers lean on creases / rings / ghosts; dark covers show edge loss and fray). One function, `kind_bias(family, lum)`, returns the multipliers; `WEAR_BIAS = False` switches it off (A/B); every multiplier is a named table entry.
WEAR_BIAS = True
KIND_BIAS_FAMILY = FS.values('wear_bias')
KIND_BIAS_TONE = {'light': dict(edgewear=.6, fray=.6, creases=1.3, ring=1.3, residue=1.2), 'dark': dict(edgewear=1.1, fray=1.1)}      # by mean luminance of the cover (light > LIGHT_LUM, dark < DARK_LUM)
LIGHT_LUM = .62; DARK_LUM = .30

def kind_bias(family, lum):
    """-> {kind: multiplier} for this cover (1 = unchanged). lum = mean luminance 0..1"""
    b = {}
    if not WEAR_BIAS: return b
    for tab in (KIND_BIAS_FAMILY.get(family, {}), KIND_BIAS_TONE['light'] if lum > LIGHT_LUM else (KIND_BIAS_TONE['dark'] if lum < DARK_LUM else {})):
        for k, v in tab.items(): b[k] = b.get(k, 1.) * v
    return b

def pick(rng, s, dmg, bias=None):
    """which kinds this cover gets (list); `bias` = {kind: multiplier} from kind_bias"""
    if dmg <= 0: return []
    if dmg < .5: return ['scratches'] if rng.random() < .55 else []
    k = int(np.clip(round(rng.normal(1.0 + s * .8, .7)), 0, 4)); ks = list(KINDS); w = np.array([WEIGHTS[x] * (bias or {}).get(x, 1.) for x in ks], float); out = []
    for _ in range(k):
        if not ks: break
        i = int(rng.choice(len(ks), p=w / w.sum())); out.append(ks.pop(i)); w = np.delete(w, i)
    return out

def apply(out, seed, pf, wr, card, force=None, paper=None, shade=None, avoid=None, hooks=None):
    dmg = float(pf.get('dmg', 1.)); rng = np.random.default_rng(seed * 131 + 977); s = dmg * min(wr, 2.2)
    _b = None if force or not (hooks or {}).get('bias', True) else kind_bias((hooks or {}).get('family'), float(np.mean(out @ np.array([.299, .587, .114], np.float32))) / 255.)
    kinds = list(force) if force else pick(rng, s, dmg, _b)
    if force and not (hooks or {}).get('pinned'): s = max(s, 1.2)                                      # the dev switch forces strength; a user's pinned kinds keep the cover's own severity
    LAST.clear(); LAST.update(dmg=round(dmg, 3), wear=round(float(wr), 3), s=round(float(s), 3), kinds=list(kinds), forced=bool(force))
    import engine.decide as DC
    if force and (hooks or {}).get('pinned'): DC.note('damage kinds', 'set by the style', result=list(kinds))
    elif not force:        # the AD's say is the bias (content-aware: family + the cover's tone); how many kinds and which is the damage dice, drawn with the placement
        DC.note('damage kinds', 'bias by family and cover tone; the count and the pick are render dice', bias={k_: round(v_, 2) for k_, v_ in (_b or {}).items()}, result=list(kinds))
    if not kinds: return out
    _setup(out); _C['paper'] = paper; _C['shade'] = shade; _C['tx'] = None; _C['avoid'] = avoid; _C['hooks'] = hooks                           # the engine's own paper colour (grime, grain) and height shading: exposed layers use them so decals match the old wear
    for k in kinds:
        r = FUNCS[k](out, rng, s if dmg >= .5 or force else s * .6, card)
        out = r if np.isfinite(r).all() else out                                      # a decal must never poison the cover (NaN -> black)
    return out
