"""Tiny SVG path rasteriser (M L H V C S Z, abs + rel; even-odd via XOR of sub-paths) -> 'L' mask. Used to bake the official Steam mark from thesvg.org (mono variant) into Assets/steam_mark.png"""
import re, numpy as np
from PIL import Image, ImageDraw
def parse(d):
    tok = re.findall(r'[MmLlHhVvCcSsZz]|-?\d*\.?\d+(?:e-?\d+)?', d); i = 0; cmd = None; x = y = sx = sy = 0.; subs = []; cur = []; lc = None
    def num():
        nonlocal i; v = float(tok[i]); i += 1; return v
    while i < len(tok):
        if re.match(r'[A-Za-z]', tok[i]): cmd = tok[i]; i += 1
        if cmd in 'Zz':
            if cur: subs.append(cur); cur = []
            x, y = sx, sy; continue
        rel = cmd.islower(); c = cmd.upper()
        if c == 'M':
            nx, ny = num(), num(); x, y = (x + nx, y + ny) if rel else (nx, ny)
            if cur: subs.append(cur)
            cur = [(x, y)]; sx, sy = x, y; cmd = 'l' if rel else 'L'; lc = None
        elif c == 'L': nx, ny = num(), num(); x, y = (x + nx, y + ny) if rel else (nx, ny); cur.append((x, y)); lc = None
        elif c == 'H': nx = num(); x = x + nx if rel else nx; cur.append((x, y)); lc = None
        elif c == 'V': ny = num(); y = y + ny if rel else ny; cur.append((x, y)); lc = None
        elif c in 'CS':
            if c == 'C': x1, y1 = num(), num(); 
            else: x1, y1 = (2 * x - lc[0], 2 * y - lc[1]) if lc else (x, y)
            if c == 'C': x2, y2, x3, y3 = num(), num(), num(), num()
            else: x2, y2, x3, y3 = num(), num(), num(), num()
            if rel:
                if c == 'C': x1, y1 = x + x1, y + y1
                x2, y2, x3, y3 = x + x2, y + y2, x + x3, y + y3
            for t in np.linspace(0, 1, 24)[1:]: cur.append(((1 - t) ** 3 * x + 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3 * x3, (1 - t) ** 3 * y + 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3 * y3))
            lc = (x2, y2); x, y = x3, y3
        else: raise ValueError('unsupported ' + cmd)
    if cur: subs.append(cur)
    return subs
def raster(d, size=256, vb=24.):
    k = 4; S = size * k; m = np.zeros((S, S), bool)
    for sp in parse(d):
        im = Image.new('L', (S, S), 0); ImageDraw.Draw(im).polygon([(px / vb * S, py / vb * S) for px, py in sp], fill=255); m ^= np.asarray(im) > 127
    return Image.fromarray((m * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS)
