#!/usr/bin/env python3
"""Roadmap V2 glyph pool builder.  python build_glyphs.py [--src Docs/Examples/RoadMapRef]
SVG -> resvg -> single-ink alpha mask (white ink on transparent, trimmed, padded) in Assets/glyphs/<name>.png.
Dev-time only: the engine reads the finished PNGs, never the SVGs (resvg is not shipped)."""
import os, glob, json, subprocess, argparse
import numpy as np
import cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..')); OUT = os.path.join(ROOT, 'Assets', 'glyphs')

NAMES = {'dolbydigital_logo_1': 'dolby_digital_stack', 'dolbydigital_logo_2': 'dolby_box', 'dolbydigital_logo_3': 'dolby_dd', 'dolbydigital_logo_4': 'dolby_modern', 'dolbydigital_logo_5': None,
         'hifi_logo_1': 'hifi_block', 'hifi_logo_2': 'hifi_vhs_dolby', 'hifi_logo_3': 'hifi_vhs_stereo', 'steam_logo_1': 'steam_wordmark', 'steam_logo_2': 'steam_lockup', 'steam_logo_3': 'steam_circle', 'steam_logo_4': 'steam_tile', 'vhs_logo_1': 'vhs_box'}

def to_mask(rgba):
    a = np.asarray(rgba.convert('RGBA'), np.float32) / 255; al = a[..., 3]; lum = a[..., :3] @ np.array([.299, .587, .114], np.float32)
    if float(al.min()) > .98:                                    # an opaque picture (logo on its own ground): the ink is whatever differs from the border colour
        bd = np.concatenate([lum[0], lum[-1], lum[:, 0], lum[:, -1]]); m = np.clip(np.abs(lum - float(np.median(bd))) * 2.2, 0, 1)
        return 1 - m if float(m.mean()) > .6 else m
    return al                                                    # transparent ground: the silhouette is the ink (holes stay holes)

def trim(m, pad=8):
    ys, xs = np.nonzero(m > .06)
    if not len(ys): return m
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; return np.pad(m, pad)

def save(name, m, man, w=900):
    m = trim(m); im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)); sc = w / max(im.size)
    im = im.resize((max(1, round(im.width * sc)), max(1, round(im.height * sc))), Image.LANCZOS); rgba = Image.new('RGBA', im.size, (255, 255, 255, 0)); rgba.putalpha(im)
    rgba.save(os.path.join(OUT, name + '.png')); man[name] = dict(w=im.width, h=im.height, ar=round(im.width / im.height, 3))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--src', default=os.path.join(ROOT, 'Docs', 'Examples', 'RoadMapRef')); a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True); man = {}; tmp = os.path.join(ROOT, 'Build', 'rm2', 'svg'); os.makedirs(tmp, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(a.src, '*.svg'))):
        n = os.path.splitext(os.path.basename(f))[0].lower(); p = os.path.join(tmp, n + '.png'); r = subprocess.run(['resvg', '-w', '1400', f, p], capture_output=True, text=True)
        if r.returncode: print('skip', n, r.stderr.strip()[:80]); continue
        m = to_mask(Image.open(p)); n = NAMES.get(n, n)
        if n is None: continue                                                    # a duplicate of another logo (white version of the same file)
        save(n, m, man)
        if n == 'steam_lockup':                                                   # glyph alone = the claw + rings left of the wordmark (first wide column gap)
            col = (m > .3).any(0); xs = np.nonzero(col)[0]; gaps = np.nonzero(np.diff(xs) > 25)[0]
            if len(gaps):
                g = trim(m[:, :xs[gaps[0]] + 6], 0); w_ = trim(m[:, xs[gaps[0]] + 6:], 0); save('steam_glyph', g, man); save('steam_word', w_, man)
                ww = max(g.shape[1], 1); sc = g.shape[1] * 1.05 / w_.shape[1]; wr = cv2.resize(w_, (max(1, round(w_.shape[1] * sc)), max(1, round(w_.shape[0] * sc))), interpolation=cv2.INTER_AREA)   # glyph over the wordmark: for a narrow spine
                gap = int(g.shape[0] * .16); Wd = max(g.shape[1], wr.shape[1]); st = np.zeros((g.shape[0] + gap + wr.shape[0], Wd), np.float32)
                st[:g.shape[0], (Wd - g.shape[1]) // 2:(Wd - g.shape[1]) // 2 + g.shape[1]] = g; st[g.shape[0] + gap:, (Wd - wr.shape[1]) // 2:(Wd - wr.shape[1]) // 2 + wr.shape[1]] = wr; save('steam_stack', st, man)
    json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1); print(len(man), 'glyphs ->', OUT)
    try: import build_glyphs_extra as X; X.main()                                  # part 2: the hand-drawn glyphs (Hi-Fi stack, format marks, decorative shapes)
    except Exception as e: print('extras skipped:', e)

if __name__ == '__main__': main()
