"""canvas-extension lab: invent rows beyond an art edge without warping.  All functions take a float (h,w,3) array in 0..1 and extend its TOP edge,
returning (e,w,3) ordered by DISTANCE from the seam (row 0 touches the art). To extend another side, flip / transpose the input (see extend_side).
modes
  detail  mirror strip high-frequency detail + gradient continued with decay          clean skies / ground, gradients, grass
  quilt   patch synthesis from the plain band beside the edge (never mirrored)         stars, clouds, speckle, film grain textures
  soft    reflected content going out of focus, drifting to the edge colour            busy edges (logos, subjects touching the edge)
choose_mode renders every candidate and scores it like a critic (seam jump, stray edges, texture mismatch, colour drift): lowest wins."""
import numpy as np, cv2
_MEMO = {}      # per choose_mode call: lowfreq_extrapolation / quiet_depth of the SAME art are shared by all five candidate modes + the critic (pure functions: bit-identical, ~4x fewer blurs)

def _luma(A): return cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
def _grad(g): return np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))

def row_energy(A):
    g = cv2.GaussianBlur(_luma(A), (0, 0), 1.2); return np.convolve(_grad(g).mean(1), np.ones(7) / 7, 'same')

def quiet_depth(A, hi=2.2, lo=36, cap=None):
    """rows from the top edge that are plain (before a title / subject starts)."""
    k_ = ('qd', id(A), hi, lo, cap)
    if _MEMO.get('A') is A and k_ in _MEMO: return _MEMO[k_]
    r_ = _quiet_depth(A, hi, lo, cap)
    if _MEMO.get('A') is A: _MEMO[k_] = r_
    return r_

def _quiet_depth(A, hi=2.2, lo=36, cap=None):
    en = row_energy(A); base = np.median(en[:max(12, lo // 2)]) + 2.0; lim = base * hi + 3.0; cap = cap or A.shape[0] // 3
    over = np.nonzero(en[lo // 2:cap] > lim)[0]
    return int(min(cap, (over[0] + lo // 2) if len(over) else cap))

def lowfreq_extrapolation(A, e, tau=45.):
    k_ = ('lf', id(A), e, tau)
    if _MEMO.get('A') is A and k_ in _MEMO: return _MEMO[k_]
    r_ = _lowfreq_extrapolation(A, e, tau)
    if _MEMO.get('A') is A: _MEMO[k_] = r_
    return r_

def _lowfreq_extrapolation(A, e, tau=45.):
    low = cv2.GaussianBlur(A, (0, 0), 7); edge = low[:6].mean(0, keepdims=True)
    c0 = cv2.GaussianBlur(edge, (0, 0), sigmaX=22, sigmaY=.1)
    slope = cv2.GaussianBlur(np.clip((edge - low[28:34].mean(0, keepdims=True)) / 28, -.004, .004), (0, 0), sigmaX=30, sigmaY=.1)
    d = np.arange(e, dtype=np.float32)[:, None, None]
    return c0 + slope * tau * (1 - np.exp(-(d + 1) / tau)), low

def ext_detail(A, e, rng):
    h, w = A.shape[:2]; ext_low, low = lowfreq_extrapolation(A, e)
    S = int(min(h // 3, 26)); m = np.arange(e) % (2 * S); idx = np.where(m < S, m, 2 * S - 1 - m)
    det = (A - low)[idx].copy(); mlow = low[idx].copy()
    for t in range(1, (e - 1) // S + 1):
        sl = slice(t * S, min((t + 1) * S, e)); sh = int(rng.integers(0, w)); det[sl] = np.roll(det[sl], sh, 1); mlow[sl] = np.roll(mlow[sl], sh, 1)
    d = np.arange(e, dtype=np.float32)[:, None, None]; wm = np.clip(d / 26., 0, 1) ** 1.2
    return np.clip(mlow * (1 - wm) + ext_low * wm + det * np.exp(-d / 55.) * .6, 0, 1)

def ext_quilt(A, e, rng, B=14):
    """blocks of the high-frequency layer are copied (natural orientation, not mirrored) from the plain band next to the edge. Each block is chosen so the
    row it will sit on matches the row already placed (SSD over horizontal shifts, re-use penalty); candidate blocks that contain edges / shapes are excluded;
    the join rows are smoothed vertically. Low frequencies come from the decaying gradient extrapolation so colour continues smoothly."""
    h, w = A.shape[:2]; ext_low, low = lowfreq_extrapolation(A, e); HP = A - low
    R = min(max(quiet_depth(A), B * 3 + 2), h // 2); ys = np.arange(1, R - B)
    hp_g = _grad(cv2.GaussianBlur(_luma(HP + .5), (0, 0), .8)).mean(1); blk_en = np.array([hp_g[y:y + B].mean() for y in ys])
    ys = ys[blk_en <= np.median(blk_en) * 2.2 + 1e-3]
    if len(ys) < 3: return ext_detail(A, e, rng)
    cur = HP[0].copy(); rows = []; joins = []; used = np.zeros(len(ys), np.float32); got = 0; shifts = np.arange(0, w, max(1, w // 48))
    HPy = HP[ys + B].astype(np.float64).reshape(len(ys), -1); sq = (HPy ** 2).sum(1); N = HPy.shape[1]; ci = (np.arange(w)[:, None] + shifts[None, :]) % w         # (w, S): cur[(i + sx) % w]
    while got < e:
        nb = min(B, e - got)
        c64 = cur.astype(np.float64); Rm = c64[ci].reshape(w * 3, len(shifts))                    # SSD of every candidate row vs every shift in one matmul (was: np.roll of the whole candidate stack per shift)
        cost = (sq[:, None] - 2 * (HPy @ Rm) + (c64 ** 2).sum()) / N + (used * 4e-4)[:, None]
        k, si = np.unravel_index(int(np.argmin(cost.T.ravel())), (len(shifts), len(ys)))[::-1]; k = int(k); sx = int(shifts[int(si)]); used[max(0, k - 3):k + 4] += 1; y = ys[k]
        blk = np.roll(HP[y:y + B], sx, 1)[B - nb:]            # natural orientation; its last row sits on `cur`
        rows.append(blk[::-1].copy()); cur = blk[0].copy(); got += nb; joins.append(got)
    det = np.concatenate(rows, 0)
    for j in joins[:-1]:                                        # soften the join rows only
        lo_, hi_ = max(j - 3, 0), min(j + 3, len(det)); det[lo_:hi_] = cv2.GaussianBlur(det[lo_:hi_], (0, 0), sigmaX=.1, sigmaY=1.1)
    d = np.arange(e, dtype=np.float32)[:, None, None]
    return np.clip(ext_low + det[:e] * (.85 * np.exp(-d / 160.) + .15), 0, 1)

def ext_soft(A, e, rng, vignette=0.):
    """depth-of-field haze: reflected content blurring with distance and drifting to the edge's (median) colour. no darkening unless vignette>0."""
    h, w = A.shape[:2]; S = int(min(h // 3, max(e, 24))); d = np.arange(e); m = d % (2 * S); idx = np.where(m < S, m, 2 * S - 1 - m); M = A[idx].copy()
    for t in range(1, (e - 1) // S + 1): sl = slice(t * S, min((t + 1) * S, e)); M[sl] = np.roll(M[sl], int(rng.integers(0, w)), 1)
    b1, b2 = cv2.GaussianBlur(M, (0, 0), 5), cv2.GaussianBlur(M, (0, 0), 22)
    far = cv2.GaussianBlur(np.percentile(A[:max(8, h // 12)], 40, axis=0)[None], (0, 0), sigmaX=40, sigmaY=.1)
    far = far * .45 + np.median(A.reshape(-1, 3), axis=0)[None, None, :] * .55 if e > 1.2 * h else far            # very tall invention: settle on the picture's ground colour, not the edge row's subject
    dd = d[:, None, None].astype(np.float32)
    w1, w2, w3 = np.clip(dd / 6, 0, 1), np.clip(dd / 18, 0, 1), .30 + .45 * np.clip(dd / 80, 0, 1)
    out = M * (1 - w1) + b1 * w1; out = out * (1 - w2) + b2 * w2; out = out * (1 - w3) + far * w3
    out = np.minimum(out, far * 1.3 + .04)
    return np.clip(out * (1 - vignette * np.clip(dd / max(e, 1), 0, 1)), 0, 1)

def ext_stat(A, e, rng):
    """statistical texture: the plain band beside the edge is re-synthesised by FFT phase randomisation (same power spectrum, colour-correlated, no repeats / no copied shapes). skies with grain, grass, rock, noise-like grounds"""
    h, w = A.shape[:2]; ext_low, low = lowfreq_extrapolation(A, e); HP = A - low; R = int(min(max(quiet_depth(A), 40), h // 2)); P = HP[1:R + 1]; hn = np.hanning(R)[:, None, None] * np.hanning(w)[None, :, None] ** .25
    mag = np.abs(np.fft.fft2(P * hn, axes=(0, 1))); std0 = float(P.std()) + 1e-6; out = []; got = 0; fade = 8
    while got < e:
        ph = np.angle(np.fft.fft2(rng.standard_normal((R, w, 1)).astype(np.float32), axes=(0, 1))); syn = np.real(np.fft.ifft2(mag * np.exp(1j * ph), axes=(0, 1))).astype(np.float32); syn *= std0 / (float(syn.std()) + 1e-6)
        if out: wgt = np.linspace(0, 1, fade, dtype=np.float32)[:, None, None]; syn[:fade] = out[-1][-fade:] * (1 - wgt) + syn[:fade] * wgt
        out.append(syn); got += R - (fade if len(out) > 1 else 0)
    det = np.concatenate([out[0]] + [o[fade:] for o in out[1:]], 0)[:e]; d = np.arange(e, dtype=np.float32)[:, None, None]
    return np.clip(ext_low + det * (.9 * np.exp(-d / 220.) + .1), 0, 1)

def ext_reflect(A, e, rng):
    """still-water / polished-floor reflection: the strip beside the edge mirrored, rippled sideways with growing amplitude, fading and softening with distance; then settles into the plain gradient"""
    h, w = A.shape[:2]; S = int(min(e, h // 2)); ext_low, low = lowfreq_extrapolation(A, e); d = np.arange(S, dtype=np.float32); M = A[:S].copy()
    ph = rng.uniform(0, 6.28); X = np.arange(w, dtype=np.float32)[None, :]
    for j in range(S): sh = 2.5 * (j / S) * 6 * np.sin(j * .45 + ph); M[j] = np.roll(M[j], int(sh), 0)
    fade = np.clip(1 - d / S, 0, 1)[:, None, None] ** 1.3 * .75; bl = cv2.GaussianBlur(M, (0, 0), 2.2); M = M * (1 - np.clip(d / S * 1.5, 0, 1)[:, None, None]) + bl * np.clip(d / S * 1.5, 0, 1)[:, None, None]
    ref = ext_low[:S] * (1 - fade) + M * fade; out = ext_low.copy(); out[:S] = ref
    if e > S: out[S - 6:S] = ext_low[S - 6:S] * np.linspace(0, 1, 6, dtype=np.float32)[:, None, None] + ref[S - 6:S] * np.linspace(1, 0, 6, dtype=np.float32)[:, None, None]
    return np.clip(out, 0, 1)

MODES = {'detail': ext_detail, 'quilt': ext_quilt, 'soft': ext_soft, 'stat': ext_stat, 'reflect': ext_reflect}
PRIOR = {'detail': 0., 'quilt': .25, 'soft': .6, 'stat': .5, 'reflect': .85}      # soft is the last resort; reflect only where it clearly wins

def critic(A, E):
    """lower = better. A: art (top edge), E: candidate extension by distance. returns (score, parts)."""
    h = A.shape[0]; R2 = min(h // 3, 120); src = A[:R2]; strip = np.concatenate([E[::-1][-60:], A[:60]], 0); gl = _luma(strip); k = len(E[::-1][-60:])
    vd = np.abs(np.diff(gl, axis=0)).mean(1)                                        # row-to-row jump
    nat = np.median(np.concatenate([vd[:max(k - 4, 1)], vd[k + 4:]])) + 1.0
    seam = float(vd[max(k - 2, 0):k + 2].max() / nat)
    gs = _grad(cv2.GaussianBlur(_luma(src), (0, 0), .8)); ge = _grad(cv2.GaussianBlur(_luma(E)[3:], (0, 0), .8))
    stray = float(np.percentile(ge, 99.7) / (np.percentile(gs, 99.7) + 4.0))      # edges stronger than the plain band has = copied shapes
    hp_s = (src - cv2.GaussianBlur(src, (0, 0), 3)).std(); hp_e = (E - cv2.GaussianBlur(E, (0, 0), 3)).std(); tex = float(abs(hp_e - hp_s) / (hp_s + .012))
    parts = dict(seam=seam, stray=stray, tex=tex)
    return seam * 1.0 + max(0, stray - 1.15) * 3.0 + tex * 1.1, parts

def choose_mode(A, e, seed, allow=('detail', 'quilt', 'soft', 'stat', 'reflect')):
    if e < 12: E = ext_detail(A, e, np.random.default_rng(seed)); return (0., 'detail', E, {})      # too small to judge
    best = None; _MEMO.clear(); _MEMO['A'] = A
    try:
        for mode in allow:
            if best is not None and PRIOR[mode] >= best[0]: continue                                              # score = critic (>= 0) + prior: a mode whose prior alone is not below the best score cannot win (strict <), so it is never rendered - same winner, a fraction of the work
            E = MODES[mode](A, e, np.random.default_rng(seed)); sc, parts = critic(A, E); sc += PRIOR[mode]
            if best is None or sc < best[0]: best = (sc, mode, E, parts)
    finally: _MEMO.clear()
    return best

def extend_side(A, e, seed, side='top', mode='auto'):
    """extend any side of A (h,w,3) by e px. returns the new array only for that strip, placed in image orientation."""
    X = {'top': A, 'bottom': A[::-1], 'left': A.transpose(1, 0, 2), 'right': A.transpose(1, 0, 2)[::-1]}[side]
    if mode == 'auto': E = choose_mode(X, e, seed)[2]
    else: E = MODES[mode](X, e, np.random.default_rng(seed))
    return {'top': E[::-1], 'bottom': E, 'left': E[::-1].transpose(1, 0, 2), 'right': E.transpose(1, 0, 2)}[side]
