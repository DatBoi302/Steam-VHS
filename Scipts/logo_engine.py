"""Logo engine: official game logos (Steam `logo.png` / SteamGridDB / the user's custom logo) as the cover title.
All functions take / return PIL RGBA unless noted. Pure, no network.
  load_logo(path_or_img)   -> trimmed RGBA or None (rejects logos with no real transparency / tiny ones)
  logo_stats(logo)         -> dict(lum, sat, aspect, ink)  weighted by alpha
  prepare(logo, bg_lum, mode, accent)  -> logo recoloured so it reads on a background of luminance bg_lum
        mode: 'orig' | 'mono' (one colour, alpha kept) | 'auto' (orig when contrast is fine, else mono cream/ink) | 'duo' (vertical two-tone of accent + cream)
  legible(logo, bg_lum)    -> True when the logo's own luminance contrasts enough with the background
  fit(logo, w, h)          -> uniform-scaled logo that fits inside w x h
  fit_spine(logo, length, thick) -> (logo ready to paste on a spine, rotated 90deg clockwise when that gives a larger result, i.e. reads top->bottom)
  composite(canvas, logo, cx, cy, shadow=..., outline=...) -> pastes with soft shadow / contrasting outline (legibility over art)"""
import numpy as np, cv2
from PIL import Image, ImageFilter, ImageDraw

def _rgba(im):
    if isinstance(im, (str, bytes)) or hasattr(im, 'read'): im = Image.open(im)
    return im.convert('RGBA')

def drop_baked_shadow(arr):
    """live test 2026-11-26 (DERELIKT): a logo with a big soft drop-shadow / glow baked into its transparency (dense, nearly opaque next to the
    letters) printed as a blurred blob wherever the logo is used in one ink (budget, spines, noir). When a large share of the logo is SOFT
    (semi-transparent) and that soft zone's colour is far from the letters' own fill, the soft zone is a shadow: its pixels lose alpha by how
    close their colour is to the shadow colour - opaque ones too (the shadow is solid right next to the letters). Only a UNIFORM soft zone counts
    (one shadow colour), so a multi-colour soft glow or plain anti-aliasing is left alone."""
    a = arr[..., 3].astype(np.float32); rgb = arr[..., :3].astype(np.float32); on = a > 16; soft = on & (a < 250) & (a > 60)
    if soft.sum() < .3 * on.sum(): return arr
    shade = np.median(rgb[soft], 0)
    if float(np.median(np.linalg.norm(rgb[soft] - shade, axis=1))) > 30: return arr               # the soft zone is not one colour: not a shadow
    dist = np.linalg.norm(rgb - shade, axis=2); letters = on & (a >= 250) & (dist > 90)
    if letters.sum() < 200: return arr                                                              # no letters in another colour: the soft edge IS the lettering
    near = cv2.distanceTransform((~letters).astype(np.uint8), cv2.DIST_L2, 3) <= max(4., .12 * arr.shape[0]); sh_ = on & (dist < 45)
    if (near[sh_]).mean() < .92: return arr                                                          # a shadow hugs the letters; dark lettering of its own (Hitman's ABSOLUTION, a rule line) sits apart from them
    span = float(np.median(dist[letters])); k = np.clip((dist / span - .25) / .45, 0, 1)
    out = arr.copy(); out[..., 3] = (a * k).astype(np.uint8); return out

def load_logo(src, min_w=40, alpha_floor=16):
    try: im = _rgba(src)
    except Exception: return None
    a = np.asarray(im)[..., 3]
    if a.min() > 240 and (a > 240).mean() > .98: return None                 # an opaque picture, not a logo
    ys, xs = np.nonzero(a > alpha_floor)
    if len(xs) < 50: return None
    arr = np.asarray(im).copy(); arr[..., 3] = np.clip((arr[..., 3].astype(np.float32) - 36) * (255. / (255 - 36)), 0, 255).astype(np.uint8)     # drop glow / faint halo: recolouring would turn it into a solid blob
    raw = arr; arr = drop_baked_shadow(arr)
    im = Image.fromarray(arr, 'RGBA'); ys, xs = np.nonzero(arr[..., 3] > alpha_floor)
    if len(xs) < 50: return None
    im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    if im.width < min_w or im.height < 8: return None
    if raw is not arr:                                                                                  # the logo as printed on the capsule (shadow included): finding the baked title matches against THIS (engine/focus.logo_title_box)
        ry, rx = np.nonzero(raw[..., 3] > alpha_floor); im.match_src = Image.fromarray(raw, 'RGBA').crop((int(rx.min()), int(ry.min()), int(rx.max()) + 1, int(ry.max()) + 1))
    return im

def logo_stats(logo):
    a = np.asarray(logo, np.float32); w = a[..., 3:4] / 255.; tw = float(w.sum()) + 1e-6
    rgb = a[..., :3] / 255.; lum = float(((rgb * [.2126, .7152, .0722]).sum(2, keepdims=True) * w).sum() / tw)
    mx, mn = rgb.max(2, keepdims=True), rgb.min(2, keepdims=True); sat = float((((mx - mn) / (mx + 1e-6)) * w).sum() / tw)
    l2 = (rgb * [.2126, .7152, .0722]).sum(2, keepdims=True); sd = float(np.sqrt((((l2 - lum) ** 2) * w).sum() / tw))
    return dict(lum=lum, sat=sat, aspect=logo.width / logo.height, ink=float(w.mean()), tone_sd=sd)

def rgb_luminance(rgb):
    """Gamma-coded RGB luminance 0..1, matching `logo_stats`/`legible` (unlike the linear-light display helper `engine.draw.lum`)."""
    c_ = np.asarray(rgb, np.float32)
    if c_.max(initial=0) > 1.5: c_ = c_ / 255.
    return float(c_ @ np.array([.2126, .7152, .0722], np.float32))

def hue_lift(logo, bg_lum, need=.24, tail=None):
    """Move a logo's VALUE (HSV) only as far as needed for contrast; keep each pixel's hue and saturation instead of tinting a chromatic mark toward white/black. `tail` optionally enforces the small-text luminance tail used by wordmarks; decorative family logos may omit it."""
    if legible(logo, bg_lum, need) and (tail is None or _tail_ok(logo, bg_lum, tail)): return logo
    a_ = np.asarray(logo.convert('RGBA'), np.float32); hsv_ = cv2.cvtColor(a_[..., :3] / 255., cv2.COLOR_RGB2HSV)
    lighter_ = logo_stats(logo)['lum'] >= bg_lum
    gammas_ = (.9, .8, .7, .6, .5, .4) if lighter_ else (1.1, 1.2, 1.35, 1.55, 1.8, 2.1)
    best_ = logo
    for g_ in gammas_:
        h_ = hsv_.copy(); h_[..., 2] = np.power(np.clip(h_[..., 2], 0, 1), g_)
        b_ = a_.copy(); b_[..., :3] = cv2.cvtColor(h_, cv2.COLOR_HSV2RGB) * 255.
        best_ = Image.fromarray(np.clip(b_, 0, 255).astype(np.uint8), 'RGBA')
        if legible(best_, bg_lum, need) and (tail is None or _tail_ok(best_, bg_lum, tail)): return best_
    return best_

def muted_spine_logo(logo, saturation=.35, value=.88):
    """The owner-approved alternate print treatment: a seeded, spine-only softer ink pass. Reduce saturation and value but retain hue, alpha, and interior detail."""
    a_ = np.asarray(logo.convert('RGBA'), np.float32); hsv_ = cv2.cvtColor(a_[..., :3] / 255., cv2.COLOR_RGB2HSV)
    hsv_[..., 1] *= float(np.clip(saturation, 0, 1)); hsv_[..., 2] *= float(np.clip(value, 0, 1))
    a_[..., :3] = cv2.cvtColor(hsv_, cv2.COLOR_HSV2RGB) * 255.
    return Image.fromarray(np.clip(a_, 0, 255).astype(np.uint8), 'RGBA')

def mixed(logo):
    """a sticker-style multi-colour logo (a saturated coloured box / badge inside an otherwise neutral dense wordmark, e.g. the LEGO tile in LEGO STAR WARS): recolouring it to one tone floods the box into a solid block, so it must keep its own colours"""
    a = np.asarray(logo, np.float32); w = a[..., 3] / 255.; tw = float(w.sum()) + 1e-6; rgb = a[..., :3] / 255.; mx, mn = rgb.max(2), rgb.min(2); sat = (mx - mn) / (mx + 1e-6)
    pop = float((((sat > .55) & (mx > .35)) * w).sum() / tw); st = logo_stats(logo); return .08 < pop < .6 and st['ink'] > .6 and st['tone_sd'] > .25

def legible(logo, bg_lum, need=.34):
    st = logo_stats(logo); return abs(st['lum'] - bg_lum) >= need or (st['sat'] > .55 and abs(st['lum'] - bg_lum) >= .22)

def _tail_ok(logo, bg_lum, tail=.3):
    """2026-12-15 (census, NFS Heat): a mean-legible logo can still hide a whole word at the ground tone -- NFS's white capitals on a cream spine label vanished while the pink script carried the mean contrast. The lightest substantial ink (p85 on a light ground, p15 on a dark one) must ALSO clear the ground by `tail`."""
    a = np.asarray(logo.convert('RGBA'), np.float32); op = a[..., 3] > 200
    if op.sum() < 300: return True
    L = (a[..., :3] @ np.array([.2126, .7152, .0722], np.float32))[op] / 255
    return bool(np.percentile(L, 85) <= bg_lum - tail) if bg_lum >= .5 else bool(np.percentile(L, 15) >= bg_lum + tail)

def plates(logo, dark=.3):
    """round 7 (owner, Doom Eternal): a bright logo with a dark ornate PLATE behind part of its lettering (the ETERNAL banner) turns into a solid black / grey slab once it is printed in one ink. The big dark regions are dropped so only the bright lettering stays. Returns the logo unchanged when there is no such plate (dark lettering with a light outline, plain wordmarks)"""
    a = np.asarray(logo).copy(); al = a[..., 3] > 40
    if al.sum() < 400: return logo
    rgb = a[..., :3].astype(np.float32) / 255.; L = (rgb * [.2126, .7152, .0722]).sum(2); lo, hi = np.percentile(L[al], (5, 95)); Ln = np.clip((L - lo) / (hi - lo + 1e-3), 0, 1)
    if float(((Ln > .5) & al).sum()) < .4 * al.sum(): return logo                      # dark-dominant logo: its lettering IS the dark part
    h, w = L.shape; k = max(5, int(min(h, w) * .07)) | 1; d = cv2.morphologyEx(((Ln < dark) & al).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k * 2 + 1, k * 2 + 1), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(d, 8); reg = np.zeros(d.shape, bool)
    for i in range(1, n):
        if stats[i, 4] > .035 * al.sum(): reg |= lab == i
    if not reg.any(): return logo
    if float(np.median(L[reg & al])) > .3: return logo                                    # round 10 (Dave the Diver): a PLATE is dark in absolute terms; the darker half of a gradient-filled logo (orange beside yellow) is only dark relative to its own brightest tones, and dropping it ate the E
    keep = ((Ln > .42) & reg & al); frac = float(keep.sum()) / max(float((reg & al).sum()), 1.)
    if not .12 < frac < .65: return logo                                                # no lettering inside it, or hardly any plate
    kf = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), .8); a[..., 3] = np.clip(a[..., 3].astype(np.float32) * np.where(reg, kf, 1.0), 0, 255).astype(np.uint8); return Image.fromarray(a, 'RGBA')

def recolor(logo, col):
    """flat one-colour logo; a multi-tone (metallic / shaded) logo keeps its light-dark structure inside the new colour, so a sword or crest does not flood into a solid blob over its lettering"""
    a = np.asarray(logo).copy()
    if logo_stats(logo)['tone_sd'] > .2:
        logo = plates(logo); a = np.asarray(logo).copy()
        if float(np.mean(col)) < 128: a = drop_glow(a); logo = Image.fromarray(a, 'RGBA')      # LT84: dark ink on a light ground: a bright glow behind the lettering would print as a grey smudge
        rgb = a[..., :3].astype(np.float32) / 255.; L = (rgb * [.2126, .7152, .0722]).sum(2); w = a[..., 3] > 40
        if w.sum() > 50:
            lo, hi = np.percentile(L[w], (8, 92)); Ln = np.clip((L - lo) / (hi - lo + 1e-3), 0, 1)[..., None]; c = np.array(col, np.float32)
            dense = logo_stats(logo)['ink'] > .45; out = c * (.6 + .4 * Ln) if float(c.mean()) > 128 else c + (255 - c) * ((.62 if dense else .22) * Ln)          # a dense stacked wordmark (DOOM / ETERNAL) flat-printed in dark ink lost its letter-shading and read as a black blob: dark ink keeps a strong light-dark range there; a[..., :3] = np.clip(out, 0, 255).astype(np.uint8); return Image.fromarray(a, 'RGBA')
    a[..., :3] = np.array(col, np.uint8); return Image.fromarray(a, 'RGBA')

def prepare(logo, bg_lum, mode='auto', accent=(214, 176, 92), cream=(240, 232, 212), ink=(18, 16, 16)):
    if mode == 'orig': return logo
    if mode in ('mono', 'accent', 'duo') and mixed(logo): return logo
    if mode == 'mono': return recolor(logo, cream if bg_lum < .5 else ink)
    if mode == 'accent': return recolor(logo, accent)
    if mode == 'duo':
        a = np.asarray(logo).copy(); t = np.linspace(0, 1, a.shape[0])[:, None, None]
        a[..., :3] = (np.array(cream) * (1 - t) + np.array(accent) * t).astype(np.uint8); return Image.fromarray(a, 'RGBA')
    if legible(logo, bg_lum, .34 if bg_lum < .6 else .46): return logo
    st = logo_stats(logo)
    if st['tone_sd'] > .16 or st['sat'] > .35:
        lifted = lift(logo, bg_lum)
        return lifted if lifted is not None else logo          #            # multi-tone / coloured logo: recolouring to one colour would erase its inner detail -> keep it, composite() adds backing
    return recolor(logo, cream if bg_lum < .5 else ink)                # auto

def has_slab(logo):
    """luminance 0..1 of the flat low-saturation tile / banner that fills >30% of the opaque pixels (None when the logo has no own ground)"""
    a = np.asarray(logo.convert('RGBA'), np.float32); op = a[..., 3] > 200
    if op.sum() < 400: return None
    rgb = a[..., :3]; q = (rgb[op] // 24).astype(np.int32); key = q[:, 0] * 100 + q[:, 1] * 10 + q[:, 2]; vals, cnt = np.unique(key, return_counts=True)
    if cnt.max() < .22 * op.sum(): return None
    kd = vals[np.argmax(cnt)]; base = rgb[op][key == kd].mean(0)
    if not ((base.max() - base.min()) / max(base.max(), 1) < .22 and cnt.max() < .85 * op.sum()): return None
    if float((a[..., 3] > 24).mean()) < .62: return None                                                                              # a tile fills most of the logo's box (lettering-only logos are sparse)
    kk = max(5, int(.15 * min(op.shape))) | 1
    if cv2.morphologyEx(op.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kk, kk))).sum() < .7 * op.sum(): return None                  # a tile is a SOLID area that survives a wide opening; lettering (even fat) is strokes
    edge = op & ~(cv2.erode(op.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=3) > 0)
    if edge.sum() < 50 or float((np.sqrt(((rgb - base) ** 2).sum(2))[edge] < 48).mean()) < .28: return None                                           # a TILE is the outermost layer; an outline logo (black letters, white keyline) has the other colour on its rim
    oth = op & (np.sqrt(((rgb - base) ** 2).sum(2)) > 60); bl = float(base @ np.array([.299, .587, .114]))
    if oth.sum() < .15 * op.sum() or abs(float(np.median(rgb[oth] @ np.array([.299, .587, .114], np.float32))) - bl) < 70: return None                 # the tile must carry lettering that contrasts with it
    return bl / 255.

GLOW_L = .80; GLOW_SPAN = .14
def drop_glow(a):
    """LT84 (Tropico 4): a logo with a bright sun / glow behind silver lettering. Darkened for a light ground by multiplying, the glow became a dark smudge. Pale, low-saturation, bright pixels fade out of the alpha instead (on a light ground they are invisible anyway); the lettering's own pale highlights stay because only the big bright mass (> 6 % of the logo) is touched."""
    rgb = a[..., :3].astype(np.float32) / 255.; L = (rgb * [.2126, .7152, .0722]).sum(2); on = a[..., 3] > 40
    if on.sum() < 400: return a
    br = on & (L > GLOW_L)
    if br.sum() < .06 * on.sum(): return a
    nb_, lab_, st_, _ = cv2.connectedComponentsWithStats(br.astype(np.uint8), 8)   # 2026-12-16 (census, NFS Heat): fade only big bright MASSES (a glow/sun behind the lettering, Tropico's 16%-of-box sun); ordinary bright GLYPHS (NFS's white capitals, <=2.7% of the box each) are the lettering itself -- fading them hollowed solid white words into outlines when lift() darkened the logo
    big_ = [i_ for i_ in range(1, nb_) if st_[i_, 4] > .04 * a.shape[0] * a.shape[1]]
    if not big_: return a
    fade_ = np.isin(lab_, big_).astype(np.float32)
    k = np.clip((L - GLOW_L) / GLOW_SPAN, 0, 1); k = cv2.GaussianBlur(k * fade_, (0, 0), 1.5); out = a.copy(); out[..., 3] = np.clip(a[..., 3].astype(np.float32) * (1 - k), 0, 255).astype(np.uint8); return out

def lift(logo, bg_lum, need=.34):
    """keep the logo's hues but push its lightness away from the background until it is legible (blend toward white on dark bg / toward black on light bg). None if it never gets there."""
    if has_slab(logo) is not None: return logo                                                            # round 9 (Disco Elysium): a logo that carries its OWN flat tile (black slab, cream letters) has its ground with it; lifting it toward white turned the slab grey and washed the letters
    a = np.asarray(plates(logo)).copy(); tgt = 255. if bg_lum < .5 else 0.                    # (a dark ornate plate behind part of the lettering would only turn into a heavy slab once the logo is pushed away from the ground)
    if bg_lum >= .5:                                             # light ground: darken by MULTIPLYING (keeps the logo's inner shading and hue; blending a pale logo toward black left Kingdom Come's a washed grey on cream)
        a = drop_glow(a)
        b = a
        for f in (.6, .42, .3, .2):
            b = a.copy(); b[..., :3] = (a[..., :3] * f).astype(np.uint8); cand = Image.fromarray(b, 'RGBA')
            if legible(cand, bg_lum, max(need, .46)) and _tail_ok(cand, bg_lum): break          # 2026-12-15 (census): mean contrast alone left the lightest word at the ground tone (NFS's capitals); keep darkening until the light tail clears too
        return Image.fromarray(b, 'RGBA')
    for k in (.35, .5, .65, .8):
        b = a.copy(); b[..., :3] = (a[..., :3] * (1 - k) + tgt * k).astype(np.uint8); cand = Image.fromarray(b, 'RGBA')
        if legible(cand, bg_lum, need) and _tail_ok(cand, bg_lum): return cand
    return None

TITLE_WORDS = 0                                       # set per render by the engine: words in the game's own name (before a colon / dash)

def headline(logo):
    """round 12 (owner, Cuphead): a lockup whose BIG title carries a much smaller subtitle / tagline beneath (or above) it is sized by the whole block, so the title prints tiny. The main band alone (rows separated by an empty gap, at least 1.6x the height of any other band) is returned, cropped; None when there is no such split. Used wherever a logo is height-limited."""
    if TITLE_WORDS != 1: return None                                                                  # only a ONE-word name can lose its second line (Dave THE DIVER / Outer WILDS keep theirs)
    a = np.asarray(logo.convert('RGBA').split()[3], np.float32) / 255.; h, w = a.shape
    if h < 40 or w < 60: return None
    prof = (a > .35).mean(1); on = prof > .012; bands = []; y = 0
    while y < h:
        if on[y]:
            y1 = y
            while y1 < h and on[y1]: y1 += 1
            bands.append([y, y1]); y = y1
        else: y += 1
    mg = []                                                       # bands closer than 3 px are one (an i-dot, a tilted baseline)
    for b in bands:
        if mg and b[0] - mg[-1][1] < 4: mg[-1][1] = b[1]
        else: mg.append(b)
    mg = [b for b in mg if b[1] - b[0] >= 5]
    if len(mg) < 2: return None
    hs = [b[1] - b[0] for b in mg]; ar = [float(a[b[0]:b[1]].sum()) for b in mg]; i = int(np.argmax(ar)); others = [x for j, x in enumerate(ar) if j != i]                      # the main band is the one carrying the most INK (a thin subtitle can be as tall as the title it sits under)
    if ar[i] < 1.8 * max(others) or hs[i] < .3 * h: return None
    y0, y1 = max(mg[i][0] - 2, 0), min(mg[i][1] + 2, h); sub = logo.crop((0, y0, w, y1)); bb = sub.split()[3].point(lambda v: 255 if v > 24 else 0).getbbox()
    return sub.crop((bb[0], 0, bb[2], sub.height)) if bb else None

def fit_head(logo, w, h):
    """LG.fit, but a height-limited lockup with a small subtitle is cut to its headline first when that prints clearly larger"""
    plain = fit(logo, w, h)
    if logo.width / logo.height >= w / h * .85: return plain
    hl = headline(logo)
    if hl is None: return plain
    big = fit(hl, w, h); return big if big.width >= 1.5 * plain.width else plain

def fit(logo, w, h, allow_up=True):
    s = min(w / logo.width, h / logo.height)
    if not allow_up: s = min(s, 1.)
    return logo.resize((max(1, round(logo.width * s)), max(1, round(logo.height * s))), Image.LANCZOS)

def _cluster_parts(logo):
    """2026-12-15 (owner, NFS Heat on frostlabel): a stacked lockup whose rows OVERLAP (the script 'Heat' over the capitals 'NFS') has no clear row and no sharp jump for stack_line to cut at, so the logo stayed upright and horizontal on the spine. Break it apart by whole glyphs instead: 2-means on connected-component centroids (y, area-weighted), each cluster cropped from its own glyphs only (nothing is sliced through), top cluster first -- the same break-apart stack_line does by rows when a gap exists (State of Decay 2's spine). None unless the clusters are clearly two rows."""
    a = np.asarray(logo.split()[3], np.float32) / 255; h, w = a.shape
    n_, lab_, st_, cent_ = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8), 8)
    if n_ < 3: return None
    areas_ = st_[1:, 4].astype(np.float64); cents_ = cent_[1:, 1]
    if areas_.sum() < 100: return None
    o_ = np.argsort(cents_); cw_ = np.cumsum(areas_[o_]); cw_ = cw_ / cw_[-1]; c0_, c1_ = float(cents_[o_][np.searchsorted(cw_, .1)]), float(cents_[o_][np.searchsorted(cw_, .9)])   # 2026-12-16 (census): .25/.75 quartiles can land on the SAME centroid when one big component (a mic, a frame) carries >50% of the ink, leaving nothing to cluster; .1/.9 seeds span the glyphs
    if c1_ - c0_ < .1 * h: return None
    top_ = None
    for _ in range(30):
        top_ = np.abs(cents_ - c0_) <= np.abs(cents_ - c1_)
        if not top_.any() or top_.all(): return None
        nc0_ = float((cents_[top_] * areas_[top_]).sum() / areas_[top_].sum()); nc1_ = float((cents_[~top_] * areas_[~top_]).sum() / areas_[~top_].sum())
        if abs(nc0_ - c0_) < .5 and abs(nc1_ - c1_) < .5: c0_, c1_ = nc0_, nc1_; break
        c0_, c1_ = nc0_, nc1_
    if abs(c1_ - c0_) < .28 * h or not (.12 <= float(areas_[top_].sum() / areas_.sum()) <= .88): return None
    arr_ = np.asarray(logo.convert('RGBA')); parts_, boxes_ = [], []
    for sel_ in (top_, ~top_):
        m_ = np.isin(lab_, np.where(sel_)[0] + 1); ys_, xs_ = np.where(m_)
        if len(ys_) == 0 or (ys_.max() - ys_.min() + 1) < .22 * h or (xs_.max() - xs_.min() + 1) < .35 * w: return None
        p_ = arr_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1].copy(); p_[~m_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]] = (0, 0, 0, 0)
        parts_.append(Image.fromarray(p_, 'RGBA')); boxes_.append((int(ys_.min()), int(ys_.max() + 1)))
    if max(0, min(boxes_[0][1], boxes_[1][1]) - max(boxes_[0][0], boxes_[1][0])) > .55 * min(q.height for q in parts_): return None
    return parts_

def _cut_parts(logo, cut):
    """2026-12-15 (census): split a logo at row `cut` by WHOLE glyphs -- each connected component goes to the side its centroid sits on, each part cropped from its own glyphs only. Rectangle crops slice every glyph crossing the cut: Argo's emblem arc became a stray crescent column, BPM's diamond frame broke into loose strokes, This War of Mine's W lost its feet."""
    arr_ = np.asarray(logo.convert('RGBA')); m8_ = (arr_[..., 3] > 128).astype(np.uint8)
    n_, lab_, _, cent_ = cv2.connectedComponentsWithStats(m8_, 8)
    if n_ < 2: return None
    cy_ = cent_[1:, 1]; parts_ = []
    for sel_ in (cy_ < cut, cy_ >= cut):
        m_ = np.isin(lab_, np.where(sel_)[0] + 1); ys_, xs_ = np.where(m_)
        if len(ys_) == 0: return None
        p_ = arr_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1].copy(); p_[~m_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]] = (0, 0, 0, 0)
        parts_.append(Image.fromarray(p_, 'RGBA'))
    return parts_

def _stack_finish(parts, h):
    if len(parts) >= 3:
        widest_ = max(q.width for q in parts)
        fragments_ = {i_ for i_, q in enumerate(parts) if q.width < .45 * widest_ and q.height < .25 * h}
        kept_ = [q for i_, q in enumerate(parts) if i_ not in fragments_]
        if fragments_ and len(kept_) >= 2 and all(q.width >= .6 * widest_ and q.height >= .25 * h for q in kept_):
            parts = kept_     # 2026-12-16 (owner feedback, BPM): discard a narrow orphan frame arc, not the whole stack; keeping BPM + tagline separate restores the long readable title while avoiding the stray chevron column
    if min(q.width for q in parts) < .45 * max(q.width for q in parts) and min(q.height for q in parts) < .25 * h: return None   # a single narrow/short part is an unsafe split; BPM's 3-part arc is handled above
    Hmax_ = max(q.height for q in parts)
    def _blobby(q):
        """2026-12-16 (owner decision, census round 2): an accessory row that cannot print legibly at spine size is DROPPED from the spine stack (it still shows on the front cover) instead of printing as a dark blob -- STALKER's solid ENHANCED EDITION slab (fill .95, 1 component), Hunt's light 1896 smudge box (domlum .84 over 49 fragments) and its 2.3px-stroke SHOWDOWN stencil. Controls stay: SoD2's JUGGERNAUT slab (fill .71, letters knocked out), NFS's Heat script (3 components) and DELUXE line (4.1px stroke), STALKER's SHADOW line (3.0px stroke, fill .28)"""
        if q.height >= .55 * Hmax_: return False
        if q.width >= max(r.width for r in parts): return False   # 2026-12-16 (census sweep): a title row spans the full logo width (Approximately Up's title text, Starship Troopers' top line) even when a tall emblem/second line makes it short -- only narrower-than-widest accessory rows may drop
        a_ = np.asarray(q.convert('RGBA'), np.float32); m_ = a_[..., 3] > 128
        if not m_.any(): return False
        fill_ = float(m_.mean())
        if any(r is not q and .75 <= r.width / q.width <= 1.33 and .5 * q.height <= r.height <= 2 * q.height for r in parts): return False   # 2026-12-16 (census sweep): a similar-sized sibling line kept beside it means the pair are title lines (OPERATION/HARSH DOORSTOP, PARAGON/THE OVERPRIME), not accessory + title -- never drop one of a pair
        if fill_ > .8: return True
        lum_ = (a_[..., :3] * np.array([.2126, .7152, .0722], np.float32)).sum(2)
        dist_ = cv2.distanceTransform(m_.astype(np.uint8), cv2.DIST_L2, 5); stroke_ = 2 * float(dist_[m_].mean())
        if float(lum_[m_].mean()) / 255 > .65 and fill_ > .4 and stroke_ > 8 and cv2.connectedComponentsWithStats(m_.astype(np.uint8), 8)[0] - 1 >= 20: return True   # stroke > 8: a smudge SLAB (1896, 11.6px), not distressed title TEXT (OPERATION, 5.4px)
        if q.height < .15 * Hmax_ and fill_ < .25 and stroke_ < 2.8: return True
        return False
    kept_ = [q for q in parts if not _blobby(q)]
    if kept_ and len(kept_) < len(parts): parts = kept_
    H0_ = max(q.height for q in parts); norm_ = []                                                                                                                        # 2026-12-15 (census): a small subtitle part (STALKER's ENHANCED EDITION, ~14% of the line height) printed at source-relative size is an unreadable blob once fit_spine scales the line to the spine; lift every part to at least 45% of the tallest (capped at 2.5x) so each column carries legible letters -- but ONLY while the line stays thickness-limited (aspect <= 6, the spine slot is ~5.7x): on a length-limited line the extra width just shrinks everything (Hunt fell 91->67px thick, STALKER to 37px), so those keep source-relative heights
    for q in parts:
        if q.height < .45 * H0_:
            s_ = min(.45 * H0_ / q.height, 2.5); norm_.append(q.resize((max(1, round(q.width * s_)), max(1, round(q.height * s_))), Image.LANCZOS))
        else: norm_.append(q)
    if sum(q.width for q in norm_) <= 6. * H0_: parts = norm_
    gap = int(.07 * max(q.height for q in parts)); H_ = max(q.height for q in parts); out = Image.new('RGBA', (sum(q.width for q in parts) + gap * (len(parts) - 1), H_), (0, 0, 0, 0)); x = 0
    for q in parts: out.alpha_composite(q, (x, (H_ - q.height) // 2)); x += q.width + gap
    return out

def _gap_parts(part):
    """2026-12-15 (owner, logo-separation census): one part of a stack_line break-apart may itself carry two rows (Hunt's SHOWDOWN over its boxed 1896, Stalker's title over SHADOW OF CHERNOBYL): split it too when it has its own CLEAR gap (same test + glyph-through guard as stack_line's clear path), so a 3-row lockup prints as 3 spine columns instead of one crammed part. None when no clean split."""
    a = np.asarray(part.split()[3], np.float32) / 255; h, w = a.shape
    if h < 48: return None
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same'); lo, hi = int(.3 * h), int(.7 * h); cut = lo + int(np.argmin(prof[lo:hi]))
    if cut < .22 * h or h - cut < .22 * h: return None
    up, dn = prof[:max(cut - 4, 1)].mean(), prof[cut + 4:].mean() if cut + 4 < h else 0.
    if min(up, dn) < .05 or prof[cut] > .62 * min(up, dn): return None
    n_, lab_, st_, _ = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8), 8)
    for i_ in range(1, n_):
        if st_[i_, 4] >= .01 * h * w and min(cut - st_[i_, 1], st_[i_, 1] + st_[i_, 3] - cut) > .25 * h: return None
    subs_ = _cut_parts(part, cut)                                                                             # whole glyphs, not rectangle slices (see _cut_parts)
    if subs_ is None or min(q.width for q in subs_) < .6 * w: return None                                   # 2026-12-16 (census, BPM): a split whose upper piece is a narrow frame arc (59% of the part width) prints as a stray chevron column; real row splits (Hunt's SHOWDOWN/1896, STALKER's edition line) keep both rows near the part's width
    return subs_

def _finish(parts, h):
    """_stack_finish after expanding any part that itself splits cleanly (3-4 row lockups), at most 4 columns on the spine"""
    out = []
    for i_, q in enumerate(parts):
        gp = _gap_parts(q)
        if gp and len(out) + 2 + (len(parts) - i_ - 1) <= 4: out += gp
        else: out.append(q)
    return _stack_finish(out, h)

def _boxes_at(logo, cut):
    """source-space (y0,y1,x0,x1) boxes of the two _cut_parts sides at `cut` (same centroid assignment)"""
    arr_ = np.asarray(logo.convert('RGBA')); m8_ = (arr_[..., 3] > 128).astype(np.uint8)
    n_, lab_, _, cent_ = cv2.connectedComponentsWithStats(m8_, 8)
    if n_ < 2: return None
    out_ = []
    for sel_ in (cent_[1:, 1] < cut, cent_[1:, 1] >= cut):
        m_ = np.isin(lab_, np.where(sel_)[0] + 1); ys_, xs_ = np.where(m_)
        if len(ys_) == 0: return None
        out_.append((int(ys_.min()), int(ys_.max()) + 1, int(xs_.min()), int(xs_.max()) + 1))
    return out_

def _nested_frag(boxes_, parts_):
    """True when one part is a frame/emblem fragment nested inside the other's span: its source box sits within the other's x-range, the boxes still overlap in y, and it is much narrower -- the diamond frame's top arc after a jump cut (BPM, census 2026-12-16) prints as a stray chevron, while a real emblem over a wordmark (Celeste) has no y-overlap with the wordmark box"""
    (y0a, y1a, x0a, x1a), (y0b, y1b, x0b, x1b) = boxes_
    if max(0, min(y1a, y1b) - max(y0a, y0b)) == 0: return False
    for (x0i, x1i, wi), (x0o, x1o, wo) in (((x0a, x1a, parts_[0].width), (x0b, x1b, parts_[1].width)), ((x0b, x1b, parts_[1].width), (x0a, x1a, parts_[0].width))):
        if x0i >= x0o - 2 and x1i <= x1o + 2 and wi < .75 * wo: return True
    return False

def _wide_trials(logo, prof, h):
    """2026-12-16 (census): last-resort break-apart for lockups the middle-band gap/jump cuts reject -- every other path has already failed, so a logo that turns whole as a tiny stub gets candidate cuts at the sparsest row of each height third (outside the .3-.7 band: GTA's ENHANCED line, BPM's frame/tagline boundary, Comedy Night's row boundary). Component-assigned parts must not interleave (source boxes overlapping more than half the smaller part = glyphs of both rows on both sides), must not be slivers (a short full-width line like ENHANCED is allowed), and must not be a nested frame fragment. A rectangle slice is normally reserved for a near-empty row (prof <= .12); a moderately sparse row (<=.22) is only sliced when a substantial connected mark visibly bridges the cut in the middle band (Comedy Night's mic stand; Soundscape's denser ring stays whole)."""
    w = logo.width; cuts_ = []
    for zlo, zhi in ((.12, .45), (.45, .7), (.7, .88)):
        lo_, hi_ = int(zlo * h), max(int(zhi * h), int(zlo * h) + 1); c_ = lo_ + int(np.argmin(prof[lo_:hi_]))
        if all(abs(c_ - q) > 4 for q in cuts_): cuts_.append(c_)
    cuts_.sort(key=lambda c_: prof[c_])
    for c_ in cuts_:
        parts_ = _cut_parts(logo, c_); boxes_ = _boxes_at(logo, c_)
        if parts_ is None or boxes_ is None: continue
        hs_ = [q.height for q in parts_]
        if min(hs_) < .15 * h and not (min(hs_) >= .04 * h and min(q.width for q in parts_) >= .8 * max(q.width for q in parts_)): continue
        if max(0, min(boxes_[0][1], boxes_[1][1]) - max(boxes_[0][0], boxes_[1][0])) > .5 * min(hs_): continue
        if _nested_frag(boxes_, parts_): continue
        fin_ = _finish(parts_, h)
        if fin_ is not None: return fin_
    for c_ in cuts_:
        parts_ = _connected_slice_parts(logo, c_, prof[c_])
        if parts_ is None: continue
        fin_ = _finish(parts_, h)
        if fin_ is not None: return fin_
    return None

def _connected_slice_parts(logo, cut, density):
    """A conservative final slice for a thin visual connector spanning separate rows (owner 2026-12-16: Comedy Night's mic stand may sever; Soundscape's dense ring must stay whole). Moderate-density cuts are accepted only in the middle band and only when a substantial connected mark really crosses the cut; the older near-empty-row path remains available anywhere."""
    h, w = logo.height, logo.width
    if density > .22: return None
    if density > .12 and not (.42 * h <= cut <= .70 * h): return None
    arr_ = np.asarray(logo.convert('RGBA')); m_ = (arr_[..., 3] > 128).astype(np.uint8)
    if density > .12:
        n_, _, st_, _ = cv2.connectedComponentsWithStats(m_, 8)
        bridge_ = any(st_[i_, 4] >= .01 * h * w and st_[i_, 1] + .12 * h < cut and st_[i_, 1] + st_[i_, 3] > cut + .12 * h for i_ in range(1, n_))
        if not bridge_: return None
    parts_ = []
    for box_ in ((0, 0, w, cut), (0, cut, w, h)):
        p_ = logo.crop(box_); bb_ = p_.split()[3].point(lambda v_: 255 if v_ > 24 else 0).getbbox()
        if bb_ is None: return None
        parts_.append(p_.crop(bb_))
    min_h_ = .25 * h if density > .12 else .15 * h
    if min(q.height for q in parts_) < min_h_: return None
    return parts_


def _cluster_or_wide(logo, prof, h):
    cp_ = _cluster_parts(logo)
    if cp_ is not None:
        fin_ = _finish(cp_, h)
        if fin_ is not None: return fin_
    return _wide_trials(logo, prof, h)

def stack_line(logo):
    """round 7 (owner, Doom Eternal): a STACKED logo (DOOM over an ETERNAL banner) re-laid as ONE line, the two rows side by side, so it can run down the spine like every other title. The cut is the sparsest pixel row in the middle band of the logo; None when there is no clear
    gap (a single script word like Palia: no cut, it is turned whole instead)"""
    a = np.asarray(logo.split()[3], np.float32) / 255; h, w = a.shape
    if h < 60: return None
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same'); lo, hi = int(.3 * h), int(.7 * h); cut = lo + int(np.argmin(prof[lo:hi]))
    up, dn = prof[:max(cut - 4, 1)].mean(), prof[cut + 4:].mean() if cut + 4 < h else 0.
    clear = not (min(up, dn) < .05 or prof[cut] > .62 * min(up, dn))
    if not clear:                                                                                    # round 9: an EMBLEM sitting on / touching its wordmark (Celeste's mountain over CELESTE) has no empty row, but the wordmark starts at a sharp jump in row ink and the emblem above it is narrower
        lo2, hi2 = int(.3 * h), int(.75 * h); jump = np.array([prof[min(i + 6, h - 1)] - prof[max(i - 6, 0)] for i in range(h)]); cut = lo2 + int(np.argmax(jump[lo2:hi2]))
        if jump[cut] < .14: return _cluster_or_wide(logo, prof, h)    # 2026-12-15 (owner, NFS Heat): no jump = overlapping rows; break apart by glyph clusters (see _cluster_parts), then wider-band cuts (2026-12-16)
        bw_ = []
        for bx in ((0, 0, w, cut), (0, cut, w, h)):
            bb_ = logo.crop(bx).split()[3].point(lambda v: 255 if v > 24 else 0).getbbox(); bw_.append((bb_[2] - bb_[0]) if bb_ else 0)
        thru_ = False; m_ = (a > .5).astype(np.uint8); n2_, lab2_, st2_, _ = cv2.connectedComponentsWithStats(m_, 8)   # 2026-12-15 (census): the jump cut must not slice through an emblem either (Soundscape's ring, GTA's script mass): a big component crossing the cut by > .18h keeps the logo whole
        for i_ in range(1, n2_):
            if st2_[i_, 4] >= .01 * h * w and min(cut - st2_[i_, 1], st2_[i_, 1] + st2_[i_, 3] - cut) > .18 * h: thru_ = True; break
        if thru_ or min(bw_) < 1 or bw_[0] / bw_[1] > (.66 if jump[cut] < .2 else 1.02) or cut < .25 * h or h - cut < .25 * h: return _cluster_or_wide(logo, prof, h)    # a STRONG jump (>= .2) may separate parts of similar width (Argo's emblem over its wordmark, census 2026-12-15); a weak one still needs the emblem clearly narrower (Celeste); the wider-band trials (2026-12-16) catch GTA's ENHANCED/script mass here
    n_ = 0
    if clear: m_ = (a > .5).astype(np.uint8); n_, lab_, st_, _ = cv2.connectedComponentsWithStats(m_, 8)                                    # round 10 (Katana Zero): never cut THROUGH a letter. A big connected shape that runs well above AND below the cut is a glyph with a notch in it (ZERO), not two stacked words
    for i_ in range(1, n_):
        if st_[i_, 4] >= .01 * h * w and min(cut - st_[i_, 1], st_[i_, 1] + st_[i_, 3] - cut) > .25 * h: return _cluster_or_wide(logo, prof, h)   # 2026-12-16 (census): a glyph through the clear cut used to stub the logo whole; whole-glyph assignment at a wider-band cut (or a near-empty-row slice) may still separate its rows cleanly
    parts_ = _cut_parts(logo, cut)
    if parts_ is None: return None
    if not clear and min(q.height for q in parts_) < .18 * h: return _cluster_or_wide(logo, prof, h)          # 2026-12-15 (census, BPM): a jump cut that leaves only a sliver above it (the diamond frame's top arc) is not a row: keep the logo whole instead of printing the sliver as a stray column
    if not clear:
        bx_ = _boxes_at(logo, cut)
        if bx_ is not None and _nested_frag(bx_, parts_): return _cluster_or_wide(logo, prof, h)              # 2026-12-16 (census, BPM): the jump cut through a frame leaves its top arc as a nested fragment part; the wider-band trials cut below the whole frame instead
    return _finish(parts_, h)

def fit_spine(logo, length, thick, force_rot=False):
    """returns (image, rotated?). Rotated 90deg CW (title reads top->bottom) unless the upright logo comes out clearly larger (square logos). A stacked logo (aspect < 1.9) is re-laid as one line when it has a clear row gap (Doom Eternal), else turned whole when it is clearly wider than tall (Palia); only a near-square one stays upright. force_rot (frostlabel, owner 2026-12-15): the spine logo is the spine's title, so it always runs down the spine, even a near-square lockup stack_line could not break apart."""
    if logo.width / logo.height < 1.9:
        ln = stack_line(logo)
        if ln is not None: logo = ln
    elif logo.width / logo.height < 2.7:
        hl = headline(logo)                                                                                  # round 12 (Cuphead): the big title without its small subtitle runs down the spine at full size
        if hl is not None and hl.width / hl.height >= 2.4: logo = hl
        else:
            ln = stack_line(logo)                                                                            # 2026-12-15 (census, Dying Light 2): a 3-row lockup just over the 1.9 line (headline needs a 1-word name) still breaks apart into columns instead of turning whole -- but only when the columns print nearly full-thick (Skyrim's turned-whole 91px letters beat a length-limited 59px stack)
            if ln is not None and ln.width / ln.height >= 1.9 and ln.height * min(length / ln.width, thick / ln.height) >= .8 * thick: logo = ln
    s_rot = min(length / logo.width, thick / logo.height); s_up = min(thick / logo.width, length / logo.height)
    if logo.width / logo.height >= 1.25 or force_rot:
        im = logo.resize((max(1, round(logo.width * s_rot)), max(1, round(logo.height * s_rot))), Image.LANCZOS).rotate(-90, expand=True); return im, True
    return logo.resize((max(1, round(logo.width * s_up)), max(1, round(logo.height * s_up))), Image.LANCZOS), False

def composite(canvas, logo, cx, cy, shadow=.55, blur=4, off=(2, 3), outline=0, outline_col=(0, 0, 0)):
    """paste RGBA `logo` centred at (cx,cy) on an RGB canvas with soft shadow and optional hard outline (px)."""
    x, y = int(cx - logo.width / 2), int(cy - logo.height / 2); a = logo.split()[3]
    if shadow:
        pad = blur * 3 + 4; sh = Image.new('L', (logo.width + pad * 2, logo.height + pad * 2), 0); sh.paste(a, (pad, pad)); sh = sh.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * shadow))
        canvas.paste(Image.new('RGB', sh.size, (0, 0, 0)), (x - pad + off[0], y - pad + off[1]), sh)
    if outline:
        pad = outline + 2; m = Image.new('L', (logo.width + pad * 2, logo.height + pad * 2), 0); m.paste(a, (pad, pad)); m = m.filter(ImageFilter.MaxFilter(outline * 2 + 1))
        canvas.paste(Image.new('RGB', m.size, outline_col), (x - pad, y - pad), m)
    canvas.paste(logo.convert('RGB'), (x, y), a)

def bg_luminance(canvas, box):
    """mean luminance 0..1 of the canvas region box=(x0,y0,x1,y1)"""
    c = np.asarray(canvas.crop(box).convert('L'), np.float32); return float(c.mean() / 255.) if c.size else .5

def bg_color(canvas, box):
    """mean RGB of the canvas region box=(x0,y0,x1,y1)"""
    c = np.asarray(canvas.crop(box).convert('RGB'), np.float32); return tuple(c.reshape(-1, 3).mean(0)) if c.size else (128., 128., 128.)

def spine_ready(sl, bg_lum, col, mode=None, accent=(214, 176, 92), ground=None, tail=.3):
    """logo on a flat spine colour: single-tone logos become `col`; multi-tone / sticker-style logos (inner detail would turn into a blob) keep their own colours, lifted if needed"""
    if mode and mode not in ('auto',): return prepare(sl, bg_lum, mode, accent)
    if bimodal(sl): return sl                                                                          # round 12 (Undertale): white letters WITH a black outline carry their own contrast on any ground; darkening them for a light spine made grey letters inside a black outline (no contrast at all)
    st = logo_stats(sl)
    if st['sat'] > .33 and st['ink'] > .12:
        if legible(sl, bg_lum, .24) and _tail_ok(sl, bg_lum): return sl                          # 2026-12-15 (census, NFS Heat): mean contrast passed by .004 while the white capitals sat AT the cream ground tone; the light tail must clear as well
        if st['sat'] > .5 and ground is not None and near_ground(sl, ground): return plated(sl, bg_lum)                          # round 12 (Cyberpunk): a strongly coloured logo on a ground of its own colour keeps its brand colour on its own plate; darkening it to black turned its thin strokes and baked shadow into one smear
        return hue_lift(sl, bg_lum, .24, tail=tail) or sl # preserve each pixel's hue/saturation while moving VALUE for contrast; blending toward white/black washed metallic logos into pastel / near-monochrome, then the halo pass could flip them to the opposite extreme
    if st['ink'] < .2 and st['sat'] <= .33 and not mixed(sl): return recolor(sl, col)                    # hair-thin strokes in a muted colour wash out on a flat spine: print them in the spine's type colour (tonal detail kept)
    if mixed(sl):
        if bg_lum >= .55 and light_bodied(sl): return plated(sl, bg_lum)                                          # round 12 (Undertale): a white outlined logo on a cream spine was a cream slab (its fill IS the ground); it keeps its look on a dark plate
        return slab_contrast(sl)                                                           # lifting toward white would wash the coloured tile out too (round 9: a grey slab behind cream letters is pushed dark so the letters read)
    slab_ = has_slab(sl)
    if bg_lum >= .55 and light_bodied(sl) and st['sat'] <= .33 and not (slab_ is not None and slab_ < .75): return recolor(sl, col)       # neutral light logos only: a COLOURED light logo (NFS's pink script) keeps its hue through the lift below (tail-strengthened), it is not flattened to ink       # 2026-12-15 (census, Dead Frontier 2): a white-filled logo on a cream spine went through lift()->plates(), which eroded its dark outline and printed hollow ghosts; in the spine ink (recolor keeps the light-dark shading) it prints solid. Bimodal white-in-black-outline logos already returned above; a logo on its own mid/dark slab (slab lum < .75 -- a LIGHT dominant colour is the lettering itself, not a slab) keeps its own ground
    if st['tone_sd'] > .27 or (st['ink'] > .6 and st['tone_sd'] > .18): return sl if legible(sl, bg_lum, .42) else (lift(sl, bg_lum, .42) or recolor(sl, col))                  # thin metallic / grey logos (Kingdom Come, Hitman) need real contrast, not the bare minimum
    return recolor(sl, col)


PLATES = [0]                                   # counts plates made, so a caller can tell the logo it got back sits on one

def plated(sl, bg_lum, pad=8):
    """round 12 (Cyberpunk): a strongly coloured logo on a ground of its own colour (yellow on a yellow spine) disappears and leaves only its baked black shadow as a smear. It keeps its brand colours on a small near-black (or cream, on a dark ground) plate that is its own ground."""
    PLATES[0] += 1; sl = sl.convert('RGBA'); w, h = sl.width + pad * 2, sl.height + pad * 2; k = 4; pl = Image.new('L', (w * k, h * k), 0); ImageDraw.Draw(pl).rounded_rectangle([0, 0, w * k - 1, h * k - 1], 7 * k, fill=255); pl = pl.resize((w, h), Image.LANCZOS)
    out = Image.new('RGBA', (w, h), (22, 20, 18, 0) if bg_lum >= .5 else (242, 236, 220, 0)); out.putalpha(pl); out.alpha_composite(sl, (pad, pad)); return out

def bimodal(sl):
    """True when the opaque pixels are mostly two extremes: a light fill (>25 %) and a dark outline (>15 %), nothing coloured (Undertale's white pixel letters in black)"""
    a = np.asarray(sl.convert('RGBA'), np.float32); op = a[..., 3] > 200
    if op.sum() < 300: return False
    rgb = a[..., :3][op]; l = rgb @ np.array([.299, .587, .114], np.float32); sat = (rgb.max(1) - rgb.min(1)) / np.maximum(rgb.max(1), 1)
    return bool((l > 200).mean() > .25 and (l < 60).mean() > .15 and float((sat > .3).mean()) < .12)

def light_bodied(sl):
    """True when most of the opaque pixels are light (a white / cream fill, whatever outline it has)"""
    a = np.asarray(sl.convert('RGBA'), np.float32); op = a[..., 3] > 200
    return bool(op.sum() > 300 and float(((a[..., :3] @ np.array([.299, .587, .114], np.float32) > 185) & op).sum() / op.sum()) > .4)

def near_ground(sl, ground_rgb, tol=110):
    """True when the logo's chromatic body colour lies within `tol` (RGB distance) of the ground colour"""
    a = np.asarray(sl.convert('RGBA'), np.float32); rgb = a[..., :3]; mx, mn = rgb.max(2), rgb.min(2); body = (a[..., 3] > 200) & ((mx - mn) / np.maximum(mx, 1) > .4) & (mx > 90)
    if body.sum() < 30: return False
    return float(np.sqrt(((rgb[body].mean(0) - np.asarray(ground_rgb, np.float32)) ** 2).sum())) < tol

def slab_contrast(sl):
    """round 9 (Disco Elysium): a logo printed on its own flat SLAB (a mid-grey tile behind cream letters) reads washed out on the spine. When one low-saturation colour fills >30% of the opaque pixels and the other ink sits close to it in tone, the slab is moved to near-black (or near-white under dark letters), texture kept; letters and accents are untouched"""
    a = np.asarray(sl.convert('RGBA'), np.float32); op = a[..., 3] > 200
    if op.sum() < 400: return sl
    rgb = a[..., :3]; q = (rgb[op] // 24).astype(np.int32); key = q[:, 0] * 100 + q[:, 1] * 10 + q[:, 2]; vals, cnt = np.unique(key, return_counts=True); k = vals[np.argmax(cnt)]
    if cnt.max() < .3 * op.sum(): return sl
    base = rgb[op][key == k].mean(0); mx, mn = base.max(), base.min()
    if (mx - mn) / max(mx, 1) > .22: return sl
    lum = lambda c: c @ np.array([.299, .587, .114], np.float32)
    d = np.sqrt(((rgb - base) ** 2).sum(2)); slab = op & (d < 42); other = op & ~slab
    if other.sum() < .04 * op.sum(): return sl
    lo, lb = float(np.median(lum(rgb[other]))), float(lum(base))
    if abs(lo - lb) > 150: return sl                                                                   # already contrasty
    tgt = 28. if lo > lb else 226.; g = lum(rgb)[..., None]; tex = (g - lb) * .5; new = np.clip(np.where(lo > lb, tgt + tex, tgt + tex)[..., :1] * np.ones(3) * (rgb / np.maximum(g, 1)) ** .15, 0, 255)
    w = np.clip(1 - (d - 30) / 24, 0, 1)[..., None] * slab[..., None]; a[..., :3] = rgb * (1 - w) + new * w
    return Image.fromarray(a.astype(np.uint8), 'RGBA')

def crisp(sl):
    """a logo asset that carries a soft glow / scan-line shadow in its alpha (CoD's lime glow, Kingdom Come, Ori) prints as a foggy smudge on a flat spine: harden the alpha so only the glyphs stay. Returns sl unchanged when the alpha is already crisp"""
    import numpy as np
    from PIL import Image
    a = np.asarray(sl.convert('RGBA'), np.float32)[..., 3] / 255.; hard = float((a > .5).sum())
    if hard < 30 or float(((a > .06) & (a <= .5)).sum()) / hard < .45: return sl
    t = np.clip((a - .62) / .22, 0, 1); t = t * t * (3 - 2 * t); r, g, b, _ = sl.convert('RGBA').split()
    return Image.merge('RGBA', (r, g, b, Image.fromarray((t * 255).astype(np.uint8))))
