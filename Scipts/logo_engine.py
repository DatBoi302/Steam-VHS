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
from PIL import Image, ImageFilter

def _rgba(im):
    if isinstance(im, (str, bytes)) or hasattr(im, 'read'): im = Image.open(im)
    return im.convert('RGBA')

def load_logo(src, min_w=40, alpha_floor=16):
    try: im = _rgba(src)
    except Exception: return None
    a = np.asarray(im)[..., 3]
    if a.min() > 240 and (a > 240).mean() > .98: return None                 # an opaque picture, not a logo
    ys, xs = np.nonzero(a > alpha_floor)
    if len(xs) < 50: return None
    arr = np.asarray(im).copy(); arr[..., 3] = np.clip((arr[..., 3].astype(np.float32) - 36) * (255. / (255 - 36)), 0, 255).astype(np.uint8)     # drop glow / faint halo: recolouring would turn it into a solid blob
    im = Image.fromarray(arr, 'RGBA'); ys, xs = np.nonzero(arr[..., 3] > alpha_floor)
    if len(xs) < 50: return None
    im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    if im.width < min_w or im.height < 8: return None
    return im

def logo_stats(logo):
    a = np.asarray(logo, np.float32); w = a[..., 3:4] / 255.; tw = float(w.sum()) + 1e-6
    rgb = a[..., :3] / 255.; lum = float(((rgb * [.2126, .7152, .0722]).sum(2, keepdims=True) * w).sum() / tw)
    mx, mn = rgb.max(2, keepdims=True), rgb.min(2, keepdims=True); sat = float((((mx - mn) / (mx + 1e-6)) * w).sum() / tw)
    l2 = (rgb * [.2126, .7152, .0722]).sum(2, keepdims=True); sd = float(np.sqrt((((l2 - lum) ** 2) * w).sum() / tw))
    return dict(lum=lum, sat=sat, aspect=logo.width / logo.height, ink=float(w.mean()), tone_sd=sd)

def mixed(logo):
    """a sticker-style multi-colour logo (a saturated coloured box / badge inside an otherwise neutral dense wordmark, e.g. the LEGO tile in LEGO STAR WARS): recolouring it to one tone floods the box into a solid block, so it must keep its own colours"""
    a = np.asarray(logo, np.float32); w = a[..., 3] / 255.; tw = float(w.sum()) + 1e-6; rgb = a[..., :3] / 255.; mx, mn = rgb.max(2), rgb.min(2); sat = (mx - mn) / (mx + 1e-6)
    pop = float((((sat > .55) & (mx > .35)) * w).sum() / tw); st = logo_stats(logo); return .08 < pop < .6 and st['ink'] > .6 and st['tone_sd'] > .25

def legible(logo, bg_lum, need=.34):
    st = logo_stats(logo); return abs(st['lum'] - bg_lum) >= need or (st['sat'] > .55 and abs(st['lum'] - bg_lum) >= .22)

def recolor(logo, col):
    """flat one-colour logo; a multi-tone (metallic / shaded) logo keeps its light-dark structure inside the new colour, so a sword or crest does not flood into a solid blob over its lettering"""
    a = np.asarray(logo).copy()
    if logo_stats(logo)['tone_sd'] > .2:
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

def lift(logo, bg_lum, need=.34):
    """keep the logo's hues but push its lightness away from the background until it is legible (blend toward white on dark bg / toward black on light bg). None if it never gets there."""
    a = np.asarray(logo).copy(); tgt = 255. if bg_lum < .5 else 0.
    if bg_lum >= .5:                                             # light ground: darken by MULTIPLYING (keeps the logo's inner shading and hue; blending a pale logo toward black left Kingdom Come's a washed grey on cream)
        b = a
        for f in (.6, .42, .3, .2):
            b = a.copy(); b[..., :3] = (a[..., :3] * f).astype(np.uint8)
            if legible(Image.fromarray(b, 'RGBA'), bg_lum, max(need, .46)): break
        return Image.fromarray(b, 'RGBA')
    for k in (.35, .5, .65, .8):
        b = a.copy(); b[..., :3] = (a[..., :3] * (1 - k) + tgt * k).astype(np.uint8); cand = Image.fromarray(b, 'RGBA')
        if legible(cand, bg_lum, need): return cand
    return None

def fit(logo, w, h, allow_up=True):
    s = min(w / logo.width, h / logo.height)
    if not allow_up: s = min(s, 1.)
    return logo.resize((max(1, round(logo.width * s)), max(1, round(logo.height * s))), Image.LANCZOS)

def fit_spine(logo, length, thick):
    """returns (image, rotated?). Rotated 90deg CW (title reads top->bottom) unless the upright logo comes out clearly larger (square / stacked logos)."""
    s_rot = min(length / logo.width, thick / logo.height); s_up = min(thick / logo.width, length / logo.height)
    if logo.width / logo.height >= 1.9:                          # v3: a stacked / squarish logo (Doom Eternal) stays upright at the spine's width; turned on its side it was an unreadable block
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

def spine_ready(sl, bg_lum, col, mode=None, accent=(214, 176, 92)):
    """logo on a flat spine colour: single-tone logos become `col`; multi-tone / sticker-style logos (inner detail would turn into a blob) keep their own colours, lifted if needed"""
    if mode and mode not in ('auto',): return prepare(sl, bg_lum, mode, accent)
    st = logo_stats(sl)
    if st['sat'] > .33 and st['ink'] > .12: return sl if legible(sl, bg_lum, .24) else (lift(sl, bg_lum, .24) or sl)                  # a coloured logo (Terraria's green, Dave's yellow ...) loses its inner detail if flooded with one colour
    if st['ink'] < .2 and st['sat'] <= .33 and not mixed(sl): return recolor(sl, col)                    # hair-thin strokes in a muted colour wash out on a flat spine: print them in the spine's type colour (tonal detail kept)
    if mixed(sl): return sl                                                                          # lifting toward white would wash the coloured tile out too
    if st['tone_sd'] > .27 or (st['ink'] > .6 and st['tone_sd'] > .18): return sl if legible(sl, bg_lum, .42) else (lift(sl, bg_lum, .42) or recolor(sl, col))                  # thin metallic / grey logos (Kingdom Come, Hitman) need real contrast, not the bare minimum
    return recolor(sl, col)


def crisp(sl):
    """a logo asset that carries a soft glow / scan-line shadow in its alpha (CoD's lime glow, Kingdom Come, Ori) prints as a foggy smudge on a flat spine: harden the alpha so only the glyphs stay. Returns sl unchanged when the alpha is already crisp"""
    import numpy as np
    from PIL import Image
    a = np.asarray(sl.convert('RGBA'), np.float32)[..., 3] / 255.; hard = float((a > .5).sum())
    if hard < 30 or float(((a > .06) & (a <= .5)).sum()) / hard < .45: return sl
    t = np.clip((a - .62) / .22, 0, 1); t = t * t * (3 - 2 * t); r, g, b, _ = sl.convert('RGBA').split()
    return Image.merge('RGBA', (r, g, b, Image.fromarray((t * 255).astype(np.uint8))))
